"""Avatar storage, serving, and a deterministic identicon generator.

Identicons are produced with a minimal PNG writer (zlib + struct only) — no
external imaging dependencies.
"""

from __future__ import annotations

import hashlib
import re
import struct
import uuid
import zlib
from pathlib import Path

from fastapi import HTTPException, Response, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import FileRecord, User

MAX_AVATAR_BYTES = 5 * 1024 * 1024
ALLOWED_AVATAR_MIME = {"image/png", "image/jpeg", "image/gif", "image/webp"}
CACHE_HEADERS = {"Cache-Control": "public, max-age=86400"}
_IDENTICON_SIZE = 64

PALETTE: list[tuple[int, int, int]] = [
    (0x1E, 0x88, 0xE5), (0x43, 0xA0, 0x47), (0xE5, 0x39, 0x35), (0xFB, 0x8C, 0x00),
    (0x8E, 0x24, 0xAA), (0x00, 0x89, 0x7B), (0x39, 0x49, 0xAB), (0xF4, 0x51, 0x1E),
    (0x6D, 0x4C, 0x41), (0xC0, 0xCA, 0x33), (0x00, 0xAC, 0xC1), (0xD8, 0x1B, 0x60),
    (0x7C, 0xB3, 0x42), (0x03, 0x9B, 0xE5), (0xFE, 0x7F, 0x9D), (0x52, 0x84, 0x6E),
]


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def _write_png(width: int, height: int, rows: list[bytes]) -> bytes:
    """Minimal RGB PNG encoder (bit depth 8, no interlace)."""
    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(raw))
        + _png_chunk(b"IEND", b"")
    )


def identicon_png(username: str) -> bytes:
    """Deterministic 5x5 mirrored identicon on a 64x64 canvas."""
    digest = hashlib.sha256(username.strip().lower().encode("utf-8")).digest()
    bg = PALETTE[digest[0] % len(PALETTE)]
    fg = (0xFF, 0xFF, 0xFF)
    # 3x3 bit pattern, mirrored horizontally+vertically into a 5x5 grid
    cells = [[False] * 3 for _ in range(3)]
    bit = 0
    for y in range(3):
        for x in range(3):
            cells[y][x] = bool((digest[1 + (bit >> 3)] >> (bit & 7)) & 1)
            bit += 1
    pad = 2
    cell = (_IDENTICON_SIZE - 2 * pad) // 5
    rows: list[bytes] = []
    for py in range(_IDENTICON_SIZE):
        gy = (py - pad) // cell
        row = bytearray()
        for px in range(_IDENTICON_SIZE):
            gx = (px - pad) // cell
            on = False
            if 0 <= gx < 5 and 0 <= gy < 5:
                sy = gy if gy < 3 else 4 - gy
                sx = gx if gx < 3 else 4 - gx
                on = cells[sy][sx]
            row.extend(fg if on else bg)
        rows.append(bytes(row))
    return _write_png(_IDENTICON_SIZE, _IDENTICON_SIZE, rows)


async def save_avatar(db: AsyncSession, user: User, upload_file: UploadFile) -> FileRecord:
    """Persist an uploaded avatar and point the user at it."""
    data = await upload_file.read(MAX_AVATAR_BYTES + 1)
    if not data:
        raise HTTPException(400, "Empty file")
    if len(data) > MAX_AVATAR_BYTES:
        raise HTTPException(400, "File exceeds the 5MB avatar size limit")
    mime = (upload_file.content_type or "").split(";")[0].strip().lower()
    if mime not in ALLOWED_AVATAR_MIME:
        raise HTTPException(400, "Unsupported avatar file type")
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", upload_file.filename or "avatar")
    rel_path = f"avatars/{uuid.uuid4().hex}_{safe_name}"
    abs_path = Path(settings.upload_dir) / rel_path
    abs_path.parent.mkdir(parents=True, exist_ok=True)
    abs_path.write_bytes(data)
    record = FileRecord(
        kind="avatar",
        user_id=user.id,
        name=safe_name,
        size=len(data),
        type=mime,
        path=rel_path,
    )
    db.add(record)
    await db.flush()
    user.avatar_file_id = record.id
    await db.commit()
    return record


async def serve_avatar(
    db: AsyncSession, user: User
) -> tuple[bytes | None, str | None, str | None]:
    """Resolve a user's avatar to (data, media_type) or (None, None, redirect_url)."""
    if user.avatar_file_id is not None:
        record = (
            await db.execute(
                select(FileRecord).where(FileRecord.id == user.avatar_file_id)
            )
        ).scalar_one_or_none()
        if record is not None:
            path = Path(settings.upload_dir) / record.path
            if path.is_file():
                return (
                    path.read_bytes(),
                    record.type or "application/octet-stream",
                    None,
                )
    if user.avatar_url:
        return None, None, user.avatar_url
    return identicon_png(user.username), "image/png", None


async def avatar_response(db: AsyncSession, user: User) -> Response:
    data, media_type, redirect_url = await serve_avatar(db, user)
    if data is None:
        return RedirectResponse(url=redirect_url or "/", status_code=302)
    return Response(content=data, media_type=media_type, headers=CACHE_HEADERS)


async def serve_avatar_username(db: AsyncSession, username: str) -> Response:
    """Root-level /avatar/{username} handler."""
    user = (
        await db.execute(
            select(User).where(func.lower(User.username) == username.strip().lower())
        )
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(404, "User not found")
    return await avatar_response(db, user)
