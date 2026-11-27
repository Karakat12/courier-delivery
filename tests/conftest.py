"""Тест ортасы: әр тест таза деректер қорымен басталады.

DATABASE_URL берілмесе, уақытша SQLite файлы қолданылады;
CI-да DATABASE_URL=postgresql://... арқылы нақты PostgreSQL-пен тестіленеді.
"""
import os

import pytest

os.environ["APP_AUTOINIT"] = "0"
if not os.getenv("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "sqlite:///test_courier.db"

from app import db  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def client():
    db.DATABASE_URL = os.environ["DATABASE_URL"]
    app = create_app()
    conn = db.connect()
    for t in ("order_status_history", "orders", "couriers"):
        db.execute(conn, f"DELETE FROM {t}")
    conn.commit()
    conn.close()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c
