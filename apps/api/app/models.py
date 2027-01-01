"""Riqtit data model — PostgreSQL schema (SQLAlchemy 2.0).

The schema mirrors the platform's core domain:
- users / roles / permissions          identity and access control
- rooms (c=channel, p=private, d=DM)   conversation containers
- subscriptions                        per-user room membership + unread state
- messages                             chat messages incl. threads, system messages
- msg_read_receipts                    per-message read tracking
- files                                uploads and avatars (metadata; bytes on disk)
- auth_sessions                        login tokens (sha256 hashes stored)
- app_settings                         server settings registry
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def gen_uuid() -> uuid.UUID:
    return uuid.uuid4()


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    scope: Mapped[str] = mapped_column(String(20), default="Global")  # Global | Subscriptions
    protected: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_username_lower", func.lower(text("username"))),
        Index("ix_users_email_lower", func.lower(text("email"))),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    username: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str | None] = mapped_column(String(254))
    name: Mapped[str] = mapped_column(String(200), default="")
    password_hash: Mapped[str | None] = mapped_column(String(100))
    avatar_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("files.id", use_alter=True, name="fk_users_avatar_file"),
        nullable=True,
    )
    avatar_url: Mapped[str | None] = mapped_column(Text)  # external avatar URL
    status: Mapped[str] = mapped_column(String(20), default="offline")  # online/away/busy/offline
    status_connection: Mapped[str] = mapped_column(String(20), default="offline")
    status_message: Mapped[str] = mapped_column(String(120), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)  # user preferences
    roles: Mapped[list[Role]] = relationship(secondary="user_roles", lazy="selectin")
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class UserRole(Base):
    __tablename__ = "user_roles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="cascade"), primary_key=True
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("roles.id", ondelete="cascade"), primary_key=True
    )


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    roles: Mapped[list[str]] = mapped_column(JSONB, default=list)  # role names granted


class AppSetting(Base):
    __tablename__ = "app_settings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    value: Mapped[Any] = mapped_column(JSONB, nullable=True)
    public: Mapped[bool] = mapped_column(Boolean, default=False)
    section: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (
        # Channel/ private-group names are unique case-insensitively
        Index(
            "uq_rooms_name",
            func.lower(text("name")),
            unique=True,
            postgresql_where=text("t IN ('c','p')"),
        ),
        # One DM room per user pair
        Index("uq_rooms_dm_key", "dm_key", unique=True, postgresql_where=text("t = 'd'")),
        Index("ix_rooms_t_name_lower", "t", func.lower(text("name"))),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    t: Mapped[str] = mapped_column(String(1), nullable=False)  # 'c' | 'p' | 'd'
    name: Mapped[str | None] = mapped_column(String(200))
    fname: Mapped[str | None] = mapped_column(String(200))
    topic: Mapped[str] = mapped_column(Text, default="")
    announcement: Mapped[str] = mapped_column(Text, default="")
    description: Mapped[str] = mapped_column(Text, default="")
    ro: Mapped[bool] = mapped_column(Boolean, default=False)  # read-only
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    default: Mapped[bool] = mapped_column(Boolean, default=False)
    muted: Mapped[list[str]] = mapped_column(JSONB, default=list)  # muted usernames
    uids: Mapped[list[str] | None] = mapped_column(JSONB)  # DM participants
    dm_key: Mapped[str | None] = mapped_column(String(120))  # sorted user-id pair, DMs only
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )
    users_count: Mapped[int] = mapped_column(Integer, default=0)
    msgs: Mapped[int] = mapped_column(Integer, default=0)
    lm: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # last message at
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        UniqueConstraint("user_id", "room_id", name="uq_subscriptions_user_room"),
        Index("ix_subscriptions_user_open", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="cascade")
    )
    room_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("rooms.id", ondelete="cascade")
    )
    # denormalised room display fields (mirrors upstream subscription model)
    name: Mapped[str] = mapped_column(String(200), default="")
    fname: Mapped[str] = mapped_column(String(200), default="")
    t: Mapped[str] = mapped_column(String(1), nullable=False)
    open: Mapped[bool] = mapped_column(Boolean, default=True)
    hide: Mapped[bool] = mapped_column(Boolean, default=False)
    alert: Mapped[bool] = mapped_column(Boolean, default=True)
    unread: Mapped[int] = mapped_column(Integer, default=0)
    user_mentions: Mapped[int] = mapped_column(Integer, default=0)
    group_mentions: Mapped[int] = mapped_column(Integer, default=0)
    ls: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # last seen
    roles: Mapped[list[str]] = mapped_column(JSONB, default=list)  # owner/moderator/leader
    notifications: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    user: Mapped[User] = relationship(lazy="joined")
    room: Mapped[Room] = relationship(lazy="joined")


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_room_ts", "room_id", "ts"),
        Index("ix_messages_tmid", "tmid"),
        Index("ix_messages_pinned", "room_id", "pinned"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    room_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("rooms.id", ondelete="cascade")
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )
    msg: Mapped[str] = mapped_column(Text, default="")
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # editing
    edited_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # system message type ('uj','ul','ut','ru','rm','r','room-archived',...)
    t: Mapped[str | None] = mapped_column(String(60))
    # threads
    tmid: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))  # parent message id
    tcount: Mapped[int | None] = mapped_column(Integer)  # on thread root: reply count
    tlm: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # last thread msg
    # reactions: {"key": {"usernames": ["user", ...]}}
    reactions: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    pinned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    starred: Mapped[list[str] | None] = mapped_column(JSONB)  # user ids who starred
    mentions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    channels: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    file: Mapped[dict[str, Any] | None] = mapped_column(JSONB)  # file message metadata
    attachments: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    # deletion (soft, so receipts/events keep working)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    groupable: Mapped[bool] = mapped_column(Boolean, default=True)
    parse_urls: Mapped[bool] = mapped_column(Boolean, default=True)

    user: Mapped[User | None] = relationship(lazy="joined")


class ReadReceipt(Base):
    __tablename__ = "msg_read_receipts"
    __table_args__ = (
        UniqueConstraint("message_id", "user_id", name="uq_receipts_message_user"),
        Index("ix_receipts_room_user", "room_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    message_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("messages.id", ondelete="cascade")
    )
    room_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="cascade")
    )
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FileRecord(Base):
    __tablename__ = "files"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    name: Mapped[str] = mapped_column(Text, default="")
    size: Mapped[int] = mapped_column(Integer, default=0)
    type: Mapped[str] = mapped_column(String(120), default="")  # mime type
    kind: Mapped[str] = mapped_column(String(20), default="upload")  # upload | avatar
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    room_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("rooms.id"))
    storage: Mapped[str] = mapped_column(String(20), default="local")
    path: Mapped[str] = mapped_column(Text, default="")  # relative path inside upload dir
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (Index("ix_auth_sessions_user", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="cascade")
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)  # sha256 hex
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
