
from rest_framework import serializers
from db_models.models import Game, PlayerModel
# сериализаторы: превращают модели БД в JSON для ответа API.

class PlayerSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlayerModel
        fields = ["id", "nickname", "color", "hand", "is_bot"]


class GameSerializer(serializers.ModelSerializer):
    players = PlayerSerializer(many=True, read_only=True)

    class Meta:
        model = Game
        fields = [
            "id",
            "status",
            "deck_type",
            "active_deck",
            "discard_pile",
            "direction",
            "queue",
            "players",
        ]