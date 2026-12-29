from db_models.models import PlayerModel


class PlayerRepository:

    def save(self, player_data: dict) -> PlayerModel:
        """
        Сохранить игрока.
        Если есть 'id' — обновляет, если нет — создаёт.
        """
        player_id = player_data.get("id")
        if player_id:
            player = PlayerModel.objects.get(id=player_id)
            for field, value in player_data.items():
                if field != "id":
                    setattr(player, field, value)
            player.save()
            return player
        player = PlayerModel(**player_data)
        player.save()
        return player

    def find_by_id(self, player_id: int):
        """Найти игрока по id."""
        return PlayerModel.objects.filter(id=player_id).first()

    def find_by_game(self, game_id: int):
        """Все игроки конкретной игры."""
        return list(PlayerModel.objects.filter(game_id=game_id))

    def delete_by_id(self, player_id: int):
        """Удалить игрока по id."""
        PlayerModel.objects.filter(id=player_id).delete()