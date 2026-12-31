"""Admin Control Plane: pages + JSON API (contract §6, spec §3.2)."""
import csv
import io
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy import text

from .. import auth, ledger, paystack
from ..audit import audit_log
from ..db import get_engine
from ..settings_service import all_settings, get_setting, set_setting
from ..settlement import tasks as settlement_tasks

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "admin_ui" / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
router = APIRouter()


def ghs(pesewas):
    """Jinja filter: pesewas → 'GHS 1,234.56'."""
    try:
        value = int(pesewas or 0)
    except (TypeError, ValueError):
        value = 0
    return f"GHS {value / 100:,.2f}"


templates.env.filters["ghs"] = ghs


def _page(request: Request, template: str, user, **context):
    return templates.TemplateResponse(
        request=request, name=template,
        context={"user": user, "role_label": user.role_label, **context},
    )


# --------------------------------------------------------------- HTML pages
@router.get("/admin", response_class=HTMLResponse)
def admin_dashboard(request: Request, user=Depends(auth.require_admin)):
    if not user.profile_completed:
        return _page(request, "profile_incomplete.html", user,
                     missing_fields=auth.missing_profile_fields(user.id))
    t = ledger.telemetry_totals()
    telemetry = {
        "escrow_float_pesewas": t["escrow_float_pesewas"],
        "locked_deposits_pesewas": t["locked_deposits_pesewas"],
        "available_deposits_pesewas": t["available_deposits_pesewas"],
        "platform_revenue_pesewas": t["platform_revenue_pesewas"],
        "reserve_pesewas": t["reserve_pesewas"],
        "payouts_pending": _payout_count("PENDING") + _payout_count("PROCESSING"),
        "payouts_failed": _payout_count("FAILED"),
    }
    return _page(request, "dashboard.html", user, telemetry=telemetry,
                 reconciliation=None, flash=None, flash_kind="ok")


@router.get("/admin/settings", response_class=HTMLResponse)
def admin_settings_page(request: Request, user=Depends(auth.require_admin)):
    return _page(request, "settings.html", user, settings=all_settings(masked=True),
                 flash=None, flash_kind="ok")


@router.get("/admin/payouts", response_class=HTMLResponse)
def admin_payouts_page(request: Request, user=Depends(auth.require_admin), status: str = ""):
    payouts = _payout_rows(status)
    return _page(request, "payouts.html", user, payouts=payouts,
                 auto_payout_enabled=get_setting("auto_payout_enabled", True),
                 payout_schedule_mode=get_setting("payout_schedule_mode", "INSTANT_ON_POT_FULL"),
                 flash=None, flash_kind="ok")


