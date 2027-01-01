"""User lifecycle business logic: registration, profiles, presence."""

from __future__ import annotations

import re
import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.core.settings_registry import get_setting
from app.models import Role, Subscription, User, UserRole
from app.realtime.protocol import publish_logged_event, publish_user_event
from app.serializers import subscription_dict

USERNAME_RE = re.compile(r"^[a-zA-Z0-9._-]+$")
VALID_STATUSES = {"online", "away", "busy", "offline"}
MAX_STATUS_MESSAGE = 120

_PREFERENCE_SETTINGS = {
    "desktopNotifications": "Accounts_Default_User_Preferences_desktopNotifications",
    "mobileNotifications": "Accounts_Default_User_Preferences_mobileNotifications",
    "emailNotifications": "Accounts_Default_User_Preferences_emailNotifications",
}


async def default_preferences(db: AsyncSession) -> dict[str, Any]:
    return {key: await get_setting(db, name) for key, name in _PREFERENCE_SETTINGS.items()}


async def find_user_by_identifier(db: AsyncSession, identifier: str) -> User | None:
    """Look up a user by username or email, case-insensitively."""
    needle = identifier.strip().lower()
    if not needle:
        return None
    row = (
        await db.execute(select(User).where(func.lower(User.username) == needle))
    ).scalar_one_or_none()
    if row is None:
        row = (
            await db.execute(select(User).where(func.lower(User.email) == needle))
        ).scalar_one_or_none()
    return row


async def find_user(
    db: AsyncSession,
    user_id: str | None = None,
    username: str | None = None,
) -> User | None:
    if user_id:
        try:
            uid = uuid.UUID(user_id)
        except ValueError:
            raise HTTPException(400, "Invalid userId") from None
        return (
            await db.execute(select(User).where(User.id == uid))
        ).scalar_one_or_none()
    if username:
        return (
            await db.execute(
                select(User).where(func.lower(User.username) == username.strip().lower())
            )
        ).scalar_one_or_none()
    return None


async def validate_username(
    db: AsyncSession, username: str, exclude_user_id: uuid.UUID | None = None
) -> str:
    username = (username or "").strip()
    if not username or len(username) > 50 or not USERNAME_RE.match(username):
        raise HTTPException(400, "Invalid username")
    stmt = select(User).where(func.lower(User.username) == username.lower())
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    if (await db.execute(stmt)).scalar_one_or_none() is not None:
        raise HTTPException(400, "Username is already taken")
    return username


async def validate_email(
    db: AsyncSession, email: str, exclude_user_id: uuid.UUID | None = None
) -> str:
    email = (email or "").strip()
    if len(email) <= 3 or "@" not in email:
        raise HTTPException(400, "Invalid email")
    stmt = select(User).where(func.lower(User.email) == email.lower())
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    if (await db.execute(stmt)).scalar_one_or_none() is not None:
        raise HTTPException(400, "Email is already in use")
    return email


async def validate_password(db: AsyncSession, password: str) -> None:
    if not password:
        raise HTTPException(400, "Password is required")
    if await get_setting(db, "Accounts_Password_Policy_Enabled"):
        raw = await get_setting(db, "Accounts_Password_Policy_MinLength")
        try:
            min_length = int(raw)
        except (TypeError, ValueError):
            min_length = 6
    else:
        min_length = 6
    if len(password) < min_length:
        raise HTTPException(400, f"Password must be at least {min_length} characters")


async def _role_by_name(db: AsyncSession, name: str) -> Role:
    role = (
        await db.execute(select(Role).where(Role.name == name))
    ).scalar_one_or_none()
    if role is None:
        raise HTTPException(400, f"Unknown role '{name}'")
    return role


async def assign_roles(db: AsyncSession, user: User, role_names: list[str]) -> None:
    await db.execute(delete(UserRole).where(UserRole.user_id == user.id))
    for name in role_names:
        role = await _role_by_name(db, name)
        db.add(UserRole(user_id=user.id, role_id=role.id))


