import random
import logging
from entities.enums import CardColor, CardValue, DeckType, PlayerColor, GameStatus
from entities.deck import Deck
from entities.card import Card
from entities.players import HumanPlayer, BotPlayer, Player
from repositories.game_repo import GameRepository
from repositories.player_repo import PlayerRepository
from dto.game_dto import (
    PlayerResponseDto,
    GameResponseDto,
    StartGameResponseDto,
    CoinTossResponseDto,
    ActionResponseDto,
)

logger = logging.getLogger(__name__)


class GameService:

    def __init__(self) -> None:
        self.game_repo: GameRepository = GameRepository()
        self.player_repo: PlayerRepository = PlayerRepository()

    # ---------- Публичные методы: лобби ----------

    def create_lobby(self, deck_type: DeckType) -> int:
        game = self.game_repo.save({
            "deck_type": deck_type.value,
            "status": GameStatus.LOBBY.value,
            "active_deck": [],
            "discard_pile": [],
            "direction": 1,
            "queue": [],
        })
        logger.info(f"Лобби {game.id} создано")
        return game.id

    def add_player(self, game_id: int, nickname: str, color: PlayerColor) -> int:
        game = self.game_repo.find_by_id(game_id)

        if game is None:
            raise ValueError("Лобби не найдено")

        if game.status != GameStatus.LOBBY.value:
            raise ValueError("Добавлять игроков можно только в лобби")

        if nickname.strip().lower() == "bot":
            raise ValueError("Ник 'Bot' зарезервирован для бота")

        self._ensure_nickname_unique(game, nickname)
        self._ensure_color_free(game, color)

        if len(game.queue) >= self._max_players_for_deck(game.deck_type):
            raise ValueError("Достигнут максимум игроков для этого типа колоды")

        model = self.player_repo.save({
            "game_id": game_id,
            "nickname": nickname,
            "is_bot": False,
            "color": color.value,
            "hand": [],
        })

        game.queue = list(game.queue) + [model.id]
        self.game_repo.save({"id": game_id, "queue": game.queue})
        logger.info(f"Игрок {nickname} добавлен в лобби {game_id}")
        return model.id

    def add_bot(self, game_id: int) -> int:
        game = self.game_repo.find_by_id(game_id)

        if game is None:
            raise ValueError("Лобби не найдено")

        if game.status != GameStatus.LOBBY.value:
            raise ValueError("Добавлять бота можно только в лобби")

        self._ensure_nickname_unique(game, "Bot")

        if len(game.queue) >= self._max_players_for_deck(game.deck_type):
            raise ValueError("Достигнут максимум игроков для этого типа колоды")

        free_colors: list[PlayerColor] = self._get_free_colors(game)
        if not free_colors:
            raise ValueError("Нет свободных цветов для бота")

        color: PlayerColor = random.choice(free_colors)

        model = self.player_repo.save({
            "game_id": game_id,
            "nickname": "Bot",
            "is_bot": True,
            "color": color.value,
            "hand": [],
        })

        game.queue = list(game.queue) + [model.id]
        self.game_repo.save({"id": game_id, "queue": game.queue})
        logger.info(f"Бот добавлен в лобби {game_id}")
        return model.id

    def start_game(self, game_id: int) -> StartGameResponseDto:
        game = self.game_repo.find_by_id(game_id)

        if game is None:
            raise ValueError("Лобби не найдено")

        if game.status != GameStatus.LOBBY.value:
            raise ValueError("Игра уже началась или завершена")

        if len(game.queue) < 2:
            raise ValueError("Нужно минимум 2 игрока")

        if len(game.queue) > self._max_players_for_deck(game.deck_type):
            raise ValueError("Игроков больше, чем позволяет тип колоды")

        players: list[Player] = [self._load_player(pid) for pid in game.queue]

        deck: Deck = Deck(DeckType(game.deck_type))
        self._deal_cards(players, deck)

        for player in players:
            self._save_player_hand(player)

        self.game_repo.save({
            "id": game_id,
            "status": GameStatus.PLAYING.value,
            "active_deck": [c.to_dict() for c in deck.active_deck],
            "discard_pile": [c.to_dict() for c in deck.discard_pile],
            "queue": [p.id for p in players],
            "direction": 1,
        })

        logger.info(f"Игра {game_id} началась")

        # Если первый — бот, пусть сходит.
        self._run_bots(game_id)

        game = self.game_repo.find_by_id(game_id)
        return StartGameResponseDto(started=True, game=self._to_game_dto(game))

    # ---------- Публичные методы: игра ----------

    def coin_toss(self, game_id: int) -> CoinTossResponseDto:
        game = self.game_repo.find_by_id(game_id)

        if game is None:
            raise ValueError("Игра не найдена")

        if game.status != GameStatus.PLAYING.value:
            raise ValueError("Жребий возможен только когда игра идёт")

        queue: list[int] = list(game.queue)
        random.shuffle(queue)
        self.game_repo.save({"id": game_id, "queue": queue})

        logger.info(f"Жребий: первый игрок id={queue[0]}")

        self._run_bots(game_id)

        return CoinTossResponseDto(first_player_id=queue[0])

    def play_card(self, game_id: int, player_id: int, card_color: str,
                  card_value: str, chosen_color: CardColor | None = None) -> ActionResponseDto:
        game = self.game_repo.find_by_id(game_id)

        if game is None:
            raise ValueError("Игра не найдена")

        if game.status != GameStatus.PLAYING.value:
            raise ValueError("Игра ещё не началась")

        self._ensure_player_turn(game, player_id)
        player: Player = self._load_player(player_id)
        card: Card = self._find_card_in_hand(player, card_color, card_value)
        self._ensure_card_can_be_played(game, card)
        self._apply_wild_color(card, chosen_color)
        player.remove_card(card)
        self._update_discard(game, card)
        self._check_win(game, player)

        need_advance, skip, message = self._apply_card_effect(game, player, card)
        if need_advance:
            self._advance_turn(game, skip)

        self._save_player_hand(player)
        self._save_game_state(game)

        self._run_bots(game_id)

        game = self.game_repo.find_by_id(game_id)
        return ActionResponseDto(ok=True, game=self._to_game_dto(game), message=message)

    def draw_card(self, game_id: int, player_id: int) -> ActionResponseDto:
        game = self.game_repo.find_by_id(game_id)

        if game is None:
            raise ValueError("Игра не найдена")

        if game.status != GameStatus.PLAYING.value:
            raise ValueError("Игра ещё не началась")

        self._ensure_player_turn(game, player_id)
        player: Player = self._load_player(player_id)
        deck: Deck = self._load_deck(game)
        card: Card | None = deck.draw()

        if card is None:
            raise ValueError("Колода пуста — взять карту невозможно")

        player.take_card(card)
        self._save_player_hand(player)
        self._save_deck_state(game, deck)

        self._advance_turn(game)
        self._save_game_state(game)

        logger.info(f"Игрок {player.nickname} взял карту {card}")

        self._run_bots(game_id)

        game = self.game_repo.find_by_id(game_id)
        return ActionResponseDto(ok=True, game=self._to_game_dto(game), message=f"Игрок {player.nickname} взял карту")

    def get_game_state(self, game_id: int) -> GameResponseDto:
        game = self.game_repo.find_by_id(game_id)
        if game is None:
            raise ValueError("Игра не найдена")
        return self._to_game_dto(game)

    # ---------- Приватные методы: DTO ----------

    def _to_game_dto(self, game) -> GameResponseDto:
        players = self.player_repo.find_by_game(game.id)
        return GameResponseDto(
            id=game.id,
            status=game.status,
            deck_type=game.deck_type,
            active_deck=game.active_deck,
            discard_pile=game.discard_pile,
            direction=game.direction,
            queue=game.queue,
            players=[
                PlayerResponseDto(
                    id=p.id,
                    nickname=p.nickname,
                    color=p.color,
                    hand=p.hand,
                    is_bot=p.is_bot,
                )
                for p in players
            ],
        )

    # ---------- Приватные методы: ход бота ----------

    def _run_bots(self, game_id: int) -> None:
        # Бот ходит сам, пока очередь не дойдёт до человека или игра не закончится.
        for _ in range(10):
            game = self.game_repo.find_by_id(game_id)
            if game is None or game.status != GameStatus.PLAYING.value:
                return
            if not game.queue:
                return
            current_id: int = game.queue[0]
            player: Player = self._load_player(current_id)
            if not isinstance(player, BotPlayer):
                return

            valid_cards: list[Card] = self._get_valid_cards(game, player)
            if not valid_cards:
                self._bot_draw(game_id, current_id)
            else:
                chosen: Card | None = player.choose_card(valid_cards)
                if chosen is None:
                    self._bot_draw(game_id, current_id)
                else:
                    chosen_color = None
                    if chosen.color == CardColor.WILD:
                        chosen_color = random.choice([
                            CardColor.RED, CardColor.BLUE, CardColor.GREEN, CardColor.YELLOW
                        ])
                    self._bot_play(game_id, current_id, chosen, chosen_color)

    def _bot_play(self, game_id: int, player_id: int, card: Card, chosen_color: CardColor | None) -> None:
        game = self.game_repo.find_by_id(game_id)
        player: Player = self._load_player(player_id)

        self._apply_wild_color(card, chosen_color)
        player.remove_card(card)
        self._update_discard(game, card)
        self._check_win(game, player)

        need_advance, skip, _ = self._apply_card_effect(game, player, card)
        if need_advance:
            self._advance_turn(game, skip)

        self._save_player_hand(player)
        self._save_game_state(game)

    def _bot_draw(self, game_id: int, player_id: int) -> None:
        game = self.game_repo.find_by_id(game_id)
        player: Player = self._load_player(player_id)
        deck: Deck = self._load_deck(game)
        card: Card | None = deck.draw()

        if card is not None:
            player.take_card(card)

        self._save_player_hand(player)
        self._save_deck_state(game, deck)

        self._advance_turn(game)
        self._save_game_state(game)

    # ---------- Приватные методы: проверки лобби ----------

    def _ensure_nickname_unique(self, game, nickname: str) -> None:
        players = self.player_repo.find_by_game(game.id)
        if any(p.nickname == nickname for p in players):
            raise ValueError(f"Ник {nickname} уже занят")

    def _ensure_color_free(self, game, color: PlayerColor) -> None:
        players = self.player_repo.find_by_game(game.id)
        if any(p.color == color.value for p in players):
            raise ValueError(f"Цвет {color.value} уже занят")

    def _get_free_colors(self, game) -> list[PlayerColor]:
        players = self.player_repo.find_by_game(game.id)
        used: set[str] = {p.color for p in players if p.color}
        return [c for c in PlayerColor if c.value not in used]

    def _max_players_for_deck(self, deck_type: str) -> int:
        limits: dict[str, int] = {
            DeckType.MINI.value: 4,
            DeckType.CLASSIC.value: 10,
            DeckType.SPECIAL.value: 10,
        }
        return limits.get(deck_type, 4)

    # ---------- Приватные методы: загрузка/сохранение ----------

    def _load_player(self, player_id: int) -> Player:
        model = self.player_repo.find_by_id(player_id)
        if model is None:
            raise ValueError("Игрок не найден")

        player: Player = (
            BotPlayer(model.nickname, player_id=model.id)
            if model.is_bot
            else HumanPlayer(model.nickname, player_id=model.id)
        )
        player.color = PlayerColor(model.color) if model.color else None
        player.hand = [Card.from_dict(c) for c in model.hand]
        return player

    def _load_deck(self, game) -> Deck:
        deck: Deck = Deck(DeckType(game.deck_type))
        deck.active_deck = [Card.from_dict(c) for c in game.active_deck]
        deck.discard_pile = [Card.from_dict(c) for c in game.discard_pile]
        return deck

    def _deal_cards(self, players: list[Player], deck: Deck) -> None:
        for player in players:
            for _ in range(7):
                card: Card | None = deck.draw()
                if card is None:
                    raise ValueError("В колоде недостаточно карт для раздачи")
                player.take_card(card)

    def _find_card_in_hand(self, player: Player, card_color: str, card_value: str) -> Card:
        for card in player.hand:
            if card.color.value == card_color and card.value.value == card_value:
                return card
        raise ValueError("Такой карты нет в руке")

    # ---------- Приватные методы: проверки хода ----------

    def _ensure_player_turn(self, game, player_id: int) -> None:
        if not game.queue or game.queue[0] != player_id:
            raise ValueError("Сейчас не твой ход")

    def _ensure_card_can_be_played(self, game, card: Card) -> None:
        top_card: Card | None = None
        if game.discard_pile:
            top_card = Card.from_dict(game.discard_pile[-1])
        if not card.can_place_on(top_card):
            raise ValueError("Эту карту нельзя сыграть")

    def _get_valid_cards(self, game, player: Player) -> list[Card]:
        top_card: Card | None = None
        if game.discard_pile:
            top_card = Card.from_dict(game.discard_pile[-1])
        return [card for card in player.hand if card.can_place_on(top_card)]

    # ---------- Приватные методы: применение хода ----------

    def _apply_wild_color(self, card: Card, chosen_color: CardColor | None) -> None:
        if card.color == CardColor.WILD:
            if chosen_color is None or chosen_color == CardColor.WILD:
                raise ValueError("Для wild нужно выбрать цвет")
            card.color = chosen_color
    def _update_discard(self, game, card: Card) -> None:
        game.discard_pile.append(card.to_dict())

    COLOR_NAMES = {
        "red": "красный",
        "blue": "синий",
        "green": "зелёный",
        "yellow": "жёлтый",
        "purple": "фиолетовый",
        "orange": "оранжевый",
        "pink": "розовый",
        "cyan": "голубой",
        "brown": "коричневый",
        "gray": "серый",
        "wild": "универсальный",
    }

    def _color_ru(self, color_value: str) -> str:
        return self.COLOR_NAMES.get(color_value, color_value)

    def _apply_card_effect(self, game, player: Player, card: Card) -> tuple[bool, bool, str]:
        value: CardValue = card.value
        color_ru = self._color_ru(card.color.value)

        if value == CardValue.SKIP:
            return True, True, f"Игрок {player.nickname} сыграл пропуск хода — следующий пропускает"

        if value == CardValue.REVERSE:
            self._reverse_queue(game)
            return False, False, f"Игрок {player.nickname} сменил направление"

        if value == CardValue.DRAW2:
            self._give_cards_to_next(game, 2)
            return True, True, "Следующий игрок берёт 2 карты и пропускает ход"

        if value == CardValue.WILD_DRAW4:
            self._give_cards_to_next(game, 4)
            return True, True, "Следующий игрок берёт 4 карты и пропускает ход"

        if value == CardValue.WILD:
            return True, False, f"Игрок {player.nickname} выбрал цвет: {color_ru}"

        return True, False, f"Игрок {player.nickname} сыграл {color_ru} {card.value.value}"

    def _reverse_queue(self, game) -> None:
        queue: list[int] = list(game.queue)
        if not queue:
            return
        current: int = queue.pop(0)
        queue.reverse()
        queue.append(current)
        game.queue = queue
        game.direction = -game.direction

    def _give_cards_to_next(self, game, count: int) -> None:
        if len(game.queue) < 2:
            return

        next_id: int = game.queue[1]
        next_player: Player = self._load_player(next_id)
        deck: Deck = self._load_deck(game)

        given: int = 0
        while given < count:
            card: Card | None = deck.draw()
            if card is None:
                break
            next_player.take_card(card)
            given += 1

        self._save_player_hand(next_player)
        self._save_deck_state(game, deck)

    def _advance_turn(self, game, skip: bool = False) -> None:
        queue: list[int] = list(game.queue)
        if not queue:
            return

        first: int = queue.pop(0)
        queue.append(first)

        if skip and queue:
            second: int = queue.pop(0)
            queue.append(second)

        game.queue = queue

    # ---------- Приватные методы: сохранение ----------

    def _save_player_hand(self, player: Player) -> None:
        model = self.player_repo.find_by_id(player.id)
        model.hand = [c.to_dict() for c in player.hand]
        if player.color is not None:
            model.color = player.color.value
        model.save()

    def _save_game_state(self, game) -> None:
        self.game_repo.save({
            "id": game.id,
            "active_deck": game.active_deck,
            "discard_pile": game.discard_pile,
            "queue": game.queue,
            "direction": game.direction,
        })

    def _save_deck_state(self, game, deck: Deck) -> None:
        game.active_deck = [c.to_dict() for c in deck.active_deck]
        game.discard_pile = [c.to_dict() for c in deck.discard_pile]
        self._save_game_state(game)

    def _check_win(self, game, player: Player) -> None:
        if not player.hand:
            self.game_repo.save({"id": game.id, "status": GameStatus.FINISHED.value})
            logger.info(f"Игрок {player.nickname} победил!")

    def finish_game(self, game_id: int) -> ActionResponseDto:
        # Досрочно завершить игру.
        game = self.game_repo.find_by_id(game_id)
        if game is None:
            raise ValueError("Игра не найдена")
        if game.status != GameStatus.PLAYING.value:
            raise ValueError("Игра уже завершена")
        self.game_repo.save({"id": game_id, "status": GameStatus.FINISHED.value})
        game = self.game_repo.find_by_id(game_id)
        return ActionResponseDto(ok=True, game=self._to_game_dto(game), message="Игра завершена досрочно")