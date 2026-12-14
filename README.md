# RoomSlot

Университетский планировщик бронирования аудиторий и оборудования. Студент или преподаватель выбирает ресурс и интервал, видит расписание и может освободить слот отменой брони. В каталоге есть аудитория, лаборатория и проектор. Проект соответствует первому кейсу с базой данных.

## Запуск

```bash
docker compose up --build --wait
```

Откройте веб-интерфейс по [localhost:8000](http://127.0.0.1:8000/). Если порт занят, используйте `ROOMSLOT_PORT=8010 docker compose up --build --wait` и откройте [localhost:8010](http://127.0.0.1:8010/). Команда `docker compose down` останавливает контейнер. История остаётся в томе `roomslot-data`.

Для запуска без Docker нужен Python 3.13.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
pre-commit install
python -m uvicorn roomslot.api:create_app --factory
```

SQLite по умолчанию сохраняется в `roomslot.sqlite3`. Переменная `ROOMSLOT_DB` переопределяет этот путь. В демонстрационной среде используйте вымышленные имена. Вход по аккаунту университета и права на отмену вынесены в [бэклог](TODO.md).

## API

Доступны [Swagger UI](http://127.0.0.1:8000/docs) и [схема OpenAPI](http://127.0.0.1:8000/openapi.json) запущенной копии.

| Запрос | Результат |
| --- | --- |
| `GET /resources` | 200 и каталог ресурсов |
| `GET /bookings` | 200 и список броней. Необязательный фильтр `resource_id` возвращает 404 для неизвестного ID. |
| `POST /bookings` | 201 и новая бронь. 409 при пересечении, 404 для неизвестного ресурса, 422 при ошибке ввода. |
| `DELETE /bookings/{id}` | 204 при отмене или её повторе. 404 для неизвестной брони. |

```bash
curl -sS http://127.0.0.1:8000/resources

curl -i http://127.0.0.1:8000/bookings \
  -H 'Content-Type: application/json' \
  -d '{
    "resource_id": "room-201",
    "holder": "Анна",
    "starts_at": "2030-03-20T12:00:00+03:00",
    "ends_at": "2030-03-20T13:00:00+03:00"
  }'

curl -sS 'http://127.0.0.1:8000/bookings?resource_id=room-201'
# Замените 1 на ID из ответа сервера.
curl -i -X DELETE http://127.0.0.1:8000/bookings/1
```

Интервалы полуоткрытые. На один ресурс можно записаться с 09:00 до 10:00 и с 10:00 до 11:00. В интерфейсе даты вводятся и отображаются в UTC.

## Архитектура

FastAPI связывает веб-интерфейс и сценарии приложения. `BookingService` обращается к хранилищу через порт, а `Period` задаёт правила интервалов. Адаптер SQLite хранит данные и начинает транзакцию записи до проверки пересечений.

```mermaid
flowchart LR
    Web["Браузер и Swagger"] --> HTTP["FastAPI"]
    HTTP --> Service["BookingService"]
    Service --> Domain["Period и правила"]
    Service --> Port["BookingRepository"]
    Adapter["Адаптер SQLite"] -. реализует .-> Port
    Adapter --> DB[("SQLite")]
```

## Качество и защита

```bash
pre-commit run --all-files
sh scripts/check.sh
sh scripts/measure.sh
```

[`mvp`](https://github.com/MagEk1511/roomslot/tree/mvp) содержит исходную версию, сгенерированную Codex. Она закреплена отдельным коммитом и защищена от записи. После начального снимка изменения входят в [`main`](https://github.com/MagEk1511/roomslot/tree/main) через [pull requests](https://github.com/MagEk1511/roomslot/pulls?q=is%3Apr+is%3Amerged). Обязательные проверки `quality-gate` и `docker-smoke` запускаются на push и PR. Порог покрытия составляет 60% для Python-кода и отдельно для бизнес-логики. В артефактах CI доступен `coverage.xml`. [GitHub Actions](https://github.com/MagEk1511/roomslot/actions).

- [Техническое задание](SPEC.md)
- [Code review и 12 замечаний](REVIEW.md)
- [Метрики и приоритеты](ANALYSIS.md)
- [Рефакторинг и сравнение версий](REFACTORING.md)
- [Бэклог](TODO.md)
- [Протокол измерений](docs/evidence/measurements.txt)
- [Лог успешного CI](docs/evidence/github-actions.txt)
- [Презентация к защите, PowerPoint](docs/RoomSlot.pptx) и [сценарий демонстрации](docs/DEFENSE.md)
