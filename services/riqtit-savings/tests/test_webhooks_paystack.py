"""§7/§10: webhook signature verification (HMAC-SHA512), idempotency per
Paystack event id, and the charge.success → ledger flow."""
import hashlib
import hmac
import json
import uuid

from app import ledger
from app.db import get_engine
from app.settings_service import set_setting

from .conftest import complete_profile

WEBHOOK_SECRET = "whsec_test_" + uuid.uuid4().hex


def _signed_event(client, user_id, amount=50000, purpose="GOAL_DEPOSIT",
                  goal_id=None, group_id=None, cycle=None, event_id=None):
    event = {
        "id": event_id or str(uuid.uuid4()),
        "event": "charge.success",
        "data": {
            "reference": "ref-" + uuid.uuid4().hex[:10],
            "amount": amount,
            "authorization": {"authorization_code": "AUTH_" + uuid.uuid4().hex[:10]},
            "metadata": {"purpose": purpose, "user_id": user_id,
                         **({"goal_id": goal_id} if goal_id else {}),
                         **({"group_id": group_id} if group_id else {}),
                         **({"cycle": cycle} if cycle else {})},
        },
    }
    raw = json.dumps(event).encode()
    signature = hmac.new(WEBHOOK_SECRET.encode(), raw, hashlib.sha512).hexdigest()
    return raw, signature


class TestWebhooks:
    def test_bad_signature_rejected_401(self, user):
        set_setting("paystack_webhook_secret", WEBHOOK_SECRET)
        raw, _ = _signed_event(user, user.user_id)
        response = user.post("/webhooks/paystack", content=raw,
                             headers={"x-paystack-signature": "deadbeef"})
        assert response.status_code == 401
        assert response.json()["error"] == "ERR_INVALID_SIGNATURE"

    def test_charge_success_credits_ledger(self, user):
        set_setting("paystack_webhook_secret", WEBHOOK_SECRET)
        complete_profile(user)
        goal = user.post("/savings/goals", json={
            "name": "Rent", "target_pesewas": 500_000}).json()["goal_id"]
        raw, signature = _signed_event(user, user.user_id, amount=50000, goal_id=goal)
        response = user.post("/webhooks/paystack", content=raw,
                             headers={"x-paystack-signature": signature})
        assert response.status_code == 200
        assert response.json()["ok"] is True
        assert ledger.balance(ledger.user_savings(user.user_id)) == 50000
        assert ledger.balance(ledger.escrow()) >= 50000

    def test_replayed_event_is_duplicate_no_double_credit(self, user):
        set_setting("paystack_webhook_secret", WEBHOOK_SECRET)
        complete_profile(user)
        goal = user.post("/savings/goals", json={
            "name": "Rent 2", "target_pesewas": 500_000}).json()["goal_id"]
        event_id = str(uuid.uuid4())
        raw, signature = _signed_event(user, user.user_id, amount=50000, goal_id=goal,
                                       event_id=event_id)
        first = user.post("/webhooks/paystack", content=raw,
                          headers={"x-paystack-signature": signature})
        second = user.post("/webhooks/paystack", content=raw,
                           headers={"x-paystack-signature": signature})
        assert first.json()["ok"] is True
        assert second.json()["duplicate"] is True
        assert ledger.balance(ledger.user_savings(user.user_id)) == 50000

    def test_goal_completes_when_target_reached(self, user):
        set_setting("paystack_webhook_secret", WEBHOOK_SECRET)
        complete_profile(user)
        goal = user.post("/savings/goals", json={
            "name": "Target", "target_pesewas": 10000}).json()["goal_id"]
        raw, signature = _signed_event(user, user.user_id, amount=10000, goal_id=goal)
        user.post("/webhooks/paystack", content=raw,
                  headers={"x-paystack-signature": signature})
        from sqlalchemy import text

        with get_engine().begin() as conn:
            state = conn.execute(
                text("SELECT state FROM savings_goals WHERE id = :g"), {"g": goal}
            ).fetchone().state
        assert state == "COMPLETED"
