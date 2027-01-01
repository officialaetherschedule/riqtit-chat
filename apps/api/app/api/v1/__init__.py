"""API v1 router registry."""

from fastapi import APIRouter

from app.api.v1 import (
    auth,
    channels,
    chat,
    groups,
    im,
    misc,
    permissions_api,
    rooms_api,
    settings_api,
    subscriptions_api,
    uploads_api,
    users,
)

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(settings_api.router)
api_router.include_router(permissions_api.router)
api_router.include_router(channels.router)
api_router.include_router(groups.router)
api_router.include_router(im.router)
api_router.include_router(chat.router)
api_router.include_router(rooms_api.router)
api_router.include_router(subscriptions_api.router)
api_router.include_router(uploads_api.router)
api_router.include_router(misc.router)
