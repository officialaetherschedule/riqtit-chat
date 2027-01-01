"""Security primitives — password hashing and session tokens.

Mirrors the upstream semantics:
- passwords are hashed with bcrypt (salt rounds 10);
- login tokens are random opaque strings; only their sha256 hex digest is stored;
- tokens may be non-expiring (token_expire_days = 0), like the upstream default.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt

from app.config import settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=10)).decode("utf-8")


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_raw_token() -> str:
    return secrets.token_hex(22)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def token_expiry() -> datetime | None:
    if settings.token_expire_days <= 0:
        return None
    return datetime.now(timezone.utc) + timedelta(days=settings.token_expire_days)
