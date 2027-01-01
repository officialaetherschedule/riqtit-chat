"""Settings router — public and privileged server settings."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, require_permission
from app.core.settings_registry import (
    CORE_SETTINGS,
    all_settings,
    public_settings,
    set_setting,
)
from app.db import get_db
from app.models import AppSetting
from app.realtime.protocol import publish_logged_event
from app.serializers import envelope

router = APIRouter(tags=["settings"])


class SettingValueBody(BaseModel):
    value: Any = None


@router.get("/settings.public")
async def settings_public(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    values = await public_settings(db)
    return envelope(
        settings=[{"_id": name, "value": value} for name, value in values.items()]
    )


@router.get("/settings")
async def settings_list(
    current: CurrentUser = Depends(require_permission("view-privileged-setting")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    rows = await all_settings(db)
    return envelope(
        settings=[
            {
                "_id": row["name"],
                "value": row["value"],
                "public": row["public"],
                "section": row["section"],
            }
            for row in rows
        ]
    )


@router.post("/settings/{name}")
async def set_setting_endpoint(
    name: str,
    body: SettingValueBody,
    current: CurrentUser = Depends(require_permission("manage-selected-settings")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    existing = (
        await db.execute(select(AppSetting).where(AppSetting.name == name))
    ).scalar_one_or_none()
    if name not in CORE_SETTINGS and existing is None:
        raise HTTPException(400, "invalid-setting")
    await set_setting(db, name, body.value)
    await db.commit()
    publish_logged_event("settings-changed", [{"_id": name, "value": body.value}])
    return envelope()
