from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Use a dedicated test SQLite database so tests are deterministic and never touch dev data.
TEST_DB_PATH = BACKEND_DIR / "test_twiggy.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-pytest-only-123456"
os.environ["ORDER_STAGE_SECONDS"] = "30"
os.environ["ALLOW_DETERMINISTIC_FALLBACK"] = "true"
os.environ["GEMINI_API_KEY"] = ""
os.environ["GROQ_API_KEY"] = ""

from app.core.database import SessionLocal, init_db
from app.main import app
from app.services.seeder import seed_dataset


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    init_db()
    db = SessionLocal()
    try:
        stats = seed_dataset(db)
        assert stats["total_restaurants"] == 120
        assert stats["total_dishes"] == 3000
    finally:
        db.close()
    yield
    if TEST_DB_PATH.exists():
        try:
            TEST_DB_PATH.unlink()
        except PermissionError:
            pass


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def make_eval_token(client: TestClient, *, diet="veg", allergens=None, city="Bengaluru", budget=None) -> str:
    payload = {"diet": diet, "allergens": allergens or [], "city": city}
    if budget is not None:
        payload["budget"] = budget
    resp = client.post("/api/eval/token", json=payload)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "token" in data and len(data["token"]) > 20
    return data["token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
