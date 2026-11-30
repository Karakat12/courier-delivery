# 🚚 Courier Delivery – курьерлік жеткізу қызметінің ақпараттық жүйесі

[![CI](https://github.com/Karakat12/courier-delivery/actions/workflows/ci.yml/badge.svg)](https://github.com/Karakat12/courier-delivery/actions/workflows/ci.yml)

СӨЖ №15, 17-нұсқа • «DevOps қолданбалы аспектілері»

Тапсырыстарды тіркеу, курьерлерді тағайындау және жеткізу күйін бақылауға арналған REST API.
Жоба DevOps циклінің барлық кезеңін қамтиды: Git → Docker → Docker Compose → CI/CD → Bash-автоматтандыру → мониторинг → бэкап → қауіпсіздік аудиті.

## Архитектура

```mermaid
flowchart LR
    U[Клиент / curl] -->|HTTP 127.0.0.1:8080| APP
    subgraph frontend [frontend желісі]
        APP[app: Flask + Gunicorn<br/>non-root, read-only]
        PROM[prometheus<br/>профиль: monitoring]
    end
    subgraph backend [backend желісі — internal]
        DB[(db: PostgreSQL 16<br/>том: pg_data)]
    end
    APP -->|5432| DB
    PROM -->|/metrics| APP
    BK[backup.sh] -->|pg_dump| DB
    BK --> F[(backups/*.sql.gz)]
```

| Құрамдас | Технология |
|---|---|
| Қосымша | Python 3.12, Flask 3.1, Gunicorn |
| ДҚ | PostgreSQL 16.4 (атаулы том `pg_data`) |
| Контейнерлеу | Docker (multi-stage, non-root UID 10001), Docker Compose |
| CI/CD | GitHub Actions: ruff + shellcheck → pytest (PostgreSQL сервисі) → docker build + smoke test + Trivy |
| Мониторинг | `/health`, `/metrics`, `docker logs`, `docker stats`, Prometheus (қосымша) |

## Деректер моделі және мәртебелер

`couriers` (id, name, phone, vehicle, is_available) · `orders` (id, клиент, мекенжайлар, status, courier_id) · `order_status_history`

```
CREATED ──assign──► ASSIGNED ──► PICKED_UP ──► IN_TRANSIT ──► DELIVERED
   │                    │
   └──────► CANCELLED ◄─┘
```
Рұқсат етілмеген ауысулар (мысалы, `CREATED → DELIVERED`) `409 Conflict` қайтарады. Тағайындалған курьер бос емес деп белгіленеді, жеткізілген/бас тартылған соң қайта босайды.

## API

| Әдіс | Жол | Сипаттама |
|---|---|---|
| GET | `/health` | Қосымша мен ДҚ күйі (ДҚ жоқ болса — 503) |
| GET | `/metrics` | Prometheus метрикалары |
| GET/POST | `/api/couriers` | Курьерлер (`?available=true`) |
| GET/POST | `/api/orders` | Тапсырыстар (`?status=CREATED`) |
| GET | `/api/orders/{id}` | Тапсырыс |
| POST | `/api/orders/{id}/assign` | Курьер тағайындау `{"courier_id": 1}` |
| POST | `/api/orders/{id}/status` | Мәртебені өзгерту `{"status": "PICKED_UP"}` |
| GET | `/api/orders/{id}/history` | Мәртебелер тарихы |

## Іске қосу

```bash
cp .env.example .env          # құпия сөзді өзгертіңіз
./scripts/deploy.sh           # немесе: ./scripts/deploy.sh --monitoring
./scripts/seed.sh             # демо деректер
./scripts/status.sh           # контейнерлер, /health, docker stats
```

## Скрипттер

| Скрипт | Міндеті |
|---|---|
| `deploy.sh` | Образды жинау, `compose up`, `/health` дайын болғанша күту |
| `status.sh` | `compose ps`, `/health`, `docker stats` |
| `logs.sh [30m]` | Логтарды сүзу: INFO/WARNING/ERROR, 4xx/5xx санауы |
| `backup.sh` | `pg_dump` → `backups/*.sql.gz`, тұтастықты тексеру, 7 көшірме ротациясы |
| `restore.sh <файл>` | Дамптан қалпына келтіру және жазбаларды санау |
| `audit.sh` | Қауіпсіздік аудиті: .env, non-root, read-only, порттар, желі, Trivy |
| `seed.sh` | Демо деректер |

## Тестілеу

```bash
pip install -r requirements-dev.txt
ruff check app tests
pytest -v                     # әдепкіде SQLite, CI-да PostgreSQL
```

## Git-ағын

`main` — тұрақты тармақ; әр мүмкіндік `feature/*` тармағында жасалып, Pull Request арқылы біріктіріледі. CI әр push пен PR-да іске қосылады.

## Қауіпсіздік

- Құпиялар тек `.env`-те, ол `.gitignore`-да; репозиторийде тек `.env.example`.
- Қосымша `app` (UID 10001) пайдаланушысымен, read-only файлдық жүйемен, `no-new-privileges` арқылы іске қосылады.
- ДҚ порты сыртқа ашылмаған, `backend` желісі `internal: true`; қосымша тек `127.0.0.1`-де тыңдайды.
- Образдардың нақты нұсқалары бекітілген (`python:3.12.7-slim-bookworm`, `postgres:16.4-alpine`).
