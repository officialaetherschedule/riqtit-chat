"""Uploads REST endpoints — room file upload and public file download."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.deps import CurrentUser, get_current_user
from app.config import settings
from app.db import get_db
from app.models import FileRecord
from app.serializers import envelope, message_dict
from app.services import messages_service, uploads_service

router = APIRouter(tags=["uploads"])


@router.post("/rooms.upload/{rid}")
async def rooms_upload(
    rid: str,
    file: UploadFile = File(...),
    description: str | None = Form(default=None),
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    room = await messages_service.get_room_or_404(db, rid)
    message = await uploads_service.save_upload(db, current.user, room, file, description)
    return envelope(message=message_dict(message))


def _disposition_filename(name: str) -> str:
    cleaned = (
        "".join(ch for ch in name if ch.isascii() and ch not in '"\\\r\n').strip() or "file"
    )
    return cleaned


@router.get("/file-upload/{file_id}")
async def file_download(
    file_id: str,
    download: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Public download of an uploaded file (unguessable UUID, like upstream)."""
    try:
        fid = uuid.UUID(file_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="not-found") from None

    record = (
        await db.execute(select(FileRecord).where(FileRecord.id == fid))
    ).scalar_one_or_none()
    if record is None:
        raise HTTPException(status_code=404, detail="not-found")

    path = Path(settings.upload_dir) / record.path
    if not path.is_file():
        raise HTTPException(status_code=404, detail="not-found")

    content = await run_in_threadpool(path.read_bytes)
    disposition = "attachment" if download else "inline"
    filename = _disposition_filename(record.name)
    media_type = record.type or "application/octet-stream"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'{disposition}; filename="{filename}"'},
    )
