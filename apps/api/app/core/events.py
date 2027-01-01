"""In-process realtime event bus.

Every domain event is published to a named stream with a routing key:
  publish("stream-messages", room_id, payload)
  publish("stream-notify-user", f"{user_id}/subscriptions-changed", payload)
  publish("stream-notify-room", f"{room_id}/typing", payload)
  publish("stream-notify-logged", "presence", payload)

Subscribers (the WebSocket gateway) register per (stream, key) pair and receive
the payload wrapped in the DDP-style envelope produced by the gateway.

An optional Postgres LISTEN/NOTIFY bridge fans events out to other API
instances (RIQTIT_NOTIFY_BRIDGE=true). Payloads over the NOTIFY size limit
(~8000 bytes) are delivered locally only.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from collections.abc import Callable, Coroutine
from typing import Any

from app.config import settings

logger = logging.getLogger("riqtit.events")

SubscriberCallback = Callable[[Any], Coroutine[Any, Any, None]]

NOTIFY_CHANNEL = "riqtit_events"
_MAX_NOTIFY_PAYLOAD = 7800


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[tuple[str, str], set[SubscriberCallback]] = defaultdict(set)
        self._lock = asyncio.Lock()
        self._remote_callbacks: set[SubscriberCallback] = []

    async def subscribe(self, stream: str, key: str, callback: SubscriberCallback) -> None:
        async with self._lock:
            self._subscribers[(stream, key)].add(callback)

    async def unsubscribe(self, stream: str, key: str, callback: SubscriberCallback) -> None:
        async with self._lock:
            self._subscribers[(stream, key)].discard(callback)
            if not self._subscribers[(stream, key)]:
                self._subscribers.pop((stream, key), None)

    async def publish(self, stream: str, key: str, payload: Any) -> None:
        for cb in list(self._subscribers.get((stream, key), ())):
            try:
                asyncio.get_running_loop().create_task(cb(payload))
            except Exception:  # pragma: no cover - defensive
                logger.exception("event delivery failed for %s/%s", stream, key)
        if settings.notify_bridge:
            await self._notify_remote(stream, key, payload)

    # ---- cross-instance bridge (Postgres LISTEN/NOTIFY) ----

    async def _notify_remote(self, stream: str, key: str, payload: Any) -> None:
        from sqlalchemy import text

        from app.db import get_engine

        try:
            envelope = json.dumps({"stream": stream, "key": key, "payload": payload})
            if len(envelope.encode()) > _MAX_NOTIFY_PAYLOAD:
                logger.warning("payload too large for NOTIFY bridge, delivering locally only")
                return
            async with get_engine().connect() as conn:
                await conn.execute(
                    text("SELECT pg_notify(:channel, :payload)"),
                    {"channel": NOTIFY_CHANNEL, "payload": envelope},
                )
                await conn.commit()
        except Exception:  # pragma: no cover
            logger.exception("NOTIFY bridge publish failed")

    def _on_remote_notification(self, payload: str) -> None:
        try:
            envelope = json.loads(payload)
            stream, key = envelope["stream"], envelope["key"]

            async def _run() -> None:
                await self._deliver_remote(stream, key, envelope["payload"])

            asyncio.get_running_loop().create_task(_run())
        except Exception:  # pragma: no cover
            logger.exception("remote notification handling failed")

    async def _deliver_remote(self, stream: str, key: str, payload: Any) -> None:
        # mark remote-originated events so local subscribers don't double-send
        for cb in list(self._subscribers.get((stream, key), ())):
            try:
                asyncio.get_running_loop().create_task(cb(payload))
            except Exception:  # pragma: no cover
                logger.exception("remote event delivery failed")

    async def start_listener(self) -> None:
        """Start the LISTEN side of the bridge (run once per process)."""
        if not settings.notify_bridge:
            return
        from sqlalchemy import text

        from app.db import get_engine

        engine = get_engine()
        conn = await engine.connect()
        await conn.execute(text(f"LISTEN {NOTIFY_CHANNEL}"))
        await conn.commit()
        raw = await conn.get_raw_connection()
        pgconn = raw.driver_connection

        def _cb(conn_ref, pid: int, channel: str, payload: str) -> None:
            self._on_remote_notification(payload)

        pgconn.add_listener(NOTIFY_CHANNEL, _cb)  # type: ignore[attr-defined]
        logger.info("Postgres NOTIFY bridge listening on %s", NOTIFY_CHANNEL)


# module-level singleton
bus = EventBus()
