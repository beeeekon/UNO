from django.urls import path
from . import views

urlpatterns = [
    path("lobby/", views.create_lobby, name="create_lobby"),
    path("lobby/<int:game_id>/player/", views.add_player, name="add_player"),
    path("lobby/<int:game_id>/bot/", views.add_bot, name="add_bot"),
    path("game/<int:game_id>/start/", views.start_game, name="start_game"),
    path("game/<int:game_id>/toss/", views.coin_toss, name="coin_toss"),
    path("game/<int:game_id>/play/", views.play_card, name="play_card"),
    path("game/<int:game_id>/draw/", views.draw_card, name="draw_card"),
    path("game/<int:game_id>/finish/", views.finish_game, name="finish_game"),
    path("game/<int:game_id>/", views.get_game, name="get_game"),
]