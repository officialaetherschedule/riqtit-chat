"""Posts immutable receipt cards to the chat bridge app (contract §4.2).

Best-effort by design: a chat outage must never roll back a ledger
transaction. Failures are recorded in the audit log.
"""
import hashlib
import hmac
import json
import time

import httpx

from .audit import audit_log
from .config import get_settings
from .settings_service import get_secret


def _sign(raw_body: bytes, timestamp: str, secret: str) -> str:
    return hmac.new(secret.encode(), f"{timestamp}.".encode() + raw_body, hashlib.sha256).hexdigest()


def post_receipt(
    *,
    type: str,
    group_id: str,
    room_id: str | None,
    fields: list[dict],
    actor_user_id: str | None = None,
    rule_hash: str | None = None,
    rules: dict | None = None,
) -> bool:
    secret = get_secret("bridge_webhook_secret", "")
    chat_url = get_settings().chat_internal_url.rstrip("/")
    if not secret or not room_id:
        audit_log(
            action="RECEIPT_SKIPPED", actor_type="SYSTEM", entity_type="receipt", entity_id=group_id,
            after_state={"reason": "bridge_webhook_secret unset" if not secret else "no room",
                         "type": type},
        )
        return False
    payload = {
        "type": type,
        "group_id": group_id,
        "room_id": room_id,
        "occurred_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "actor_user_id": actor_user_id,
        "title": "Riqtit Savings Receipt",
        "fields": fields,
        "rule_hash": rule_hash,
        "rules": rules,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode()
    ts = str(int(time.time()))
    headers = {
        "x-riqtit-signature": _sign(raw, ts, secret),
        "x-riqtit-timestamp": ts,
        "Content-Type": "application/json",
    }
    app_id = get_setting("bridge_app_id", "riqtit-bridge")
    url = f"{chat_url}/api/apps/public/{app_id}/receipts"
    try:
        with httpx.Client(timeout=10) as client:
            resp = client.post(url, content=raw, headers=headers)
        ok = resp.status_code == 200
        if not ok:
            audit_log(action="RECEIPT_REJECTED", actor_type="SYSTEM", entity_type="receipt",
                      entity_id=group_id,
                      after_state={"type": type, "status": resp.status_code, "body": resp.text[:200]})
        return ok
    except Exception as e:  # noqa: BLE001
        audit_log(action="RECEIPT_FAILED", actor_type="SYSTEM", entity_type="receipt",
                  entity_id=group_id, after_state={"type": type, "error": str(e)})
        return False


def verify_bridge_signature(raw_body: bytes, signature: str, timestamp: str, max_skew: int = 300) -> bool:
    """Verify an inbound signed request from the bridge app (contract §4)."""
    secret = get_secret("bridge_webhook_secret", "")
    if not secret or not signature or not timestamp:
        return False
    try:
        if abs(time.time() - int(timestamp)) > max_skew:
            return False
    except ValueError:
        return False
    expected = _sign(raw_body, timestamp, secret)
    return hmac.compare_digest(expected, signature)
