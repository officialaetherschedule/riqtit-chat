"""Rotating savings groups: create, join, activate, inspect (contract §5)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from .. import auth, ledger
from ..audit import audit_log
from ..db import get_engine
from ..settlement import engine

router = APIRouter()


class GroupCreate(BaseModel):
    name: str = Field(min_length=3, max_length=100)
    visibility: str
    contribution_amount_pesewas: int = Field(gt=0)
    cadence_days: int = Field(ge=1, le=365)
    deposit_policy: str = "DYNAMIC_SCALED"
    target_members: int = Field(ge=2, le=100)
    room_id: str | None = None
    description: str | None = None


def _group_dict(row, members_count=None):
    return {
        "id": str(row.id),
        "name": row.name,
        "description": row.description,
        "visibility": row.visibility,
        "state": row.state,
        "contribution_amount_pesewas": row.contribution_amount_pesewas,
        "cadence_days": row.cadence_days,
        "deposit_policy": row.deposit_policy,
        "target_members": row.target_members,
        "payout_schedule": row.payout_schedule,
        "rule_hash": row.rule_hash,
        "current_cycle": row.current_cycle,
        "settled_payout_cycles": row.settled_payout_cycles,
        "room_id": row.room_id,
        "created_by": str(row.created_by),
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


@router.post("/groups", status_code=201)
def create_group_api(payload: GroupCreate, request: Request,
                     user=Depends(auth.require_profile_complete)):
    if payload.visibility not in ("PUBLIC", "PRIVATE"):
        raise HTTPException(status_code=422, detail={"error": "ERR_INVALID_VISIBILITY"})
    if payload.deposit_policy not in ("DYNAMIC_SCALED", "FLAT_1X"):
        raise HTTPException(status_code=422, detail={"error": "ERR_INVALID_DEPOSIT_POLICY"})
    try:
        result = engine.create_group(
            creator_user_id=user.id,
            name=payload.name,
            visibility=payload.visibility,
            contribution_amount_pesewas=payload.contribution_amount_pesewas,
            cadence_days=payload.cadence_days,
            deposit_policy=payload.deposit_policy,
            target_members=payload.target_members,
            room_id=payload.room_id,
            description=payload.description,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail={"error": "ERR_VALIDATION", "detail": str(e)}) from e
    return result


@router.get("/groups")
def list_groups(request: Request, user=Depends(auth.require_profile_complete)):
    with get_engine().begin() as conn:
        rows = conn.execute(
            text(
                "SELECT g.*, (SELECT COUNT(*) FROM group_memberships m WHERE m.group_id = g.id"
                " AND m.member_state NOT IN ('REPLACED')) AS members_count"
                " FROM savings_groups g WHERE g.visibility = 'PUBLIC' OR g.created_by = :u"
                " OR EXISTS (SELECT 1 FROM group_memberships mm WHERE mm.group_id = g.id"
                "  AND mm.user_id = :u)"
                " ORDER BY g.created_at DESC"
            ),
            {"u": user.id},
        ).fetchall()
    return {"groups": [{**_group_dict(r), "members_count": r.members_count} for r in rows]}


@router.get("/groups/{group_id}")
def get_group(group_id: str, request: Request, user=Depends(auth.require_profile_complete)):
    with get_engine().begin() as conn:
        row = conn.execute(
            text("SELECT * FROM savings_groups WHERE id = :g"), {"g": group_id}
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail={"error": "ERR_NOT_FOUND"})
        members = conn.execute(
            text(
                "SELECT m.*, u.full_name FROM group_memberships m"
                " JOIN users u ON u.id = m.user_id WHERE m.group_id = :g ORDER BY m.slot_number"
            ),
            {"g": group_id},
        ).fetchall()
    return {
        **_group_dict(row),
        "members": [
            {
                "user_id": str(m.user_id), "full_name": m.full_name, "slot_number": m.slot_number,
                "member_state": m.member_state,
                "security_deposit_pesewas": m.security_deposit_pesewas,
                "paid_contribution_count": m.paid_contribution_count,
                "missed_post_payout_count": m.missed_post_payout_count,
                "missed_pre_payout_count": m.missed_pre_payout_count,
            }
            for m in members
        ],
    }


@router.post("/groups/{group_id}/join")
def join_group_api(group_id: str, request: Request,
                   user=Depends(auth.require_profile_complete)):
    try:
        result = engine.join_group(group_id=group_id, user_id=user.id)
    except ValueError as e:
        message = str(e)
        status = 404 if "ERR_NOT_FOUND" in message else 422
        raise HTTPException(status_code=status, detail={"error": message}) from e
    return result


@router.post("/groups/{group_id}/activate")
def activate_group_api(group_id: str, request: Request,
                       user=Depends(auth.require_profile_complete)):
    try:
        return engine.activate_group(group_id=group_id, actor_user_id=user.id)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail={"error": "ERR_FORBIDDEN"}) from e
    except ValueError as e:
        raise HTTPException(status_code=422, detail={"error": str(e)}) from e


@router.post("/groups/{group_id}/leave")
def leave_group(group_id: str, request: Request, user=Depends(auth.require_profile_complete)):
    with get_engine().begin() as conn:
        membership = conn.execute(
            text("SELECT * FROM group_memberships WHERE group_id = :g AND user_id = :u"
                 " AND member_state IN ('ACTIVE','WARNING_DELINQUENT')"),
            {"g": group_id, "u": user.id},
        ).fetchone()
        group = conn.execute(
            text("SELECT state FROM savings_groups WHERE id = :g"), {"g": group_id}
        ).fetchone()
    if not membership:
        raise HTTPException(status_code=404, detail={"error": "ERR_NOT_FOUND"})
    if not group or group.state == "ACTIVE":
        raise HTTPException(status_code=422,
                            detail={"error": "use the settlement flow — an active group cannot be left ad hoc"})
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE group_memberships SET member_state = 'REPLACED', left_at = now()"
                 " WHERE id = :m"),
            {"m": str(membership.id)},
        )
    audit_log(action="GROUP_LEFT", actor_id=user.id, entity_type="savings_group",
              entity_id=group_id, after_state={"slot_number": membership.slot_number})
    return {"ok": True}
