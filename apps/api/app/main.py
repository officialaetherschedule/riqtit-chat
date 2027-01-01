"""Riqtit backend — FastAPI application factory."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.core.events import bus
from app.db import Base, dispose_engine, get_engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("riqtit.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        # import models so they register on Base
        import app.models  # noqa: F401

        async with get_engine().begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    if settings.seed_defaults:
        from app.db import get_session_factory
        from app.seed import seed_defaults

        async with get_session_factory()() as db:
            await seed_defaults(
                db,
                settings.admin_username,
                settings.admin_email,
                settings.admin_password,
            )
    await bus.start_listener()
    logger.info("Riqtit backend ready")
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    app = FastAPI(title="Riqtit API", version="1.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from app.api.v1 import api_router
    from app.api.v1.misc import avatar_router
    from app.realtime.gateway import router as realtime_router

    app.include_router(api_router)
    app.include_router(avatar_router)
    app.include_router(realtime_router)

    @app.get("/health", include_in_schema=False)
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
