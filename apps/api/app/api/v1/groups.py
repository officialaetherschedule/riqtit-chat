"""Private groups API."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, Pagination, get_current_user, get_db, get_pagination
from app.serializers import message_dict, paginated, room_dict
from app.services import rooms_service
from app.api.v1.channels import (
    CreateChannelBody,
    MemberBody,
    RenameBody,
    RoomRefBody,
    TopicBody,
)

router = APIRouter(tags=["groups"])


def _slice(items: list, pagination: Pagination) -> list:
    return items[pagination.offset : pagination.offset + pagination.count]


@router.get("/groups.list")
async def groups_list(
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
    pagination: Pagination = Depends(get_pagination),
):
    subs = await rooms_service.user_subscriptions(db, current.user)
    rooms = [s.room for s in subs if s.t == "p"]
    rooms = _slice(rooms, pagination)
    return paginated(
        "groups", [room_dict(r) for r in rooms], len(rooms), pagination.count, pagination.offset
    )


@router.post("/groups.create")
async def groups_create(
    body: CreateChannelBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.create_room(
        db, current.user, "p", body.name, body.members, body.readOnly or False
    )
    return {"success": True, "group": room_dict(room)}


@router.post("/groups.invite")
async def groups_invite(
    body: MemberBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId, room_name=body.roomName)
    other = await rooms_service.find_user(db, user_id=body.userId, username=body.username)
    await rooms_service.invite_member(db, current.user, room, other)
    return {"success": True, "group": room_dict(room)}


@router.post("/groups.kick")
async def groups_kick(
    body: MemberBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId, room_name=body.roomName)
    other = await rooms_service.find_user(db, user_id=body.userId, username=body.username)
    await rooms_service.kick_member(db, current.user, room, other)
    return {"success": True, "group": room_dict(room)}


@router.get("/groups.history")
async def groups_history(
    roomId: str,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
    pagination: Pagination = Depends(get_pagination),
):
    room = await rooms_service.find_room(db, room_id=roomId)
    rows, total = await rooms_service.room_history(db, current.user, room, pagination.count, pagination.offset)
    return paginated(
        "messages",
        [message_dict(m) for m in rows],
        total,
        pagination.count,
        pagination.offset,
    )


@router.post("/groups.rename")
async def groups_rename(
    body: RenameBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId)
    room = await rooms_service.rename_room(db, current.user, room, body.name)
    return {"success": True, "group": room_dict(room)}


@router.post("/groups.setTopic")
async def groups_set_topic(
    body: TopicBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId)
    room = await rooms_service.update_room_fields(db, current.user, room, topic=body.topic)
    return {"success": True, "topic": room.topic}


@router.post("/groups.archive")
async def groups_archive(
    body: RoomRefBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId, room_name=body.roomName)
    await rooms_service.set_archived(db, current.user, room, True)
    return {"success": True}


@router.post("/groups.unarchive")
async def groups_unarchive(
    body: RoomRefBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.roomId, room_name=body.roomName)
    await rooms_service.set_archived(db, current.user, room, False)
    return {"success": True}
