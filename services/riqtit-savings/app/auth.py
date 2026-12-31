"""SSO sessions: chat OAuth2 login → JWT cookie; admin role sync (spec §3.1)."""
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy import text

from . import chat_api, crypto
from .audit import audit_log
from .db import get_engine
from .settings_service import get_setting

COOKIE_NAME = "riqtit_savings_session"
SESSION_HOURS = 12


class SessionUser:
    def __init__(self, row, roles: list[str]):
        self.id = str(row.id)
        self.chat_user_id = row.chat_user_id
        self.full_name = row.full_name
        self.email = row.email
        self.profile_completed = row.profile_completed
        self.wallet_frozen = row.wallet_frozen
        self.trust_score = row.trust_score
        self.roles = roles

    @property
    def is_admin(self) -> bool:
        return bool(self.roles)

    @property
    def role_label(self) -> str:
        return ", ".join(sorted(self.roles)) if self.roles else "Member"


def _jwt_key() -> bytes:
    return crypto.jwt_signing_key()


def create_session_token(user_id: str, chat_user_id: str, roles: list[str]) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "chat_user_id": chat_user_id,
        "roles": roles,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=SESSION_HOURS)).timestamp()),
    }
    return jwt.encode(payload, _jwt_key(), algorithm="HS256")


def parse_session_token(token: str) -> dict:
    try:
        return jwt.decode(token, _jwt_key(), algorithms=["HS256"])
    except jwt.PyJWTError as e:
        raise HTTPException(status_code=401, detail="invalid session") from e


def upsert_chat_user(
    *, chat_user_id: str, username: str | None, full_name: str,
    email: str | None, google_sub: str | None,
) -> Any:
    """Find-or-create the users row for a chat identity (spec §4.2 step 1)."""
    with get_engine().begin() as conn:
        row = conn.execute(
            text("SELECT * FROM users WHERE chat_user_id = :c"), {"c": chat_user_id}
        ).fetchone()
        if row:
            return row
        conn.execute(
            text(
                "INSERT INTO users (chat_user_id, chat_username, full_name, email, google_sub,"
                " profile_completed, created_at, updated_at)"
                " VALUES (:c, :u, :n, :e, :g, FALSE, now(), now())"
            ),
            {"c": chat_user_id, "u": username, "n": full_name, "e": email, "g": google_sub},
        )
        row = conn.execute(
            text("SELECT * FROM users WHERE chat_user_id = :c"), {"c": chat_user_id}
        ).fetchone()
    audit_log(
        action="USER_SIGNED_UP",
        actor_id=row.id,
        actor_type="USER",
        entity_type="user",
        entity_id=str(row.id),
        after_state={"chat_user_id": chat_user_id, "email": email, "via": "chat_sso"},
    )
    return row


def get_admin_roles(user_id: str) -> list[str]:
    with get_engine().begin() as conn:
        rows = conn.execute(
            text("SELECT role FROM admin_user_roles WHERE user_id = :u"), {"u": user_id}
        ).fetchall()
    return [r.role for r in rows]


def sync_admin_role(user_id: str, chat_roles: list[str]) -> list[str]:
    """'The Holy Way' (spec §3.1): a chat admin inherits Riqtit Super Admin."""
    roles = get_admin_roles(user_id)
    if "admin" in chat_roles and "SUPER_ADMIN" not in roles:
        with get_engine().begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO admin_user_roles (user_id, role, granted_at)"
                    " VALUES (:u, 'SUPER_ADMIN', now())"
                    " ON CONFLICT (user_id, role) DO NOTHING"
                ),
                {"u": user_id},
            )
        audit_log(
            action="ADMIN_ROLE_SYNCED",
            actor_id=user_id,
            actor_type="SYSTEM",
            entity_type="admin_role",
            entity_id=str(user_id),
            after_state={"role": "SUPER_ADMIN", "chat_roles": chat_roles},
        )
        roles = get_admin_roles(user_id)
    return roles


def get_user_row(user_id: str):
    with get_engine().begin() as conn:
        return conn.execute(
            text("SELECT * FROM users WHERE id = :u"), {"u": user_id}
        ).fetchone()


def load_session_user(request: Request) -> SessionUser | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    try:
        claims = parse_session_token(token)
    except HTTPException:
        return None
    row = get_user_row(claims["sub"])
    if not row:
        return None
    return SessionUser(row, claims.get("roles", []))


def require_user(request: Request) -> SessionUser:
    user = load_session_user(request)
    if not user:
        raise HTTPException(status_code=401, detail={"error": "ERR_UNAUTHORIZED"})
    return user


def require_profile_complete(request: Request) -> SessionUser:
    user = require_user(request)
    if not user.profile_completed:
        raise HTTPException(
            status_code=428,
            detail={"error": "ERR_PROFILE_INCOMPLETE", "missing_fields": missing_profile_fields(user.id)},
        )
    if user.wallet_frozen:
        raise HTTPException(status_code=403, detail={"error": "ERR_WALLET_FROZEN"})
    return user


def require_admin(request: Request) -> SessionUser:
    user = require_user(request)
    if not user.is_admin:
        raise HTTPException(status_code=403, detail={"error": "ERR_FORBIDDEN"})
    return user


def missing_profile_fields(user_id: str) -> list[str]:
    row = get_user_row(user_id)
    missing = []
    if row is None:
        return ["full_name", "date_of_birth", "gender", "country_code", "phone_e164"]
    if not row.full_name:
        missing.append("full_name")
    if not row.date_of_birth:
        missing.append("date_of_birth")
    if not row.gender:
        missing.append("gender")
    if not row.country_code:
        missing.append("country_code")
    if not row.phone_e164:
        missing.append("phone_e164")
    return missing


def handle_oauth_callback(code: str) -> tuple[SessionUser, str]:
    """Exchange the code, sync identity + roles, return (user, session token)."""
    token = chat_api.exchange_code(code)
    access_token = token.get("access_token", "")
    info = chat_api.user_info(access_token)
    me_info = {}
    try:
        me_info = chat_api.me(access_token)
    except chat_api.ChatAPIError:
        me_info = {}
    chat_user_id = str(info.get("sub") or info.get("_id") or info.get("id") or me_info.get("_id", ""))
    if not chat_user_id:
        raise chat_api.ChatAPIError("userinfo carried no user id")
    full_name = info.get("name") or me_info.get("name") or me_info.get("username") or "Member"
    email = info.get("email") or (me_info.get("emails") or [{}])[0].get("address")
    google_sub = info.get("sub") if "google" in (info.get("amr") or []) else None
    row = upsert_chat_user(
        chat_user_id=chat_user_id,
        username=me_info.get("username"),
        full_name=full_name,
        email=email,
        google_sub=google_sub,
    )
    chat_roles = me_info.get("roles", [])
    roles = sync_admin_role(str(row.id), chat_roles)
    audit_log(
        action="USER_LOGGED_IN",
        actor_id=row.id,
        actor_type="USER",
        entity_type="user",
        entity_id=str(row.id),
        after_state={"chat_user_id": chat_user_id, "roles": roles},
    )
    user = SessionUser(row, roles)
    token_str = create_session_token(str(row.id), chat_user_id, roles)
    return user, token_str


def new_state() -> str:
    return secrets.token_urlsafe(24)
