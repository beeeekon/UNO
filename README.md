# UNO

Веб-игра в карточную UNO с бэкендом на Django, PostgreSQL и фронтендом на HTML/CSS/JS. Всё упаковано в Docker.


## О проекте

- Создание лобби, добавление игроков и бота.
- Три типа колод: `special`, `classic`, `mini`.
- Полная логика UNO: skip, reverse, draw2, wild, wild_draw4, возврат бито в колоду.
- Бот сам делает ходы.
- Фронтенд рисует карты, очередь по кругу, стрелки направления и анимации.

## Запуск

Требуется установленный Docker и Docker Compose.

1. Клонируй репозиторий:

```bash
git clone https://github.com/beeeekon/UNO.git
cd UNO
```

2. Создай в корне проекта файл `.env`:

```env
POSTGRES_DB=uno_game
POSTGRES_USER=<твой user>
POSTGRES_PASSWORD=<твой пароль>
POSTGRES_PORT=5432
POSTGRES_HOST=localhost
APP_PORT=8082
BACKEND_PORT=8000
```

3. Запусти контейнеры:

```bash
docker compose up --build -d
```

4. Проверь, что всё поднялось:

```bash
docker compose ps
```

Должны быть запущены `db`, `backend`, `frontend`.

Остановить:

```bash
docker compose down
```

## Где открыть игру

- Игра: `http://localhost:8082/`

## API / Swagger

- Swagger UI: `http://localhost:8082/api/docs/`
- Схема OpenAPI: `http://localhost:8082/api/schema/`

## Тесты

```bash
cd backend
python manage.py test api
```

## Структура

```
UNO/
├── backend/          # Django, логика игры, API
├── frontend/         # HTML, CSS, JS
├── docker-compose.yml
└── .env              # создаётся вручную (см. выше)
```
