"""Users router — registration, profiles, admin management, avatars, presence."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUser,
    Pagination,
    get_current_user,
    get_pagination,
    require_permission,
)
from app.core.permissions import has_permission
from app.db import get_db
from app.serializers import envelope, paginated, user_dict
from app.services import avatars_service, users_service

router = APIRouter(tags=["users"])


class RegisterBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    username: str
    email: str
    name: str = ""
    password: str | None = None
    pass_field: str | None = Field(default=None, alias="pass")

    def resolved_password(self) -> str | None:
        return self.password or self.pass_field


class CreateBody(RegisterBody):
    roles: list[str] | None = None


class AdminUpdateBody(BaseModel):
    userId: str
    username: str | None = None
    email: str | None = None
    name: str | None = None
    active: bool | None = None
    password: str | None = None
    roles: list[str] | None = None


class OwnBasicInfoBody(BaseModel):
    name: str | None = None
    username: str | None = None
    email: str | None = None


class DeleteBody(BaseModel):
    userId: str


class SetStatusBody(BaseModel):
    status: str | None = None
    message: str | None = None


def _required_password(body: RegisterBody) -> str:
    password = body.resolved_password()
    if not password:
        raise HTTPException(400, "Missing password")
    return password


@router.post("/users.register")
async def users_register(
    body: RegisterBody, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    user = await users_service.register_user(
        db,
        username=body.username,
        email=body.email,
        password=_required_password(body),
        name=body.name,
    )
    return envelope(user=user_dict(user, include_roles=True))


@router.get("/users.info")
async def users_info(
    userId: str | None = None,
    username: str | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    if not userId and not username:
        raise HTTPException(400, "userId or username is required")
    target = await users_service.find_user(db, user_id=userId, username=username)
    if target is None:
        raise HTTPException(404, "User not found")
    privileged = target.id == current.user.id or await has_permission(
        db, current.user, "view-full-other-user-info"
    )
    return envelope(
        user=user_dict(
            target, include_roles=True, include_active=True, include_emails=privileged
        )
    )


@router.get("/users.list")
async def users_list(
    current: CurrentUser = Depends(require_permission("view-full-other-user-info")),
    pagination: Pagination = Depends(get_pagination),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    users, total = await users_service.list_users(db, pagination.limit, pagination.offset)
    items = [user_dict(u, include_roles=True, include_active=True) for u in users]
    return paginated("users", items, total, pagination.count, pagination.offset)


@router.post("/users.create")
async def users_create(
    body: CreateBody,
    current: CurrentUser = Depends(require_permission("create-user")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await users_service.create_user(
        db,
        username=body.username,
        email=body.email,
        password=_required_password(body),
        name=body.name,
        role_names=body.roles,
    )
    return envelope(user=user_dict(user, include_roles=True))


@router.post("/users.update")
async def users_update(
    body: AdminUpdateBody,
    current: CurrentUser = Depends(require_permission("edit-other-user-info")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    target = await users_service.find_user(db, user_id=body.userId)
    if target is None:
        raise HTTPException(404, "User not found")
    if body.password is not None and not await has_permission(
        db, current.user, "edit-other-user-password"
    ):
        raise HTTPException(403, "not-authorized")
    if body.roles is not None and not await has_permission(
        db, current.user, "access-permissions"
    ):
        raise HTTPException(403, "not-authorized")
    user = await users_service.admin_update_user(
        db,
        target,
        username=body.username,
        email=body.email,
        name=body.name,
        active=body.active,
        password=body.password,
        role_names=body.roles,
    )
    return envelope(user=user_dict(user, include_roles=True, include_active=True))


@router.post("/users.updateOwnBasicInfo")
async def users_update_own_basic_info(
    body: OwnBasicInfoBody,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = await users_service.update_own_basic_info(
        db, current.user, name=body.name, username=body.username, email=body.email
    )
    return envelope(user=user_dict(user, include_roles=True, include_prefs=True))


@router.post("/users.delete")
async def users_delete(
    body: DeleteBody,
    current: CurrentUser = Depends(require_permission("edit-other-user-active-status")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    target = await users_service.find_user(db, user_id=body.userId)
    if target is None:
        raise HTTPException(404, "User not found")
    await users_service.deactivate_user(db, target)
    return envelope()


@router.post("/users.setAvatar")
async def users_set_avatar(
    image: UploadFile = File(...),
    userId: str | None = Form(default=None),
    username: str | None = Form(default=None),
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    target = current.user
    if userId or username:
        found = await users_service.find_user(db, user_id=userId, username=username)
        if found is None:
            raise HTTPException(404, "User not found")
        if found.id != current.user.id and not await has_permission(
            db, current.user, "edit-other-user-info"
        ):
            raise HTTPException(403, "not-authorized")
        target = found
    await avatars_service.save_avatar(db, target, image)
    return envelope()


@router.get("/users.getAvatar")
async def users_get_avatar(
    userId: str | None = None,
    username: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> Response:
    if not userId and not username:
        raise HTTPException(400, "userId or username is required")
    user = await users_service.find_user(db, user_id=userId, username=username)
    if user is None:
        raise HTTPException(404, "User not found")
    return await avatars_service.avatar_response(db, user)


@router.get("/users.getStatus")
async def users_get_status(
    userId: str | None = None,
    username: str | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    if not userId and not username:
        raise HTTPException(400, "userId or username is required")
    user = await users_service.find_user(db, user_id=userId, username=username)
    if user is None:
        raise HTTPException(404, "User not found")
    return envelope(
        user={
            "username": user.username,
            "status": user.status,
            "message": user.status_message,
        }
    )


@router.post("/users.setStatus")
async def users_set_status(
    body: SetStatusBody,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    await users_service.set_status(
        db, current.user, status=body.status, message=body.message
    )
    return envelope()
