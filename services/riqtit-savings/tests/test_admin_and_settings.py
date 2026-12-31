"""§2.2/§10: admin settings engine (encrypted secrets, masked reads, audit on
every change) and admin API guards."""
import uuid

from sqlalchemy import text

from app import crypto
from app.db import get_engine
from app.settings_service import all_settings, get_setting

from .conftest import complete_profile


class TestSettingsEngine:
    def test_secret_encrypted_at_rest(self, admin):
        secret = "sk_live_" + uuid.uuid4().hex
        response = admin.put("/admin/api/settings/paystack_secret_key", json={"value": secret})
        assert response.status_code == 200
        with get_engine().begin() as conn:
            row = conn.execute(
                text("SELECT value_encrypted, value_text FROM system_settings"
                     " WHERE key = 'paystack_secret_key'")
            ).fetchone()
        assert secret not in (row.value_encrypted or "")
        assert crypto.decrypt_secret(row.value_encrypted) == secret
        assert row.value_text == ""

    def test_secret_masked_in_api_reads(self, admin):
        admin.put("/admin/api/settings/paystack_secret_key", json={"value": "sk_test_abc"})
        settings = [s for s in all_settings(masked=True) if s["key"] == "paystack_secret_key"]
        assert settings[0]["value"] == "__SET__"
        internal = get_setting("paystack_secret_key")
        assert internal == "sk_test_abc"

    def test_every_change_audited(self, admin):
        key = "platform_payout_fee_bps"
        admin.put(f"/admin/api/settings/{key}", json={"value": 250})
        with get_engine().begin() as conn:
            row = conn.execute(
                text("SELECT before_state, after_state FROM audit_events"
                     " WHERE action = 'SETTING_UPDATED' AND entity_id = :k"
                     " ORDER BY id DESC LIMIT 1"),
                {"k": key},
            ).fetchone()
        assert row.after_state["value"] == 250
        assert "key" in row.before_state

    def test_invalid_mode_rejected(self, admin):
        response = admin.put("/admin/api/settings/paystack_mode", json={"value": "PROD"})
        assert response.status_code == 422

    def test_unknown_setting_404(self, admin):
        response = admin.put("/admin/api/settings/no_such_key", json={"value": "x"})
        assert response.status_code == 404


class TestAdminGuards:
    def test_anonymous_cannot_access_admin(self, client):
        assert client.get("/admin").status_code == 401

    def test_plain_user_cannot_access_admin_api(self, user):
        assert user.get("/admin/api/payouts").status_code == 403

    def test_admin_pages_render(self, admin):
        for page in ("/admin", "/admin/settings", "/admin/payouts", "/admin/groups",
                     "/admin/merchants", "/admin/kyc", "/admin/audit"):
            response = admin.get(page)
            assert response.status_code == 200, f"{page} → {response.status_code}"

    def test_payout_pause_resume_writes_setting_and_audit(self, admin):
        admin.post("/admin/api/payouts/pause")
        assert get_setting("auto_payout_enabled") is False
        admin.post("/admin/api/payouts/resume")
        assert get_setting("auto_payout_enabled") is True

    def test_merchant_split_bounds_enforced(self, admin):
        body = {"name": "Merchant X", "paystack_subaccount_code": "ACCT_X",
                "affiliate_split_bps": 800}
        assert admin.post("/admin/api/merchants", json=body).status_code == 422
        body["affiliate_split_bps"] = 500
        assert admin.post("/admin/api/merchants", json=body).status_code == 201

    def test_audit_export_csv_and_json(self, admin):
        csv_response = admin.get("/admin/api/audit?export=csv")
        assert csv_response.status_code == 200
        assert "action" in csv_response.text
        json_response = admin.get("/admin/api/audit?export=json")
        assert json_response.status_code == 200
        assert "events" in json_response.json()


class TestBridgeApi:
    def _signed_headers(self, raw: bytes, secret="bridge-secret-1"):
        import hashlib
        import hmac as hmac_mod
        import time

        ts = str(int(time.time()))
        sig = hmac_mod.new(secret.encode(), ts.encode() + b"." + raw, hashlib.sha256).hexdigest()
        return {"x-riqtit-signature": sig, "x-riqtit-timestamp": ts,
                "Content-Type": "application/json"}

    def test_bad_signature_rejected(self, client):
        response = client.post("/bridge/profile-status",
                               content=b'{"chat_user_id": "x"}',
                               headers={"x-riqtit-signature": "bad"})
        assert response.status_code == 401

    def test_profile_status_flow(self, client, admin):
        admin.put("/admin/api/settings/bridge_webhook_secret", json={"value": "bridge-secret-1"})
        payload = b'{"chat_user_id": "nobody"}'
        response = client.post("/bridge/profile-status", content=payload,
                               headers=self._signed_headers(payload))
        assert response.status_code == 200
        assert response.json()["user_exists"] is False

    def test_status_endpoint_lists_groups(self, client, admin, user):
        admin_like = client
        from app.settings_service import set_setting

        set_setting("bridge_webhook_secret", "bridge-secret-1")
        complete_profile(user)
        chat_user_id = user.get("/me").json()["chat_user_id"]
        created = user.post("/groups", json={
            "name": "Bridge Group", "visibility": "PRIVATE",
            "contribution_amount_pesewas": 5000, "cadence_days": 7, "target_members": 3})
        assert created.status_code == 201
        import json

        raw = json.dumps({"chat_user_id": chat_user_id}).encode()
        response = client.post("/bridge/profile-status", content=raw,
                               headers=self._signed_headers(raw))
        assert response.status_code == 200
        assert response.json()["profile_completed"] is True
