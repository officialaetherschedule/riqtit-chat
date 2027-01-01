"""Room domain service — channels, private groups, DMs, membership and reads."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import has_permission
from app.models import Message, Room, Subscription, User
from app.realtime.protocol import publish_user_event
from app.serializers import room_dict, subscription_dict, user_dict
from app.services.messages_service import create_system_message, get_room_or_404

ROOM_NAME_RE = re.compile(r"^[a-zA-Z0-9._-]+$")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def parse_uuid(value: str, what: str = "id") -> UUID:
    try:
        return UUID(value)
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=400, detail=f"invalid-{what}") from None


async def find_room(
    db: AsyncSession, room_id: str | None = None, room_name: str | None = None
) -> Room:
    if room_id:
        return await get_room_or_404(db, room_id)
    if room_name:
        room = (
            await db.execute(select(Room).where(func.lower(Room.name) == room_name.lower()))
        ).scalar_one_or_none()
        if room is None:
            raise HTTPException(status_code=400, detail="invalid-room")
        return room
    raise HTTPException(status_code=400, detail="roomId or roomName is required")


async def find_user(
    db: AsyncSession, user_id: str | None = None, username: str | None = None
) -> User:
    user: User | None = None
    if user_id:
        user = (
            await db.execute(select(User).where(User.id == parse_uuid(user_id, "user-id")))
        ).scalar_one_or_none()
    elif username:
        user = (
            await db.execute(
                select(User).where(func.lower(User.username) == username.lower())
            )
        ).scalar_one_or_none()
    else:
        raise HTTPException(status_code=400, detail="userId or username is required")
    if user is None or not user.active:
        raise HTTPException(status_code=400, detail="invalid-user")
    return user


async def get_member_sub(db: AsyncSession, user: User, room_id: Any) -> Subscription | None:
    return (
        await db.execute(
            select(Subscription).where(
                Subscription.user_id == user.id, Subscription.room_id == room_id
            )
        )
    ).scalar_one_or_none()


async def _notify_room_change(db: AsyncSession, room: Room, kind: str = "updated") -> None:
    subs = (
        (await db.execute(select(Subscription).where(Subscription.room_id == room.id)))
        .scalars()
        .all()
    )
    payload = room_dict(room)
    for sub in subs:
        publish_user_event(sub.user_id, "rooms-changed", kind, payload)


async def _add_subscription(
    db: AsyncSession,
    room: Room,
    user: User,
    roles: list[str] | None = None,
    display_name: str | None = None,
) -> Subscription:
    name = display_name if display_name is not None else (room.name or "")
    sub = Subscription(user_id=user.id, room_id=room.id, name=name, fname=name, t=room.t, roles=roles or [])
    db.add(sub)
    room.users_count += 1
    await db.flush()
    publish_user_event(user.id, "subscriptions-changed", "inserted", subscription_dict(sub))
    publish_user_event(user.id, "rooms-changed", "inserted", room_dict(room))
    return sub


def _removed_payload(sub: Subscription, room: Room) -> dict[str, Any]:
    return {"_id": str(sub.id), "rid": str(room.id)}


async def create_room(
    db: AsyncSession,
    user: User,
    t: str,
    name: str,
    member_usernames: list[str] | None = None,
    read_only: bool = False,
    is_default: bool = False,
) -> Room:
    name = (name or "").strip()
    if not name or not ROOM_NAME_RE.match(name) or len(name) > 64:
        raise HTTPException(status_code=400, detail="invalid-room-name")
    perm = "create-c" if t == "c" else "create-p"
    if not await has_permission(db, user, perm):
        raise HTTPException(status_code=403, detail="not-allowed")
    existing = (
        await db.execute(
            select(Room).where(func.lower(Room.name) == name.lower(), Room.t.in_(["c", "p"]))
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=400, detail=f"A room with name '{name}' already exists")
    room = Room(
        t=t, name=name, fname=name, ro=read_only, default=is_default, owner_user_id=user.id
    )
    db.add(room)
    await db.flush()
    await _add_subscription(db, room, user, roles=["owner"])
    for uname in member_usernames or []:
        uname = (uname or "").strip()
        if not uname or uname.lower() == user.username.lower():
            continue
        other = (
            await db.execute(
                select(User).where(
                    func.lower(User.username) == uname.lower(), User.active.is_(True)
                )
            )
        ).scalar_one_or_none()
        if other is None:
            raise HTTPException(status_code=400, detail=f"User '{uname}' does not exist")
        await _add_subscription(db, room, other)
    await db.commit()
    await _notify_room_change(db, room, "updated")
    return room


async def join_channel(db: AsyncSession, user: User, room: Room) -> Subscription:
    if room.t != "c":
        raise HTTPException(status_code=400, detail="invalid-room")
    if not await has_permission(db, user, "view-c-room"):
        raise HTTPException(status_code=403, detail="not-allowed")
    sub = await get_member_sub(db, user, room.id)
    if sub is not None:
        return sub
    sub = await _add_subscription(db, room, user)
    await db.commit()
    await create_system_message(db, room, "uj", "", user=user)
    await _notify_room_change(db, room, "updated")
    return sub


async def leave_room(db: AsyncSession, user: User, room: Room) -> None:
    sub = await get_member_sub(db, user, room.id)
    if sub is None:
        raise HTTPException(status_code=400, detail="not-joined")
    if room.t == "d":
        sub.open = False
        sub.hide = True
        await db.commit()
        publish_user_event(user.id, "subscriptions-changed", "updated", subscription_dict(sub))
        return
    await db.delete(sub)
    room.users_count = max(0, room.users_count - 1)
    await db.commit()
    publish_user_event(user.id, "subscriptions-changed", "removed", _removed_payload(sub, room))
    await create_system_message(db, room, "ul", "", user=user)


async def invite_member(db: AsyncSession, user: User, room: Room, other: User) -> Subscription:
    if room.t == "d":
        raise HTTPException(status_code=400, detail="invalid-room")
    if await get_member_sub(db, user, room.id) is not None:
        if not await has_permission(db, user, "add-user-to-joined-room"):
            raise HTTPException(status_code=403, detail="not-allowed")
    else:
        perm = "add-user-to-any-c-room" if room.t == "c" else "add-user-to-any-p-room"
        if not await has_permission(db, user, perm):
            raise HTTPException(status_code=403, detail="not-allowed")
    if await get_member_sub(db, other, room.id) is not None:
        raise HTTPException(status_code=400, detail="User already exists in the room")
    sub = await _add_subscription(db, room, other)
    await db.commit()
    await create_system_message(db, room, "au", other.username, user=other)
    await _notify_room_change(db, room, "updated")
    return sub


async def kick_member(db: AsyncSession, user: User, room: Room, other: User) -> None:
    sub = await get_member_sub(db, user, room.id)
    if sub is None:
        raise HTTPException(status_code=403, detail="not-allowed")
    other_sub = await get_member_sub(db, other, room.id)
    if other_sub is None:
        raise HTTPException(status_code=400, detail="User is not in the room")
    if not await has_permission(db, user, "remove-user", subscription=sub):
        raise HTTPException(status_code=403, detail="not-allowed")
    await db.delete(other_sub)
    room.users_count = max(0, room.users_count - 1)
    await db.commit()
    publish_user_event(other.id, "subscriptions-changed", "removed", _removed_payload(other_sub, room))
    await create_system_message(db, room, "ru", other.username, user=other)


async def rename_room(db: AsyncSession, user: User, room: Room, new_name: str) -> Room:
    perm = "rename-c" if room.t == "c" else "rename-p"
    sub = await get_member_sub(db, user, room.id)
    if not await has_permission(db, user, perm, subscription=sub):
        raise HTTPException(status_code=403, detail="not-allowed")
    new_name = (new_name or "").strip()
    if not new_name or not ROOM_NAME_RE.match(new_name) or len(new_name) > 64:
        raise HTTPException(status_code=400, detail="invalid-room-name")
    existing = (
        await db.execute(
            select(Room).where(func.lower(Room.name) == new_name.lower(), Room.t.in_(["c", "p"]))
        )
    ).scalar_one_or_none()
    if existing is not None and existing.id != room.id:
        raise HTTPException(status_code=400, detail=f"A room with name '{new_name}' already exists")
    room.name = new_name
    room.fname = new_name
    subs = (
        (await db.execute(select(Subscription).where(Subscription.room_id == room.id)))
        .scalars()
        .all()
    )
    for s in subs:
        s.name = new_name
        s.fname = new_name
        publish_user_event(s.user_id, "subscriptions-changed", "updated", subscription_dict(s))
    await db.commit()
    await create_system_message(db, room, "r", new_name, user=user)
    await _notify_room_change(db, room, "updated")
    return room


async def set_archived(db: AsyncSession, user: User, room: Room, archived: bool) -> Room:
    sub = await get_member_sub(db, user, room.id)
    perm = "archive-room" if archived else "unarchive-room"
    if not await has_permission(db, user, perm, subscription=sub):
        raise HTTPException(status_code=403, detail="not-allowed")
    room.archived = archived
    await db.commit()
    await create_system_message(
        db, room, "room-archived" if archived else "room-unarchived", "", user=user
    )
    await _notify_room_change(db, room, "updated")
    return room


async def update_room_fields(
    db: AsyncSession,
    user: User,
    room: Room,
    topic: str | None = None,
    announcement: str | None = None,
    description: str | None = None,
    read_only: bool | None = None,
) -> Room:
    sub = await get_member_sub(db, user, room.id)
    if not await has_permission(db, user, "edit-room", subscription=sub):
        raise HTTPException(status_code=403, detail="not-allowed")
    if topic is not None:
        room.topic = topic
    if announcement is not None:
        room.announcement = announcement
    if description is not None:
        room.description = description
    if read_only is not None:
        room.ro = read_only
    await db.commit()
    await _notify_room_change(db, room, "updated")
    return room


def _dm_key(a: Any, b: Any) -> str:
    return "-".join(sorted([str(a), str(b)]))


async def create_direct_message(db: AsyncSession, user: User, other_username: str) -> tuple[Room, bool]:
    other = (
        await db.execute(
            select(User).where(
                func.lower(User.username) == (other_username or "").lower(),
                User.active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if other is None:
        raise HTTPException(status_code=400, detail="invalid-user")
    key = _dm_key(user.id, other.id)
    room = (
        await db.execute(select(Room).where(Room.dm_key == key))
    ).scalar_one_or_none()
    if room is not None:
        return room, False
    room = Room(t="d", uids=[str(user.id), str(other.id)], dm_key=key)
    db.add(room)
    await db.flush()
    await _add_subscription(db, room, user, display_name=other.username)
    await _add_subscription(db, room, other, display_name=user.username)
    await db.commit()
    return room, True


async def mark_read(db: AsyncSession, user: User, room: Room) -> Subscription:
    sub = await get_member_sub(db, user, room.id)
    if sub is None:
        raise HTTPException(status_code=400, detail="invalid-subscription")
    sub.unread = 0
    sub.user_mentions = 0
    sub.group_mentions = 0
    sub.alert = False
    sub.ls = _now()
    sub.open = True
    await db.commit()
    publish_user_event(user.id, "subscriptions-changed", "updated", subscription_dict(sub))
    return sub


async def room_history(
    db: AsyncSession, user: User, room: Room, count: int, offset: int
) -> tuple[list[Message], int]:
    sub = await get_member_sub(db, user, room.id)
    if sub is None:
        if room.t == "c":
            if not (
                await has_permission(db, user, "view-history")
                and await has_permission(db, user, "view-c-room")
            ):
                raise HTTPException(status_code=403, detail="not-allowed")
        else:
            raise HTTPException(status_code=403, detail="not-allowed")
    total = (
        await db.execute(
            select(func.count())
            .select_from(Message)
            .where(Message.room_id == room.id, Message.deleted_at.is_(None))
        )
    ).scalar_one()
    rows = (
        (
            await db.execute(
                select(Message)
                .where(Message.room_id == room.id, Message.deleted_at.is_(None))
                .order_by(Message.ts.desc())
                .limit(count)
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return list(rows), int(total)


async def user_subscriptions(db: AsyncSession, user: User) -> list[Subscription]:
    return list(
        (
            await db.execute(select(Subscription).where(Subscription.user_id == user.id))
        )
        .scalars()
        .all()
    )


async def user_rooms(db: AsyncSession, user: User) -> list[Room]:
    subs = await user_subscriptions(db, user)
    if not subs:
        return []
    ids = [s.room_id for s in subs]
    return list((await db.execute(select(Room).where(Room.id.in_(ids)))).scalars().all())


async def list_public_channels(db: AsyncSession, count: int, offset: int) -> tuple[list[Room], int]:
    total = (
        await db.execute(select(func.count()).select_from(Room).where(Room.t == "c"))
    ).scalar_one()
    rows = (
        (
            await db.execute(
                select(Room).where(Room.t == "c").order_by(Room.name).limit(count).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return list(rows), int(total)


async def room_members(
    db: AsyncSession, user: User, room: Room, count: int, offset: int
) -> tuple[list[dict[str, Any]], int]:
    if await get_member_sub(db, user, room.id) is None and room.t != "c":
        raise HTTPException(status_code=403, detail="not-allowed")
    total = (
        await db.execute(
            select(func.count()).select_from(Subscription).where(Subscription.room_id == room.id)
        )
    ).scalar_one()
    subs = (
        (
            await db.execute(
                select(Subscription)
                .where(Subscription.room_id == room.id)
                .limit(count)
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )
    members = [user_dict(s.user, include_roles=True) for s in subs if s.user is not None]
    return members, int(total)


async def spotlight(
    db: AsyncSession, query: str, limit: int = 10
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    query = (query or "").strip()
    if not query:
        return [], []
    like = f"%{query.lower()}%"
    users = (
        (
            await db.execute(
                select(User)
                .where(
                    User.active.is_(True),
                    (func.lower(User.username).like(like) | func.lower(User.name).like(like)),
                )
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    rooms = (
        (
            await db.execute(
                select(Room).where(Room.t == "c", func.lower(Room.name).like(like)).limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [user_dict(u) for u in users], [room_dict(r) for r in rooms]
