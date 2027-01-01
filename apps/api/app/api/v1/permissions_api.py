"""Permissions and roles router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_current_user, require_permission
from app.db import get_db
from app.models import Permission, Role
from app.serializers import envelope

router = APIRouter(tags=["permissions"])


class PermissionsUpdateBody(BaseModel):
    permissions: list[dict[str, Any]]  # [{"_id": name, "roles": [role, ...]}]


@router.get("/permissions")
async def permissions_list(
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    rows = (
        await db.execute(select(Permission).order_by(Permission.name))
    ).scalars().all()
    return envelope(
        update=[{"_id": p.name, "roles": p.roles or []} for p in rows], remove=[]
    )


@router.get("/roles")
async def roles_list(
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    rows = (await db.execute(select(Role).order_by(Role.name))).scalars().all()
    return envelope(
        roles=[
            {
                "_id": role.name,
                "description": role.description,
                "scope": role.scope,
                "protected": role.protected,
            }
            for role in rows
        ]
    )


@router.post("/permissions.update")
async def permissions_update(
    body: PermissionsUpdateBody,
    current: CurrentUser = Depends(require_permission("access-permissions")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    for item in body.permissions:
        name = str(item.get("_id", "")).strip()
        roles = list(item.get("roles") or [])
        if not name:
            raise HTTPException(400, "Missing permission id")
        row = (
            await db.execute(select(Permission).where(Permission.name == name))
        ).scalar_one_or_none()
        if row is None:
            db.add(Permission(name=name, roles=roles))
        else:
            row.roles = roles
    await db.commit()
    return envelope()
