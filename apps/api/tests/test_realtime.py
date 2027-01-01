"""Realtime WebSocket gateway tests — run against the real uvicorn server
(live_server fixture) so the ASGI app instance, bus and WS endpoint are the
same ones the REST calls hit."""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any

import websockets
from httpx import AsyncClient
from sqlalchemy import select

from app.core.security import create_raw_token, hash_password, hash_token
from app.db import get_session_factory
from app.models import AuthSession, Role, Room, Subscription, User, UserRole

WS_URL = "ws://127.0.0.1:8770/realtime"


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


async def _login(base_url: str, username: str, password: str = "pass-1234") -> dict[str, str]:
    async with AsyncClient(base_url=base_url) as client:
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


async def recv_until(ws: Any, predicate: Any, timeout: float = 3.0) -> dict[str, Any]:
    """Receive frames until predicate matches (skips ping/pong and noise)."""

    async def _recv_loop() -> dict[str, Any]:
        while True:
            frame = json.loads(await ws.recv())
            if predicate(frame):
                return frame

    return await asyncio.wait_for(_recv_loop(), timeout)


async def _ws_connect(url: str = WS_URL) -> Any:
    ws = await websockets.connect(url, open_timeout=5)
    await ws.send(json.dumps({"msg": "connect", "version": "1", "support": ["1"]}))
    frame = json.loads(await asyncio.wait_for(ws.recv(), 5))
    assert frame["msg"] == "connected"
    assert frame["session"]
    return ws


async def _ws_login(ws: Any, token: str, frame_id: str = "login-1") -> dict[str, Any]:
    await ws.send(
        json.dumps({"msg": "method", "id": frame_id, "method": "login", "params": [{"resume": token}]})
    )
    return await recv_until(ws, lambda f: f.get("msg") == "result" and f.get("id") == frame_id)


async def _ws_sub(ws: Any, sub_id: str, stream: str, key: str) -> dict[str, Any]:
    await ws.send(
        json.dumps({"msg": "sub", "id": sub_id, "name": stream, "params": [key, False]})
    )
    return await recv_until(ws, lambda f: f.get("msg") == "ready" and sub_id in f.get("subs", []))


async def _close_all(*sockets: Any) -> None:
    for ws in sockets:
        if ws is not None:
            try:
                await ws.close()
            except Exception:
                pass


# ---- tests ----


async def test_realtime_full_journey(live_server):
    alice = await _login(live_server, "alice")
    bob = await _login(live_server, "bob")
    rid = await make_room("general", ("alice", "bob"), owner="alice")

    alice_ws = None
    bob_ws = None
    try:
        # alice connects, logs in via resume token, subscribes to the room stream
        alice_ws = await _ws_connect()
        result = await _ws_login(alice_ws, alice["x-auth-token"])
        assert result["result"]["id"] == alice["x-user-id"]
        assert result["result"]["token"] == alice["x-auth-token"]
        ready = await _ws_sub(alice_ws, "s1", "stream-messages", rid)
        assert ready["subs"] == ["s1"]

        # bob posts over REST → alice receives the insert event
        async with AsyncClient(base_url=live_server) as client:
            r = await client.post(
                "/api/v1/chat.postMessage",
                json={"rid": rid, "text": "hello from bob"},
                headers=bob,
            )
            assert r.status_code == 200, r.text

        frame = await recv_until(
            alice_ws,
            lambda f: f.get("msg") == "changed" and f.get("collection") == "stream-messages",
        )
        args = frame["fields"]["args"]
        assert frame["id"] == rid
        assert args[0]["t"] == "insert"
        assert args[0]["msg"]["msg"] == "hello from bob"
        assert args[0]["msg"]["rid"] == rid

        # bob subscribes to his own subscriptions-changed stream
        bob_ws = await _ws_connect()
        bres = await _ws_login(bob_ws, bob["x-auth-token"], "login-bob")
        assert bres["result"]["id"] == bob["x-user-id"]
        bob_key = f"{bob['x-user-id']}/subscriptions-changed"
        await _ws_sub(bob_ws, "s2", "stream-notify-user", bob_key)

        # alice posts → bob's subscription is updated with unread 1
        async with AsyncClient(base_url=live_server) as client:
            r = await client.post(
                "/api/v1/chat.postMessage",
                json={"rid": rid, "text": "from alice"},
                headers=alice,
            )
            assert r.status_code == 200, r.text

        frame = await recv_until(
            bob_ws,
            lambda f: f.get("msg") == "changed" and f.get("collection") == "stream-notify-user",
        )
        args = frame["fields"]["args"]
        assert args[0] == "updated"
        assert args[1]["rid"] == rid
        assert args[1]["unread"] == 1

        # typing: bob relays, alice (subscribed to the room) receives it
        await _ws_sub(alice_ws, "s3", "stream-notify-room", f"{rid}/typing")
        await bob_ws.send(
            json.dumps(
                {
                    "msg": "method",
                    "id": "typing-1",
                    "method": "stream-notify-room",
                    "params": [f"{rid}/typing", ["bob", True]],
                }
            )
        )
        tres = await recv_until(
            bob_ws, lambda f: f.get("msg") == "result" and f.get("id") == "typing-1"
        )
        assert tres["result"] is True
        frame = await recv_until(
            alice_ws,
            lambda f: f.get("msg") == "changed" and f.get("collection") == "stream-notify-room",
        )
        assert frame["id"] == f"{rid}/typing"
        assert frame["fields"]["args"] == ["bob", True]

        # permission: alice may not subscribe to bob's notify-user stream
        await alice_ws.send(
            json.dumps(
                {
                    "msg": "sub",
                    "id": "s4",
                    "name": "stream-notify-user",
                    "params": [f"{bob['x-user-id']}/notification", False],
                }
            )
        )
        frame = await recv_until(alice_ws, lambda f: f.get("msg") == "nosub" and f.get("id") == "s4")
        assert frame["error"]["error"] == 403
    finally:
        await _close_all(alice_ws, bob_ws)


