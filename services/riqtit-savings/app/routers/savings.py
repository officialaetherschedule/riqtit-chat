"""Individual target savings + payment initialization (contract §5)."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from .. import auth, ledger, paystack
from ..audit import audit_log
from ..config import get_settings
from ..db import get_engine
from ..settings_service import get_setting

router = APIRouter()


class GoalCreate(BaseModel):
    name: str = Field(min_length=3, max_length=100)
    target_pesewas: int = Field(gt=0)
    target_date: str | None = None


class DepositInit(BaseModel):
    amount_pesewas: int = Field(gt=0)
    purpose: str = "GOAL_DEPOSIT"
    group_id: str | None = None
    goal_id: str | None = None
    cycle: int | None = None


def _user_row(user_id: str):
    with get_engine().begin() as conn:
        return conn.execute(
            text("SELECT * FROM users WHERE id = :u"), {"u": user_id}
        ).fetchone()


def initialize_payment(*, user_id: str, purpose: str, amount_pesewas: int,
                       group_id: str | None = None, goal_id: str | None = None,
                       cycle: int | None = None) -> dict:
    """Paystack transaction.initialize with metadata routing the webhook."""
    user = _user_row(user_id)
    if not user:
        raise HTTPException(status_code=404, detail={"error": "ERR_NOT_FOUND"})
    reference = paystack.new_reference()
    metadata = {"purpose": purpose, "user_id": user_id}
    if group_id:
        metadata["group_id"] = group_id
    if goal_id:
        metadata["goal_id"] = goal_id
    if cycle:
        metadata["cycle"] = int(cycle)
    callback = f"{get_settings().app_base_url.rstrip('/')}/payments/callback"
    try:
        client = paystack.PaystackClient()
        data = client.transaction_initialize(
            email=user.email or f"{user.chat_user_id}@riqtit.chat",
            amount_pesewas=amount_pesewas,
            reference=reference,
            callback_url=callback,
            metadata=metadata,
            channels=["mobile_money", "card"],
        )
    except paystack.PaystackError as e:
        raise HTTPException(status_code=502, detail={"error": "ERR_PAYSTACK", "detail": str(e)[:200]}) from e
    audit_log(action="PAYMENT_INITIALIZED", actor_id=user_id, entity_type="payment",
              entity_id=reference, after_state={"purpose": purpose, "amount_pesewas": amount_pesewas,
                                                "group_id": group_id, "goal_id": goal_id})
    return {
        "authorization_url": data.get("authorization_url"),
        "reference": reference,
        "access_code": data.get("access_code"),
    }


@router.post("/savings/goals", status_code=201)
def create_goal(payload: GoalCreate, request: Request, user=Depends(auth.require_profile_complete)):
    if not get_setting("individual_savings_enabled", True):
        raise HTTPException(status_code=403, detail={"error": "ERR_FEATURE_DISABLED"})
    with get_engine().begin() as conn:
        row = conn.execute(
            text(
                "INSERT INTO savings_goals (user_id, name, target_pesewas, state, created_at)"
                " VALUES (:u, :n, :t, 'ACTIVE', now()) RETURNING id"
            ),
            {"u": user.id, "n": payload.name, "t": payload.target_pesewas},
        ).fetchone()
    audit_log(action="GOAL_CREATED", actor_id=user.id, entity_type="savings_goal",
              entity_id=str(row.id), after_state={"name": payload.name,
                                                  "target_pesewas": payload.target_pesewas})
    return {"goal_id": str(row.id)}


@router.get("/savings/goals")
def list_goals(request: Request, user=Depends(auth.require_profile_complete)):
    with get_engine().begin() as conn:
        rows = conn.execute(
            text("SELECT * FROM savings_goals WHERE user_id = :u ORDER BY created_at DESC"),
            {"u": user.id},
        ).fetchall()
    goals = []
    for r in rows:
        saved = ledger.balance(ledger.user_savings(str(r.user_id)))
        goals.append({
            "id": str(r.id), "name": r.name, "target_pesewas": r.target_pesewas,
            "saved_pesewas": saved, "state": r.state,
            "target_date": r.target_date.isoformat() if r.target_date else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        })
    return {"goals": goals}


@router.post("/savings/goals/{goal_id}/deposit")
def deposit_goal(goal_id: str, payload: DepositInit, request: Request,
                 user=Depends(auth.require_profile_complete)):
    with get_engine().begin() as conn:
        goal = conn.execute(
            text("SELECT * FROM savings_goals WHERE id = :g AND user_id = :u AND state = 'ACTIVE'"),
            {"g": goal_id, "u": user.id},
        ).fetchone()
    if not goal:
        raise HTTPException(status_code=404, detail={"error": "ERR_NOT_FOUND"})
    return initialize_payment(user_id=user.id, purpose="GOAL_DEPOSIT",
                              amount_pesewas=payload.amount_pesewas, goal_id=goal_id)


@router.post("/savings/goals/{goal_id}/withdraw")
def withdraw_goal(goal_id: str, request: Request, user=Depends(auth.require_profile_complete)):
    with get_engine().begin() as conn:
        goal = conn.execute(
            text("SELECT * FROM savings_goals WHERE id = :g AND user_id = :u AND state = 'ACTIVE'"),
            {"g": goal_id, "u": user.id},
        ).fetchone()
        conn.execute(
            text("UPDATE savings_goals SET state = 'WITHDRAWN', completed_at = :ts WHERE id = :g"),
            {"ts": datetime.now(timezone.utc), "g": goal_id},
        )
    if not goal:
        raise HTTPException(status_code=404, detail={"error": "ERR_NOT_FOUND"})
    bal = ledger.balance(ledger.user_savings(user.id))
    if bal <= 0:
        raise HTTPException(status_code=422, detail={"error": "ERR_NOTHING_TO_WITHDRAW"})
    penalty_bps = int(get_setting("pre_payout_early_exit_penalty_bps", 1000))
    penalty = bal * penalty_bps // 10000
    refund = bal - penalty
    with get_engine().begin() as conn:
        row = conn.execute(
            text(
                "INSERT INTO payout_queue (goal_id, recipient_user_id, amount_pesewas, fee_pesewas,"
                " status, idempotency_key, created_at, updated_at)"
                " VALUES (:gl, :u, :a, :f, 'PENDING', :k, now(), now())"
                " ON CONFLICT (idempotency_key) DO NOTHING RETURNING id"
            ),
            {"gl": goal_id, "u": user.id, "a": refund, "f": penalty,
             "k": f"goal_withdraw:{goal_id}"},
        ).fetchone()
    ledger.post_transaction(
        kind="GOAL_EARLY_WITHDRAWAL",
        entries=[
            ledger.Entry(ledger.user_savings(user.id), "DEBIT", bal, "goal_withdrawal", goal_id),
            ledger.Entry(ledger.platform_revenue(), "CREDIT", penalty, "withdrawal_penalty", goal_id),
            ledger.Entry(ledger.escrow(), "CREDIT", refund, "goal_withdrawal", goal_id),
        ],
        idempotency_key=f"goal_withdraw:{goal_id}",
        meta={"goal_id": goal_id, "penalty_pesewas": penalty},
    )
    audit_log(action="GOAL_EARLY_WITHDRAWAL", actor_id=user.id, entity_type="savings_goal",
              entity_id=goal_id,
              after_state={"amount_pesewas": refund, "penalty_pesewas": penalty})
    return {"payout_id": str(row.id) if row else None, "refund_pesewas": refund,
            "penalty_pesewas": penalty}


@router.post("/payments/deposit/init")
def deposit_init(payload: DepositInit, request: Request,
                 user=Depends(auth.require_profile_complete)):
    if payload.purpose not in ("CONTRIBUTION", "SECURITY_DEPOSIT", "GOAL_DEPOSIT"):
        raise HTTPException(status_code=422, detail={"error": "ERR_INVALID_PURPOSE"})
    if payload.purpose in ("CONTRIBUTION", "SECURITY_DEPOSIT") and not payload.group_id:
        raise HTTPException(status_code=422, detail={"error": "ERR_GROUP_REQUIRED"})
    if payload.purpose == "GOAL_DEPOSIT" and not payload.goal_id:
        raise HTTPException(status_code=422, detail={"error": "ERR_GOAL_REQUIRED"})
    return initialize_payment(
        user_id=user.id, purpose=payload.purpose, amount_pesewas=payload.amount_pesewas,
        group_id=payload.group_id, goal_id=payload.goal_id, cycle=payload.cycle,
    )


@router.get("/payments/callback")
def payments_callback(request: Request, reference: str = ""):
    """Landing after the Paystack checkout — the webhook is the source of
    truth; this page simply tells the user their payment is processing."""
    return {"reference": reference, "status": "processing",
            "message": "Your payment is being confirmed. Receipts appear in your chat room."}
