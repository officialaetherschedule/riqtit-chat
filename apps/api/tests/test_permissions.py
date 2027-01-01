"""Permissions API tests — permission grants, roles, admin updates."""

from __future__ import annotations


async def test_permissions_list_shape(client, user_headers):
    r = await client.get("/api/v1/permissions", headers=user_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["remove"] == []
    perms = {p["_id"]: p["roles"] for p in body["update"]}
    assert "admin" in perms["create-c"]
    assert "user" in perms["post-message"]


async def test_permissions_require_auth(client):
    r = await client.get("/api/v1/permissions")
    assert r.status_code == 401


async def test_roles_list(client, user_headers):
    r = await client.get("/api/v1/roles", headers=user_headers)
    assert r.status_code == 200
    roles = {role["_id"]: role for role in r.json()["roles"]}
    assert roles["admin"]["protected"] is True
    assert roles["moderator"]["scope"] == "Subscriptions"
    assert roles["user"]["protected"] is False


async def test_permissions_update_forbidden_for_non_admin(client, user_headers):
    r = await client.post(
        "/api/v1/permissions.update",
        json={"permissions": [{"_id": "create-c", "roles": ["admin"]}]},
        headers=user_headers,
    )
    assert r.status_code == 403


async def test_admin_updates_permission_roles(client, admin_headers):
    r = await client.post(
        "/api/v1/permissions.update",
        json={
            "permissions": [
                {"_id": "create-c", "roles": ["admin", "bot"]},
                {"_id": "brand-new-perm", "roles": ["user"]},
            ]
        },
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    r = await client.get("/api/v1/permissions", headers=admin_headers)
    perms = {p["_id"]: p["roles"] for p in r.json()["update"]}
    assert perms["create-c"] == ["admin", "bot"]
    assert perms["brand-new-perm"] == ["user"]


async def test_permission_change_takes_effect(
    client, user_headers, other_user_headers, admin_headers
):
    # grant view-full-other-user-info to the plain user role, then alice can see emails
    r = await client.post(
        "/api/v1/permissions.update",
        json={
            "permissions": [
                {"_id": "view-full-other-user-info", "roles": ["admin", "user"]}
            ]
        },
        headers=admin_headers,
    )
    assert r.status_code == 200
    r = await client.get(
        "/api/v1/users.info", params={"username": "bob"}, headers=user_headers
    )
    assert r.status_code == 200
    assert "emails" in r.json()["user"]
