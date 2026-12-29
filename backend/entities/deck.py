import random
from entities.card import Card
from entities.enums import CardColor, CardValue, DeckType


ACTION_VALUES: list[CardValue] = [CardValue.SKIP, CardValue.REVERSE, CardValue.DRAW2]
# Список спецкарт, привязанных к цвету.


class Deck:
    # Класс колоды. Хранит активную колоду и бито.

    def __init__(self, deck_type: DeckType):
        self.deck_type: DeckType = deck_type
        self.active_deck: list[Card] = self._build()
        # Бито изначально пустое.
        self.discard_pile: list[Card] = []
        random.shuffle(self.active_deck)
        # Перемешиваем колоду.

    def _build(self) -> list[Card]:
        # Базовые цвета без wild
        base_colors: list[CardColor] = [c for c in CardColor if c != CardColor.WILD]
  
        action_values: list[CardValue] = [CardValue.SKIP, CardValue.REVERSE, CardValue.DRAW2]

        wild_values: list[CardValue] = [CardValue.WILD, CardValue.WILD_DRAW4]
        # Параметры по типу колоды: (числа, дублировать ли числа, 
        # сколько копий спецкарты на цвет, сколько wild каждого вида).
        params: dict[DeckType, tuple[list[int], bool, int, int]] = {
            DeckType.MINI: (list(range(4, 10)), False, 1, 1),
            # mini: 4-9 без дублей, по 1 спецкарте на цвет, по 1 wild каждого вида.
            DeckType.CLASSIC: (list(range(0, 10)), True, 0, 0),
            # classic: 0-9 с дублями 1-9, без спецкарт.
            DeckType.SPECIAL: (list(range(0, 10)), True, 2, 4),
            # special: 0-9 с дублями 1-9, по 2 спецкарты на цвет, по 4 wild каждого вида.
        }
        numbers, duplicate, action_copies, wild_copies = params[self.deck_type]
        cards: list[Card] = []

        # Числовые карты по цветам.
        for color in base_colors:
            for num in numbers:
                cards.append(Card(color, CardValue(str(num))))
                # Дубли чисел 1-9 (только classic/special).
                if duplicate and num != 0:
                    cards.append(Card(color, CardValue(str(num))))

        # Цветные спецкарты.
        for color in base_colors:
            for value in action_values:
                for _ in range(action_copies):
                    cards.append(Card(color, value))

        # Wild-карты.
        for value in wild_values:
            for _ in range(wild_copies):
                cards.append(Card(CardColor.WILD, value))

        return cards

    def draw(self) -> Card | None:
        # Вытащить верхнюю карту из активной колоды.
        # Возвращает Card или None, если взять нечего.
        if not self.active_deck:
            self._refill()
        if not self.active_deck:
            # Если после перемешивания бито колода всё ещё пуста вернуть None
            return None
        return self.active_deck.pop()

    def put_to_discard(self, card: Card) -> None:
        # Положить карту в бито.
        self.discard_pile.append(card)

    def top_card(self) -> Card | None:
        # Верхняя карта бито или None.
        if not self.discard_pile:
            return None
        return self.discard_pile[-1]

    def _refill(self) -> None:
        # Вернуть бито в активную колоду, оставив верхнюю карту.
        if len(self.discard_pile) > 1:
            top: Card = self.discard_pile[-1]
            rest: list[Card] = self.discard_pile[:-1]
            random.shuffle(rest)
            self.active_deck = rest
            self.discard_pile = [top]