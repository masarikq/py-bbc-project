# TRAVEL MAP RUSSIA

Учебное асинхронное веб-приложение о путешествиях по России.

## Запуск на macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Откройте http://127.0.0.1:8000. Демо-доступ: `admin@travel.ru` / `admin123`, `user@travel.ru` / `user123`.

## Архитектура

- `backend/` — API, модели SQLAlchemy и авторизация.
- `database/` — асинхронный движок и seed-данные.
- `frontend/` — HTML, CSS и JavaScript.
- `tests/` — проверки API, авторизации, бронирований и маршрутов.

## Git-командная разработка

Работайте в feature-ветках: `git switch -c feature/catalog`, затем Pull Request в `develop`, а после проверки — merge в `main` релизным участником. Прямые коммиты в `main` запрещены.

GUI находится в `frontend/`; `async def`, `AsyncSession`, `asyncio.gather` — в `backend/routes.py`; SQL — в `database/` и `backend/models.py`. Пароли хранятся как PBKDF2-SHA256 хеши с солью.

Основной учебный сценарий: каталог → страница места → бронирование → профиль → многодневный маршрут. Аналитика и сложные рекомендации отключены, чтобы код было проще защищать.

