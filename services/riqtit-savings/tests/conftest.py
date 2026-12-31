import base64
import os
import uuid

import pytest

# Test environment: the sandbox PostgreSQL on 5433 (see docker-compose for prod)
os.environ["DATABASE_URL"] = "postgresql+psycopg2://riqtit:riqtit@localhost:5433/riqtit_savings_test"
os.environ["REDIS_URL"] = "redis://localhost:6379/0"
os.environ["CHAT_INTERNAL_URL"] = "http://chat.test"
os.environ["CHAT_OAUTH_CLIENT_ID"] = "test-client"
os.environ["CHAT_OAUTH_CLIENT_SECRET"] = "test-secret"
os.environ["MASTER_ENCRYPTION_KEY"] = base64.b64encode(b"0123456789abcdef0123456789abcdef").decode()
os.environ["APP_BASE_URL"] = "http://savings.test"

from fastapi.testclient import TestClient  # noqa: E402

from app import auth as auth_mod  # noqa: E402
from app.db import get_engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.migrate import run_migrations  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _fresh_database():
    """Drop and rebuild the schema once per session — tests start from zero."""
    engine = get_engine()
    with engine.begin() as conn:
        conn.exec_driver_sql("DROP SCHEMA public CASCADE")
        conn.exec_driver_sql("CREATE SCHEMA public")
    run_migrations()
    yield


@pytest.fixture()
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def user(client):
    """A profile-complete adult user with a session cookie."""
    payload = {
        "chat_user_id": f"chat-{uuid.uuid4().hex[:8]}",
        "full_name": "Ama Mensah",
        "email": "ama@example.com",
    }
    response = client.post("/__test__/user", json=payload)
    user_id = response.json()["user_id"]
    token = auth_mod.create_session_token(user_id, payload["chat_user_id"], [])
    client.cookies.set(auth_mod.COOKIE_NAME, token)
    client.user_id = user_id
    yield client
    client.cookies.clear()


@pytest.fixture()
def admin(client):
    """A chat-admin user: SUPER_ADMIN via role sync."""
    payload = {
        "chat_user_id": f"chat-admin-{uuid.uuid4().hex[:8]}",
        "full_name": "Kofi Admin",
        "email": "admin@example.com",
        "admin": True,
    }
    response = client.post("/__test__/user", json=payload)
    user_id = response.json()["user_id"]
    token = auth_mod.create_session_token(user_id, payload["chat_user_id"], ["SUPER_ADMIN"])
    client.cookies.set(auth_mod.COOKIE_NAME, token)
    client.user_id = user_id
    yield client
    client.cookies.clear()


@pytest.fixture()
def incomplete_user(client):
    """An OAuth signup whose profile is not yet complete."""
    payload = {
        "chat_user_id": f"chat-{uuid.uuid4().hex[:8]}",
        "full_name": "Google User",
        "email": "google-user@example.com",
    }
    response = client.post("/__test__/user", json=payload)
    user_id = response.json()["user_id"]
    token = auth_mod.create_session_token(user_id, payload["chat_user_id"], [])
    client.cookies.set(auth_mod.COOKIE_NAME, token)
    client.user_id = user_id
    yield client
    client.cookies.clear()


ADULT_DOB = "1995-06-15"


def complete_profile(client):
    response = client.put("/me/profile", json={
        "full_name": "Ama Mensah",
        "date_of_birth": ADULT_DOB,
        "gender": "FEMALE",
        "country_code": "GH",
        "phone_e164": "+233201234567",
        "city_region": "Accra",
    })
    assert response.status_code == 200, response.text
    return response
