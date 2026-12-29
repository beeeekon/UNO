from django.db import models as dj_models


class Game(dj_models.Model):
    """Таблица партии в БД."""
    DECK_CLASSIC = "classic"
    DECK_SPECIAL = "special"
    DECK_MINI = "mini"
    DECK_CHOICES = [
        (DECK_CLASSIC, "Классика (0-9)"),
        (DECK_SPECIAL, "Со спецкартами"),
        (DECK_MINI, "Мини (4-9 + спец)"),
    ]

    status = dj_models.CharField(max_length=10, default="playing")
    deck_type = dj_models.CharField(max_length=10, choices=DECK_CHOICES, default=DECK_SPECIAL)

    active_deck = dj_models.JSONField(default=list)
    discard_pile = dj_models.JSONField(default=list)

    direction = dj_models.IntegerField(default=1)

    queue = dj_models.JSONField(default=list)
    # Список id игроков в очереди

    created_at = dj_models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "games"


class PlayerModel(dj_models.Model):
    """Игрок (человек или бот)."""
    game = dj_models.ForeignKey(Game, on_delete=dj_models.CASCADE, related_name="players")
    nickname = dj_models.CharField(max_length=50)
    color = dj_models.CharField(max_length=10, default="")
    hand = dj_models.JSONField(default=list)
    is_bot = dj_models.BooleanField(default=False)

    class Meta:
        db_table = "players"