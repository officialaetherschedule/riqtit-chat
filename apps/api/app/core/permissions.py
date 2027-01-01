"""Role and permission engine.

Permissions are named grants (e.g. "create-c", "delete-message") attached to
role names. A user holds global roles (admin, user, ...) and may hold room
roles (owner, moderator, leader) via their subscription. Permission checks
take an optional room context: room roles grant the room-scoped subset.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Permission, Subscription, User

# ---- default role set ----
DEFAULT_ROLES: list[dict] = [
    {"name": "admin", "description": "Administrator", "scope": "Global", "protected": True},
    {"name": "user", "description": "Authenticated user", "scope": "Global", "protected": False},
    {"name": "bot", "description": "Bot account", "scope": "Global", "protected": False},
    {"name": "guest", "description": "Guest user", "scope": "Global", "protected": False},
    {
        "name": "moderator",
        "description": "Room moderator",
        "scope": "Subscriptions",
        "protected": True,
    },
    {"name": "owner", "description": "Room owner", "scope": "Subscriptions", "protected": True},
    {"name": "leader", "description": "Room leader", "scope": "Subscriptions", "protected": True},
]

# ---- default permission grants (role names per permission) ----
DEFAULT_PERMISSIONS: dict[str, list[str]] = {
    # viewing
    "view-c-room": ["admin", "user", "bot"],
    "view-p-room": ["admin"],
    "view-d-room": ["admin", "user", "bot"],
    "view-joined-room": ["admin", "user", "bot"],
    "view-history": ["admin", "user", "bot"],
    "view-all-mentions": ["admin", "user", "bot"],
    "view-full-other-user-info": ["admin"],
    "view-other-user-channels": ["admin"],
    "view-outside-room": ["admin", "user", "bot"],
    "view-privileged-setting": ["admin"],
    "view-join-code": ["admin"],
    "view-broadcast-member-list": ["admin", "user", "bot"],
    # creating rooms
    "create-c": ["admin", "user", "bot"],
    "create-p": ["admin", "user", "bot"],
    "create-d": ["admin", "user", "bot"],
    "create-user": ["admin"],
    "create-personal-access-tokens": ["admin", "user", "bot"],
    # posting
    "post-message": ["admin", "user", "bot"],
    "post-readonly": ["admin", "moderator", "owner"],
    "delete-message": ["admin", "moderator", "owner", "leader"],
    "delete-own-message": ["admin", "user", "bot"],
    "edit-message": ["admin", "moderator", "owner", "leader"],
    "edit-own-message": ["admin", "user", "bot"],
    "force-delete-message": ["admin", "moderator", "owner", "leader"],
    "pin-message": ["admin", "owner", "moderator", "leader"],
    "pin-message-with-force-delete": ["admin"],
    "star-message": ["admin", "user", "bot"],
    "set-react": ["admin", "user", "bot"],
    "set-react-when-archived": ["admin", "owner", "moderator"],
    "mention-all": ["admin", "owner", "moderator", "leader"],
    "mention-here": ["admin", "owner", "moderator", "leader"],
    "upload-file": ["admin", "user", "bot"],
    # members
    "add-user-to-joined-room": ["admin", "user", "bot"],
    "add-user-to-any-c-room": ["admin"],
    "add-user-to-any-p-room": ["admin"],
    "remove-user": ["admin", "moderator", "owner", "leader"],
    "set-moderator": ["admin", "owner"],
    "set-owner": ["admin", "owner"],
    "set-leader": ["admin", "owner"],
    "set-react-when-muted": ["admin"],
    "mute-user": ["admin", "moderator", "owner", "leader"],
    "unmute-user": ["admin", "moderator", "owner", "leader"],
    "join-without-join-code": ["admin"],
    # room management
    "edit-room": ["admin", "owner", "moderator", "leader"],
    "edit-privileged-setting": ["admin"],
    "rename-c": ["admin", "owner", "moderator", "leader"],
    "rename-p": ["admin", "owner", "moderator", "leader"],
    "archive-room": ["admin", "owner", "moderator"],
    "unarchive-room": ["admin", "owner", "moderator"],
    "delete-c": ["admin", "owner"],
    "delete-p": ["admin", "owner"],
    "delete-d": ["admin", "user", "bot"],
    "clean-channel-history": ["admin"],
    "close-others-d-room": ["admin"],
    "leave-c": ["admin", "user", "bot"],
    "leave-p": ["admin", "user", "bot"],
    # administration
    "access-permissions": ["admin"],
    "access-settings-permissions": ["admin"],
    "assign-admin-role": ["admin"],
    "manage-selected-settings": ["admin"],
    "manage-sounds": ["admin"],
    "manage-emoji": ["admin"],
    "manage-assets": ["admin"],
    "manage-user-status": ["admin", "user", "bot"],
    "edit-other-user-active-status": ["admin"],
    "edit-other-user-info": ["admin"],
    "edit-other-user-password": ["admin"],
    "reset-other-user-e2e-key": ["admin"],
    "manage-outgoing-integrations": ["admin"],
    "manage-incoming-integrations": ["admin"],
    # read receipts
    "view-read-receipts": ["admin", "user", "bot"],
}

# permissions granted to room-scoped roles only when the user holds that role
# in the specific room (they are included above where applicable — the engine
# below merges global + room roles before matching).


def user_role_names(user: User, subscription: Subscription | None = None) -> list[str]:
    names = [r.name for r in user.roles]
    if subscription is not None:
        names.extend(subscription.roles or [])
    return names


async def has_permission(
    db: AsyncSession,
    user: User,
    permission: str,
    subscription: Subscription | None = None,
) -> bool:
    """Check a named permission for a user, optionally in a room context."""
    result = await db.execute(select(Permission).where(Permission.name == permission))
    perm = result.scalar_one_or_none()
    if perm is None:
        return False
    held = user_role_names(user, subscription)
    return bool(set(held) & set(perm.roles or []))


async def has_any_permission(
    db: AsyncSession, user: User, permissions: list[str]
) -> bool:
    for permission in permissions:
        if await has_permission(db, user, permission):
            return True
    return False
