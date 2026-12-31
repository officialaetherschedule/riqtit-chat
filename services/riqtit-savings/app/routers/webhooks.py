"""Paystack webhook: HMAC-SHA512 verified, idempotent per event id (spec §7)."""
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .. import ledger, paystack
from ..audit import audit_log
from ..db import get_engine
from ..settlement import engine

router = APIRouter()


@router.post("/webhooks/paystack")
async def paystack_webhook(request: Request):
    raw = await request.body()
    signature = request.headers.get("x-paystack-signature", "")

    if not paystack.PaystackClient.verify_webhook_signature(raw, signature):
        audit_log(action="WEBHOOK_INVALID_SIGNATURE", actor_type="PAYSTACK",
                  entity_type="webhook", entity_id="paystack",
                  after_state={"remote": request.client.host if request.client else None})
        return JSONResponse(status_code=401, content={"error": "ERR_INVALID_SIGNATURE"})

    try:
        event = json.loads(raw)
    except ValueError:
        return JSONResponse(status_code=400, content={"error": "ERR_BAD_PAYLOAD"})

    event_id = str(event.get("id") or "")
    event_type = event.get("event", "")
    data = event.get("data", {}) or {}

    # Idempotency: the event id is the primary key of webhook_events. A replay
    # (Paystack retries!) is recorded as DUPLICATE and never re-processed.
    with get_engine().begin() as conn:
        inserted = conn.execute(
            text(
                "INSERT INTO webhook_events (id, source, event_type, payload, signature, status,"
                " received_at) VALUES (:id, 'PAYSTACK', :t, CAST(:p AS JSONB), :s, 'RECEIVED', now())"
                " ON CONFLICT (id) DO NOTHING RETURNING id"
            ),
            {"id": event_id, "t": event_type, "p": raw.decode("utf-8", "replace"), "s": signature},
        ).fetchone()
    if not inserted:
        return {"ok": True, "duplicate": True}

    audit_log(action="WEBHOOK_RECEIVED", actor_type="PAYSTACK", entity_type="webhook",
              entity_id=event_id, after_state={"event": event_type, "reference": data.get("reference")})

    try:
        if event_type == "charge.success":
            _handle_charge_success(event_id, data)
        elif event_type == "transfer.success":
            _handle_transfer_success(data)
        elif event_type in ("transfer.failed", "transfer.reversed"):
            _handle_transfer_failed(data)
        status = "PROCESSED"
    except Exception as e:  # noqa: BLE001
        status = "ERROR"
        with get_engine().begin() as conn:
            conn.execute(
                text("UPDATE webhook_events SET status = 'ERROR', error = :e,"
                     " processed_at = now() WHERE id = :id"),
                {"e": str(e)[:500], "id": event_id},
            )
        audit_log(action="WEBHOOK_ERROR", actor_type="PAYSTACK", entity_type="webhook",
                  entity_id=event_id, after_state={"error": str(e)[:500]})
        return JSONResponse(status_code=200, content={"ok": False, "error": str(e)[:200]})

    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE webhook_events SET status = :s, processed_at = now() WHERE id = :id"),
            {"s": status, "id": event_id},
        )
    return {"ok": True}


