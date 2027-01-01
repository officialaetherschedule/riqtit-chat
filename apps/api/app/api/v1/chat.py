"""Chat REST endpoints — send/edit/delete messages, reactions, pins, stars,
threads, search. Thin routers; domain logic lives in messages_service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, Pagination, get_current_user, get_pagination
from app.db import get_db
from app.models import Message
from app.serializers import envelope, iso, message_dict, paginated
from app.services import messages_service

router = APIRouter(tags=["chat"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


class PostMessageBody(BaseModel):
    rid: str
    text: str | None = None
    attachments: list[dict[str, Any]] | None = None


class SendMessageInner(BaseModel):
    rid: str
    msg: str
    tmid: str | None = None
    attachments: list[dict[str, Any]] | None = None


class SendMessageBody(BaseModel):
    message: SendMessageInner


class UpdateBody(BaseModel):
    roomId: str
    msgId: str
    text: str


class DeleteBody(BaseModel):
    roomId: str
    msgId: str


class GetMessageBody(BaseModel):
    msgId: str


class ReactBody(BaseModel):
    msgId: str
    reaction: str
    reverse: bool = True


class PinStarBody(BaseModel):
    messageId: str | None = None
    msgId: str | None = None


def _pick_message_id(body: PinStarBody) -> str:
    mid = body.messageId or body.msgId
    if not mid:
        raise HTTPException(status_code=400, detail="invalid-message")
    return mid


@router.post("/chat.postMessage")
async def post_message(
    body: PostMessageBody,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    room = await messages_service.get_room_or_404(db, body.rid)
    message = await messages_service.send_message(
        db, current.user, room, body.text or "", attachments=body.attachments
    )
    return envelope(message=message_dict(message))


@router.post("/chat.sendMessage")
async def send_message(
    body: SendMessageBody,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    inner = body.message
    room = await messages_service.get_room_or_404(db, inner.rid)
    message = await messages_service.send_message(
        db,
        current.user,
        room,
        inner.msg,
        tmid=inner.tmid,
        attachments=inner.attachments,
    )
    return envelope(message=message_dict(message))


@router.post("/chat.update")
async def update_message(
    body: UpdateBody,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    room = await messages_service.get_room_or_404(db, body.roomId)
    message = await messages_service.get_message_or_404(db, body.msgId)
    if str(message.room_id) != str(room.id):
        raise HTTPException(status_code=400, detail="invalid-message")
    message = await messages_service.edit_message(db, current.user, message, body.text)
    return envelope(message=message_dict(message))


@router.post("/chat.delete")
async def delete_message(
    body: DeleteBody,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    room = await messages_service.get_room_or_404(db, body.roomId)
    message = await messages_service.get_message_or_404(db, body.msgId)
    if str(message.room_id) != str(room.id):
        raise HTTPException(status_code=400, detail="invalid-message")
    await messages_service.delete_message(db, current.user, message)
    return envelope(_id=body.msgId, ts=iso(_now()))


@router.post("/chat.getMessage")
async def get_message(
    body: GetMessageBody,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    message = await messages_service.get_message_or_404(db, body.msgId)
    await messages_service.require_member(db, current.user, message.room_id)
    return envelope(message=message_dict(message))


@router.get("/chat.search")
async def search_messages(
    roomId: str,
    searchText: str,
    pagination: Pagination = Depends(get_pagination),
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    room = await messages_service.get_room_or_404(db, roomId)
    await messages_service.require_member(db, current.user, room.id)
    conditions = [
        Message.room_id == room.id,
        Message.msg.ilike(f"%{searchText}%"),
        Message.deleted_at.is_(None),
        Message.tmid.is_(None),
    ]
    total = (
        await db.execute(select(func.count()).select_from(Message).where(*conditions))
    ).scalar_one()
    rows = (
        (
            await db.execute(
                select(Message)
                .where(*conditions)
                .order_by(Message.ts.desc())
                .offset(pagination.offset)
                .limit(pagination.count)
            )
        )
        .scalars()
        .all()
    )
    return paginated(
        "messages", [message_dict(m) for m in rows], total, pagination.count, pagination.offset
    )


@router.post("/chat.react")
async def react_to_message(
    body: ReactBody,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    message = await messages_service.get_message_or_404(db, body.msgId)
    if body.reverse:
        await messages_service.toggle_reaction(db, current.user, message, body.reaction)
    else:
        # reverse=false → "ensure set": idempotent add (no-op when already reacted)
        reactions = message.reactions or {}
        usernames = (reactions.get(body.reaction) or {}).get("usernames", [])
        if current.user.username not in usernames:
            await messages_service.toggle_reaction(db, current.user, message, body.reaction)
    return envelope()


@router.post("/chat.pin")
async def pin_message(
    body: PinStarBody,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    message = await messages_service.get_message_or_404(db, _pick_message_id(body))
    message = await messages_service.set_pinned(db, current.user, message, True)
    return envelope(message=message_dict(message))


@router.post("/chat.unpin")
async def unpin_message(
    body: PinStarBody,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    message = await messages_service.get_message_or_404(db, _pick_message_id(body))
    message = await messages_service.set_pinned(db, current.user, message, False)
    return envelope(message=message_dict(message))


@router.post("/chat.star")
async def star_message(
    body: PinStarBody,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    message = await messages_service.get_message_or_404(db, _pick_message_id(body))
    message = await messages_service.set_starred(db, current.user, message, True)
    return envelope(message=message_dict(message))


@router.post("/chat.unstar")
async def unstar_message(
    body: PinStarBody,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    message = await messages_service.get_message_or_404(db, _pick_message_id(body))
    message = await messages_service.set_starred(db, current.user, message, False)
    return envelope(message=message_dict(message))


@router.get("/chat.getThreadMessages")
async def get_thread_messages(
    tmid: str,
    pagination: Pagination = Depends(get_pagination),
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    root = await messages_service.get_message_or_404(db, tmid)
    await messages_service.require_member(db, current.user, root.room_id)
    conditions = [Message.tmid == root.id, Message.deleted_at.is_(None)]
    total = (
        await db.execute(select(func.count()).select_from(Message).where(*conditions))
    ).scalar_one()
    rows = (
        (
            await db.execute(
                select(Message)
                .where(*conditions)
                .order_by(Message.ts.asc())
                .offset(pagination.offset)
                .limit(pagination.count)
            )
        )
        .scalars()
        .all()
    )
    return paginated(
        "messages", [message_dict(m) for m in rows], total, pagination.count, pagination.offset
    )
