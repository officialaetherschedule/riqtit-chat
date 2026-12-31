"""Profile completion + the strict 18+ age gate (spec §4)."""
import re
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from .. import auth
from ..audit import audit_log
from ..db import get_engine
from ..settings_service import get_setting

router = APIRouter()

GENDERS = {"MALE", "FEMALE", "PREFER_NOT_TO_SAY"}
PHONE_RE = re.compile(r"^\+[1-9]\d{6,14}$")


class ProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    date_of_birth: date
    gender: str
    country_code: str = Field(min_length=2, max_length=2)
    phone_e164: str
    city_region: str | None = None


def _age_years(dob: date) -> int:
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


@router.get("/me")
def me(request: Request, user=Depends(auth.require_user)):
    return {
        "id": user.id,
        "chat_user_id": user.chat_user_id,
        "full_name": user.full_name,
        "email": user.email,
        "profile_completed": user.profile_completed,
        "wallet_frozen": user.wallet_frozen,
        "trust_score": user.trust_score,
        "roles": user.roles,
        "missing_fields": auth.missing_profile_fields(user.id),
    }


@router.get("/me/profile")
def get_profile(request: Request, user=Depends(auth.require_user)):
    with get_engine().begin() as conn:
        row = conn.execute(
            text("SELECT full_name, date_of_birth, gender, country_code, phone_e164, city_region,"
                 " profile_completed, trust_score, wallet_frozen FROM users WHERE id = :u"),
            {"u": user.id},
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail={"error": "ERR_NOT_FOUND"})
    return {
        "full_name": row.full_name,
        "date_of_birth": row.date_of_birth.isoformat() if row.date_of_birth else None,
        "gender": row.gender,
        "country_code": row.country_code,
        "phone_e164": row.phone_e164,
        "city_region": row.city_region,
        "profile_completed": row.profile_completed,
        "trust_score": row.trust_score,
        "wallet_frozen": row.wallet_frozen,
    }


@router.put("/me/profile")
def update_profile(payload: ProfileUpdate, request: Request, user=Depends(auth.require_user)):
    # STRICT 18+ AGE GATE (spec §4.1) — enforced here AND by the DB CHECK.
    if _age_years(payload.date_of_birth) < 18:
        audit_log(
            action="SIGNUP_REJECTED_UNDERAGE", actor_id=user.id, actor_type="USER",
            entity_type="user", entity_id=user.id,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            after_state={"reason": "age < 18"},
        )
        raise HTTPException(status_code=403, detail={"error": "ERR_UNDERAGE_USER_FORBIDDEN"})
    if payload.gender not in GENDERS:
        raise HTTPException(status_code=422, detail={"error": "ERR_INVALID_GENDER"})
    if not PHONE_RE.match(payload.phone_e164):
        raise HTTPException(status_code=422, detail={"error": "ERR_INVALID_PHONE"})

    before = auth.missing_profile_fields(user.id)
    try:
        with get_engine().begin() as conn:
            conn.execute(
                text(
                    "UPDATE users SET full_name = :n, date_of_birth = :dob, gender = :g,"
                    " country_code = UPPER(:cc), phone_e164 = :p, city_region = :cr,"
                    " profile_completed = TRUE WHERE id = :u"
                ),
                {
                    "n": payload.full_name, "dob": payload.date_of_birth, "g": payload.gender,
                    "cc": payload.country_code, "p": payload.phone_e164,
                    "cr": payload.city_region, "u": user.id,
                },
            )
    except Exception as e:  # noqa: BLE001
        # The users_adult_only CHECK is the second gate.
        if "users_adult_only" in str(e):
            raise HTTPException(status_code=403,
                                detail={"error": "ERR_UNDERAGE_USER_FORBIDDEN"}) from e
        raise
    audit_log(
        action="PROFILE_COMPLETED", actor_id=user.id, actor_type="USER", entity_type="user",
        entity_id=user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        before_state={"missing_fields": before},
        after_state={"profile_completed": True},
    )
    return {"ok": True, "profile_completed": True}
