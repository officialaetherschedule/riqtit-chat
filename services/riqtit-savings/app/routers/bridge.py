"""Bridge API: HMAC-signed machine endpoints for the chat app (contract §4.1)."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import text

from .. import auth, ledger, paystack
from ..audit import audit_log
from ..db import get_engine
from ..receipt_poster import verify_bridge_signature
from ..routers.me import GENDERS, PHONE_RE, _age_years
from ..settlement import engine

router = APIRouter()


async def require_bridge(request: Request):
    raw = await request.body()
    signature = request.headers.get("x-riqtit-signature", "")
    timestamp = request.headers.get("x-riqtit-timestamp", "")
    if not verify_bridge_signature(raw, signature, timestamp):
        raise HTTPException(status_code=401, detail={"error": "ERR_INVALID_BRIDGE_SIGNATURE"})


def _user_by_chat_id(chat_user_id: str):
    with get_engine().begin() as conn:
        return conn.execute(
            text("SELECT * FROM users WHERE chat_user_id = :c"), {"c": chat_user_id}
        ).fetchone()


def _acting_user(request: Request):
    chat_user_id = request.headers.get("x-riqtit-user-id", "")
    if not chat_user_id:
        raise HTTPException(status_code=400, detail={"error": "ERR_MISSING_ACTING_USER"})
    row = _user_by_chat_id(chat_user_id)
    if not row:
        raise HTTPException(status_code=404, detail={"error": "ERR_USER_UNKNOWN"})
    return row


class CompleteProfileBody(BaseModel):
    chat_user_id: str
    full_name: str = Field(min_length=2, max_length=120)
    date_of_birth: date
    gender: str
    country_code: str = Field(min_length=2, max_length=2)
    phone_e164: str
    city_region: str | None = None


class CreateGroupBody(BaseModel):
    chat_user_id: str
    name: str = Field(min_length=3, max_length=100)
    visibility: str
    contribution_amount_pesewas: int = Field(gt=0)
    cadence_days: int = Field(ge=1, le=365)
    deposit_policy: str = "DYNAMIC_SCALED"
    target_members: int = Field(ge=2, le=100)
    room_id: str | None = None


class JoinBody(BaseModel):
    chat_user_id: str
    room_id: str | None = None


class PayInitBody(BaseModel):
    chat_user_id: str
    purpose: str
    amount_pesewas: int = Field(gt=0)
    group_id: str | None = None
    goal_id: str | None = None
    cycle: int | None = None


@router.post("/bridge/profile-status")
async def profile_status(request: Request, _=Depends(require_bridge)):
    chat_user_id = (await request.json()).get("chat_user_id", "")
    row = _user_by_chat_id(chat_user_id)
    if not row:
        return {"user_exists": False, "profile_completed": False, "eligible": False,
                "missing_fields": ["full_name", "date_of_birth", "gender", "country_code", "phone_e164"]}
    missing = []
    if not row.full_name:
        missing.append("full_name")
    if not row.date_of_birth:
        missing.append("date_of_birth")
    if not row.gender:
        missing.append("gender")
    if not row.country_code:
        missing.append("country_code")
    if not row.phone_e164:
        missing.append("phone_e164")
    return {"user_exists": True, "profile_completed": row.profile_completed,
            "eligible": row.profile_completed and not row.wallet_frozen,
            "missing_fields": missing}


@router.post("/bridge/complete-profile")
async def complete_profile(body: CompleteProfileBody, request: Request,
                           _=Depends(require_bridge)):
    if _age_years(body.date_of_birth) < 18:
        raise HTTPException(status_code=403, detail={"error": "ERR_UNDERAGE_USER_FORBIDDEN"})
    if body.gender not in GENDERS:
        raise HTTPException(status_code=422, detail={"error": "ERR_INVALID_GENDER"})
    if not PHONE_RE.match(body.phone_e164):
        raise HTTPException(status_code=422, detail={"error": "ERR_INVALID_PHONE"})
    row = _user_by_chat_id(body.chat_user_id)
    if not row:
        raise HTTPException(status_code=404, detail={"error": "ERR_USER_UNKNOWN"})
    try:
        with get_engine().begin() as conn:
            conn.execute(
                text(
                    "UPDATE users SET full_name = :n, date_of_birth = :dob, gender = :g,"
                    " country_code = UPPER(:cc), phone_e164 = :p, city_region = :cr,"
                    " profile_completed = TRUE WHERE id = :u"
                ),
                {"n": body.full_name, "dob": body.date_of_birth, "g": body.gender,
                 "cc": body.country_code, "p": body.phone_e164, "cr": body.city_region,
                 "u": str(row.id)},
            )
    except Exception as e:  # noqa: BLE001
        if "users_adult_only" in str(e):
            raise HTTPException(status_code=403,
                                detail={"error": "ERR_UNDERAGE_USER_FORBIDDEN"}) from e
        raise
    audit_log(action="PROFILE_COMPLETED", actor_id=str(row.id), actor_type="BRIDGE",
              entity_type="user", entity_id=str(row.id),
              after_state={"profile_completed": True, "via": "chat_modal"})
    return {"ok": True}


@router.post("/bridge/create-group", status_code=201)
async def create_group(body: CreateGroupBody, request: Request, _=Depends(require_bridge)):
    row = _user_by_chat_id(body.chat_user_id)
    if not row:
        raise HTTPException(status_code=404, detail={"error": "ERR_USER_UNKNOWN"})
    if not row.profile_completed:
        return JSONResponse(status_code=428, content={
            "error": "ERR_PROFILE_INCOMPLETE",
            "missing_fields": auth.missing_profile_fields(str(row.id)),
        })
    if body.visibility not in ("PUBLIC", "PRIVATE"):
        raise HTTPException(status_code=422, detail={"error": "ERR_INVALID_VISIBILITY"})
    try:
        result = engine.create_group(
            creator_user_id=str(row.id), name=body.name, visibility=body.visibility,
            contribution_amount_pesewas=body.contribution_amount_pesewas,
            cadence_days=body.cadence_days, deposit_policy=body.deposit_policy,
            target_members=body.target_members, room_id=body.room_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail={"error": "ERR_VALIDATION", "detail": str(e)}) from e
    join = engine.join_group(group_id=result["group_id"], user_id=str(row.id),
                             room_id=body.room_id)
    return {"group_id": result["group_id"], "state": "DRAFT",
            "slot_number": join["slot_number"],
            "security_deposit_pesewas": join["security_deposit_pesewas"]}


@router.post("/bridge/groups/{group_id}/join")
async def join(group_id: str, body: JoinBody, request: Request, _=Depends(require_bridge)):
    row = _user_by_chat_id(body.chat_user_id)
    if not row:
        raise HTTPException(status_code=404, detail={"error": "ERR_USER_UNKNOWN"})
    if not row.profile_completed:
        return JSONResponse(status_code=428, content={
            "error": "ERR_PROFILE_INCOMPLETE",
            "missing_fields": auth.missing_profile_fields(str(row.id)),
        })
    try:
        return engine.join_group(group_id=group_id, user_id=str(row.id), room_id=body.room_id)
    except ValueError as e:
        message = str(e)
        status = 404 if "ERR_NOT_FOUND" in message else 422
        raise HTTPException(status_code=status, detail={"error": message}) from e


@router.post("/bridge/pay-init")
async def pay_init(body: PayInitBody, request: Request, _=Depends(require_bridge)):
    row = _user_by_chat_id(body.chat_user_id)
    if not row:
        raise HTTPException(status_code=404, detail={"error": "ERR_USER_UNKNOWN"})
    if not row.profile_completed:
        return JSONResponse(status_code=428, content={
            "error": "ERR_PROFILE_INCOMPLETE",
            "missing_fields": auth.missing_profile_fields(str(row.id)),
        })
    if body.purpose not in ("CONTRIBUTION", "SECURITY_DEPOSIT", "GOAL_DEPOSIT"):
        raise HTTPException(status_code=422, detail={"error": "ERR_INVALID_PURPOSE"})
    from .savings import initialize_payment

    return initialize_payment(
        user_id=str(row.id), purpose=body.purpose, amount_pesewas=body.amount_pesewas,
        group_id=body.group_id, goal_id=body.goal_id, cycle=body.cycle,
    )


@router.get("/bridge/status")
def status(request: Request, chat_user_id: str = "", group_id: str | None = None,
           _=Depends(require_bridge)):
    row = _user_by_chat_id(chat_user_id)
    if not row:
        return {"profile": {"user_exists": False, "profile_completed": False},
                "groups": [], "goals": []}
    profile = {
        "user_exists": True,
        "profile_completed": row.profile_completed,
        "wallet_frozen": row.wallet_frozen,
        "trust_score": row.trust_score,
        "missing_fields": auth.missing_profile_fields(str(row.id)),
    }
    with get_engine().begin() as conn:
        groups_rows = conn.execute(
            text(
                "SELECT g.*, m.slot_number, m.member_state, m.security_deposit_pesewas"
                " FROM savings_groups g JOIN group_memberships m ON m.group_id = g.id"
                " WHERE m.user_id = :u ORDER BY g.created_at DESC"
            ),
            {"u": str(row.id)},
        ).fetchall()
        goals_rows = conn.execute(
            text("SELECT * FROM savings_goals WHERE user_id = :u ORDER BY created_at DESC"),
            {"u": str(row.id)},
        ).fetchall()
    groups = [{
        "id": str(g.id), "name": g.name, "state": g.state, "slot_number": g.slot_number,
        "member_state": g.member_state,
        "contribution_amount_pesewas": g.contribution_amount_pesewas,
        "current_cycle": g.current_cycle, "target_members": g.target_members,
        "deposit_balance_pesewas": ledger.balance(ledger.user_deposit(str(row.id), str(g.id))),
    } for g in groups_rows]
    goals = [{
        "id": str(gg.id), "name": gg.name, "state": gg.state,
        "target_pesewas": gg.target_pesewas,
        "saved_pesewas": ledger.balance(ledger.user_savings(str(row.id))),
    } for gg in goals_rows]
    return {"profile": profile, "groups": groups, "goals": goals}
