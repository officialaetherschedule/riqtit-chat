"""Auth router — login, logout, me."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_current_user
from app.db import get_db
from app.serializers import envelope, user_dict
from app.services import auth_service

router = APIRouter(tags=["auth"])


class LoginBody(BaseModel):
    user: str | None = None
    username: str | None = None  # alias for "user"
    password: str


@router.post("/login")
async def login(body: LoginBody, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    data = await auth_service.login(
        db, identifier=body.user or body.username, password=body.password
    )
    return envelope(data=data)


@router.get("/logout")
@router.post("/logout")
async def logout(
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    await auth_service.logout(db, current.user, current.session)
    return envelope()


@router.get("/me")
async def me(current: CurrentUser = Depends(get_current_user)) -> dict[str, Any]:
    return envelope(
        me=user_dict(
            current.user, include_emails=True, include_roles=True, include_prefs=True
        )
    )
