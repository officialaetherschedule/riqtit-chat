"""Riqtit Savings Engine — FastAPI application factory."""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .migrate import run_migrations
from .routers import admin, auth, bridge, groups, legal, me, savings, webhooks

BASE_DIR = Path(__file__).resolve().parent.parent


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Riqtit Savings Engine",
        version="1.0.0",
        description="Rotating savings groups (digital susu/ROSCA) and individual goal"
                    " savings — an isolated FinTech microservice for the Riqtit chat"
                    " platform. All money is tracked in an append-only double-entry"
                    " ledger; the chat platform's MongoDB is never touched.",
        docs_url="/docs",
        openapi_url="/openapi.json",
    )

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        names = {
            "ERR_LEDGER_IMMUTABLE": 409,
            "ERR_UNBALANCED_LEDGER_GROUP": 409,
            "ERR_AUDIT_IMMUTABLE": 409,
            "ERR_ACTIVE_GROUP_RULES_LOCKED": 409,
            "ERR_ACTIVE_GROUP_DELETE_FORBIDDEN": 409,
        }
        for code, status in names.items():
            if code in str(exc):
                return JSONResponse(status_code=status, content={"error": code})
        raise exc

    run_migrations()

    app.include_router(webhooks.router)
    app.include_router(auth.router)
    app.include_router(me.router)
    app.include_router(groups.router)
    app.include_router(savings.router)
    app.include_router(bridge.router)
    app.include_router(admin.router)
    app.include_router(legal.router)

    static_dir = BASE_DIR / "app" / "admin_ui" / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/healthz")
    def healthz():
        return {"ok": True, "service": "riqtit-savings", "env": settings.env}

    if settings.env == "test":
        # Test-only identity factory so tests can create users without the
        # chat OAuth round-trip. Never available outside the test environment.
        from fastapi import Body

        from . import auth as auth_mod
        from .db import get_engine

        @app.post("/__test__/user")
        def __test_user(payload: dict = Body(...)):
            row = auth_mod.upsert_chat_user(
                chat_user_id=payload["chat_user_id"],
                username=None,
                full_name=payload.get("full_name", "Test User"),
                email=payload.get("email"),
                google_sub=payload.get("google_sub"),
            )
            if payload.get("admin"):
                auth_mod.sync_admin_role(str(row.id), ["admin"])
            return {"user_id": str(row.id)}

        @app.post("/__test__/ledger-balance")
        def __test_balance(payload: dict = Body(...)):
            from . import ledger as ledger_mod

            return {"balance": ledger_mod.balance(payload["account_code"])}

    return app


app = create_app()
