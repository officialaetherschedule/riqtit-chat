"""Misc router — server info and avatar serving.

Exports both the standard router (mounted under /api/v1) and a separate
`avatar_router` with no prefix, so main.py can mount `/avatar/{username}`
at the server root as the frontend expects.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.settings_registry import get_setting
from app.serializers import envelope
from app.services import avatars_service

router = APIRouter(tags=["misc"])
avatar_router = APIRouter()


@router.get("/info")
async def server_info(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    site_name = await get_setting(db, "Site_Name")
    return envelope(
        info={
            "version": "1.0.0",
            "siteName": site_name,
            "description": "Riqtit — chat platform backend",
        }
    )


async def _avatar_by_username(username: str, db: AsyncSession = Depends(get_db)):
    return await avatars_service.serve_avatar_username(db, username)


router.add_api_route("/avatar/{username}", _avatar_by_username, methods=["GET"])
avatar_router.add_api_route("/avatar/{username}", _avatar_by_username, methods=["GET"])
