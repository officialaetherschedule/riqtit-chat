"""Wire-shape serializers.

Every REST response and every realtime event payload must use these shapes so
the frontend and API stay consistent. Field naming mirrors the platform's
public API (camelCase, _id keys).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.models import FileRecord, Message, Room, Subscription, User


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def user_mini(user: User | None) -> dict[str, Any] | None:
    if user is None:
        return None
    return {
        "_id": str(user.id),
        "username": user.username,
        "name": user.name,
        "status": user.status,
        "statusConnection": user.status_connection,
    }


def user_dict(
    user: User,
    include_emails: bool = False,
    include_roles: bool = False,
    include_prefs: bool = False,
    include_active: bool = False,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "_id": str(user.id),
        "username": user.username,
        "name": user.name,
        "status": user.status,
        "statusConnection": user.status_connection,
        "statusText": user.status_message,
        "avatarUrl": f"/avatar/{user.username}",
        "type": "user",
        "createdAt": iso(user.created_at),
        "_updatedAt": iso(user.updated_at),
    }
    if include_emails:
        out["emails"] = [{"address": user.email, "verified": True}] if user.email else []
    if include_roles:
        out["roles"] = [r.name for r in user.roles]
    if include_prefs:
        out["settings"] = {"preferences": user.settings or {}}
    if include_active:
        out["active"] = user.active
    return out


def room_dict(room: Room, include_last_message: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {
        "_id": str(room.id),
        "t": room.t,
        "name": room.name,
        "fname": room.fname or room.name,
        "topic": room.topic,
        "announcement": room.announcement,
        "description": room.description,
        "ro": room.ro,
        "archived": room.archived,
        "default": room.default,
        "muted": room.muted or [],
        "usersCount": room.users_count,
        "msgs": room.msgs,
        "lm": iso(room.lm),
        "ts": iso(room.created_at),
        "_updatedAt": iso(room.updated_at),
    }
    if room.owner_user_id:
        out["u"] = {"_id": str(room.owner_user_id)}
    return out


def subscription_dict(sub: Subscription) -> dict[str, Any]:
    return {
        "_id": str(sub.id),
        "rid": str(sub.room_id),
        "name": sub.name,
        "fname": sub.fname or sub.name,
        "t": sub.t,
        "open": sub.open,
        "alert": sub.alert,
        "hide": sub.hide,
        "unread": sub.unread,
        "userMentions": sub.user_mentions,
        "groupMentions": sub.group_mentions,
        "ls": iso(sub.ls),
        "roles": sub.roles or [],
        "u": {"_id": str(sub.user_id), "username": sub.user.username} if sub.user else None,
        "ts": iso(sub.created_at),
        "_updatedAt": iso(sub.updated_at),
    }


def message_dict(
    msg: Message,
    include_room: bool = False,
    thread_fields: bool = True,
) -> dict[str, Any]:
    author = msg.user
    out: dict[str, Any] = {
        "_id": str(msg.id),
        "rid": str(msg.room_id),
        "msg": msg.msg,
        "ts": iso(msg.ts),
        "u": user_mini(author) or {"_id": str(msg.user_id or ""), "username": "system"},
        "mentions": msg.mentions or [],
        "channels": msg.channels or [],
        "groupable": msg.groupable,
        "parseUrls": msg.parse_urls,
    }
    if msg.edited_at is not None:
        out["editedAt"] = iso(msg.edited_at)
        out["editedBy"] = {"_id": str(msg.edited_by)} if msg.edited_by else None
    if msg.t is not None:
        out["t"] = msg.t
    if thread_fields and msg.tmid is not None:
        out["tmid"] = str(msg.tmid)
    if thread_fields and msg.tcount is not None:
        out["tcount"] = msg.tcount
        out["tlm"] = iso(msg.tlm)
    if msg.reactions:
        out["reactions"] = msg.reactions
    if msg.pinned:
        out["pinned"] = True
        out["pinnedAt"] = iso(msg.pinned_at)
    if msg.starred:
        out["starred"] = msg.starred
    if msg.file:
        out["file"] = msg.file
        out["attachments"] = msg.attachments or []
    elif msg.attachments:
        out["attachments"] = msg.attachments
    if msg.deleted_at is not None:
        out["_deletedAt"] = iso(msg.deleted_at)
    if include_room:
        out["r"] = {"_id": str(msg.room_id)}
    return out


def file_dict(file: FileRecord) -> dict[str, Any]:
    return {
        "_id": str(file.id),
        "name": file.name,
        "size": file.size,
        "type": file.type,
        "kind": file.kind,
        "userId": str(file.user_id) if file.user_id else None,
        "rid": str(file.room_id) if file.room_id else None,
        "url": f"/file-upload/{file.id}",
        "uploadedAt": iso(file.created_at),
    }


def envelope(**kwargs: Any) -> dict[str, Any]:
    return {"success": True, **kwargs}


def paginated(key: str, items: list[Any], total: int, count: int, offset: int) -> dict[str, Any]:
    return {"success": True, key: items, "count": count, "offset": offset, "total": total}
