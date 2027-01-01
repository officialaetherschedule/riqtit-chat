"""Chat REST API tests — posting, permissions, threads, reactions, pins, stars,
search. Rooms and memberships are created directly in the DB (the channels API
is built by a parallel agent)."""

from __future__ import annotations

import asyncio
import uuid

from httpx import AsyncClient
from sqlalchemy import select

from app.core.security import create_raw_token, hash_password, hash_token
from app.db import get_session_factory
from app.models import AuthSession, Role, Room, Subscription, User, UserRole

# ---- helpers ----


async def _seed_login_direct(username: str, password: str = "pass-1234") -> dict[str, str]:
    """Direct-DB user + session (fallback while users/auth routers are stubs)."""
    async with get_session_factory()() as db:
        user = (
            await db.execute(select(User).where(User.username == username))
        ).scalar_one_or_none()
        if user is None:
            user = User(
                username=username,
                email=f"{username}@example.com",
                name=username.capitalize(),
                password_hash=hash_password(password),
            )
            db.add(user)
            await db.flush()
            role = (await db.execute(select(Role).where(Role.name == "user"))).scalar_one()
            db.add(UserRole(user_id=user.id, role_id=role.id))
        raw = create_raw_token()
        db.add(AuthSession(user_id=user.id, token_hash=hash_token(raw)))
        await db.commit()
        return {"x-user-id": str(user.id), "x-auth-token": raw}


async def _login(client: AsyncClient, username: str, password: str = "pass-1234") -> dict[str, str]:
    """register_and_login with a direct-DB fallback when the auth routes are absent."""
    r = await client.post(
        "/api/v1/users.register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "pass": password,
            "name": username.capitalize(),
        },
    )
    if r.status_code == 404:  # route not wired yet (parallel development)
        return await _seed_login_direct(username, password)
    assert r.status_code == 200, r.text
    r = await client.post("/api/v1/login", json={"user": username, "password": password})
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    return {"x-user-id": data["userId"], "x-auth-token": data["authToken"]}


async def make_room(name: str, members: tuple[str, ...], owner: str | None = None) -> str:
    async with get_session_factory()() as db:
        room = Room(t="c", name=name, fname=name)
        db.add(room)
        await db.flush()
        for username in members:
            user = (
                await db.execute(select(User).where(User.username == username))
            ).scalar_one()
            db.add(
                Subscription(
                    user_id=user.id,
                    room_id=room.id,
                    name=room.name,
                    fname=room.fname,
                    t="c",
                    roles=["owner"] if username == owner else [],
                )
            )
        await db.commit()
        return str(room.id)


async def _update_room(rid: str, **fields: object) -> None:
    async with get_session_factory()() as db:
        room = (
            await db.execute(select(Room).where(Room.id == uuid.UUID(rid)))
        ).scalar_one()
        for key, value in fields.items():
            setattr(room, key, value)
        await db.commit()


async def _set_sub_roles(rid: str, username: str, roles: list[str]) -> None:
    async with get_session_factory()() as db:
        sub = (
            await db.execute(
                select(Subscription)
                .where(
                    Subscription.room_id == uuid.UUID(rid),
                    Subscription.user_id
                    == select(User.id).where(User.username == username).scalar_subquery(),
                )
            )
        ).scalar_one()
        sub.roles = roles
        await db.commit()


