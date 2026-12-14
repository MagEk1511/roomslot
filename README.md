# RoomSlot

Учебное API для бронирования аудиторий, лаборатории и оборудования. Данные хранятся в SQLite. Условия приёмки перечислены в [техническом задании](SPEC.md).

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn roomslot.api:create_app --factory
```

Swagger UI открывается по [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).
Для запуска тестов выполните `python -m pytest`.
