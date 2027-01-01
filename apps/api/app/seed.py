"""First-boot seeding: roles, default permission grants, core settings, admin user."""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import DEFAULT_PERMISSIONS, DEFAULT_ROLES
from app.core.security import hash_password
from app.core.settings_registry import CORE_SETTINGS
from app.models import AppSetting, Permission, Role, User, UserRole

logger = logging.getLogger("riqtit.seed")


async def seed_defaults(db: AsyncSession, admin_username: str, admin_email: str, admin_password: str) -> None:
    await _seed_roles(db)
    await _seed_permissions(db)
    await _seed_settings(db)
    await _seed_admin(db, admin_username, admin_email, admin_password)
    await db.commit()
    logger.info("seeded default roles, permissions, settings%s", " and admin user" if admin_password else "")


async def _seed_roles(db: AsyncSession) -> None:
    existing = {r.name for r in (await db.execute(select(Role))).scalars()}
    for role_def in DEFAULT_ROLES:
        if role_def["name"] not in existing:
            db.add(Role(**role_def))


async def _seed_permissions(db: AsyncSession) -> None:
    existing = {p.name for p in (await db.execute(select(Permission))).scalars()}
    for name, roles in DEFAULT_PERMISSIONS.items():
        if name not in existing:
            db.add(Permission(name=name, roles=roles))


async def _seed_settings(db: AsyncSession) -> None:
    existing = {s.name for s in (await db.execute(select(AppSetting))).scalars()}
    for name, (default, public, section) in CORE_SETTINGS.items():
        if name not in existing:
            db.add(AppSetting(name=name, value=default, public=public, section=section))


async def _seed_admin(db: AsyncSession, username: str, email: str, password: str) -> None:
    if not password:
        return
    row = (
        await db.execute(select(User).where(User.username == username))
    ).scalar_one_or_none()
    if row is not None:
        return
    admin_role = (
        await db.execute(select(Role).where(Role.name == "admin"))
    ).scalar_one_or_none()
    user_role = (
        await db.execute(select(Role).where(Role.name == "user"))
    ).scalar_one_or_none()
    admin = User(
        username=username,
        email=email,
        name=username.capitalize(),
        password_hash=hash_password(password),
        status="offline",
    )
    db.add(admin)
    await db.flush()
    if admin_role is not None:
        db.add(UserRole(user_id=admin.id, role_id=admin_role.id))
    if user_role is not None:
        db.add(UserRole(user_id=admin.id, role_id=user_role.id))
