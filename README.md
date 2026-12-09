# TRAVEL MAP RUSSIA

Учебное асинхронное веб-приложение о путешествиях по России.

## Запуск на macOS

```bash
/private/tmp/travel-map-venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Откройте http://127.0.0.1:8000. 

## Архитектура

- `backend/` — API, модели SQLAlchemy и авторизация.
- `database/` — асинхронный движок и seed-данные.
- `frontend/` — HTML, CSS и JavaScript.
- `tests/` — проверки API, авторизации и бронирований.



