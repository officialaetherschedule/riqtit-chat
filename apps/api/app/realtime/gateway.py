"""Realtime WebSocket gateway — DDP-style JSON frame protocol on /realtime.

Consumes app.core.events.bus and forwards published payloads to subscribed
connections as {"msg": "changed", ...} frames. Handles login/logout (token
resume + username/password), stream subscriptions with permission checks,
typing notifications (stream-notify-room method) and user presence.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import func, select

from app.core.events import bus
from app.core.security import create_raw_token, hash_token, token_expiry, verify_password
from app.db import get_session_factory
from app.models import AuthSession, Subscription, User
from app.realtime.protocol import publish_logged_event
from app.serializers import iso

router = APIRouter()


def _now() -> datetime:
    return datetime.now(UTC)


# --- contract compatibility shim (NOTE FOR INTEGRATOR) ---------------------
# app/core/events.py declares `async def publish`, but the frozen
# app/realtime/protocol.py helpers invoke `bus.publish(...)` fire-and-forget
# (no `await`), which silently drops every realtime event. Bridge the mismatch
# here instead of editing frozen files: bus.publish becomes a synchronous call
# that schedules the original coroutine on the running loop.
_original_bus_publish = bus.publish
_pending_publications: set[asyncio.Task[None]] = set()


def _publish_scheduled(stream: str, key: str, payload: Any) -> None:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:  # pragma: no cover - called outside a running loop
        return
    task = loop.create_task(_original_bus_publish(stream, key, payload))
    _pending_publications.add(task)
    task.add_done_callback(_pending_publications.discard)


bus.publish = _publish_scheduled  # type: ignore[method-assign]


class Connection:
    """One WebSocket connection (anonymous until login)."""

    def __init__(self, websocket: WebSocket) -> None:
        self.websocket = websocket
        self.user: User | None = None
        self.session_token: str | None = None
        self.subs: dict[str, tuple[str, str, Any]] = {}
        self.subs_lock = asyncio.Lock()
        self._send_lock = asyncio.Lock()
        self.closed = False

    @property
    def user_id(self) -> str | None:
        return str(self.user.id) if self.user is not None else None

    async def send_raw(self, payload: dict[str, Any]) -> None:
        """Send one JSON frame; failures mark the connection closed."""
        async with self._send_lock:
            if self.closed:
                return
            try:
                await self.websocket.send_text(json.dumps(payload))
            except Exception:
                self.closed = True

    async def cleanup_subs(self) -> None:
        """Unsubscribe from every bus stream this connection holds."""
        async with self.subs_lock:
            subs = list(self.subs.items())
            self.subs.clear()
        for _sub_id, (stream, key, callback) in subs:
            try:
                await bus.unsubscribe(stream, key, callback)
            except Exception:  # pragma: no cover - defensive
                pass


class ConnectionRegistry:
    """user_id → set of live connections."""

    def __init__(self) -> None:
        self.connections: dict[str, set[Connection]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def add(self, conn: Connection) -> bool:
        """Register a logged-in connection; True when it is the user's first."""
        async with self._lock:
            conns = self.connections[conn.user_id]  # type: ignore[index]
            first = len(conns) == 0
            conns.add(conn)
            return first

    async def remove(self, conn: Connection) -> bool:
        """Unregister; True when the user has no remaining connections."""
        async with self._lock:
            uid = conn.user_id
            conns = self.connections.get(uid) if uid is not None else None
            if conns is None:
                return False
            conns.discard(conn)
            if not conns:
                self.connections.pop(uid, None)
                return True
            return False


registry = ConnectionRegistry()


def _result_error(frame_id: Any, code: int, reason: str) -> dict[str, Any]:
    return {
        "msg": "result",
        "id": frame_id,
        "error": {"error": code, "reason": reason, "message": reason},
    }


def _nosub(sub_id: Any, code: int, reason: str) -> dict[str, Any]:
    return {
        "msg": "nosub",
        "id": sub_id,
        "error": {"error": code, "reason": reason, "message": reason},
    }


async def _publish_presence(user_id: str, status: str) -> None:
    async with get_session_factory()() as db:
        user = (
            await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
        ).scalar_one_or_none()
        if user is None:  # pragma: no cover - defensive
            return
        user.status = status
        user.status_connection = status
        await db.commit()
        publish_logged_event(
            "presence", [{"username": user.username, "status": status, "uid": str(user.id)}]
        )


