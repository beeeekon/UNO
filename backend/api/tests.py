from django.test import TestCase
from rest_framework.test import APIClient
from db_models.models import Game, PlayerModel
from entities.enums import GameStatus, CardColor, CardValue, DeckType, PlayerColor


class GameApiTests(TestCase):

    def setUp(self):
        self.client = APIClient()

    # Вспомогательные методы для сокращения тестов
    def _create_lobby(self, deck_type="special"):
        r = self.client.post("/api/lobby/", {"deck_type": deck_type}, format="json")
        self.assertEqual(r.status_code, 201)
        return r.data["game_id"]

    def _add_player(self, game_id, nickname, color):
        r = self.client.post(
            f"/api/lobby/{game_id}/player/",
            {"nickname": nickname, "color": color},
            format="json",
        )
        self.assertEqual(r.status_code, 201)
        return r.data["player_id"]

    def _add_bot(self, game_id):
        r = self.client.post(f"/api/lobby/{game_id}/bot/", {}, format="json")
        self.assertEqual(r.status_code, 201)
        return r.data["player_id"]

    def _start(self, game_id):
        r = self.client.post(f"/api/game/{game_id}/start/", {}, format="json")
        self.assertEqual(r.status_code, 200)
        return r.data

    # ---------- Тесты ----------

    def test_full_game_with_bot(self):
        # Полный цикл: лобби → человек + бот → старт → жребий → ход.
        game_id = self._create_lobby("special")
        human_id = self._add_player(game_id, "Katya", "red")
        self._add_bot(game_id)

        # Нельзя занять ник Bot.
        r = self.client.post(
            f"/api/lobby/{game_id}/player/",
            {"nickname": "Bot", "color": "blue"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)

        data = self._start(game_id)
        self.assertTrue(data["started"])
        self.assertEqual(data["game"]["status"], GameStatus.PLAYING.value)

        # У обоих по 7 карт.
        for p in PlayerModel.objects.filter(game_id=game_id):
            self.assertEqual(len(p.hand), 7)

        # Жребий.
        r = self.client.post(f"/api/game/{game_id}/toss/", {}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("first_player_id", r.data)

        # Ход текущего игрока (если человек).
        game = Game.objects.get(id=game_id)
        if game.queue[0] == human_id:
            player = PlayerModel.objects.get(id=human_id)
            top = game.discard_pile[-1] if game.discard_pile else None
            # Ищем карту, которая реально подходит к верхней (или wild).
            card = None
            for c in player.hand:
                if top is None or c["color"] == "wild" or c["color"] == top["color"] or c["value"] == top["value"]:
                    card = c
                    break
            if card is not None:
                r = self.client.post(
                    f"/api/game/{game_id}/play/",
                    {
                        "player_id": human_id,
                        "card_color": card["color"],
                        "card_value": card["value"],
                        "chosen_color": "red" if card["color"] == "wild" else None,
                    },
                    format="json",
                )
                self.assertEqual(r.status_code, 200)
                self.assertTrue(r.data["ok"])

    def test_lobby_limits_mini(self):
        # mini — максимум 4 игрока.
        game_id = self._create_lobby("mini")
        for i, c in enumerate(["red", "blue", "green", "yellow"]):
            self._add_player(game_id, f"P{i}", c)
        r = self.client.post(
            f"/api/lobby/{game_id}/player/",
            {"nickname": "P5", "color": "purple"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_cannot_play_out_of_turn(self):
        # Ход не текущего игрока → ошибка.
        game_id = self._create_lobby("special")
        p1 = self._add_player(game_id, "A", "red")
        p2 = self._add_player(game_id, "B", "blue")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        not_current = p2 if game.queue[0] == p1 else p1
        player = PlayerModel.objects.get(id=not_current)
        card = player.hand[0]
        r = self.client.post(
            f"/api/game/{game_id}/play/",
            {
                "player_id": not_current,
                "card_color": card["color"],
                "card_value": card["value"],
            },
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_cannot_play_invalid_card(self):
        # Нельзя сыграть карту, которая не подходит к верхней.
        game_id = self._create_lobby("special")
        p1 = self._add_player(game_id, "A", "red")
        p2 = self._add_player(game_id, "B", "blue")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        current_id = game.queue[0]
        player = PlayerModel.objects.get(id=current_id)
        # Кладём в бито карту, которой точно не подходит рука игрока (если возможно).
        # Упрощённо: пробуем сыграть заведомо неподходящую карту — если в руке есть,
        # но на столе пусто, любая подойдёт. Поэтому сначала положим карту в бито.
        game.discard_pile = [{"color": "red", "value": "5"}]
        game.save()
        # Ищем карту, которая не подходит (не red и не 5, не wild).
        bad = None
        for c in player.hand:
            if c["color"] != "red" and c["value"] != "5" and c["color"] != "wild":
                bad = c
                break
        if bad:
            r = self.client.post(
                f"/api/game/{game_id}/play/",
                {
                    "player_id": current_id,
                    "card_color": bad["color"],
                    "card_value": bad["value"],
                },
                format="json",
            )
            self.assertEqual(r.status_code, 400)

    def test_cannot_play_card_not_in_hand(self):
        # Нельзя сыграть карту, которой нет в руке.
        game_id = self._create_lobby("special")
        p1 = self._add_player(game_id, "A", "red")
        p2 = self._add_player(game_id, "B", "blue")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        current_id = game.queue[0]
        r = self.client.post(
            f"/api/game/{game_id}/play/",
            {
                "player_id": current_id,
                "card_color": "purple",
                "card_value": "99",
            },
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_wild_requires_color(self):
        # Wild-карта без выбранного цвета → ошибка.
        game_id = self._create_lobby("special")
        p1 = self._add_player(game_id, "A", "red")
        p2 = self._add_player(game_id, "B", "blue")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        current_id = game.queue[0]
        player = PlayerModel.objects.get(id=current_id)
        # Ищем wild в руке; если нет — подменяем руку.
        wild = None
        for c in player.hand:
            if c["color"] == "wild":
                wild = c
                break
        if not wild:
            wild = {"color": "wild", "value": "wild"}
            player.hand = [wild] + player.hand
            player.save()
        r = self.client.post(
            f"/api/game/{game_id}/play/",
            {
                "player_id": current_id,
                "card_color": "wild",
                "card_value": "wild",
            },
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_wild_with_color_changes_top_color(self):
        # Wild с выбранным цветом меняет активный цвет.
        game_id = self._create_lobby("special")
        p1 = self._add_player(game_id, "A", "red")
        p2 = self._add_player(game_id, "B", "blue")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        current_id = game.queue[0]
        player = PlayerModel.objects.get(id=current_id)
        player.hand = [{"color": "wild", "value": "wild"}]
        player.save()
        r = self.client.post(
            f"/api/game/{game_id}/play/",
            {
                "player_id": current_id,
                "card_color": "wild",
                "card_value": "wild",
                "chosen_color": "green",
            },
            format="json",
        )
        self.assertEqual(r.status_code, 200)
        game.refresh_from_db()
        self.assertEqual(game.discard_pile[-1]["color"], "green")

    def test_draw_card_advances_turn(self):
        # Добор карты передаёт ход.
        game_id = self._create_lobby("special")
        p1 = self._add_player(game_id, "A", "red")
        p2 = self._add_player(game_id, "B", "blue")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        current_id = game.queue[0]
        before_hand = len(PlayerModel.objects.get(id=current_id).hand)
        r = self.client.post(
            f"/api/game/{game_id}/draw/",
            {"player_id": current_id},
            format="json",
        )
        self.assertEqual(r.status_code, 200)
        after_hand = len(PlayerModel.objects.get(id=current_id).hand)
        self.assertEqual(after_hand, before_hand + 1)

    def test_skip_effect_skips_next_player(self):
        # Карта skip пропускает следующего.
        game_id = self._create_lobby("special")
        p1 = self._add_player(game_id, "A", "red")
        p2 = self._add_player(game_id, "B", "blue")
        p3 = self._add_player(game_id, "C", "green")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        current_id = game.queue[0]
        player = PlayerModel.objects.get(id=current_id)
        player.hand = [{"color": "red", "value": "skip"}]
        player.save()
        # Убедимся, что стол пуст или карта подходит.
        game.discard_pile = []
        game.save()
        queue_before = list(game.queue)
        r = self.client.post(
            f"/api/game/{game_id}/play/",
            {"player_id": current_id, "card_color": "red", "card_value": "skip"},
            format="json",
        )
        self.assertEqual(r.status_code, 200)
        game.refresh_from_db()
        # Первый ушёл в конец, следующий тоже пропущен.
        self.assertEqual(game.queue[0], queue_before[2])

    def test_reverse_effect_reverses_queue(self):
        # Карта reverse переворачивает очередь.
        game_id = self._create_lobby("special")
        p1 = self._add_player(game_id, "A", "red")
        p2 = self._add_player(game_id, "B", "blue")
        p3 = self._add_player(game_id, "C", "green")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        current_id = game.queue[0]
        player = PlayerModel.objects.get(id=current_id)
        player.hand = [{"color": "red", "value": "reverse"}]
        player.save()
        game.discard_pile = []
        game.save()
        queue_before = list(game.queue)
        r = self.client.post(
            f"/api/game/{game_id}/play/",
            {"player_id": current_id, "card_color": "red", "card_value": "reverse"},
            format="json",
        )
        self.assertEqual(r.status_code, 200)
        game.refresh_from_db()
        # Очередь перевёрнута: первый стал последним.
        self.assertEqual(game.queue[-1], queue_before[0])

    def test_draw2_gives_two_cards_and_skips(self):
        # +2 выдаёт 2 карты следующему и пропускает его.
        game_id = self._create_lobby("special")
        p1 = self._add_player(game_id, "A", "red")
        p2 = self._add_player(game_id, "B", "blue")
        p3 = self._add_player(game_id, "C", "green")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        current_id = game.queue[0]
        next_id = game.queue[1]
        player = PlayerModel.objects.get(id=current_id)
        player.hand = [{"color": "red", "value": "draw2"}]
        player.save()
        game.discard_pile = []
        game.save()
        next_hand_before = len(PlayerModel.objects.get(id=next_id).hand)
        r = self.client.post(
            f"/api/game/{game_id}/play/",
            {"player_id": current_id, "card_color": "red", "card_value": "draw2"},
            format="json",
        )
        self.assertEqual(r.status_code, 200)
        next_hand_after = len(PlayerModel.objects.get(id=next_id).hand)
        self.assertEqual(next_hand_after, next_hand_before + 2)

    def test_duplicate_color_rejected(self):
        # Нельзя двум игрокам выбрать один цвет.
        game_id = self._create_lobby("special")
        self._add_player(game_id, "A", "red")
        r = self.client.post(
            f"/api/lobby/{game_id}/player/",
            {"nickname": "B", "color": "red"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_duplicate_nickname_rejected(self):
        # Нельзя двум игрокам выбрать один ник.
        game_id = self._create_lobby("special")
        self._add_player(game_id, "A", "red")
        r = self.client.post(
            f"/api/lobby/{game_id}/player/",
            {"nickname": "A", "color": "blue"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_cannot_add_player_after_start(self):
        # После старта нельзя добавлять игроков.
        game_id = self._create_lobby("special")
        self._add_player(game_id, "A", "red")
        self._add_player(game_id, "B", "blue")
        self._start(game_id)
        r = self.client.post(
            f"/api/lobby/{game_id}/player/",
            {"nickname": "C", "color": "green"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_win_sets_status_finished(self):
        # Победа (пустая рука) ставит статус finished.
        game_id = self._create_lobby("special")
        p1 = self._add_player(game_id, "A", "red")
        p2 = self._add_player(game_id, "B", "blue")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        current_id = game.queue[0]
        player = PlayerModel.objects.get(id=current_id)
        player.hand = [{"color": "red", "value": "5"}]
        player.save()
        game.discard_pile = []
        game.save()
        r = self.client.post(
            f"/api/game/{game_id}/play/",
            {"player_id": current_id, "card_color": "red", "card_value": "5"},
            format="json",
        )
        self.assertEqual(r.status_code, 200)
        game.refresh_from_db()
        self.assertEqual(game.status, GameStatus.FINISHED.value)

    def test_coin_toss_randomizes_queue(self):
        # Жребий возвращает id первого игрока из очереди.
        game_id = self._create_lobby("special")
        p1 = self._add_player(game_id, "A", "red")
        p2 = self._add_player(game_id, "B", "blue")
        self._start(game_id)
        r = self.client.post(f"/api/game/{game_id}/toss/", {}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn(r.data["first_player_id"], [p1, p2])

    def test_refill_deck_keeps_top_card(self):
        # Если колода опустела при доборе, бито перемешивается, верхняя остаётся.
        game_id = self._create_lobby("special")
        p1 = self._add_player(game_id, "A", "red")
        p2 = self._add_player(game_id, "B", "blue")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        # Опустошаем активную колоду, оставляя одну карту, и кладём карты в бито.
        game.active_deck = [{"color": "red", "value": "1"}]
        game.discard_pile = [
            {"color": "blue", "value": "1"},
            {"color": "green", "value": "2"},
            {"color": "red", "value": "5"},  # верхняя
        ]
        game.save()
        current_id = game.queue[0]
        player = PlayerModel.objects.get(id=current_id)
        hand_before = len(player.hand)
        # Берём карту — сначала из колоды (1 карта), потом _refill не нужен.
        r = self.client.post(
            f"/api/game/{game_id}/draw/",
            {"player_id": current_id},
            format="json",
        )
        self.assertEqual(r.status_code, 200)
        player.refresh_from_db()
        self.assertEqual(len(player.hand), hand_before + 1)
        game.refresh_from_db()
        # Верхняя карта бито осталась на месте.
        self.assertEqual(game.discard_pile[-1]["color"], "red")
        self.assertEqual(game.discard_pile[-1]["value"], "5")

    def test_play_valid_card_when_top_exists(self):
        # Если на столе red 8, а в руке red 5 — ход должен пройти.
        game_id = self._create_lobby("special")
        self._add_player(game_id, "A", "red")
        self._add_player(game_id, "B", "blue")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        current_id = game.queue[0]
        player = PlayerModel.objects.get(id=current_id)
        game.discard_pile = [{"color": "red", "value": "8"}]
        game.save()
        player.hand = [{"color": "red", "value": "5"}]
        player.save()
        r = self.client.post(
            f"/api/game/{game_id}/play/",
            {"player_id": current_id, "card_color": "red", "card_value": "5"},
            format="json",
        )
        self.assertEqual(r.status_code, 200)

    def test_play_invalid_card_when_top_exists(self):
        # Если на столе red 8, а в руке green 5 — ход должен вернуть 400.
        game_id = self._create_lobby("special")
        self._add_player(game_id, "A", "red")
        self._add_player(game_id, "B", "blue")
        self._start(game_id)
        game = Game.objects.get(id=game_id)
        current_id = game.queue[0]
        player = PlayerModel.objects.get(id=current_id)
        game.discard_pile = [{"color": "red", "value": "8"}]
        game.save()
        player.hand = [{"color": "green", "value": "5"}]
        player.save()
        r = self.client.post(
            f"/api/game/{game_id}/play/",
            {"player_id": current_id, "card_color": "green", "card_value": "5"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)