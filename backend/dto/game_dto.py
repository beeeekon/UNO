from dataclasses import dataclass
from typing import Optional


@dataclass
class CreateLobbyDto:
    # DTO запроса на создание лобби.
    deck_type: str


@dataclass
class CreateLobbyResponseDto:
    # DTO ответа: id созданного лобби.
    game_id: int


@dataclass
class AddPlayerDto:
    # DTO запроса на добавление игрока.
    nickname: str
    color: str


@dataclass
class AddPlayerResponseDto:
    # DTO ответа: id добавленного игрока.
    player_id: int


@dataclass
class PlayCardDto:
    # DTO запроса на ход картой.
    player_id: int
    card_color: str
    card_value: str
    chosen_color: Optional[str] = None


@dataclass
class DrawCardDto:
    # DTO запроса на добор карты.
    player_id: int


@dataclass
class PlayerResponseDto:
    # DTO ответа: игрок.
    id: int
    nickname: str
    color: str
    hand: list
    is_bot: bool


@dataclass
class GameResponseDto:
    # DTO ответа: состояние игры.
    id: int
    status: str
    deck_type: str
    active_deck: list
    discard_pile: list
    direction: int
    queue: list
    players: list[PlayerResponseDto]


@dataclass
class StartGameResponseDto:
    # DTO ответа: результат старта игры.
    started: bool
    game: GameResponseDto


@dataclass
class CoinTossResponseDto:
    # DTO ответа: результат жребия.
    first_player_id: int


@dataclass
class ActionResponseDto:
    # DTO ответа: результат действия (ход/добор).
    ok: bool
    game: GameResponseDto


@dataclass
class ErrorDto:
    # DTO ответа: ошибка.
    error: str
    
@dataclass
class ActionResponseDto:
    # DTO ответа: результат действия (ход/добор).
    ok: bool
    game: GameResponseDto
    message: str = ""