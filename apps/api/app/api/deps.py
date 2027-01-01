"""FastAPI dependencies — database session, current user, permissions, pagination."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import has_permission
from app.core.security import hash_token
from app.db import get_db
from app.models import AuthSession, User


@dataclass
class CurrentUser:
    user: User
    session: AuthSession


def _unauthorized(detail: str = "unauthorized") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
    )


async def get_current_user(
    db: AsyncSession = Depends(get_db),
    x_user_id: str | None = Header(default=None),
    x_auth_token: str | None = Header(default=None),
) -> CurrentUser:
    if not x_user_id or not x_auth_token:
        raise _unauthorized("Missing credentials")
    try:
        user_uuid = uuid.UUID(x_user_id)
    except ValueError:
        raise _unauthorized("Invalid user id") from None

    row = (
        await db.execute(
            select(AuthSession).where(AuthSession.token_hash == hash_token(x_auth_token))
        )
    ).scalar_one_or_none()
    if row is None or row.user_id != user_uuid or row.revoked_at is not None:
        raise _unauthorized("Invalid token")
    if row.expires_at is not None and row.expires_at < datetime.now(timezone.utc):
        raise _unauthorized("Token expired")

    user = (await db.execute(select(User).where(User.id == user_uuid))).scalar_one_or_none()
    if user is None or not user.active:
        raise _unauthorized("User is inactive")

    row.last_used_at = datetime.now(timezone.utc)
    await db.flush()
    return CurrentUser(user=user, session=row)


async def get_optional_user(
    db: AsyncSession = Depends(get_db),
    x_user_id: str | None = Header(default=None),
    x_auth_token: str | None = Header(default=None),
) -> CurrentUser | None:
    if not x_user_id or not x_auth_token:
        return None
    try:
        return await get_current_user(db=db, x_user_id=x_user_id, x_auth_token=x_auth_token)
    except HTTPException:
        return None


def require_permission(permission: str):
    async def checker(
        db: AsyncSession = Depends(get_db), current: CurrentUser = Depends(get_current_user)
    ) -> CurrentUser:
        if not await has_permission(db, current.user, permission):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not-authorized")
        return current

    return checker


@dataclass
class Pagination:
    count: int
    offset: int

    @property
    def limit(self) -> int:
        return self.count


def get_pagination(
    count: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> Pagination:
    return Pagination(count=count, offset=offset)
