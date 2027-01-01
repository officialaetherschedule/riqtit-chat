"""Settings API tests — public settings, privileged list, updates, info."""

from __future__ import annotations


async def test_settings_public_unauthenticated(client):
    r = await client.get("/api/v1/settings.public")
    assert r.status_code == 200
    values = {s["_id"]: s["value"] for s in r.json()["settings"]}
    assert values["Site_Name"] == "Riqtit"
    assert values["Accounts_Registration_Enabled"] is True
    assert values["Accounts_RegistrationForm"] == "Public"


async def test_settings_list_requires_privilege(client, user_headers):
    r = await client.get("/api/v1/settings", headers=user_headers)
    assert r.status_code == 403


async def test_admin_lists_settings(client, admin_headers):
    r = await client.get("/api/v1/settings", headers=admin_headers)
    assert r.status_code == 200
    values = {s["_id"]: s["value"] for s in r.json()["settings"]}
    assert values["Site_Name"] == "Riqtit"
    assert values["Accounts_Registration_Enabled"] is True


async def test_admin_sets_and_reads_back_setting(client, admin_headers):
    r = await client.post(
        "/api/v1/settings/Site_Name",
        json={"value": "My Riqtit"},
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    r = await client.get("/api/v1/settings", headers=admin_headers)
    values = {s["_id"]: s["value"] for s in r.json()["settings"]}
    assert values["Site_Name"] == "My Riqtit"
    # the public endpoint reflects the change too
    r = await client.get("/api/v1/settings.public")
    values = {s["_id"]: s["value"] for s in r.json()["settings"]}
    assert values["Site_Name"] == "My Riqtit"
    # and /info picks it up as the site name
    r = await client.get("/api/v1/info")
    assert r.json()["info"]["siteName"] == "My Riqtit"


async def test_set_unknown_setting_rejected(client, admin_headers):
    r = await client.post(
        "/api/v1/settings/Not_A_Real_Setting",
        json={"value": 1},
        headers=admin_headers,
    )
    assert r.status_code == 400


async def test_set_setting_requires_admin(client, user_headers):
    r = await client.post(
        "/api/v1/settings/Site_Name", json={"value": "Hax"}, headers=user_headers
    )
    assert r.status_code == 403


async def test_info_endpoint(client):
    r = await client.get("/api/v1/info")
    assert r.status_code == 200
    info = r.json()["info"]
    assert info["version"] == "1.0.0"
    assert info["siteName"] == "Riqtit"
    assert "Riqtit" in info["description"]