@router.get("/admin/groups", response_class=HTMLResponse)
def admin_groups_page(request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        rows = conn.execute(
            text(
                "SELECT g.*, (SELECT COUNT(*) FROM group_memberships m WHERE m.group_id = g.id"
                " AND m.member_state <> 'REPLACED') AS members_count"
                " FROM savings_groups g ORDER BY g.created_at DESC"
            )
        ).fetchall()
    groups = [{
        "id": str(r.id), "name": r.name, "visibility": r.visibility, "state": r.state,
        "members_count": r.members_count,
        "contribution_pesewas": r.contribution_amount_pesewas,
        "current_cycle": r.current_cycle, "target_members": r.target_members,
        "rule_hash": r.rule_hash,
        "created_at": r.created_at.isoformat() if r.created_at else "",
    } for r in rows]
    return _page(request, "groups.html", user, groups=groups)


@router.get("/admin/groups/{group_id}", response_class=HTMLResponse)
def admin_group_detail(group_id: str, request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        g = conn.execute(
            text("SELECT * FROM savings_groups WHERE id = :g"), {"g": group_id}
        ).fetchone()
        if not g:
            raise HTTPException(status_code=404, detail={"error": "ERR_NOT_FOUND"})
        members = conn.execute(
            text(
                "SELECT m.*, u.full_name, u.wallet_frozen FROM group_memberships m"
                " JOIN users u ON u.id = m.user_id WHERE m.group_id = :g ORDER BY m.slot_number"
            ),
            {"g": group_id},
        ).fetchall()
        waitlist = conn.execute(
            text(
                "SELECT w.*, u.full_name FROM slot_takeover_waitlist w"
                " JOIN users u ON u.id = w.user_id WHERE w.group_id = :g ORDER BY w.position"
            ),
            {"g": group_id},
        ).fetchall()
    group = {
        "id": str(g.id), "name": g.name, "visibility": g.visibility, "state": g.state,
        "contribution_amount_pesewas": g.contribution_amount_pesewas,
        "cadence_days": g.cadence_days, "deposit_policy": g.deposit_policy,
        "target_members": g.target_members, "payout_schedule": g.payout_schedule,
        "rule_hash": g.rule_hash, "current_cycle": g.current_cycle,
        "settled_payout_cycles": g.settled_payout_cycles,
        "created_at": g.created_at.isoformat() if g.created_at else "",
    }
    member_list = [{
        "user_id": str(m.user_id), "user_full_name": m.full_name, "slot_number": m.slot_number,
        "member_state": m.member_state, "security_deposit_pesewas": m.security_deposit_pesewas,
        "paid_contribution_count": m.paid_contribution_count,
        "missed_post_payout_count": m.missed_post_payout_count,
        "missed_pre_payout_count": m.missed_pre_payout_count,
        "wallet_frozen": m.wallet_frozen,
    } for m in members]
    waitlist_list = [{
        "user_full_name": w.full_name, "position": w.position,
        "created_at": w.created_at.isoformat() if w.created_at else "",
    } for w in waitlist]
    return _page(request, "group_detail.html", user, group=group, members=member_list,
                 waitlist=waitlist_list, flash=None, flash_kind="ok")


@router.get("/admin/merchants", response_class=HTMLResponse)
def admin_merchants_page(request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        rows = conn.execute(text("SELECT * FROM partner_merchants ORDER BY created_at DESC")).fetchall()
    merchants = [{
        "id": str(r.id), "name": r.name, "paystack_subaccount_code": r.paystack_subaccount_code,
        "affiliate_split_bps": r.affiliate_split_bps, "active": r.active,
    } for r in rows]
    return _page(request, "merchants.html", user, merchants=merchants,
                 flash=None, flash_kind="ok")


@router.get("/admin/kyc", response_class=HTMLResponse)
def admin_kyc_page(request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        rows = conn.execute(
            text(
                "SELECT k.*, u.full_name FROM kyc_verifications k"
                " JOIN users u ON u.id = k.user_id ORDER BY k.created_at DESC"
            )
        ).fetchall()
    kyc = [{
        "id": str(r.id), "user_full_name": r.full_name, "user_id": str(r.user_id),
        "ghana_card_hash": (r.ghana_card_hash or "")[:20] + "…",
        "status": r.status,
        "created_at": r.created_at.isoformat() if r.created_at else "",
    } for r in rows]
    return _page(request, "kyc.html", user, kyc=kyc, flash=None, flash_kind="ok")


@router.get("/admin/audit", response_class=HTMLResponse)
def admin_audit_page(request: Request, user=Depends(auth.require_admin),
                     action: str = "", actor_id: str = "", frm: str = "", to: str = ""):
    events = _audit_rows(action=action, actor_id=actor_id, frm=frm, to=to, limit=200)
    filters = {"action": action, "actor_id": actor_id, "from": frm, "to": to}
    query = "&".join(f"{k}={v}" for k, v in (("action", action), ("actor_id", actor_id),
                                             ("from", frm), ("to", to)) if v)
    return _page(request, "audit.html", user, events=events, filters=filters,
                 export_base=f"/admin/api/audit?export=json&{query}&", flash=None, flash_kind="ok")


# ------------------------------------------------------------- JSON API
class SettingValue(BaseModel):
    value: object


@router.get("/admin/api/telemetry")
def telemetry(request: Request, user=Depends(auth.require_admin)):
    return JSONResponse(status_code=404, content={"error": "see /admin"})  # dashboard is the page


@router.put("/admin/api/settings/{key}")
def update_setting(key: str, body: SettingValue, request: Request,
                   user=Depends(auth.require_admin)):
    try:
        set_setting(key, body.value, actor_id=user.id,
                    ip_address=request.client.host if request.client else None,
                    user_agent=request.headers.get("user-agent"))
    except KeyError as e:
        raise HTTPException(status_code=404, detail={"error": "ERR_NOT_FOUND"}) from e
    except ValueError as e:
        raise HTTPException(status_code=422, detail={"error": "ERR_VALIDATION", "detail": str(e)}) from e
    return {"ok": True, "key": key}


@router.post("/admin/api/settings/test-paystack")
def test_paystack(request: Request, user=Depends(auth.require_admin)):
    mode = get_setting("paystack_mode", "TEST")
    try:
        client = paystack.PaystackClient()
        balances = client.balance()
        audit_log(action="PAYSTACK_CONNECTION_TESTED", actor_id=user.id, actor_type="ADMIN",
                  entity_type="paystack", entity_id=mode, after_state={"ok": True})
        return {"ok": True, "mode": mode,
                "message": f"Connected ({mode}). " + ", ".join(
                    f"{b.get('currency')} {int(b.get('balance', 0)) / 100:,.2f}" for b in balances
                )}
    except paystack.PaystackError as e:
        audit_log(action="PAYSTACK_CONNECTION_TESTED", actor_id=user.id, actor_type="ADMIN",
                  entity_type="paystack", entity_id=mode, after_state={"ok": False})
        return JSONResponse(status_code=200, content={"ok": False, "mode": mode,
                                                      "message": str(e)[:300]})


@router.get("/admin/api/payouts")
def payouts_api(request: Request, user=Depends(auth.require_admin), status: str = ""):
    return {"payouts": _payout_rows(status)}


@router.post("/admin/api/payouts/{payout_id}/retry")
def payout_retry(payout_id: str, request: Request, user=Depends(auth.require_admin)):
    try:
        result = settlement_tasks.retry_payout(payout_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail={"error": str(e)}) from e
    audit_log(action="PAYOUT_RETRY_REQUESTED", actor_id=user.id, actor_type="ADMIN",
              entity_type="payout", entity_id=payout_id)
    return result


@router.post("/admin/api/payouts/{payout_id}/approve")
def payout_approve(payout_id: str, request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        row = conn.execute(
            text("UPDATE payout_queue SET needs_approval = FALSE, approved_by = :u, status = 'PENDING',"
                 " updated_at = now() WHERE id = :id AND status = 'ON_HOLD' RETURNING id"),
            {"u": user.id, "id": payout_id},
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail={"error": "ERR_NOT_FOUND"})
    audit_log(action="PAYOUT_APPROVED", actor_id=user.id, actor_type="ADMIN",
              entity_type="payout", entity_id=payout_id,
              before_state={"status": "ON_HOLD"}, after_state={"status": "PENDING"})
    return {"ok": True}


@router.post("/admin/api/payouts/{payout_id}/hold")
def payout_hold(payout_id: str, request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        row = conn.execute(
            text("UPDATE payout_queue SET status = 'ON_HOLD', needs_approval = TRUE,"
                 " updated_at = now() WHERE id = :id AND status IN ('PENDING','PROCESSING')"
                 " RETURNING id"),
            {"id": payout_id},
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail={"error": "ERR_NOT_FOUND"})
    audit_log(action="PAYOUT_HELD", actor_id=user.id, actor_type="ADMIN",
              entity_type="payout", entity_id=payout_id, after_state={"status": "ON_HOLD"})
    return {"ok": True}


@router.post("/admin/api/payouts/pause")
def payouts_pause(request: Request, user=Depends(auth.require_admin)):
    set_setting("auto_payout_enabled", False, actor_id=user.id)
    return {"ok": True, "auto_payout_enabled": False}


@router.post("/admin/api/payouts/resume")
def payouts_resume(request: Request, user=Depends(auth.require_admin)):
    set_setting("auto_payout_enabled", True, actor_id=user.id)
    return {"ok": True, "auto_payout_enabled": True}


@router.get("/admin/api/groups")
def groups_api(request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        rows = conn.execute(text("SELECT * FROM savings_groups ORDER BY created_at DESC")).fetchall()
    return {"groups": [{
        "id": str(r.id), "name": r.name, "state": r.state, "visibility": r.visibility,
        "rule_hash": r.rule_hash, "current_cycle": r.current_cycle,
        "target_members": r.target_members,
    } for r in rows]}


@router.get("/admin/api/groups/{group_id}")
def group_api(group_id: str, request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        g = conn.execute(
            text("SELECT * FROM savings_groups WHERE id = :g"), {"g": group_id}
        ).fetchone()
        if not g:
            raise HTTPException(status_code=404, detail={"error": "ERR_NOT_FOUND"})
        members = conn.execute(
            text("SELECT m.*, u.full_name FROM group_memberships m"
                 " JOIN users u ON u.id = m.user_id WHERE m.group_id = :g"),
            {"g": group_id},
        ).fetchall()
    return {"group": {
        "id": str(g.id), "name": g.name, "state": g.state, "rule_hash": g.rule_hash,
        "contribution_amount_pesewas": g.contribution_amount_pesewas,
        "cadence_days": g.cadence_days, "deposit_policy": g.deposit_policy,
        "target_members": g.target_members, "current_cycle": g.current_cycle,
        "settled_payout_cycles": g.settled_payout_cycles,
    }, "members": [{
        "user_id": str(m.user_id), "full_name": m.full_name, "slot_number": m.slot_number,
        "member_state": m.member_state, "missed_post_payout_count": m.missed_post_payout_count,
        "missed_pre_payout_count": m.missed_pre_payout_count,
    } for m in members]}


@router.post("/admin/api/users/{user_id}/freeze")
def freeze_wallet(user_id: str, request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        conn.execute(text("UPDATE users SET wallet_frozen = TRUE WHERE id = :u"), {"u": user_id})
    audit_log(action="WALLET_FROZEN", actor_id=user.id, actor_type="ADMIN",
              entity_type="user", entity_id=user_id,
              before_state={"wallet_frozen": False}, after_state={"wallet_frozen": True})
    return {"ok": True}


@router.post("/admin/api/users/{user_id}/unfreeze")
def unfreeze_wallet(user_id: str, request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        conn.execute(text("UPDATE users SET wallet_frozen = FALSE WHERE id = :u"), {"u": user_id})
    audit_log(action="WALLET_UNFROZEN", actor_id=user.id, actor_type="ADMIN",
              entity_type="user", entity_id=user_id,
              before_state={"wallet_frozen": True}, after_state={"wallet_frozen": False})
    return {"ok": True}


class MerchantBody(BaseModel):
    name: str
    paystack_subaccount_code: str
    affiliate_split_bps: int


@router.get("/admin/api/merchants")
def merchants_api(request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        rows = conn.execute(text("SELECT * FROM partner_merchants ORDER BY created_at DESC")).fetchall()
    return {"merchants": [{
        "id": str(r.id), "name": r.name, "paystack_subaccount_code": r.paystack_subaccount_code,
        "affiliate_split_bps": r.affiliate_split_bps, "active": r.active,
    } for r in rows]}


@router.post("/admin/api/merchants", status_code=201)
def merchant_create(body: MerchantBody, request: Request, user=Depends(auth.require_admin)):
    if not 300 <= body.affiliate_split_bps <= 700:
        raise HTTPException(status_code=422,
                            detail={"error": "ERR_SPLIT_OUT_OF_RANGE", "detail": "300–700 bps (3%–7%)"})
    with get_engine().begin() as conn:
        row = conn.execute(
            text(
                "INSERT INTO partner_merchants (name, paystack_subaccount_code,"
                " affiliate_split_bps, created_at, updated_at)"
                " VALUES (:n, :c, :b, now(), now()) ON CONFLICT (paystack_subaccount_code)"
                " DO UPDATE SET name = :n, affiliate_split_bps = :b, updated_at = now()"
                " RETURNING id"
            ),
            {"n": body.name, "c": body.paystack_subaccount_code, "b": body.affiliate_split_bps},
        ).fetchone()
    audit_log(action="MERCHANT_SAVED", actor_id=user.id, actor_type="ADMIN",
              entity_type="partner_merchant", entity_id=str(row.id),
              after_state=body.model_dump())
    return {"merchant_id": str(row.id)}


@router.put("/admin/api/merchants/{merchant_id}")
def merchant_update(merchant_id: str, body: MerchantBody, request: Request,
                    user=Depends(auth.require_admin)):
    if not 300 <= body.affiliate_split_bps <= 700:
        raise HTTPException(status_code=422, detail={"error": "ERR_SPLIT_OUT_OF_RANGE"})
    with get_engine().begin() as conn:
        conn.execute(
            text(
                "UPDATE partner_merchants SET name = :n, paystack_subaccount_code = :c,"
                " affiliate_split_bps = :b, updated_at = now() WHERE id = :id"
            ),
            {"n": body.name, "c": body.paystack_subaccount_code, "b": body.affiliate_split_bps,
             "id": merchant_id},
        )
    audit_log(action="MERCHANT_SAVED", actor_id=user.id, actor_type="ADMIN",
              entity_type="partner_merchant", entity_id=merchant_id,
              after_state=body.model_dump())
    return {"ok": True}


@router.get("/admin/api/kyc")
def kyc_api(request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        rows = conn.execute(
            text("SELECT k.*, u.full_name FROM kyc_verifications k"
                 " JOIN users u ON u.id = k.user_id ORDER BY k.created_at DESC")
        ).fetchall()
    return {"kyc": [{
        "id": str(r.id), "user_full_name": r.full_name, "status": r.status,
        "ghana_card_hash": r.ghana_card_hash,
    } for r in rows]}


@router.post("/admin/api/kyc/{kyc_id}/approve")
def kyc_approve(kyc_id: str, request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE kyc_verifications SET status = 'APPROVED', reviewed_by = :u,"
                 " reviewed_at = now() WHERE id = :id"),
            {"u": user.id, "id": kyc_id},
        )
    audit_log(action="KYC_APPROVED", actor_id=user.id, actor_type="ADMIN",
              entity_type="kyc_verification", entity_id=kyc_id,
              after_state={"status": "APPROVED"})
    return {"ok": True}


@router.post("/admin/api/kyc/{kyc_id}/reject")
def kyc_reject(kyc_id: str, request: Request, user=Depends(auth.require_admin)):
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE kyc_verifications SET status = 'REJECTED', reviewed_by = :u,"
                 " reviewed_at = now() WHERE id = :id"),
            {"u": user.id, "id": kyc_id},
        )
    audit_log(action="KYC_REJECTED", actor_id=user.id, actor_type="ADMIN",
              entity_type="kyc_verification", entity_id=kyc_id,
              after_state={"status": "REJECTED"})
    return {"ok": True}


@router.get("/admin/api/audit")
def audit_api(request: Request, user=Depends(auth.require_admin),
              action: str = "", actor_id: str = "", frm: str = "", to: str = "",
              export: str = "", limit: int = 500):
    events = _audit_rows(action=action, actor_id=actor_id, frm=frm, to=to, limit=limit)
    if export == "csv":
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=[
            "id", "created_at", "action", "actor_type", "actor_label", "entity_type",
            "entity_id", "ip_address", "before_state", "after_state"])
        writer.writeheader()
        for e in events:
            writer.writerow({**e, "before_state": json.dumps(e.get("before_state")),
                             "after_state": json.dumps(e.get("after_state"))})
        return StreamingResponse(iter([buffer.getvalue()]), media_type="text/csv",
                                 headers={"Content-Disposition": "attachment; filename=riqtit-audit.csv"})
    if export == "json":
        return StreamingResponse(iter([json.dumps({"events": events}, default=str)]),
                                 media_type="application/json",
                                 headers={"Content-Disposition": "attachment; filename=riqtit-audit.json"})
    return {"events": events}


@router.post("/admin/api/reconciliation")
def reconciliation(request: Request, user=Depends(auth.require_admin)):
    t = ledger.telemetry_totals()
    try:
        client = paystack.PaystackClient()
        balances = client.balance()
        paystack_balance = int(next(
            (b.get("balance", 0) for b in balances if b.get("currency") == "GHS"), 0))
        delta = paystack_balance - t["escrow_float_pesewas"]
        result = {"ok": delta == 0, "paystack_balance_pesewas": paystack_balance,
                  "ledger_escrow_pesewas": t["escrow_float_pesewas"], "delta_pesewas": delta,
                  "message": "Balances match" if delta == 0 else f"Mismatch of {ghs(delta)}",
                  "checked_at": _now()}
    except paystack.PaystackError as e:
        result = {"ok": False, "paystack_balance_pesewas": 0,
                  "ledger_escrow_pesewas": t["escrow_float_pesewas"], "delta_pesewas": 0,
                  "message": f"Paystack error: {str(e)[:200]}", "checked_at": _now()}
    audit_log(action="RECONCILIATION_RUN", actor_id=user.id, actor_type="ADMIN",
              entity_type="reconciliation", entity_id="paystack", after_state=result)
    return result


# ------------------------------------------------------------- helpers
def _now():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


def _payout_count(status: str) -> int:
    with get_engine().begin() as conn:
        return conn.execute(
            text("SELECT COUNT(*) AS c FROM payout_queue WHERE status = :s"), {"s": status}
        ).fetchone().c


def _payout_rows(status: str = ""):
    query = (
        "SELECT p.*, u.full_name AS recipient_name FROM payout_queue p"
        " JOIN users u ON u.id = p.recipient_user_id"
    )
    params: dict = {}
    if status:
        query += " WHERE p.status = :s"
        params["s"] = status
    query += " ORDER BY p.created_at DESC LIMIT 200"
    with get_engine().begin() as conn:
        rows = conn.execute(text(query), params).fetchall()
    return [{
        "id": str(r.id), "group_id": str(r.group_id) if r.group_id else None,
        "recipient_name": r.recipient_name, "amount_pesewas": r.amount_pesewas,
        "fee_pesewas": r.fee_pesewas, "status": r.status,
        "needs_approval": r.needs_approval, "retry_count": r.retry_count,
        "last_error": r.last_error,
        "created_at": r.created_at.isoformat() if r.created_at else "",
    } for r in rows]


def _audit_rows(action: str = "", actor_id: str = "", frm: str = "", to: str = "",
                limit: int = 200):
    query = "SELECT a.*, u.full_name AS actor_name FROM audit_events a LEFT JOIN users u ON u.id = a.actor_id WHERE 1=1"
    params: dict = {}
    if action:
        query += " AND a.action ILIKE :action"
        params["action"] = f"%{action}%"
    if actor_id:
        query += " AND (CAST(a.actor_id AS TEXT) = :actor OR u.full_name ILIKE :actor_name)"
        params["actor"] = actor_id
        params["actor_name"] = f"%{actor_id}%"
    if frm:
        query += " AND a.created_at >= CAST(:frm AS TIMESTAMPTZ)"
        params["frm"] = frm
    if to:
        query += " AND a.created_at < CAST(:to AS TIMESTAMPTZ) + INTERVAL '1 day'"
        params["to"] = to
    query += " ORDER BY a.created_at DESC LIMIT :limit"
    params["limit"] = limit
    with get_engine().begin() as conn:
        rows = conn.execute(text(query), params).fetchall()
    return [{
        "id": r.id,
        "action": r.action,
        "actor_type": r.actor_type,
        "actor_label": r.actor_name or ("SYSTEM" if r.actor_type in ("SYSTEM", "PAYSTACK") else "—"),
        "entity_type": r.entity_type,
        "entity_id": r.entity_id,
        "ip_address": r.ip_address,
        "created_at": r.created_at.isoformat() if r.created_at else "",
        "before_state": r.before_state,
        "after_state": r.after_state,
    } for r in rows]
