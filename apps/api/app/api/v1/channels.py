"""Channels (public rooms) API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, Pagination, get_current_user, get_db, get_pagination
from app.core.permissions import has_permission
from app.serializers import message_dict, paginated, room_dict
from app.services import rooms_service

router = APIRouter(tags=["channels"])


class CreateChannelBody(BaseModel):
    name: str
    members: list[str] | None = None
    readOnly: bool | None = None


class RoomRefBody(BaseModel):
    roomId: str | None = None
    roomName: str | None = None


class MemberBody(RoomRefBody):
    userId: str | None = None
    username: str | None = None


class RenameBody(BaseModel):
    roomId: str
    name: str


class TopicBody(BaseModel):
    roomId: str
    topic: str | None = None
    announcement: str | None = None
    description: str | None = None


async def _history(
    db: AsyncSession, current: CurrentUser, room_id: str, pagination: Pagination
):
    room = await rooms_service.find_room(db, room_id=room_id)
    rows, total = await rooms_service.room_history(
        db, current.user, room, pagination.count, pagination.offset
    )
    return paginated(
        "messages",
        [message_dict(m) for m in rows],
        total,
        pagination.count,
        pagination.offset,
    )


@router.get("/channels.list")
async def channels_list(
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
    pagination: Pagination = Depends(get_pagination),
):
    if not await has_permission(db, current.user, "view-c-room"):
        raise HTTPException(status_code=403, detail="not-allowed")
    rooms, total = await rooms_service.list_public_channels(db, pagination.count, pagination.offset)
    return paginated(
        "channels", [room_dict(r) for r in rooms], total, pagination.count, pagination.offset
    )


@router.post("/channels.create")
async def channels_create(
    body: CreateChannelBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.create_room(
        db, current.user, "c", body.name, body.members, body.readOnly or False
    )
    return {"success": True, "channel": room_dict(room)}


@router.post("/channels.join")
async def channels_join(
    body: RoomRefBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId, room_name=body.roomName)
    await rooms_service.join_channel(db, current.user, room)
    return {"success": True, "channel": room_dict(room)}


@router.post("/channels.leave")
async def channels_leave(
    body: RoomRefBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId, room_name=body.roomName)
    await rooms_service.leave_room(db, current.user, room)
    return {"success": True}


@router.post("/channels.invite")
async def channels_invite(
    body: MemberBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId, room_name=body.roomName)
    other = await rooms_service.find_user(db, user_id=body.userId, username=body.username)
    await rooms_service.invite_member(db, current.user, room, other)
    return {"success": True, "channel": room_dict(room)}


@router.post("/channels.kick")
async def channels_kick(
    body: MemberBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId, room_name=body.roomName)
    other = await rooms_service.find_user(db, user_id=body.userId, username=body.username)
    await rooms_service.kick_member(db, current.user, room, other)
    return {"success": True, "channel": room_dict(room)}


@router.get("/channels.members")
async def channels_members(
    roomId: str,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
    pagination: Pagination = Depends(get_pagination),
):
    room = await rooms_service.find_room(db, room_id=roomId)
    members, total = await rooms_service.room_members(
        db, current.user, room, pagination.count, pagination.offset
    )
    return paginated("members", members, total, pagination.count, pagination.offset)


@router.get("/channels.history")
async def channels_history(
    roomId: str,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
    pagination: Pagination = Depends(get_pagination),
):
    return await _history(db, current, roomId, pagination)


@router.post("/channels.rename")
async def channels_rename(
    body: RenameBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId)
    room = await rooms_service.rename_room(db, current.user, room, body.name)
    return {"success": True, "channel": room_dict(room)}


@router.post("/channels.setTopic")
async def channels_set_topic(
    body: TopicBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId)
    room = await rooms_service.update_room_fields(db, current.user, room, topic=body.topic)
    return {"success": True, "topic": room.topic, "announcement": room.announcement}


@router.post("/channels.archive")
async def channels_archive(
    body: RoomRefBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId, room_name=body.roomName)
    await rooms_service.set_archived(db, current.user, room, True)
    return {"success": True}


@router.post("/channels.unarchive")
async def channels_unarchive(
    body: RoomRefBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId, room_name=body.roomName)
    await rooms_service.set_archived(db, current.user, room, False)
    return {"success": True}
