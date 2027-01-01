"""users.* API tests — register, info, admin CRUD, own info, avatars, presence."""

from __future__ import annotations

from sqlalchemy import select

from app.db import get_session_factory
from app.models import Room, Subscription, User


def _no_json_content_type(headers: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in headers.items() if k.lower() != "content-type"}


async def _user_id(client, headers, username: str) -> str:
    r = await client.get(
        "/api/v1/users.info", params={"username": username}, headers=headers
    )
    assert r.status_code == 200, r.text
    return r.json()["user"]["_id"]


async def _register(client, **overrides):
    body = {
        "username": "carol",
        "email": "carol@example.com",
        "pass": "pass-1234",
        "name": "Carol",
    }
    body.update(overrides)
    return await client.post("/api/v1/users.register", json=body)


# ---- registration ----


async def test_register_success(client):
    r = await _register(client)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["success"] is True
    assert body["user"]["username"] == "carol"
    assert "user" in body["user"]["roles"]


async def test_register_duplicate_username(client, user_headers):
    r = await _register(client, username="Alice", email="other@example.com")
    assert r.status_code == 400
    assert "taken" in r.json()["detail"].lower()


async def test_register_duplicate_email(client, user_headers):
    r = await _register(client, email="alice@example.com")
    assert r.status_code == 400
    assert "email" in r.json()["detail"].lower()


async def test_register_invalid_username(client):
    r = await _register(client, username="not valid!")
    assert r.status_code == 400


async def test_register_short_password(client):
    r = await client.post(
        "/api/v1/users.register",
        json={
            "username": "shorty",
            "email": "s@example.com",
            "pass": "abc",
        },
    )
    assert r.status_code == 400


async def test_register_disabled_registration(client, admin_headers):
    r = await client.post(
        "/api/v1/settings/Accounts_Registration_Enabled",
        json={"value": False},
        headers=admin_headers,
    )
    assert r.status_code == 200
    r = await _register(client)
    assert r.status_code == 403


# ---- users.info ----


async def test_users_info_by_id_and_username(client, user_headers):
    uid = await _user_id(client, user_headers, "alice")
    r = await client.get(
        "/api/v1/users.info", params={"userId": uid}, headers=user_headers
    )
    assert r.status_code == 200
    user = r.json()["user"]
    assert user["username"] == "alice"
    assert "emails" in user  # requester is the user themself
    assert user["active"] is True
    assert "roles" in user


async def test_users_info_requires_a_param(client, user_headers):
    r = await client.get("/api/v1/users.info", headers=user_headers)
    assert r.status_code == 400


async def test_users_info_non_admin_cannot_see_emails(client, user_headers, other_user_headers):
    r = await client.get(
        "/api/v1/users.info", params={"username": "bob"}, headers=user_headers
    )
    assert r.status_code == 200
    assert "emails" not in r.json()["user"]


async def test_users_info_admin_sees_emails(client, user_headers, admin_headers):
    r = await client.get(
        "/api/v1/users.info", params={"username": "alice"}, headers=admin_headers
    )
    assert r.status_code == 200
    emails = r.json()["user"]["emails"]
    assert emails and emails[0]["address"] == "alice@example.com"


# ---- admin management ----


