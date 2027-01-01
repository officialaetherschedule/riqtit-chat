"""Upload domain service — validation, local storage, file messages."""

from __future__ import annotations

import os
import re
import uuid
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.core.permissions import has_permission
from app.core.settings_registry import get_setting
from app.models import FileRecord, Message, Room, User
from app.services.messages_service import require_member, send_message

UNSAFE_CHARS = re.compile(r"[^a-zA-Z0-9._-]")


def _safe_filename(name: str) -> str:
    base = os.path.basename(name or "file")
    cleaned = UNSAFE_CHARS.sub("_", base)
    return cleaned or "file"


async def save_upload(
    db: AsyncSession,
    user: User,
    room: Room,
    upload: UploadFile,
    description: str | None = None,
) -> Message:
    """Validate and persist an uploaded file, then send the file message."""
    if not await get_setting(db, "FileUploads_Enabled"):
        raise HTTPException(status_code=403, detail="file-uploads-disabled")
    sub = await require_member(db, user, room.id)
    if not await has_permission(db, user, "upload-file", sub):
        raise HTTPException(status_code=403, detail="not-allowed")

    content = await upload.read()
    await upload.close()

    max_size = await get_setting(db, "FileUploads_MaxFileSize")
    if max_size is not None and len(content) > int(max_size):
        raise HTTPException(status_code=400, detail="file-too-large")

    mime = upload.content_type or "application/octet-stream"
    whitelist = await get_setting(db, "FileUploads_MediaTypeWhiteList")
    if isinstance(whitelist, str) and whitelist.strip():
        allowed = {m.strip().lower() for m in whitelist.split(",") if m.strip()}
        if mime.lower() not in allowed:
            raise HTTPException(status_code=400, detail="invalid-file-type")

    original_name = os.path.basename(upload.filename or "file")
    safe_name = _safe_filename(original_name)
    rel_dir = f"files/{uuid.uuid4()}"
    abs_dir = Path(settings.upload_dir) / rel_dir
    file_path = abs_dir / safe_name

    def _write() -> None:
        abs_dir.mkdir(parents=True, exist_ok=True)
        file_path.write_bytes(content)

    await run_in_threadpool(_write)

    record = FileRecord(
        kind="upload",
        room_id=room.id,
        user_id=user.id,
        name=original_name,
        size=len(content),
        type=mime,
        path=f"{rel_dir}/{safe_name}",
    )
    db.add(record)
    await db.flush()

    file_meta: dict[str, Any] = {
        "_id": str(record.id),
        "name": record.name,
        "type": record.type,
        "size": record.size,
        "url": f"/file-upload/{record.id}",
    }
    attachment: dict[str, Any] = {
        "title": record.name,
        "title_link": f"/file-upload/{record.id}",
        "title_link_download": True,
        "description": description or "",
    }
    if mime.startswith("image/"):
        attachment["image_url"] = f"/file-upload/{record.id}"

    return await send_message(
        db, user, room, text=description or "", file_meta=file_meta, attachments=[attachment]
    )
