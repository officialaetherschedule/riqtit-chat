"""Realtime wire protocol contract.

WebSocket endpoint: /realtime (JSON frames over a DDP-style envelope).

Client → Server frames:
  {"msg": "connect", "version": "1", "support": ["1"]}
  {"msg": "method", "id": "<id>", "method": "login", "params": [{"resume": "<token>"}]}
  {"msg": "sub", "id": "<sub-id>", "name": "<stream>", "params": ["<key>", false]}
  {"msg": "unsub", "id": "<sub-id>"}
  {"msg": "ping"} / {"msg": "pong"}
  {"msg": "method", "id": "<id>", "method": "stream-notify-room",
   "params": ["<rid>/typing", ["<username>", true]]}   # typing indicator

Server → Client frames:
  {"msg": "connected", "session": "<id>"}
  {"msg": "result", "id": "<id>", "result": {...}} / {"msg": "result", "id": "<id>", "error": {...}}
  {"msg": "sub_ready", "id": "<sub-id>"}                    # after successful sub
  {"msg": "changed", "collection": "<stream>", "id": "<key>",
   "fields": {"args": [<published payload list>]}}
  {"msg": "pong"}
  {"msg": "error", "reason": "..."}                          # fatal protocol errors

Streams and their keys/payloads (the published payload IS the `args` list):
  stream-messages        key=<room_id>
     [{"t": "insert", "msg": <message_dict>}] | [{"t": "update", "msg": <message_dict>}]
     | [{"t": "delete", "msg": {"_id": <id>, "rid": <rid>}...}]
  stream-notify-user     key="<user_id>/<event>"
     subscriptions-changed: ["updated"|"inserted"|"removed", <subscription_dict>]
     rooms-changed:        ["updated"|"inserted"|"removed", <room_dict>]
     notification:         [<notification_dict>]
  stream-notify-room     key="<room_id>/<event>"
     typing:               ["<username>", <bool>]
  stream-notify-logged   key=<event>            (requires 'user' role)
     presence:             [{"username": ..., "status": ..., "uid": ...}]
     settings-changed:     [{"_id": <setting_name>, "value": <value>}]

Subscription permissions enforced by the gateway:
  stream-messages       → user must have an open subscription to the room
  stream-notify-user    → key prefix must equal the authenticated user id
  stream-notify-room    → user must be subscribed to the room
  stream-notify-logged  → any authenticated user
"""

from __future__ import annotations

import asyncio
from typing import Any

from app.core.events import bus
from app.serializers import message_dict


def _schedule(stream: str, key: str, payload: list[Any]) -> None:
    """Publish to the bus as a task — keeps helper call-sites synchronous
    while still awaiting the async bus publish on the running loop."""

    async def _publish() -> None:
        await bus.publish(stream, key, payload)

    try:
        asyncio.get_running_loop().create_task(_publish())
    except RuntimeError:  # no loop (e.g. CLI context) — drop silently
        pass


def publish_message_insert(msg: Any) -> None:
    """Broadcast a new message to its room stream."""
    payload = message_dict(msg)
    _schedule("stream-messages", str(msg.room_id), [{"t": "insert", "msg": payload}])


def publish_message_update(msg: Any) -> None:
    payload = message_dict(msg)
    _schedule("stream-messages", str(msg.room_id), [{"t": "update", "msg": payload}])


def publish_message_delete(room_id: Any, message_id: Any, user_id: Any | None) -> None:
    payload = {
        "_id": str(message_id),
        "rid": str(room_id),
        "u": {"_id": str(user_id)} if user_id else None,
    }
    _schedule("stream-messages", str(room_id), [{"t": "delete", "msg": payload}])


def publish_user_event(user_id: Any, event: str, *args: Any) -> None:
    """stream-notify-user events: subscriptions-changed / rooms-changed / notification."""
    _schedule("stream-notify-user", f"{user_id}/{event}", list(args))


def publish_room_event(room_id: Any, event: str, *args: Any) -> None:
    """stream-notify-room events: typing etc."""
    _schedule("stream-notify-room", f"{room_id}/{event}", list(args))


def publish_logged_event(event: str, *args: Any) -> None:
    """stream-notify-logged events: presence / settings-changed."""
    _schedule("stream-notify-logged", event, list(args))
