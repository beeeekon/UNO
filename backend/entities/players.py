import random
from abc import ABC, abstractmethod
from entities.card import Card
from entities.enums import PlayerColor


class Player(ABC):

    def __init__(self, nickname: str, player_id: int | None = None, color: PlayerColor | None = None):
        self.id: int | None = player_id
        self.nickname: str = nickname
        self.color: PlayerColor | None = color
        self.hand: list[Card] = []

    def show_hand(self) -> list[Card]:
        return self.hand

    def take_card(self, card: Card) -> None:
        self.hand.append(card)

    def remove_card(self, card: Card) -> None:
        if card not in self.hand:
            raise ValueError("Такой карты нет в руке")
        self.hand.remove(card)

    @abstractmethod
    def choose_card(self, valid_cards: list[Card]) -> Card | None:
        pass


class HumanPlayer(Player):
    # Игрок-человек.

    def __init__(self, nickname: str, player_id: int | None = None, color: PlayerColor | None = None):
        super().__init__(nickname, player_id, color)

    def choose_card(self, valid_cards: list[Card]) -> Card | None:
        # Человек выбирает карту через интерфейс.
        return None


class BotPlayer(Player):
    # Игрок-бот.

    def __init__(self, nickname: str, player_id: int | None = None, color: PlayerColor | None = None):
        super().__init__(nickname, player_id, color)

    def choose_card(self, valid_cards: list[Card]) -> Card | None:
        # Бот выбирает случайную подходящую карту.
        if not valid_cards:
            return None
        return random.choice(valid_cards)