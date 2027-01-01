"""Rooms and spotlight API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_current_user, get_db
from app.core.permissions import has_permission
from app.serializers import room_dict
from app.services import rooms_service

router = APIRouter(tags=["rooms"])


@router.get("/rooms.get")
async def rooms_get(
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    rooms = await rooms_service.user_rooms(db, current.user)
    return {"success": True, "update": [room_dict(r) for r in rooms], "remove": []}


@router.get("/rooms.info")
async def rooms_info(
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
    roomId: str | None = Query(default=None),
    roomName: str | None = Query(default=None),
):
    room = await rooms_service.find_room(db, room_id=roomId, room_name=roomName)
    member = await rooms_service.get_member_sub(db, current.user, room.id)
    if member is None and not await has_permission(db, current.user, "view-outside-room"):
        raise HTTPException(status_code=403, detail="not-allowed")
    return {"success": True, "room": room_dict(room)}


@router.get("/spotlight")
async def spotlight(
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
    query: str = Query(default=""),
):
    users, rooms = await rooms_service.spotlight(db, query)
    return {"success": True, "users": users, "rooms": rooms}
