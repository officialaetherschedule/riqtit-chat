"""Subscriptions API."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_current_user, get_db
from app.serializers import subscription_dict
from app.services import rooms_service

router = APIRouter(tags=["subscriptions"])


class ReadBody(BaseModel):
    rid: str


@router.get("/subscriptions/get")
async def subscriptions_get(
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    subs = await rooms_service.user_subscriptions(db, current.user)
    return {"success": True, "update": [subscription_dict(s) for s in subs], "remove": []}


@router.post("/subscriptions.read")
async def subscriptions_read(
    body: ReadBody,
    db: AsyncSession = Depends(get_db),
    current: CurrentUser = Depends(get_current_user),
):
    room = await rooms_service.find_room(db, room_id=body.rid)
    await rooms_service.mark_read(db, current.user, room)
    return {"success": True}
