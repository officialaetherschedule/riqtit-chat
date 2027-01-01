"""Server settings registry.

A small set of core settings with upstream-compatible names and defaults.
Settings marked public are exposed to unauthenticated clients
(GET /api/v1/settings.public) — the frontend needs them before login.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AppSetting

# name -> (default, public, section)
CORE_SETTINGS: dict[str, tuple[Any, bool, str]] = {
    "Site_Name": ("Riqtit", True, "General"),
    "Site_Url": ("", True, "General"),
    "Language": ("en", True, "General"),
    "Accounts_RegistrationForm": ("Public", True, "Accounts"),
    "Accounts_Registration_Enabled": (True, True, "Accounts"),
    "Accounts_NamePlaceholder": ("Name", True, "Accounts"),
    "Accounts_EmailOrUsernamePlaceholder": ("Email or username", True, "Accounts"),
    "Accounts_PasswordPlaceholder": ("Password", True, "Accounts"),
    "Accounts_Password_Policy_Enabled": (False, True, "Accounts"),
    "Accounts_Password_Policy_MinLength": (6, True, "Accounts"),
    "Accounts_AllowRealNameChange": (True, True, "Accounts"),
    "Accounts_AllowUsernameChange": (True, True, "Accounts"),
    "Accounts_AllowEmailChange": (True, True, "Accounts"),
    "Accounts_AllowUserAvatarChange": (True, True, "Accounts"),
    "Accounts_Default_User_Preferences_desktopNotifications": ("all", True, "Accounts"),
    "Accounts_Default_User_Preferences_mobileNotifications": ("all", True, "Accounts"),
    "Accounts_Default_User_Preferences_emailNotifications": ("mentions", True, "Accounts"),
    "UI_DisplayRoles": (True, True, "UI"),
    "UI_Use_Count_As_Unread": (True, True, "UI"),
    "UI_Show_top_navbar_search": (True, True, "UI"),
    "Accounts_Directory_DefaultView": ("users", True, "Accounts"),
    "FileUploads_Enabled": (True, True, "FileUploads"),
    "FileUploads_MaxFileSize": (104857600, True, "FileUploads"),
    "FileUploads_MediaTypeWhiteList": ("", True, "FileUploads"),
    "Message_AllowEditing": (True, True, "Message"),
    "Message_AllowEditing_BlockEditInMinutes": (0, True, "Message"),
    "Message_AllowDeleting": (True, True, "Message"),
    "Message_AllowDeleting_BlockDeleteInMinutes": (0, True, "Message"),
    "Message_AllowPinning": (True, True, "Message"),
    "Message_AllowStarring": (True, True, "Message"),
    "Message_ShowDeletedStatus": (True, True, "Message"),
    "Message_AllowReaction": (True, True, "Message"),
    "Thread_message": ("Thread", True, "Message"),
    "Unread_Count": ("user_and_group_mentions_only", True, "Message"),
    "Hide_System_Messages": ([], True, "Message"),
}


async def get_setting(db: AsyncSession, name: str) -> Any:
    row = (
        await db.execute(select(AppSetting).where(AppSetting.name == name))
    ).scalar_one_or_none()
    if row is not None and row.value is not None:
        return row.value
    default = CORE_SETTINGS.get(name)
    return default[0] if default else None


async def set_setting(db: AsyncSession, name: str, value: Any) -> None:
    row = (
        await db.execute(select(AppSetting).where(AppSetting.name == name))
    ).scalar_one_or_none()
    if row is None:
        meta = CORE_SETTINGS.get(name)
        row = AppSetting(
            name=name,
            value=value,
            public=bool(meta and meta[1]),
            section=meta[2] if meta else "",
        )
        db.add(row)
    else:
        row.value = value
    await db.flush()


async def public_settings(db: AsyncSession) -> dict[str, Any]:
    result = await db.execute(select(AppSetting).where(AppSetting.public.is_(True)))
    rows = result.scalars().all()
    out: dict[str, Any] = {}
    for name, meta in CORE_SETTINGS.items():
        if meta[1]:
            out[name] = meta[0]
    for row in rows:
        if row.name in out:
            out[row.name] = row.value
    return out


async def all_settings(db: AsyncSession) -> list[dict[str, Any]]:
    result = await db.execute(select(AppSetting))
    rows = result.scalars().all()
    known = {r["name"]: r for r in (await _all_rows_with_defaults(db))}
    for row in rows:
        known[row.name] = {
            "name": row.name,
            "value": row.value,
            "public": row.public,
            "section": row.section,
        }
    return list(known.values())


async def _all_rows_with_defaults(db: AsyncSession) -> list[dict[str, Any]]:
    return [
        {"name": name, "value": meta[0], "public": meta[1], "section": meta[2]}
        for name, meta in CORE_SETTINGS.items()
    ]
