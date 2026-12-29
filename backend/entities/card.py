from entities.enums import CardColor, CardValue


class Card:

    def __init__(self, color: CardColor, value: CardValue):
        
        self.color: CardColor = color
        self.value: CardValue = value


    def to_dict(self) -> dict:
        # Преобразовать карту в словарь для JSONField БД.
        return {"color": self.color.value, "value": self.value.value}

    @staticmethod
    def from_dict(data: dict) -> "Card":
        # Восстановить карту из словаря БД.
        return Card(CardColor(data["color"]), CardValue(data["value"]))
        # Создаём Card из строковых значений enum.

    def can_place_on(self, top_card: "Card" | None) -> bool:
        # Можно ли положить эту карту на верхнюю карту бито.
        result: bool = False

        if top_card is None:
            result = True

        elif self.color == CardColor.WILD:
            # Wild-карту можно положить всегда.
            result = True

        elif self.color == top_card.color:
            result = True

        elif self.value == top_card.value:
            result = True

        return result

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, Card)
            and self.color == other.color
            and self.value == other.value
        )

    def __repr__(self) -> str:
        # Строковое представление для отладки.
        return f"{self.color.value} {self.value.value}"