"""Authentication business logic — login and logout."""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_raw_token, hash_token, token_expiry, verify_password
from app.models import AuthSession, User, utcnow
from app.serializers import user_dict
from app.services.users_service import find_user_by_identifier


async def login(db: AsyncSession, *, identifier: str | None, password: str) -> dict:
    """Verify credentials and create an AuthSession; returns the login payload."""
    if not identifier or not identifier.strip():
        raise HTTPException(400, "Missing user")
    user = await find_user_by_identifier(db, identifier)
    if user is None or not user.active or not verify_password(password, user.password_hash):
        raise HTTPException(401, "Invalid credentials")
    raw_token = create_raw_token()
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=token_expiry(),
        )
    )
    user.last_login_at = utcnow()
    await db.commit()
    return {
        "userId": str(user.id),
        "authToken": raw_token,
        "me": user_dict(
            user, include_emails=True, include_roles=True, include_prefs=True
        ),
    }


async def logout(db: AsyncSession, user: User, session: AuthSession) -> None:
    """Revoke the current session token."""
    session.revoked_at = utcnow()
    await db.commit()
