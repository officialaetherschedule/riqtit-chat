"""Message domain service — sending, editing, deleting, reactions, pins, stars,
threads, system messages, unread counters and realtime event publication.

Functions commit their transaction and publish events after commit.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import has_permission
from app.core.settings_registry import get_setting
from app.models import Message, Room, Subscription, User
from app.realtime.protocol import (
    publish_message_delete,
    publish_message_insert,
    publish_message_update,
    publish_user_event,
)
from app.serializers import message_dict, subscription_dict, user_mini

MENTION_RE = re.compile(r"@([a-zA-Z0-9._-]+)")
MAX_MESSAGE_LENGTH = 10000


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def get_room_or_404(db: AsyncSession, room_id: str) -> Room:
    room = (
        await db.execute(select(Room).where(Room.id == _uuid(room_id)))
    ).scalar_one_or_none()
    if room is None:
        raise HTTPException(status_code=400, detail="invalid-room")
    return room


def _uuid(value: str):
    import uuid as _uuid_mod

    try:
        return _uuid_mod.UUID(value)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid-id") from None


async def require_member(db: AsyncSession, user: User, room_id: Any) -> Subscription:
    sub = (
        await db.execute(
            select(Subscription).where(
                Subscription.user_id == user.id, Subscription.room_id == room_id
            )
        )
    ).scalar_one_or_none()
    if sub is None:
        raise HTTPException(status_code=403, detail="not-allowed")
    return sub


async def parse_mentions(
    db: AsyncSession, sender: User, room: Room, text: str
) -> tuple[list[dict[str, Any]], bool, bool]:
    """Returns (mentions, has_here, has_all) — group mentions only flag when the
    sender holds mention-here / mention-all."""
    mentions: list[dict[str, Any]] = []
    has_here = has_all = False
    seen: set[str] = set()
    for match in MENTION_RE.finditer(text):
        token = match.group(1)
        if token.lower() == "here":
            if await has_permission(db, sender, "mention-here"):
                has_here = True
            continue
        if token.lower() == "all":
            if await has_permission(db, sender, "mention-all"):
                has_all = True
            continue
        if token in seen:
            continue
        seen.add(token)
        user = (
            await db.execute(
                select(User).where(User.username.ilike(token), User.active.is_(True))
            )
        ).scalar_one_or_none()
        if user is None:
            continue
        sub = (
            await db.execute(
                select(Subscription).where(
                    Subscription.user_id == user.id, Subscription.room_id == room.id
                )
            )
        ).scalar_one_or_none()
        if sub is None:
            continue
        mentions.append({"_id": str(user.id), "username": user.username, "name": user.name})
    return mentions, has_here, has_all


async def _publish_unread_updates(
    db: AsyncSession, room: Room, sender: User, message: Message, mentions: list[dict], has_group_mention: bool
) -> None:
    mentioned_ids = {m["_id"] for m in mentions}
    subs = (
        (
            await db.execute(
                select(Subscription).where(
                    Subscription.room_id == room.id, Subscription.user_id != sender.id
                )
            )
        )
        .scalars()
        .all()
    )
    for sub in subs:
        sub.unread += 1
        sub.alert = True
        if str(sub.user_id) in mentioned_ids:
            sub.user_mentions += 1
        if has_group_mention:
            sub.group_mentions += 1
        await db.flush()
        payload = subscription_dict(sub)
        publish_user_event(sub.user_id, "subscriptions-changed", "updated", payload)
        if str(sub.user_id) in mentioned_ids:
            publish_user_event(
                sub.user_id,
                "notification",
                {
                    "payload": {
                        "sender": user_mini(sender),
                        "message": {
                            "_id": str(message.id),
                            "rid": str(room.id),
                            "msg": message.msg,
                            "tmid": str(message.tmid) if message.tmid else None,
                        },
                        "roomId": str(room.id),
                        "roomName": room.name,
                        "type": room.t,
                    },
                    "title": f" @{sender.username}",
                    "text": (message.msg or "")[:120],
                    "name": room.name or "",
                },
            )


async def create_system_message(
    db: AsyncSession,
    room: Room,
    msg_type: str,
    text: str,
    user: User | None = None,
    extra_fields: dict[str, Any] | None = None,
) -> Message:
    """System messages: user joined ('uj'), left ('ul'), added ('ut'), removed
    ('ru'), message removed ('rm'), renamed ('r'), archived, etc.
    They do not increment unread counters."""
    now = _now()
    msg = Message(
        room_id=room.id,
        user_id=user.id if user is not None else None,
        msg=text,
        ts=now,
        t=msg_type,
        groupable=False,
        **(extra_fields or {}),
    )
    db.add(msg)
    room.msgs += 1
    room.lm = now
    await db.commit()
    publish_message_insert(msg)
    return msg


async def send_message(
    db: AsyncSession,
    user: User,
    room: Room,
    text: str,
    tmid: str | None = None,
    attachments: list[dict[str, Any]] | None = None,
    file_meta: dict[str, Any] | None = None,
) -> Message:
    """Send a chat message. Enforces membership, read-only and muted rules,
    parses mentions, updates unread state and publishes realtime events."""
    sub = await require_member(db, user, room.id)

    if room.archived:
        raise HTTPException(status_code=403, detail="room is archived")
    if room.ro and not await has_permission(db, user, "post-readonly", sub):
        raise HTTPException(status_code=403, detail="room is read only")
    if user.username in (room.muted or []) and not await has_permission(
        db, user, "delete-message", sub
    ):
        raise HTTPException(status_code=403, detail="You have been muted")

    text = (text or "").strip()
    if not text and not file_meta and not attachments:
        raise HTTPException(status_code=400, detail="invalid-message")
    if len(text) > MAX_MESSAGE_LENGTH:
        raise HTTPException(status_code=400, detail="message is too long")

    thread_root: Message | None = None
    if tmid is not None:
        thread_root = (
            await db.execute(
                select(Message).where(
                    Message.id == _uuid(tmid), Message.room_id == room.id
                )
            )
        ).scalar_one_or_none()
        if thread_root is None or thread_root.tmid is not None:
            raise HTTPException(status_code=400, detail="invalid-thread")
        if thread_root.deleted_at is not None:
            raise HTTPException(status_code=400, detail="invalid-thread")

    mentions, has_here, has_all = await parse_mentions(db, user, room, text)

    now = _now()
    message = Message(
        room_id=room.id,
        user_id=user.id,
        msg=text,
        ts=now,
        tmid=thread_root.id if thread_root is not None else None,
        mentions=mentions,
        attachments=attachments,
        file=file_meta,
    )
    db.add(message)

    room.msgs += 1
    room.lm = now

    if thread_root is not None:
        thread_root.tcount = (thread_root.tcount or 0) + 1
        thread_root.tlm = now
        await db.flush()
        publish_message_update(thread_root)

    await db.flush()
    await _publish_unread_updates(
        db, room, user, message, mentions, has_group_mention=has_here or has_all
    )
    await db.commit()
    publish_message_insert(message)
    return message


async def get_message_or_404(db: AsyncSession, message_id: str) -> Message:
    message = (
        await db.execute(select(Message).where(Message.id == _uuid(message_id)))
    ).scalar_one_or_none()
    if message is None:
        raise HTTPException(status_code=400, detail="invalid-message")
    return message


async def edit_message(db: AsyncSession, user: User, message: Message, new_text: str) -> Message:
    if message.deleted_at is not None:
        raise HTTPException(status_code=400, detail="invalid-message")
    if message.t is not None:
        raise HTTPException(status_code=400, detail="system message cannot be edited")
    sub = await require_member(db, user, message.room_id)
    own = message.user_id == user.id
    if own:
        if not await has_permission(db, user, "edit-own-message", sub):
            raise HTTPException(status_code=403, detail="not-allowed")
        if not await get_setting(db, "Message_AllowEditing"):
            raise HTTPException(status_code=403, detail="editing_not_allowed")
        window = await get_setting(db, "Message_AllowEditing_BlockEditInMinutes")
        if window and message.ts < _now() - timedelta(minutes=int(window)):
            raise HTTPException(status_code=403, detail="editing_blocked")
    else:
        if not await has_permission(db, user, "edit-message", sub):
            raise HTTPException(status_code=403, detail="not-allowed")

    new_text = (new_text or "").strip()
    if not new_text:
        raise HTTPException(status_code=400, detail="invalid-message")

    room = (await db.execute(select(Room).where(Room.id == message.room_id))).scalar_one()
    mentions, _, _ = await parse_mentions(db, user, room, new_text)
    message.msg = new_text
    message.edited_by = user.id
    message.edited_at = _now()
    message.mentions = mentions
    await db.commit()
    publish_message_update(message)
    return message


async def delete_message(db: AsyncSession, user: User, message: Message) -> None:
    if message.deleted_at is not None:
        return
    sub = await require_member(db, user, message.room_id)
    own = message.user_id == user.id
    if own:
        if not await has_permission(db, user, "delete-own-message", sub):
            raise HTTPException(status_code=403, detail="not-allowed")
        if not await get_setting(db, "Message_AllowDeleting"):
            raise HTTPException(status_code=403, detail="deleting_not_allowed")
        window = await get_setting(db, "Message_AllowDeleting_BlockDeleteInMinutes")
        if window and message.ts < _now() - timedelta(minutes=int(window)):
            raise HTTPException(status_code=403, detail="deleting_blocked")
    else:
        if not await has_permission(db, user, "delete-message", sub):
            raise HTTPException(status_code=403, detail="not-allowed")

    message.deleted_at = _now()
    message.deleted_by = user.id
    await db.commit()
    publish_message_delete(message.room_id, message.id, user.id)


async def toggle_reaction(db: AsyncSession, user: User, message: Message, reaction: str) -> Message:
    if message.deleted_at is not None:
        raise HTTPException(status_code=400, detail="invalid-message")
    sub = await require_member(db, user, message.room_id)
    room = (await db.execute(select(Room).where(Room.id == message.room_id))).scalar_one()
    if room.archived and not await has_permission(db, user, "set-react-when-archived", sub):
        raise HTTPException(status_code=403, detail="not-allowed")
    if not await has_permission(db, user, "set-react", sub):
        raise HTTPException(status_code=403, detail="not-allowed")

    reaction = (reaction or "").strip()
    if not reaction or len(reaction) > 40:
        raise HTTPException(status_code=400, detail="invalid-reaction")

    reactions: dict[str, Any] = dict(message.reactions or {})
    if reaction not in reactions:
        reactions[reaction] = {"usernames": [user.username]}
    else:
        usernames = reactions[reaction].get("usernames", [])
        if user.username in usernames:
            usernames = [u for u in usernames if u != user.username]
            if usernames:
                reactions[reaction] = {"usernames": usernames}
            else:
                reactions.pop(reaction)
        else:
            usernames.append(user.username)
            reactions[reaction] = {"usernames": usernames}
    message.reactions = reactions if reactions else None
    await db.commit()
    publish_message_update(message)
    return message


async def set_pinned(db: AsyncSession, user: User, message: Message, pinned: bool) -> Message:
    sub = await require_member(db, user, message.room_id)
    if not await has_permission(db, user, "pin-message", sub):
        raise HTTPException(status_code=403, detail="not-allowed")
    if not await get_setting(db, "Message_AllowPinning"):
        raise HTTPException(status_code=403, detail="not-allowed")
    message.pinned = pinned
    message.pinned_at = _now() if pinned else None
    await db.commit()
    publish_message_update(message)
    return message


async def set_starred(db: AsyncSession, user: User, message: Message, starred: bool) -> Message:
    await require_member(db, user, message.room_id)
    if not await get_setting(db, "Message_AllowStarring"):
        raise HTTPException(status_code=403, detail="not-allowed")
    stars: list[str] = list(message.starred or [])
    uid = str(user.id)
    if starred and uid not in stars:
        stars.append(uid)
    elif not starred and uid in stars:
        stars = [s for s in stars if s != uid]
    message.starred = stars if stars else None
    await db.commit()
    publish_message_update(message)
    return message