async def _is_member(user_id: Any, room_key: str) -> bool:
    try:
        rid = uuid.UUID(room_key)
    except (ValueError, TypeError):
        return False
    async with get_session_factory()() as db:
        sub = (
            await db.execute(
                select(Subscription).where(
                    Subscription.user_id == user_id, Subscription.room_id == rid
                )
            )
        ).scalar_one_or_none()
        return sub is not None


# ---- method handlers ----


async def _method_login(conn: Connection, frame: dict[str, Any], params: list[Any]) -> None:
    frame_id = frame.get("id")

    async def invalid() -> None:
        await conn.send_raw(_result_error(frame_id, 401, "Invalid token"))

    if not params or not isinstance(params[0], dict):
        await invalid()
        return
    param = params[0]

    user: User | None = None
    raw_token: str | None = None
    expires_at: datetime | None = None

    async with get_session_factory()() as db:
        resume = param.get("resume")
        if isinstance(resume, str):
            session = (
                await db.execute(
                    select(AuthSession).where(AuthSession.token_hash == hash_token(resume))
                )
            ).scalar_one_or_none()
            if (
                session is None
                or session.revoked_at is not None
                or (session.expires_at is not None and session.expires_at < _now())
            ):
                await invalid()
                return
            user = (
                await db.execute(select(User).where(User.id == session.user_id))
            ).scalar_one_or_none()
            if user is None or not user.active:
                await invalid()
                return
            raw_token = resume
            expires_at = session.expires_at
        elif isinstance(param.get("user"), dict) and param.get("password") is not None:
            username = str(param["user"].get("username") or "")
            password = str(param.get("password") or "")
            user = (
                await db.execute(
                    select(User).where(func.lower(User.username) == username.lower())
                )
            ).scalar_one_or_none()
            if user is None or not user.active or not verify_password(
                password, user.password_hash
            ):
                await invalid()
                return
            raw_token = create_raw_token()
            session = AuthSession(
                user_id=user.id, token_hash=hash_token(raw_token), expires_at=token_expiry()
            )
            db.add(session)
            await db.commit()
            expires_at = session.expires_at
        else:
            await invalid()
            return

    conn.user = user
    conn.session_token = raw_token
    first = await registry.add(conn)
    if first:
        await _publish_presence(str(user.id), "online")
    await conn.send_raw(
        {
            "msg": "result",
            "id": frame_id,
            "result": {
                "id": str(user.id),
                "token": raw_token,
                "tokenExpires": iso(expires_at),
            },
        }
    )


async def _method_logout(conn: Connection, frame: dict[str, Any]) -> None:
    frame_id = frame.get("id")
    if conn.user is not None and conn.session_token:
        async with get_session_factory()() as db:
            session = (
                await db.execute(
                    select(AuthSession).where(
                        AuthSession.token_hash == hash_token(conn.session_token)
                    )
                )
            ).scalar_one_or_none()
            if session is not None:
                session.revoked_at = _now()
                await db.commit()
        await _release_connection(conn)
        conn.user = None
        conn.session_token = None
    await conn.send_raw({"msg": "result", "id": frame_id, "result": True})


async def _method_notify_room(
    conn: Connection, frame: dict[str, Any], params: list[Any]
) -> None:
    """Client-published room event (typing indicators). Member-only relay."""
    frame_id = frame.get("id")
    if conn.user is None:
        await conn.send_raw(_result_error(frame_id, 401, "not-logged-in"))
        return
    if len(params) < 2 or not isinstance(params[0], str):
        await conn.send_raw(_result_error(frame_id, 400, "invalid-params"))
        return
    key, args = params[0], params[1]
    rid = key.split("/", 1)[0]
    if not await _is_member(conn.user.id, rid):
        await conn.send_raw(_result_error(frame_id, 403, "not-authorized"))
        return
    payload = list(args) if isinstance(args, (list, tuple)) else [args]
    bus.publish("stream-notify-room", key, payload)  # sync shim (see module header)
    await conn.send_raw({"msg": "result", "id": frame_id, "result": True})


