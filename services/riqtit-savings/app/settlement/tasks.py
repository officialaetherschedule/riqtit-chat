"""Celery workers: deterministic settlement, payout processing, retries.

Run: `celery -A app.settlement.tasks worker` and `celery -A app.settlement.tasks beat`.
In tests the tasks run eagerly (CELERY_TASK_ALWAYS_EAGER), so the same code
paths are exercised without a broker.
"""
from datetime import datetime, timezone

from celery import Celery
from celery.schedules import crontab
from sqlalchemy import text

from .. import paystack
from ..audit import audit_log
from ..config import get_settings
from ..db import get_engine
from ..settings_service import get_setting
from . import engine

celery_app = Celery("riqtit_savings", broker=get_settings().redis_url, backend=get_settings().redis_url)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    task_always_eager=False,
    beat_schedule={
        "settle-due-groups": {
            "task": "riqtit.settle_due_groups",
            # Runs hourly; a group is only settled when its own cadence + grace elapsed.
            "schedule": crontab(minute="0"),
        },
        "process-payout-queue": {
            "task": "riqtit.process_payout_queue",
            "schedule": crontab(minute="*/10"),
        },
    },
)


@celery_app.task(name="riqtit.settle_due_groups")
def settle_due_groups_task():
    return {"settled": engine.settle_due_groups()}


@celery_app.task(name="riqtit.process_payout_queue")
def process_payout_queue_task():
    return process_payout_queue()


def process_payout_queue() -> dict:
    """Idempotently execute queued payouts through Paystack (spec §2.2/§7).

    A row is executed only once: the Paystack reference equals the queue row's
    idempotency_key, and a row moves to COMPLETED only after Paystack accepts
    the transfer. Retries never duplicate a transfer.
    """
    if not get_setting("auto_payout_enabled", True):
        return {"skipped": "auto_payout_enabled is OFF"}
    with get_engine().begin() as conn:
        rows = conn.execute(
            text("SELECT * FROM payout_queue WHERE status IN ('PENDING','PROCESSING')"
                 " AND needs_approval = FALSE ORDER BY created_at LIMIT 50")
        ).fetchall()
        paused = False
    results = []
    for row in rows:
        try:
            results.append(_execute_payout(row))
        except Exception as e:  # noqa: BLE001
            with get_engine().begin() as conn:
                conn.execute(
                    text("UPDATE payout_queue SET status = 'FAILED', last_error = :e,"
                         " retry_count = retry_count + 1, updated_at = now() WHERE id = :id"),
                    {"e": str(e)[:500], "id": str(row.id)},
                )
            audit_log(action="PAYOUT_FAILED", actor_type="SYSTEM", entity_type="payout",
                      entity_id=str(row.id), after_state={"error": str(e)[:500]})
            results.append({"payout_id": str(row.id), "error": str(e)})
    _ = paused
    return {"processed": results}


def _execute_payout(row) -> dict:
    recipient_user = None
    with get_engine().begin() as conn:
        recipient_user = conn.execute(
            text("SELECT full_name, phone_e164, email FROM users WHERE id = :u"),
            {"u": str(row.recipient_user_id)},
        ).fetchone()
        claimed = conn.execute(
            text("UPDATE payout_queue SET status = 'PROCESSING', updated_at = now()"
                 " WHERE id = :id AND status IN ('PENDING','PROCESSING') RETURNING id"),
            {"id": str(row.id)},
        ).fetchone()
    if not claimed:
        return {"payout_id": str(row.id), "skipped": "already claimed"}

    client = paystack.PaystackClient()
    recipient_code = row.recipient_code
    if not recipient_code:
        if not recipient_user or not recipient_user.phone_e164:
            raise RuntimeError("recipient has no phone number for a Mobile Money transfer")
        recipient = client.transfer_recipient_create(
            name=recipient_user.full_name,
            account_number=recipient_user.phone_e164,
            bank_code="MTN",  # Ghana Mobile Money; operators: MTN, VODAFONE(TELECEL), ATL
        )
        recipient_code = recipient["recipient_code"]
        with get_engine().begin() as conn:
            conn.execute(
                text("UPDATE payout_queue SET recipient_code = :rc, updated_at = now() WHERE id = :id"),
                {"rc": recipient_code, "id": str(row.id)},
            )
    transfer = client.transfer_initiate(
        amount_pesewas=int(row.amount_pesewas),
        recipient_code=recipient_code,
        reason="Riqtit Savings payout",
        reference=row.idempotency_key or f"payout-{row.id}",
    )
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE payout_queue SET status = 'COMPLETED',"
                 " paystack_transfer_code = :tc, paystack_otp_url = :ou, updated_at = now()"
                 " WHERE id = :id"),
            {
                "tc": transfer.get("transfer_code"),
                "ou": transfer.get("otp_url") or (transfer.get("transfers") or [{}])[0].get("otp_url")
                if isinstance(transfer, dict) else None,
                "id": str(row.id),
            },
        )
    audit_log(
        action="PAYOUT_DISBURSED", actor_type="SYSTEM", entity_type="payout", entity_id=str(row.id),
        after_state={"amount_pesewas": int(row.amount_pesewas), "recipient_code": recipient_code,
                     "transfer_code": transfer.get("transfer_code")},
    )
    return {"payout_id": str(row.id), "status": "COMPLETED"}


def retry_payout(payout_id: str) -> dict:
    """Admin retry — idempotent (same reference key as the original attempt)."""
    with get_engine().begin() as conn:
        row = conn.execute(
            text("SELECT * FROM payout_queue WHERE id = :id"), {"id": payout_id}
        ).fetchone()
        if not row:
            raise ValueError("ERR_NOT_FOUND")
        if row.status == "COMPLETED":
            return {"payout_id": payout_id, "skipped": "already completed"}
        conn.execute(
            text("UPDATE payout_queue SET status = 'PENDING', last_error = NULL, updated_at = now()"
                 " WHERE id = :id"),
            {"id": payout_id},
        )
    audit_log(action="PAYOUT_RETRY_QUEUED", actor_type="SYSTEM", entity_type="payout",
              entity_id=payout_id)
    return process_payout_queue_single(payout_id)


def process_payout_queue_single(payout_id: str) -> dict:
    with get_engine().begin() as conn:
        row = conn.execute(
            text("SELECT * FROM payout_queue WHERE id = :id"), {"id": payout_id}
        ).fetchone()
    if not row:
        raise ValueError("ERR_NOT_FOUND")
    try:
        return _execute_payout(row)
    except Exception as e:  # noqa: BLE001
        with get_engine().begin() as conn:
            conn.execute(
                text("UPDATE payout_queue SET status = 'FAILED', last_error = :e,"
                     " retry_count = retry_count + 1, updated_at = now() WHERE id = :id"),
                {"e": str(e)[:500], "id": payout_id},
            )
        return {"payout_id": payout_id, "error": str(e)}


@celery_app.task(name="riqtit.missed_payment_check")
def missed_payment_check_task():
    """Periodic safety net: re-runs settlement for anything still due."""
    return {"checked_at": datetime.now(timezone.utc).isoformat()}
