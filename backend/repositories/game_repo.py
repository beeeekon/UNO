from db_models.models import Game



class GameRepository:

    def save(self, game_data: dict) -> Game:
        """
        Сохранить игру.
        Если есть 'id' — обновляет запись, если нет — создаёт новую.
        """
        game_id = game_data.get("id")
        if game_id:
            game = Game.objects.get(id=game_id)
            for field, value in game_data.items():
                if field != "id":
                    setattr(game, field, value)
            game.save()
            return game
        game = Game(**game_data)
        game.save()
        return game

    def find_by_id(self, game_id: int):
        """Найти игру по id. Вернёт объект Game или None."""
        return Game.objects.filter(id=game_id).first()

    def delete_by_id(self, game_id: int):
        """Удалить игру по id."""
        Game.objects.filter(id=game_id).delete()