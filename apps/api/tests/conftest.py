"""Shared test fixtures.

Local runs: spins up an embedded PostgreSQL server (pgserver) under
/tmp/riqtit-pg and creates a fresh `riqtit_test` database.
CI runs: set RIQTIT_DATABASE_URL to the service Postgres connection string.
"""

from __future__ import annotations

import asyncio
import os

# Configure environment BEFORE importing the app
os.environ.setdefault("RIQTIT_ADMIN_USERNAME", "admin")
os.environ.setdefault("RIQTIT_ADMIN_EMAIL", "admin@example.com")
os.environ.setdefault("RIQTIT_ADMIN_PASSWORD", "admin-super-secret")
os.environ.setdefault("RIQTIT_AUTO_CREATE_TABLES", "false")
os.environ.setdefault("RIQTIT_SEED_DEFAULTS", "false")
os.environ.setdefault("RIQTIT_UPLOAD_DIR", "/tmp/riqtit-test-uploads")


def _database_url() -> str:
    url = os.environ.get("RIQTIT_DATABASE_URL")
    if url:
        return url.replace("postgresql://", "postgresql+asyncpg://").replace(
            "postgresql+asyncpg+asyncpg://", "postgresql+asyncpg://"
        )
    # local embedded server
    import pgserver

    server = pgserver.get_server("/tmp/riqtit-pg", cleanup_mode=None)
    return "postgresql+asyncpg://postgres@/riqtit_test?host=/tmp/riqtit-pg"


os.environ["RIQTIT_DATABASE_URL"] = _database_url()

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import Base, get_engine, get_session_factory  # noqa: E402
from app.seed import seed_defaults  # noqa: E402


@pytest_asyncio.fixture(scope="session")
async def db_engine():
    import app.models  # noqa: F401

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def live_server(db):
    """Run the real ASGI app on a local port (same session loop) — used by
    realtime WebSocket tests."""
    import asyncio as _asyncio

    import uvicorn

    from app.main import app

    config = uvicorn.Config(app, host="127.0.0.1", port=8770, log_level="warning", lifespan="on")
    server = uvicorn.Server(config)
    task = _asyncio.get_running_loop().create_task(server.serve())
    # wait for the server socket
    for _ in range(100):
        if server.started:
            break
        await _asyncio.sleep(0.05)
    yield "http://127.0.0.1:8770"
    server.should_exit = True
    await task


async def _reset_db() -> None:
    engine = get_engine()
    async with engine.begin() as conn:
        tables = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
        await conn.execute(text(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE"))
    async with get_session_factory()() as db:
        await seed_defaults(
            db,
            os.environ["RIQTIT_ADMIN_USERNAME"],
            os.environ["RIQTIT_ADMIN_EMAIL"],
            os.environ["RIQTIT_ADMIN_PASSWORD"],
        )


@pytest_asyncio.fixture
async def db(db_engine):
    """Fresh schema + seed per test (fast: small schema)."""
    await _reset_db()
    yield


@pytest_asyncio.fixture
async def client(db):
    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


def _headers(user_id: str, token: str) -> dict[str, str]:
    return {"x-user-id": user_id, "x-auth-token": token, "Content-Type": "application/json"}


async def register_and_login(client: AsyncClient, username: str, password: str = "pass-1234") -> dict[str, str]:
    r = await client.post(
        "/api/v1/users.register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "pass": password,
            "name": username.capitalize(),
        },
    )
    assert r.status_code == 200, r.text
    r = await client.post("/api/v1/login", json={"user": username, "password": password})
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    return _headers(data["userId"], data["authToken"])


@pytest_asyncio.fixture
async def user_headers(client) -> dict[str, str]:
    return await register_and_login(client, "alice")


@pytest_asyncio.fixture
async def other_user_headers(client) -> dict[str, str]:
    return await register_and_login(client, "bob")


@pytest_asyncio.fixture
async def admin_headers(client) -> dict[str, str]:
    r = await client.post(
        "/api/v1/login",
        json={"user": "admin", "password": os.environ["RIQTIT_ADMIN_PASSWORD"]},
    )
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    return _headers(data["userId"], data["authToken"])
