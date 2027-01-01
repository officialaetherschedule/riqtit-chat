"""Auth API tests — login, logout, me."""

from __future__ import annotations

import os

ADMIN_PASSWORD = os.environ["RIQTIT_ADMIN_PASSWORD"]


async def test_login_success_returns_token_and_me(client):
    r = await client.post(
        "/api/v1/login", json={"user": "admin", "password": ADMIN_PASSWORD}
    )
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["authToken"]
    assert data["userId"]
    me = data["me"]
    assert me["username"] == "admin"
    assert "admin" in me["roles"]
    assert "emails" in me
    assert "preferences" in me["settings"]


async def test_login_accepts_username_alias(client):
    r = await client.post(
        "/api/v1/login", json={"username": "admin", "password": ADMIN_PASSWORD}
    )
    assert r.status_code == 200
    assert r.json()["data"]["me"]["username"] == "admin"


async def test_login_by_email_case_insensitive(client):
    r = await client.post(
        "/api/v1/login", json={"user": "ADMIN@EXAMPLE.COM", "password": ADMIN_PASSWORD}
    )
    assert r.status_code == 200
    assert r.json()["data"]["me"]["username"] == "admin"


async def test_login_wrong_password(client):
    r = await client.post("/api/v1/login", json={"user": "admin", "password": "wrong"})
    assert r.status_code == 401


async def test_login_unknown_user(client):
    r = await client.post(
        "/api/v1/login", json={"user": "ghost", "password": "whatever"}
    )
    assert r.status_code == 401


async def test_login_inactive_user(client, user_headers, admin_headers):
    r = await client.get(
        "/api/v1/users.info", params={"username": "alice"}, headers=admin_headers
    )
    uid = r.json()["user"]["_id"]
    r = await client.post(
        "/api/v1/users.delete", json={"userId": uid}, headers=admin_headers
    )
    assert r.status_code == 200
    r = await client.post(
        "/api/v1/login", json={"user": "alice", "password": "pass-1234"}
    )
    assert r.status_code == 401


async def test_logout_revokes_session(client, user_headers):
    r = await client.post("/api/v1/logout", headers=user_headers)
    assert r.status_code == 200
    r = await client.get("/api/v1/me", headers=user_headers)
    assert r.status_code == 401


async def test_logout_get_also_works(client, user_headers):
    r = await client.get("/api/v1/logout", headers=user_headers)
    assert r.status_code == 200


async def test_me_requires_auth(client):
    r = await client.get("/api/v1/me")
    assert r.status_code == 401


async def test_me_returns_roles_and_prefs(client, user_headers):
    r = await client.get("/api/v1/me", headers=user_headers)
    assert r.status_code == 200
    me = r.json()["me"]
    assert me["username"] == "alice"
    assert "user" in me["roles"]
    prefs = me["settings"]["preferences"]
    assert prefs["desktopNotifications"] == "all"
    assert prefs["mobileNotifications"] == "all"
    assert prefs["emailNotifications"] == "mentions"
