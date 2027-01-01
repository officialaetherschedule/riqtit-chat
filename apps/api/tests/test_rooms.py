"""Room and subscription API tests."""

from __future__ import annotations

import uuid

from sqlalchemy import select

from app.db import get_session_factory
from app.models import Room, Subscription, User
from app.services import messages_service


async def test_create_channel_shape(client, user_headers):
    r = await client.post(
        "/api/v1/channels.create", json={"name": "general"}, headers=user_headers
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    ch = data["channel"]
    assert ch["t"] == "c" and ch["name"] == "general" and ch["usersCount"] == 1


async def test_create_channel_duplicate_and_invalid(client, user_headers):
    await client.post("/api/v1/channels.create", json={"name": "dev"}, headers=user_headers)
    r = await client.post("/api/v1/channels.create", json={"name": "DEV"}, headers=user_headers)
    assert r.status_code == 400
    r = await client.post(
        "/api/v1/channels.create", json={"name": "bad name!"}, headers=user_headers
    )
    assert r.status_code == 400


async def test_join_creates_uj_system_message(client, user_headers, other_user_headers):
    r = await client.post(
        "/api/v1/channels.create", json={"name": "general"}, headers=user_headers
    )
    rid = r.json()["channel"]["_id"]
    r = await client.post(
        "/api/v1/channels.join", json={"roomId": rid}, headers=other_user_headers
    )
    assert r.status_code == 200
    r = await client.get(
        "/api/v1/channels.history", params={"roomId": rid}, headers=user_headers
    )
    msgs = r.json()["messages"]
    assert any(m.get("t") == "uj" and m["u"]["username"] == "bob" for m in msgs)


async def test_dm_create_and_reuse(client, user_headers, other_user_headers):
    r = await client.post("/api/v1/im.create", json={"username": "bob"}, headers=user_headers)
    assert r.status_code == 200
    room = r.json()["room"]
    assert room["t"] == "d"
    r2 = await client.post(
        "/api/v1/im.create", json={"username": "alice"}, headers=other_user_headers
    )
    assert r2.json()["room"]["_id"] == room["_id"]
    async with get_session_factory()() as db:
        subs = (
            (
                await db.execute(
                    select(Subscription).where(Subscription.room_id == uuid.UUID(room["_id"]))
                )
            )
            .scalars()
            .all()
        )
        names = {s.user.username: s.name for s in subs}
        assert names["alice"] == "bob"
        assert names["bob"] == "alice"


async def test_invite_kick_flow(client, user_headers, other_user_headers):
    r = await client.post(
        "/api/v1/groups.create", json={"name": "secret"}, headers=user_headers
    )
    rid = r.json()["group"]["_id"]
    r = await client.post(
        "/api/v1/groups.invite",
        json={"roomId": rid, "username": "bob"},
        headers=user_headers,
    )
    assert r.status_code == 200
    r = await client.get("/api/v1/subscriptions/get", headers=other_user_headers)
    assert any(s["rid"] == rid for s in r.json()["update"])
    r = await client.post(
        "/api/v1/groups.kick", json={"roomId": rid, "username": "bob"}, headers=user_headers
    )
    assert r.status_code == 200
    r = await client.get("/api/v1/subscriptions/get", headers=other_user_headers)
    assert not any(s["rid"] == rid for s in r.json()["update"])
    r = await client.get("/api/v1/groups.history", params={"roomId": rid}, headers=user_headers)
    types = [m.get("t") for m in r.json()["messages"]]
    assert "au" in types and "ru" in types


async def test_rename_updates_subscription_names(client, user_headers, other_user_headers):
    r = await client.post(
        "/api/v1/channels.create", json={"name": "general"}, headers=user_headers
    )
    rid = r.json()["channel"]["_id"]
    await client.post(
        "/api/v1/channels.join", json={"roomId": rid}, headers=other_user_headers
    )
    r = await client.post(
        "/api/v1/channels.rename", json={"roomId": rid, "name": "renamed"}, headers=user_headers
    )
    assert r.status_code == 200
    r = await client.get("/api/v1/subscriptions/get", headers=other_user_headers)
    sub = [s for s in r.json()["update"] if s["rid"] == rid][0]
    assert sub["name"] == "renamed"


async def test_read_zeroes_unread(client, user_headers, other_user_headers):
    r = await client.post(
        "/api/v1/channels.create", json={"name": "general"}, headers=user_headers
    )
    rid = r.json()["channel"]["_id"]
    await client.post(
        "/api/v1/channels.join", json={"roomId": rid}, headers=other_user_headers
    )
    async with get_session_factory()() as db:
        room = (
            await db.execute(select(Room).where(Room.id == uuid.UUID(rid)))
        ).scalar_one()
        alice = (
            await db.execute(select(User).where(User.username == "alice"))
        ).scalar_one()
        await messages_service.send_message(db, alice, room, "hello @bob")
    r = await client.get("/api/v1/subscriptions/get", headers=other_user_headers)
    sub = [s for s in r.json()["update"] if s["rid"] == rid][0]
    assert sub["unread"] == 1 and sub["userMentions"] == 1
    r = await client.post(
        "/api/v1/subscriptions.read", json={"rid": rid}, headers=other_user_headers
    )
    assert r.json()["success"] is True
    r = await client.get("/api/v1/subscriptions/get", headers=other_user_headers)
    sub = [s for s in r.json()["update"] if s["rid"] == rid][0]
    assert sub["unread"] == 0 and sub["userMentions"] == 0


async def test_history_newest_first(client, user_headers):
    r = await client.post(
        "/api/v1/channels.create", json={"name": "general"}, headers=user_headers
    )
    rid = r.json()["channel"]["_id"]
    async with get_session_factory()() as db:
        room = (
            await db.execute(select(Room).where(Room.id == uuid.UUID(rid)))
        ).scalar_one()
        alice = (
            await db.execute(select(User).where(User.username == "alice"))
        ).scalar_one()
        for i in range(5):
            await messages_service.send_message(db, alice, room, f"m{i}")
    r = await client.get(
        "/api/v1/channels.history",
        params={"roomId": rid, "count": 2},
        headers=user_headers,
    )
    data = r.json()
    assert data["total"] == 5
    assert [m["msg"] for m in data["messages"]] == ["m4", "m3"]


async def test_private_group_hidden_from_non_member(client, user_headers, other_user_headers):
    await client.post("/api/v1/groups.create", json={"name": "secret"}, headers=user_headers)
    r = await client.get("/api/v1/groups.history", params={"roomId": None}, headers=other_user_headers)
    assert r.status_code == 400
    async with get_session_factory()() as db:
        room = (
            await db.execute(select(Room).where(Room.name == "secret"))
        ).scalar_one()
        rid = str(room.id)
    r = await client.get("/api/v1/groups.history", params={"roomId": rid}, headers=other_user_headers)
    assert r.status_code == 403


async def test_rooms_get_and_spotlight(client, user_headers, other_user_headers):
    await client.post(
        "/api/v1/channels.create", json={"name": "general"}, headers=user_headers
    )
    r = await client.get("/api/v1/rooms.get", headers=user_headers)
    assert any(room["name"] == "general" for room in r.json()["update"])
    r = await client.get("/api/v1/spotlight", params={"query": "gen"}, headers=user_headers)
    assert any(room["name"] == "general" for room in r.json()["rooms"])
    r = await client.get("/api/v1/spotlight", params={"query": "bob"}, headers=user_headers)
    assert any(u["username"] == "bob" for u in r.json()["users"])