async def test_users_list_admin_only(client, user_headers, other_user_headers, admin_headers):
    r = await client.get("/api/v1/users.list", headers=user_headers)
    assert r.status_code == 403
    r = await client.get(
        "/api/v1/users.list",
        params={"count": 2, "offset": 0},
        headers=admin_headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["total"] == 3  # alice, bob, admin
    assert len(body["users"]) == 2
    assert body["offset"] == 0


async def test_users_create_admin_only(client, user_headers, admin_headers):
    payload = {
        "username": "dave",
        "email": "dave@example.com",
        "password": "pass-1234",
        "roles": ["user"],
    }
    r = await client.post("/api/v1/users.create", json=payload, headers=user_headers)
    assert r.status_code == 403
    r = await client.post("/api/v1/users.create", json=payload, headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["user"]["username"] == "dave"
    assert "user" in r.json()["user"]["roles"]


async def test_users_update_by_admin(client, user_headers, admin_headers):
    uid = await _user_id(client, admin_headers, "alice")
    r = await client.post(
        "/api/v1/users.update",
        json={"userId": uid, "name": "Alice A"},
        headers=admin_headers,
    )
    assert r.status_code == 200
    assert r.json()["user"]["name"] == "Alice A"
    # non-admin is rejected by the permission gate
    r = await client.post(
        "/api/v1/users.update", json={"userId": uid, "name": "X"}, headers=user_headers
    )
    assert r.status_code == 403


async def test_users_delete_deactivates(client, other_user_headers, admin_headers):
    uid = await _user_id(client, admin_headers, "bob")
    r = await client.post(
        "/api/v1/users.delete", json={"userId": uid}, headers=admin_headers
    )
    assert r.status_code == 200
    r = await client.get(
        "/api/v1/users.info", params={"username": "bob"}, headers=admin_headers
    )
    assert r.json()["user"]["active"] is False


async def test_users_delete_non_admin_forbidden(client, user_headers, other_user_headers):
    uid = await _user_id(client, user_headers, "bob")
    r = await client.post(
        "/api/v1/users.delete", json={"userId": uid}, headers=user_headers
    )
    assert r.status_code == 403


# ---- updateOwnBasicInfo ----


async def test_update_own_basic_info_name(client, user_headers):
    r = await client.post(
        "/api/v1/users.updateOwnBasicInfo",
        json={"name": "Alice Cooper"},
        headers=user_headers,
    )
    assert r.status_code == 200
    assert r.json()["user"]["name"] == "Alice Cooper"
    assert "preferences" in r.json()["user"]["settings"]


async def test_update_own_email_blocked_when_disabled(client, user_headers, admin_headers):
    r = await client.post(
        "/api/v1/settings/Accounts_AllowEmailChange",
        json={"value": False},
        headers=admin_headers,
    )
    assert r.status_code == 200
    r = await client.post(
        "/api/v1/users.updateOwnBasicInfo",
        json={"email": "new@example.com"},
        headers=user_headers,
    )
    assert r.status_code == 400


async def test_update_own_username_renames_dm_subscriptions(
    client, user_headers, other_user_headers
):
    factory = get_session_factory()
    async with factory() as db:
        alice = (
            await db.execute(select(User).where(User.username == "alice"))
        ).scalar_one()
        bob = (
            await db.execute(select(User).where(User.username == "bob"))
        ).scalar_one()
        pair = sorted([str(alice.id), str(bob.id)])
        room = Room(t="d", uids=pair, dm_key="-".join(pair))
        db.add(room)
        await db.flush()
        db.add(Subscription(user_id=alice.id, room_id=room.id, name="bob", t="d"))
        db.add(Subscription(user_id=bob.id, room_id=room.id, name="alice", t="d"))
        await db.commit()

    r = await client.post(
        "/api/v1/users.updateOwnBasicInfo",
        json={"username": "alice-renamed"},
        headers=user_headers,
    )
    assert r.status_code == 200, r.text
    assert r.json()["user"]["username"] == "alice-renamed"

    async with factory() as db:
        bob = (
            await db.execute(select(User).where(User.username == "bob"))
        ).scalar_one()
        subs = (
            await db.execute(
                select(Subscription).where(Subscription.user_id == bob.id)
            )
        ).scalars().all()
        assert [s.name for s in subs] == ["alice-renamed"]


# ---- presence ----


async def test_set_status_then_get_status(client, user_headers):
    uid = await _user_id(client, user_headers, "alice")
    r = await client.post(
        "/api/v1/users.setStatus",
        json={"status": "busy", "message": "working"},
        headers=user_headers,
    )
    assert r.status_code == 200
    r = await client.get(
        "/api/v1/users.getStatus", params={"userId": uid}, headers=user_headers
    )
    assert r.status_code == 200
    user = r.json()["user"]
    assert user["status"] == "busy"
    assert user["message"] == "working"
    # /me reflects the connection status too
    r = await client.get("/api/v1/me", headers=user_headers)
    assert r.json()["me"]["statusConnection"] == "busy"


async def test_set_status_invalid_value(client, user_headers):
    r = await client.post(
        "/api/v1/users.setStatus", json={"status": "sleeping"}, headers=user_headers
    )
    assert r.status_code == 400


# ---- avatars ----


async def test_get_avatar_returns_identicon_png(client, user_headers):
    r = await client.get("/api/v1/users.getAvatar", params={"username": "alice"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/png")
    assert r.content.startswith(b"\x89PNG\r\n\x1a\n")


async def test_avatar_alias_route(client, other_user_headers):
    r = await client.get("/api/v1/avatar/bob")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/png")


async def test_get_avatar_unknown_user(client):
    r = await client.get("/api/v1/users.getAvatar", params={"username": "ghost"})
    assert r.status_code == 404


async def test_set_avatar_then_serves_stored_bytes(client, user_headers):
    payload = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    r = await client.post(
        "/api/v1/users.setAvatar",
        headers=_no_json_content_type(user_headers),
        files={"image": ("me.png", payload, "image/png")},
    )
    assert r.status_code == 200, r.text
    r = await client.get("/api/v1/users.getAvatar", params={"username": "alice"})
    assert r.status_code == 200
    assert r.content == payload


async def test_set_avatar_rejects_bad_mime(client, user_headers):
    r = await client.post(
        "/api/v1/users.setAvatar",
        headers=_no_json_content_type(user_headers),
        files={"image": ("notes.txt", b"hello", "text/plain")},
    )
    assert r.status_code == 400