def _handle_charge_success(event_id: str, data: dict):
    reference = str(data.get("reference", ""))
    amount = int(data.get("amount", 0))
    metadata = data.get("metadata", {}) or {}
    if isinstance(metadata, str):
        metadata = json.loads(metadata)
    purpose = metadata.get("purpose", "")
    user_id = metadata.get("user_id")
    group_id = metadata.get("group_id")
    goal_id = metadata.get("goal_id")
    cycle = metadata.get("cycle")

    with get_engine().begin() as conn:
        row = conn.execute(
            text("SELECT id, full_name, email FROM users WHERE id = :u"), {"u": user_id}
        ).fetchone() if user_id else None
    if row is None:
        audit_log(action="WEBHOOK_UNMATCHED_USER", actor_type="PAYSTACK", entity_type="webhook",
                  entity_id=event_id, after_state={"reference": reference, "user_id": user_id})
        return

    if purpose == "CONTRIBUTION" and group_id:
        engine.record_contribution(
            group_id=group_id, user_id=user_id, cycle=int(cycle or 0), amount_pesewas=amount,
            external_ref=reference, idempotency_key=f"charge:{event_id}",
        )
    elif purpose == "SECURITY_DEPOSIT" and group_id:
        ledger.post_transaction(
            kind="SECURITY_DEPOSIT",
            entries=[
                ledger.Entry(ledger.escrow(), "DEBIT", amount, "security_deposit", group_id),
                ledger.Entry(ledger.user_deposit(user_id, group_id), "CREDIT", amount,
                             "security_deposit", group_id),
            ],
            idempotency_key=f"charge:{event_id}",
            external_ref=reference,
            meta={"group_id": group_id, "authorization_code": (data.get("authorization") or {}).get("authorization_code")},
        )
    elif purpose == "GOAL_DEPOSIT" and goal_id:
        ledger.post_transaction(
            kind="GOAL_DEPOSIT",
            entries=[
                ledger.Entry(ledger.escrow(), "DEBIT", amount, "goal_deposit", goal_id),
                ledger.Entry(ledger.user_savings(user_id), "CREDIT", amount, "goal_deposit", goal_id),
            ],
            idempotency_key=f"charge:{event_id}",
            external_ref=reference,
            meta={"goal_id": goal_id, "authorization_code": (data.get("authorization") or {}).get("authorization_code")},
        )
        _maybe_complete_goal(goal_id)
    elif purpose == "DEPOSIT_REPLENISH" and group_id:
        ledger.post_transaction(
            kind="DEPOSIT_REPLENISH",
            entries=[
                ledger.Entry(ledger.escrow(), "DEBIT", amount, "replenish", group_id),
                ledger.Entry(ledger.user_deposit(user_id, group_id), "CREDIT", amount,
                             "replenish", group_id),
            ],
            idempotency_key=f"charge:{event_id}",
            external_ref=reference,
            meta={"group_id": group_id},
        )
    else:
        audit_log(action="WEBHOOK_UNHANDLED_PURPOSE", actor_type="PAYSTACK", entity_type="webhook",
                  entity_id=event_id, after_state={"purpose": purpose, "reference": reference})
        return

    # Keep the authorization code for recurring auto-debit mandates (spec §7.1)
    auth = (data.get("authorization") or {}).get("authorization_code")
    if auth:
        with get_engine().begin() as conn:
            conn.execute(
                text("UPDATE transactions SET meta = jsonb_set(COALESCE(meta, '{}'::jsonb),"
                     " '{authorization_code}', to_jsonb(CAST(:a AS text))) WHERE external_ref = :r"),
                {"a": auth, "r": reference},
            )


def _handle_transfer_success(data: dict):
    reference = str(data.get("reference", ""))
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE payout_queue SET status = 'COMPLETED', updated_at = now()"
                 " WHERE idempotency_key = :r OR paystack_transfer_code = :tc"),
            {"r": reference, "tc": data.get("transfer_code")},
        )
    audit_log(action="TRANSFER_SUCCESS", actor_type="PAYSTACK", entity_type="payout",
              entity_id=reference)


def _handle_transfer_failed(data: dict):
    reference = str(data.get("reference", ""))
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE payout_queue SET status = 'FAILED', last_error = :e, updated_at = now()"
                 " WHERE idempotency_key = :r OR paystack_transfer_code = :tc"),
            {"e": json.dumps(data.get("reason", ""))[:500], "r": reference,
             "tc": data.get("transfer_code")},
        )
    audit_log(action="TRANSFER_FAILED", actor_type="PAYSTACK", entity_type="payout",
              entity_id=reference)


def _maybe_complete_goal(goal_id: str):
    with get_engine().begin() as conn:
        goal = conn.execute(
            text("SELECT * FROM savings_goals WHERE id = :g"), {"g": goal_id}
        ).fetchone()
        if not goal or goal.state != "ACTIVE":
            return
    saved = ledger.balance(ledger.user_savings(str(goal.user_id)))
    if saved >= goal.target_pesewas:
        with get_engine().begin() as conn:
            conn.execute(
                text("UPDATE savings_goals SET state = 'COMPLETED', completed_at = :ts WHERE id = :g"),
                {"ts": datetime.now(timezone.utc), "g": goal_id},
            )
        audit_log(action="GOAL_COMPLETED", actor_id=str(goal.user_id), actor_type="SYSTEM",
                  entity_type="savings_goal", entity_id=goal_id,
                  after_state={"saved_pesewas": saved, "target_pesewas": goal.target_pesewas})
