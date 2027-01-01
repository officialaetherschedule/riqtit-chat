"""Uploads API tests — file upload, download, size/type/permission checks."""

from __future__ import annotations

import uuid
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select

from app.core.security import create_raw_token, hash_password, hash_token
from app.db import get_session_factory
from app.models import AppSetting, AuthSession, Role, Room, Subscription, User, UserRole

# ---- helpers ----


async def _seed_login_direct(username: str, password: str = "pass-1234") -> dict[str, str]:
    """Direct-DB user + session (fallback while users/auth routers are stubs)."""
    async with get_session_factory()() as db:
        user = (
            await db.execute(select(User).where(User.username == username))
        ).scalar_one_or_none()
        if user is None:
            user = User(
                username=username,
                email=f"{username}@example.com",
                name=username.capitalize(),
                password_hash=hash_password(password),
            )
            db.add(user)
            await db.flush()
            role = (await db.execute(select(Role).where(Role.name == "user"))).scalar_one()
            db.add(UserRole(user_id=user.id, role_id=role.id))
        raw = create_raw_token()
        db.add(AuthSession(user_id=user.id, token_hash=hash_token(raw)))
        await db.commit()
        return {"x-user-id": str(user.id), "x-auth-token": raw}


async def _login(client: AsyncClient, username: str, password: str = "pass-1234") -> dict[str, str]:
    """register_and_login with a direct-DB fallback when the auth routes are absent."""
    r = await client.post(
        "/api/v1/users.register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "pass": password,
            "name": username.capitalize(),
        },
    )
    if r.status_code == 404:  # route not wired yet (parallel development)
        return await _seed_login_direct(username, password)
    assert r.status_code == 200, r.text
    r = await client.post("/api/v1/login", json={"user": username, "password": password})
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    return {"x-user-id": data["userId"], "x-auth-token": data["authToken"]}


def _multipart_headers(headers: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in headers.items() if k.lower() != "content-type"}


async def make_room(name: str, members: tuple[str, ...], owner: str | None = None) -> str:
    async with get_session_factory()() as db:
        room = Room(t="c", name=name, fname=name)
        db.add(room)
        await db.flush()
        for username in members:
            user = (
                await db.execute(select(User).where(User.username == username))
            ).scalar_one()
            db.add(
                Subscription(
                    user_id=user.id,
                    room_id=room.id,
                    name=room.name,
                    fname=room.fname,
                    t="c",
                    roles=["owner"] if username == owner else [],
                )
            )
        await db.commit()
        return str(room.id)


async def _set_setting(name: str, value: Any) -> None:
    """Update a seeded AppSetting row (rows are created by per-test seeding)."""
    async with get_session_factory()() as db:
        row = (
            await db.execute(select(AppSetting).where(AppSetting.name == name))
        ).scalar_one()
        row.value = value
        await db.commit()


# ---- tests ----


async def test_upload_and_download(client):
    alice = await _login(client, "alice")
    rid = await make_room("general", ("alice",), owner="alice")

    r = await client.post(
        f"/api/v1/rooms.upload/{rid}",
        files={"file": ("hello.txt", b"hello world", "text/plain")},
        data={"description": "my file"},
        headers=_multipart_headers(alice),
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["success"] is True
    msg = body["message"]
    assert msg["msg"] == "my file"

    file = msg["file"]
    assert file["_id"]
    assert file["name"] == "hello.txt"
    assert file["size"] == 11
    assert file["type"] == "text/plain"
    assert file["url"] == f"/file-upload/{file['_id']}"

    att = msg["attachments"][0]
    assert att["title"] == "hello.txt"
    assert att["title_link"] == f"/file-upload/{file['_id']}"
    assert att["title_link_download"] is True
    assert att["description"] == "my file"
    assert "image_url" not in att  # not an image upload

    # inline download (default) — images/files preview in the browser
    r = await client.get(f"/api/v1/file-upload/{file['_id']}")
    assert r.status_code == 200
    assert r.content == b"hello world"
    assert r.headers["content-type"].startswith("text/plain")
    assert "inline" in r.headers.get("content-disposition", "")

    # forced download
    r = await client.get(f"/api/v1/file-upload/{file['_id']}", params={"download": "1"})
    assert r.status_code == 200
    assert r.content == b"hello world"
    assert "attachment" in r.headers.get("content-disposition", "")
    assert "hello.txt" in r.headers.get("content-disposition", "")


async def test_upload_image_attachment(client):
    alice = await _login(client, "alice")
    rid = await make_room("general", ("alice",), owner="alice")
    r = await client.post(
        f"/api/v1/rooms.upload/{rid}",
        files={"file": ("pic.png", b"\x89PNG fake image bytes", "image/png")},
        headers=_multipart_headers(alice),
    )
    assert r.status_code == 200, r.text
    att = r.json()["message"]["attachments"][0]
    assert att["image_url"].startswith("/file-upload/")

    r = await client.get(f"/api/v1/file-upload/{r.json()['message']['file']['_id']}")
    assert r.headers["content-type"].startswith("image/png")


async def test_upload_oversize_400(client):
    await _login(client, "alice")
    rid = await make_room("general", ("alice",), owner="alice")
    await _set_setting("FileUploads_MaxFileSize", 10)
    r = await client.post(
        f"/api/v1/rooms.upload/{rid}",
        files={"file": ("big.txt", b"x" * 11, "text/plain")},
        headers=_multipart_headers(alice),
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "file-too-large"


async def test_upload_disabled_403(client):
    await _login(client, "alice")
    rid = await make_room("general", ("alice",), owner="alice")
    await _set_setting("FileUploads_Enabled", False)
    r = await client.post(
        f"/api/v1/rooms.upload/{rid}",
        files={"file": ("hello.txt", b"hello world", "text/plain")},
        headers=_multipart_headers(alice),
    )
    assert r.status_code == 403


async def test_upload_non_member_403(client):
    await _login(client, "alice")
    bob = await _login(client, "bob")
    rid = await make_room("general", ("alice",), owner="alice")
    r = await client.post(
        f"/api/v1/rooms.upload/{rid}",
        files={"file": ("hello.txt", b"hello world", "text/plain")},
        headers=_multipart_headers(bob),
    )
    assert r.status_code == 403


async def test_download_unknown_file_404(client):
    r = await client.get(f"/api/v1/file-upload/{uuid.uuid4()}")
    assert r.status_code == 404
    r = await client.get("/api/v1/file-upload/not-a-uuid")
    assert r.status_code == 404