async def test_presence_and_protocol(live_server):
    alice = await _login(live_server, "alice")
    bob = await _login(live_server, "bob")

    violation_ws = None
    anon_ws = None
    bob_ws = None
    alice_ws = None
    try:
        # first frame must be "connect"
        violation_ws = await websockets.connect(WS_URL, open_timeout=5)
        await violation_ws.send(json.dumps({"msg": "ping"}))
        frame = json.loads(await asyncio.wait_for(violation_ws.recv(), 5))
        assert frame == {"msg": "error", "reason": "protocol-violation"}

        # anonymous sub → nosub 401
        anon_ws = await _ws_connect()
        await anon_ws.send(
            json.dumps(
                {
                    "msg": "sub",
                    "id": "n1",
                    "name": "stream-messages",
                    "params": [str(uuid.uuid4()), False],
                }
            )
        )
        frame = await recv_until(anon_ws, lambda f: f.get("msg") == "nosub")
        assert frame["error"]["error"] == 401

        # password login (username case-insensitive)
        await anon_ws.send(
            json.dumps(
                {
                    "msg": "method",
                    "id": "pw",
                    "method": "login",
                    "params": [{"user": {"username": "BOB"}, "password": "pass-1234"}],
                }
            )
        )
        frame = await recv_until(anon_ws, lambda f: f.get("msg") == "result" and f.get("id") == "pw")
        assert frame["result"]["id"] == bob["x-user-id"]
        assert frame["result"]["token"]
        await anon_ws.close()
        anon_ws = None

        # presence: alice watches the logged stream; bob comes online then offline
        alice_ws = await _ws_connect()
        await _ws_login(alice_ws, alice["x-auth-token"])
        await _ws_sub(alice_ws, "p1", "stream-notify-logged", "presence")

        bob_ws = await _ws_connect()
        await _ws_login(bob_ws, bob["x-auth-token"], "login-b")
        frame = await recv_until(
            alice_ws,
            lambda f: f.get("msg") == "changed" and f.get("collection") == "stream-notify-logged",
        )
        args = frame["fields"]["args"]
        assert args[0]["username"] == "bob"
        assert args[0]["status"] == "online"
        assert args[0]["uid"] == bob["x-user-id"]

        await bob_ws.close()
        bob_ws = None
        frame = await recv_until(
            alice_ws,
            lambda f: (
                f.get("msg") == "changed"
                and f.get("collection") == "stream-notify-logged"
                and f["fields"]["args"][0]["status"] == "offline"
            ),
        )
        assert frame["fields"]["args"][0]["username"] == "bob"
    finally:
        await _close_all(violation_ws, anon_ws, bob_ws, alice_ws)