async def _post(client: AsyncClient, headers: dict, json_body: dict) -> dict:
    r = await client.post("/api/v1/chat.postMessage", json=json_body, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


# ---- tests ----


async def test_post_message_success_and_shape(client):
    alice = await _login(client, "alice")
    rid = await make_room("general", ("alice", "bob"), owner="alice")
    body = await _post(client, alice, {"rid": rid, "text": "hello world"})
    assert body["success"] is True
    msg = body["message"]
    assert msg["_id"]
    assert msg["rid"] == rid
    assert msg["msg"] == "hello world"
    assert msg["u"]["username"] == "alice"
    assert msg["ts"]


async def test_post_message_non_member_403(client):
    await _login(client, "alice")
    bob = await _login(client, "bob")
    rid = await make_room("secret", ("alice",), owner="alice")
    r = await client.post(
        "/api/v1/chat.postMessage", json={"rid": rid, "text": "hi"}, headers=bob
    )
    assert r.status_code == 403


async def test_read_only_room(client):
    await _login(client, "alice")
    bob = await _login(client, "bob")
    rid = await make_room("general", ("alice", "bob"), owner="alice")
    await _update_room(rid, ro=True)
    r = await client.post(
        "/api/v1/chat.postMessage", json={"rid": rid, "text": "nope"}, headers=bob
    )
    assert r.status_code == 403
    await _set_sub_roles(rid, "bob", ["owner"])
    r = await client.post(
        "/api/v1/chat.postMessage", json={"rid": rid, "text": "now ok"}, headers=bob
    )
    assert r.status_code == 200, r.text


async def test_muted_user_403(client):
    await _login(client, "alice")
    bob = await _login(client, "bob")
    rid = await make_room("general", ("alice", "bob"), owner="alice")
    await _update_room(rid, muted=["bob"])
    r = await client.post(
        "/api/v1/chat.postMessage", json={"rid": rid, "text": "silenced"}, headers=bob
    )
    assert r.status_code == 403


async def test_thread_flow(client):
    await _login(client, "alice")
    bob = await _login(client, "bob")
    rid = await make_room("general", ("alice", "bob"), owner="alice")
    root = (await _post(client, alice, {"rid": rid, "text": "thread root"}))["message"]

    r = await client.post(
        "/api/v1/chat.sendMessage",
        json={"message": {"rid": rid, "msg": "reply one", "tmid": root["_id"]}},
        headers=bob,
    )
    assert r.status_code == 200, r.text
    reply1 = r.json()["message"]
    assert reply1["tmid"] == root["_id"]

    r = await client.post("/api/v1/chat.getMessage", json={"msgId": root["_id"]}, headers=alice)
    assert r.status_code == 200
    assert r.json()["message"]["tcount"] == 1

    await asyncio.sleep(0.02)  # distinct timestamps for ordering
    r = await client.post(
        "/api/v1/chat.sendMessage",
        json={"message": {"rid": rid, "msg": "reply two", "tmid": root["_id"]}},
        headers=alice,
    )
    assert r.status_code == 200, r.text

    r = await client.get(
        "/api/v1/chat.getThreadMessages",
        params={"tmid": root["_id"], "count": 10, "offset": 0},
        headers=alice,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] == 2
    assert [m["msg"] for m in body["messages"]] == ["reply one", "reply two"]

    r = await client.post("/api/v1/chat.getMessage", json={"msgId": root["_id"]}, headers=alice)
    assert r.json()["message"]["tcount"] == 2


async def test_edit_own_message(client):
    alice = await _login(client, "alice")
    rid = await make_room("general", ("alice",), owner="alice")
    msg = (await _post(client, alice, {"rid": rid, "text": "original"}))["message"]
    r = await client.post(
        "/api/v1/chat.update",
        json={"roomId": rid, "msgId": msg["_id"], "text": "edited"},
        headers=alice,
    )
    assert r.status_code == 200, r.text
    updated = r.json()["message"]
    assert updated["msg"] == "edited"
    assert updated["editedAt"]

    r = await client.post("/api/v1/chat.getMessage", json={"msgId": msg["_id"]}, headers=alice)
    assert r.json()["message"]["msg"] == "edited"


async def test_edit_others_message_permissions(client):
    await _login(client, "alice")
    bob = await _login(client, "bob")
    rid = await make_room("general", ("alice", "bob"), owner="alice")
    msg = (await _post(client, alice, {"rid": rid, "text": "alice says"}))["message"]
    r = await client.post(
        "/api/v1/chat.update",
        json={"roomId": rid, "msgId": msg["_id"], "text": "hacked"},
        headers=bob,
    )
    assert r.status_code == 403

    await _set_sub_roles(rid, "bob", ["moderator"])
    r = await client.post(
        "/api/v1/chat.update",
        json={"roomId": rid, "msgId": msg["_id"], "text": "moderated"},
        headers=bob,
    )
    assert r.status_code == 200, r.text
    assert r.json()["message"]["msg"] == "moderated"


async def test_delete_message_permissions(client):
    await _login(client, "alice")
    bob = await _login(client, "bob")
    rid = await make_room("general", ("alice", "bob"), owner="alice")
    msg = (await _post(client, alice, {"rid": rid, "text": "delete me"}))["message"]

    r = await client.post(
        "/api/v1/chat.delete", json={"roomId": rid, "msgId": msg["_id"]}, headers=bob
    )
    assert r.status_code == 403

    r = await client.post(
        "/api/v1/chat.delete", json={"roomId": rid, "msgId": msg["_id"]}, headers=alice
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["success"] is True
    assert body["_id"] == msg["_id"]
    assert body["ts"]


async def test_react_toggle_and_idempotent_add(client):
    alice = await _login(client, "alice")
    rid = await make_room("general", ("alice",), owner="alice")
    msg = (await _post(client, alice, {"rid": rid, "text": "react to me"}))["message"]

    r = await client.post(
        "/api/v1/chat.react", json={"msgId": msg["_id"], "reaction": "tada"}, headers=alice
    )
    assert r.status_code == 200, r.text
    r = await client.post("/api/v1/chat.getMessage", json={"msgId": msg["_id"]}, headers=alice)
    reactions = r.json()["message"]["reactions"]
    assert reactions["tada"]["usernames"] == ["alice"]

    # toggle again → removed
    r = await client.post(
        "/api/v1/chat.react", json={"msgId": msg["_id"], "reaction": "tada"}, headers=alice
    )
    assert r.status_code == 200, r.text
    r = await client.post("/api/v1/chat.getMessage", json={"msgId": msg["_id"]}, headers=alice)
    assert "reactions" not in r.json()["message"]

    # reverse=false → idempotent "ensure set"
    r = await client.post(
        "/api/v1/chat.react", json={"msgId": msg["_id"], "reaction": "tada"}, headers=alice
    )
    assert r.status_code == 200
    for _ in range(2):
        r = await client.post(
            "/api/v1/chat.react",
            json={"msgId": msg["_id"], "reaction": "tada", "reverse": False},
            headers=alice,
        )
        assert r.status_code == 200, r.text
    r = await client.post("/api/v1/chat.getMessage", json={"msgId": msg["_id"]}, headers=alice)
    assert r.json()["message"]["reactions"]["tada"]["usernames"] == ["alice"]


async def test_pin_permissions(client):
    await _login(client, "alice")
    bob = await _login(client, "bob")
    rid = await make_room("general", ("alice", "bob"), owner="alice")
    msg = (await _post(client, alice, {"rid": rid, "text": "pin me"}))["message"]

    r = await client.post("/api/v1/chat.pin", json={"messageId": msg["_id"]}, headers=bob)
    assert r.status_code == 403

    r = await client.post("/api/v1/chat.pin", json={"msgId": msg["_id"]}, headers=alice)
    assert r.status_code == 200, r.text
    assert r.json()["message"]["pinned"] is True

    r = await client.post("/api/v1/chat.unpin", json={"messageId": msg["_id"]}, headers=alice)
    assert r.status_code == 200, r.text
    assert "pinned" not in r.json()["message"]


async def test_star_unstar(client):
    alice = await _login(client, "alice")
    rid = await make_room("general", ("alice",), owner="alice")
    msg = (await _post(client, alice, {"rid": rid, "text": "star me"}))["message"]

    r = await client.post("/api/v1/chat.star", json={"messageId": msg["_id"]}, headers=alice)
    assert r.status_code == 200, r.text
    assert r.json()["message"]["starred"] == [alice["x-user-id"]]

    r = await client.post("/api/v1/chat.unstar", json={"msgId": msg["_id"]}, headers=alice)
    assert r.status_code == 200, r.text
    assert "starred" not in r.json()["message"]


async def test_search(client):
    alice = await _login(client, "alice")
    rid = await make_room("general", ("alice",), owner="alice")
    await _post(client, alice, {"rid": rid, "text": "hello world"})
    await _post(client, alice, {"rid": rid, "text": "goodbye world"})

    r = await client.get(
        "/api/v1/chat.search",
        params={"roomId": rid, "searchText": "hello"},
        headers=alice,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] == 1
    assert body["messages"][0]["msg"] == "hello world"
    assert body["count"] == 50 and body["offset"] == 0

    r = await client.get(
        "/api/v1/chat.search",
        params={"roomId": rid, "searchText": "world"},
        headers=alice,
    )
    assert r.json()["total"] == 2


async def test_empty_text_400(client):
    alice = await _login(client, "alice")
    rid = await make_room("general", ("alice",), owner="alice")
    r = await client.post("/api/v1/chat.postMessage", json={"rid": rid, "text": ""}, headers=alice)
    assert r.status_code == 400
    r = await client.post("/api/v1/chat.postMessage", json={"rid": rid}, headers=alice)
    assert r.status_code == 400
    r = await client.post(
        "/api/v1/chat.sendMessage", json={"message": {"rid": rid, "msg": ""}}, headers=alice
    )
    assert r.status_code == 400