async def _handle_method(conn: Connection, frame: dict[str, Any]) -> None:
    method = frame.get("method")
    params = frame.get("params")
    if not isinstance(params, list):
        params = []
    if method == "login":
        await _method_login(conn, frame, params)
    elif method == "logout":
        await _method_logout(conn, frame)
    elif method == "stream-notify-room":
        await _method_notify_room(conn, frame, params)
    elif method == "stream-notify-logged":
        # logged stream is server-only: clients may subscribe but not publish
        await conn.send_raw(_result_error(frame.get("id"), 403, "not-authorized"))
    else:
        await conn.send_raw(_result_error(frame.get("id"), 404, "Method not found"))


# ---- sub/unsub handlers ----


async def _handle_sub(conn: Connection, frame: dict[str, Any]) -> None:
    sub_id = frame.get("id")
    stream = frame.get("name")
    params = frame.get("params")
    if conn.user is None:
        await conn.send_raw(_nosub(sub_id, 401, "not-logged-in"))
        return
    if (
        not isinstance(stream, str)
        or not isinstance(params, list)
        or not params
        or not isinstance(params[0], str)
    ):
        await conn.send_raw(_nosub(sub_id, 400, "invalid-params"))
        return
    key = params[0]

    if stream == "stream-messages":
        allowed = await _is_member(conn.user.id, key)
    elif stream == "stream-notify-user":
        allowed = key.startswith(f"{conn.user_id}/")
    elif stream == "stream-notify-room":
        allowed = await _is_member(conn.user.id, key.split("/", 1)[0])
    elif stream == "stream-notify-logged":
        allowed = True
    else:
        await conn.send_raw(_nosub(sub_id, 404, "Method not found"))
        return

    if not allowed:
        await conn.send_raw(_nosub(sub_id, 403, "not-authorized"))
        return

    async def _on_event(payload: Any) -> None:
        try:
            await conn.send_raw(
                {
                    "msg": "changed",
                    "collection": stream,
                    "id": key,
                    "fields": {"args": payload},
                }
            )
            if conn.closed:
                await conn.cleanup_subs()
        except Exception:  # pragma: no cover - defensive (backpressure guard)
            pass

    await bus.subscribe(stream, key, _on_event)
    async with conn.subs_lock:
        conn.subs[sub_id] = (stream, key, _on_event)
    await conn.send_raw({"msg": "ready", "subs": [sub_id]})


async def _handle_unsub(conn: Connection, frame: dict[str, Any]) -> None:
    sub_id = frame.get("id")
    async with conn.subs_lock:
        entry = conn.subs.pop(sub_id, None)
    if entry is not None:
        stream, key, callback = entry
        await bus.unsubscribe(stream, key, callback)
    await conn.send_raw({"msg": "nosub", "id": sub_id})


# ---- lifecycle ----


async def _release_connection(conn: Connection) -> None:
    """Drop bus subscriptions and, for the user's last connection, go offline."""
    await conn.cleanup_subs()
    if conn.user is None:
        return
    last = await registry.remove(conn)
    if last:
        await _publish_presence(str(conn.user.id), "offline")


@router.websocket("/realtime")
async def realtime_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    conn = Connection(websocket)
    try:
        raw = await websocket.receive_text()
        try:
            first = json.loads(raw)
        except json.JSONDecodeError:
            first = None
        if not isinstance(first, dict) or first.get("msg") != "connect":
            await conn.send_raw({"msg": "error", "reason": "protocol-violation"})
            await websocket.close()
            return
        await conn.send_raw({"msg": "connected", "session": uuid.uuid4().hex})

        while True:
            try:
                raw = await websocket.receive_text()
            except (WebSocketDisconnect, RuntimeError, KeyError):
                break
            try:
                frame = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                break
            if not isinstance(frame, dict):
                continue
            msg_type = frame.get("msg")
            if msg_type == "ping":
                await conn.send_raw({"msg": "pong"})
            elif msg_type == "pong":
                continue
            elif msg_type == "method":
                await _handle_method(conn, frame)
            elif msg_type == "sub":
                await _handle_sub(conn, frame)
            elif msg_type == "unsub":
                await _handle_unsub(conn, frame)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        await _release_connection(conn)
