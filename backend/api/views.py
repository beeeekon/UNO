import logging
from dataclasses import asdict
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from dto.game_dto import (
    CreateLobbyDto,
    CreateLobbyResponseDto,
    AddPlayerDto,
    AddPlayerResponseDto,
    PlayCardDto,
    DrawCardDto,
    StartGameResponseDto,
    CoinTossResponseDto,
    ActionResponseDto,
    GameResponseDto,
    ErrorDto,
)
from entities.enums import DeckType, PlayerColor
from services.game_service import GameService

logger = logging.getLogger(__name__)
service = GameService()


@api_view(["POST"])
def create_lobby(request):
    dto = CreateLobbyDto(deck_type=request.data.get("deck_type", "special"))
    logger.info(f"create_lobby: deck_type={dto.deck_type}")
    try:
        deck_type = DeckType(dto.deck_type)
        game_id = service.create_lobby(deck_type)
    except ValueError as e:
        logger.warning(f"create_lobby ошибка: {e}")
        return Response(asdict(ErrorDto(error=str(e))), status=status.HTTP_400_BAD_REQUEST)
    return Response(asdict(CreateLobbyResponseDto(game_id=game_id)), status=status.HTTP_201_CREATED)


@api_view(["POST"])
def add_player(request, game_id: int):
    dto = AddPlayerDto(
        nickname=request.data.get("nickname", ""),
        color=request.data.get("color", ""),
    )
    logger.info(f"add_player: game={game_id}, nickname={dto.nickname}, color={dto.color}")
    try:
        color = PlayerColor(dto.color)
        player_id = service.add_player(game_id, dto.nickname, color)
    except ValueError as e:
        logger.warning(f"add_player ошибка: {e} | game={game_id}")
        return Response(asdict(ErrorDto(error=str(e))), status=status.HTTP_400_BAD_REQUEST)
    return Response(asdict(AddPlayerResponseDto(player_id=player_id)), status=status.HTTP_201_CREATED)


@api_view(["POST"])
def add_bot(request, game_id: int):
    logger.info(f"add_bot: game={game_id}")
    try:
        bot_id = service.add_bot(game_id)
    except ValueError as e:
        logger.warning(f"add_bot ошибка: {e} | game={game_id}")
        return Response(asdict(ErrorDto(error=str(e))), status=status.HTTP_400_BAD_REQUEST)
    return Response(asdict(AddPlayerResponseDto(player_id=bot_id)), status=status.HTTP_201_CREATED)


@api_view(["POST"])
def start_game(request, game_id: int):
    logger.info(f"start_game: game={game_id}")
    try:
        response_dto: StartGameResponseDto = service.start_game(game_id)
    except ValueError as e:
        logger.warning(f"start_game ошибка: {e} | game={game_id}")
        return Response(asdict(ErrorDto(error=str(e))), status=status.HTTP_400_BAD_REQUEST)
    except Exception:
        logger.exception(f"start_game неожиданная ошибка | game={game_id}")
        return Response(asdict(ErrorDto(error="Внутренняя ошибка")), status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    return Response(asdict(response_dto), status=status.HTTP_200_OK)


@api_view(["POST"])
def coin_toss(request, game_id: int):
    logger.info(f"coin_toss: game={game_id}")
    try:
        response_dto: CoinTossResponseDto = service.coin_toss(game_id)
    except ValueError as e:
        logger.warning(f"coin_toss ошибка: {e} | game={game_id}")
        return Response(asdict(ErrorDto(error=str(e))), status=status.HTTP_400_BAD_REQUEST)
    return Response(asdict(response_dto), status=status.HTTP_200_OK)


@api_view(["POST"])
def play_card(request, game_id: int):
    dto = PlayCardDto(
        player_id=int(request.data.get("player_id", 0)),
        card_color=request.data.get("card_color", ""),
        card_value=request.data.get("card_value", ""),
        chosen_color=request.data.get("chosen_color"),
    )
    logger.info(
        f"play_card: game={game_id}, player={dto.player_id}, "
        f"card={dto.card_color} {dto.card_value}, chosen={dto.chosen_color}"
    )
    try:
        chosen = PlayerColor(dto.chosen_color) if dto.chosen_color else None
        response_dto: ActionResponseDto = service.play_card(
            game_id, dto.player_id, dto.card_color, dto.card_value, chosen
        )
    except (KeyError, ValueError) as e:
        logger.warning(f"play_card ошибка: {e} | game={game_id}, player={dto.player_id}")
        return Response(asdict(ErrorDto(error=str(e))), status=status.HTTP_400_BAD_REQUEST)
    except Exception:
        logger.exception(f"play_card неожиданная ошибка | game={game_id}")
        return Response(asdict(ErrorDto(error="Внутренняя ошибка")), status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    return Response(asdict(response_dto), status=status.HTTP_200_OK)


@api_view(["POST"])
def draw_card(request, game_id: int):
    dto = DrawCardDto(player_id=int(request.data.get("player_id", 0)))
    logger.info(f"draw_card: game={game_id}, player={dto.player_id}")
    try:
        response_dto: ActionResponseDto = service.draw_card(game_id, dto.player_id)
    except (KeyError, ValueError) as e:
        logger.warning(f"draw_card ошибка: {e} | game={game_id}, player={dto.player_id}")
        return Response(asdict(ErrorDto(error=str(e))), status=status.HTTP_400_BAD_REQUEST)
    except Exception:
        logger.exception(f"draw_card неожиданная ошибка | game={game_id}")
        return Response(asdict(ErrorDto(error="Внутренняя ошибка")), status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    return Response(asdict(response_dto), status=status.HTTP_200_OK)


@api_view(["POST"])
def finish_game(request, game_id: int):
    logger.info(f"finish_game: game={game_id}")
    try:
        response_dto: ActionResponseDto = service.finish_game(game_id)
    except ValueError as e:
        logger.warning(f"finish_game ошибка: {e} | game={game_id}")
        return Response(asdict(ErrorDto(error=str(e))), status=status.HTTP_400_BAD_REQUEST)
    return Response(asdict(response_dto), status=status.HTTP_200_OK)


@api_view(["GET"])
def get_game(request, game_id: int):
    try:
        game_dto: GameResponseDto = service.get_game_state(game_id)
    except ValueError as e:
        logger.warning(f"get_game ошибка: {e} | game={game_id}")
        return Response(asdict(ErrorDto(error=str(e))), status=status.HTTP_404_NOT_FOUND)
    return Response(asdict(game_dto), status=status.HTTP_200_OK)