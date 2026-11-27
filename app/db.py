"""Деректер қорымен жұмыс: PostgreSQL (өндіріс) немесе SQLite (жергілікті тест)."""
import os
import sqlite3

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///courier.db")

SCHEMA_POSTGRES = """
CREATE TABLE IF NOT EXISTS couriers (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    phone       VARCHAR(20)  NOT NULL UNIQUE,
    vehicle     VARCHAR(20)  NOT NULL DEFAULT 'bike',
    is_available BOOLEAN     NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS orders (
    id              SERIAL PRIMARY KEY,
    customer_name   VARCHAR(100) NOT NULL,
    customer_phone  VARCHAR(20)  NOT NULL,
    pickup_address  VARCHAR(255) NOT NULL,
    delivery_address VARCHAR(255) NOT NULL,
    status          VARCHAR(20)  NOT NULL DEFAULT 'CREATED',
    courier_id      INTEGER REFERENCES couriers(id),
    created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS order_status_history (
    id          SERIAL PRIMARY KEY,
    order_id    INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    old_status  VARCHAR(20),
    new_status  VARCHAR(20) NOT NULL,
    changed_at  TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_history_order ON order_status_history(order_id);
"""

SCHEMA_SQLITE = (
    SCHEMA_POSTGRES.replace("SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
    .replace("BOOLEAN     NOT NULL DEFAULT TRUE", "INTEGER     NOT NULL DEFAULT 1")
)


def is_postgres() -> bool:
    return DATABASE_URL.startswith(("postgresql://", "postgres://"))


def connect():
    """Жаңа қосылым қайтарады (әр сұранысқа бөлек)."""
    if is_postgres():
        import psycopg  # тек контейнерде/CI-да орнатылады
        from psycopg.rows import dict_row

        return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=3)
    path = DATABASE_URL.replace("sqlite:///", "", 1)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _sql(query: str) -> str:
    return query if is_postgres() else query.replace("%s", "?")


def fetch_all(conn, query, params=()):
    cur = conn.execute(_sql(query), params)
    return [dict(r) for r in cur.fetchall()]


def fetch_one(conn, query, params=()):
    cur = conn.execute(_sql(query), params)
    row = cur.fetchone()
    return dict(row) if row else None


def execute(conn, query, params=()):
    return conn.execute(_sql(query), params)


def init_db():
    conn = connect()
    try:
        schema = SCHEMA_POSTGRES if is_postgres() else SCHEMA_SQLITE
        for stmt in [s.strip() for s in schema.split(";") if s.strip()]:
            conn.execute(stmt)
        conn.commit()
    finally:
        conn.close()