async def create_user(
    db: AsyncSession,
    *,
    username: str,
    email: str,
    password: str,
    name: str = "",
    role_names: list[str] | None = None,
) -> User:
    username = await validate_username(db, username)
    email = await validate_email(db, email)
    await validate_password(db, password)
    if role_names is None:
        role_names = ["user"]
    roles = [await _role_by_name(db, name) for name in role_names]
    user = User(
        username=username,
        email=email,
        name=name or "",
        password_hash=hash_password(password),
        # stored flat: the frozen user_dict(include_prefs=True) wraps this dict
        # under "preferences" when serializing, yielding settings.preferences.*
        settings=await default_preferences(db),
    )
    db.add(user)
    await db.flush()
    for role in roles:
        db.add(UserRole(user_id=user.id, role_id=role.id))
    await db.commit()
    await db.refresh(user, attribute_names=["roles"])
    return user


async def register_user(
    db: AsyncSession, *, username: str, email: str, password: str, name: str = ""
) -> User:
    if not await get_setting(db, "Accounts_Registration_Enabled"):
        raise HTTPException(403, "Registration is disabled")
    if await get_setting(db, "Accounts_RegistrationForm") != "Public":
        raise HTTPException(403, "Registration form is not Public")
    return await create_user(
        db, username=username, email=email, password=password, name=name
    )


async def admin_update_user(
    db: AsyncSession,
    user: User,
    *,
    username: str | None = None,
    email: str | None = None,
    name: str | None = None,
    active: bool | None = None,
    password: str | None = None,
    role_names: list[str] | None = None,
) -> User:
    if username is not None:
        user.username = await validate_username(db, username, exclude_user_id=user.id)
    if email is not None:
        user.email = await validate_email(db, email, exclude_user_id=user.id)
    if name is not None:
        user.name = name
    if active is not None:
        user.active = active
    if password is not None:
        await validate_password(db, password)
        user.password_hash = hash_password(password)
    if role_names is not None:
        await assign_roles(db, user, role_names)
    await db.commit()
    await db.refresh(user, attribute_names=["roles"])
    return user


async def update_own_basic_info(
    db: AsyncSession,
    user: User,
    *,
    name: str | None = None,
    username: str | None = None,
    email: str | None = None,
) -> User:
    if name is not None:
        if not await get_setting(db, "Accounts_AllowRealNameChange"):
            raise HTTPException(400, "not-allowed")
        user.name = name
    if username is not None:
        if not await get_setting(db, "Accounts_AllowUsernameChange"):
            raise HTTPException(400, "not-allowed")
        new_username = await validate_username(db, username, exclude_user_id=user.id)
        if new_username != user.username:
            old_username = user.username
            user.username = new_username
            await _rename_dm_subscriptions(db, user, old_username, new_username)
    if email is not None:
        if not await get_setting(db, "Accounts_AllowEmailChange"):
            raise HTTPException(400, "not-allowed")
        user.email = await validate_email(db, email, exclude_user_id=user.id)
    await db.commit()
    return user


async def _rename_dm_subscriptions(
    db: AsyncSession, user: User, old_username: str, new_username: str
) -> None:
    """Keep the denormalized peer-username on the other side of the user's DMs."""
    dm_room_ids = select(Subscription.room_id).where(
        Subscription.user_id == user.id, Subscription.t == "d"
    )
    stmt = select(Subscription).where(
        Subscription.room_id.in_(dm_room_ids),
        Subscription.user_id != user.id,
        Subscription.name == old_username,
    )
    subs = (await db.execute(stmt)).scalars().all()
    for sub in subs:
        sub.name = new_username
        publish_user_event(
            sub.user_id, "subscriptions-changed", "updated", subscription_dict(sub)
        )


async def deactivate_user(db: AsyncSession, user: User) -> None:
    user.active = False
    await db.commit()


async def list_users(
    db: AsyncSession, limit: int, offset: int
) -> tuple[list[User], int]:
    total = (await db.execute(select(func.count()).select_from(User))).scalar_one()
    users = (
        await db.execute(select(User).order_by(User.created_at).limit(limit).offset(offset))
    ).scalars().all()
    return list(users), int(total)


async def set_status(
    db: AsyncSession, user: User, *, status: str | None, message: str | None
) -> None:
    if status is None and message is None:
        raise HTTPException(400, "Nothing to update")
    if status is not None:
        if status not in VALID_STATUSES:
            raise HTTPException(400, "Invalid status")
        user.status = status
        user.status_connection = status
    if message is not None:
        if len(message) > MAX_STATUS_MESSAGE:
            raise HTTPException(400, "Status message too long")
        user.status_message = message
    await db.commit()
    publish_logged_event(
        "presence",
        [{"username": user.username, "status": user.status, "uid": str(user.id)}],
    )
