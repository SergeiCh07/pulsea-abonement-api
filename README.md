# Pulsea — API абонементов фитнес-клуба

Backend на FastAPI, SQLite и SQLAlchemy. При запуске автоматически создаются таблицы и три тарифа.

## Запуск

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

По умолчанию база `pulsea.db` создаётся в текущей директории. Путь можно изменить переменной `DATABASE_URL`, например `sqlite:///./pulsea.db`. Swagger UI доступен по адресу `http://127.0.0.1:8000/docs`.

## Тесты

```bash
.venv/bin/python -m pytest -q
```

## Примеры запросов

В примерах ниже предполагается, что база новая и созданный клиент получил ID `1`. Для существующей базы подставьте ID из ответа `POST /clients`.

```bash
curl http://127.0.0.1:8000/plans
curl -X POST http://127.0.0.1:8000/clients -H 'Content-Type: application/json' -d '{"name":"Анна","phone":"+79991234567"}'
curl 'http://127.0.0.1:8000/clients?phone=%2B79991234567'
curl -X POST http://127.0.0.1:8000/clients/1/memberships -H 'Content-Type: application/json' -d '{"plan_id":2}'
curl -X POST http://127.0.0.1:8000/clients/1/visits
curl http://127.0.0.1:8000/clients/1/visits
```

Посещение доступно в даты от покупки до даты покупки плюс длительность тарифа включительно. У безлимитного тарифа остаток занятий равен `null` и не уменьшается.
