"""Direct messages API."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, Pagination, get_current_user, get_db, get_pagination
from app.serializers import message_dict, paginated, room_dict
from app.services import rooms_service

router = APIRouter(tags=["im"])


class CreateDMBody(BaseModel):
    username: str
    userId: str | None = None


@router.get("/im.list")
async def im_list(
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
    pagination: Pagination = Depends(get_pagination),
):
    subs = await rooms_service.user_subscriptions(db, current.user)
    rooms = [s.room for s in subs if s.t == "d"]
    total = len(rooms)
    rooms = rooms[pagination.offset : pagination.offset + pagination.count]
    return paginated("ims", [room_dict(r) for r in rooms], total, pagination.count, pagination.offset)


@router.post("/im.create")
async def im_create(
    body: CreateDMBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room, _created = await rooms_service.create_direct_message(db, current.user, body.username)
    return {"success": True, "room": room_dict(room)}


@router.get("/im.history")
async def im_history(
    roomId: str,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
    pagination: Pagination = Depends(get_pagination),
):
    room = await rooms_service.find_room(db, room_id=roomId)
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
