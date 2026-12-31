"""Group lifecycle + settlement engine (spec §6).

All money moves through app.ledger (double-entry, idempotent). The engine
never touches the chat platform's MongoDB — receipts are posted over the
signed bridge API.
"""
import hashlib
import json
import math
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from .. import ledger
from ..audit import audit_log
from ..db import get_engine, serialization_retry
from ..receipt_poster import post_receipt
from ..settings_service import get_setting


# ----------------------------------------------------------------- helpers
def compute_rule_hash(rules: dict) -> str:
    canonical = json.dumps(rules, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


def slot_band(slot: int, target_members: int) -> str:
    third = max(1, math.ceil(target_members / 3))
    if slot <= third:
        return "early"
    if slot <= 2 * third:
        return "middle"
    return "late"


def slot_multiplier(slot: int, target_members: int, deposit_policy: str) -> float:
    if deposit_policy == "FLAT_1X":
        return 1.0
    multipliers = get_setting("slot_deposit_multipliers", {"early": 2.5, "middle": 1.5, "late": 1.0})
    return float(multipliers[slot_band(slot, target_members)])


def security_deposit_pesewas(slot: int, target_members: int, deposit_policy: str, contribution: int) -> int:
    return int(contribution * slot_multiplier(slot, target_members, deposit_policy))


def _get_group(conn, group_id: str):
    return conn.execute(
        text("SELECT * FROM savings_groups WHERE id = :g"), {"g": group_id}
    ).fetchone()


# ---------------------------------------------------------------- lifecycle
def create_group(
    *,
    creator_user_id: str,
    name: str,
    visibility: str,
    contribution_amount_pesewas: int,
    cadence_days: int,
    deposit_policy: str,
    target_members: int,
    room_id: str | None = None,
    description: str | None = None,
) -> dict:
    if visibility == "PUBLIC" and not get_setting("public_groups_enabled", True):
        raise ValueError("public groups are disabled")
    if visibility == "PRIVATE" and not get_setting("private_groups_enabled", True):
        raise ValueError("private groups are disabled")
    if contribution_amount_pesewas <= 0 or cadence_days < 1 or not 2 <= target_members <= 100:
        raise ValueError("invalid group rules")

    def _write(session):
        row = session.execute(
            text(
                "INSERT INTO savings_groups (name, description, visibility, state,"
                " contribution_amount_pesewas, cadence_days, deposit_policy, target_members,"
                " payout_schedule, room_id, created_by, created_at, updated_at)"
                " VALUES (:n, :d, :v, 'DRAFT', :c, :cd, :dp, :tm, 'ROTATIONAL', :r, :u, now(), now())"
                " RETURNING id"
            ),
            {
                "n": name, "d": description, "v": visibility, "c": contribution_amount_pesewas,
                "cd": cadence_days, "dp": deposit_policy, "tm": target_members,
                "r": room_id, "u": creator_user_id,
            },
        ).fetchone()
        group_id = str(row.id)
        join_group(group_id=group_id, user_id=creator_user_id, session=session)
        session.execute(
            text("UPDATE savings_groups SET created_by = :u, room_id = :r WHERE id = :g"),
            {"u": creator_user_id, "r": room_id, "g": group_id},
        )
        return {"group_id": group_id}

    result = serialization_retry(_write)
    audit_log(
        action="GROUP_CREATED",
        actor_id=creator_user_id,
        entity_type="savings_group",
        entity_id=result["group_id"],
        after_state={"name": name, "visibility": visibility, "contribution_pesewas": contribution_amount_pesewas},
    )
    return result


def join_group(*, group_id: str, user_id: str, session=None, room_id: str | None = None) -> dict:
    def _write(s):
        group = _get_group(s, group_id)
        if not group:
            raise ValueError("ERR_NOT_FOUND")
        if group.state not in ("DRAFT", "FUNDING_LOCK"):
            raise ValueError("group is not open for joining")
        if group.visibility == "PUBLIC":
            row = s.execute(
                text("SELECT ghana_card_hash FROM users WHERE id = :u"), {"u": user_id}
            ).fetchone()
            if row and row.ghana_card_hash:
                banned = s.execute(
                    text("SELECT 1 FROM public_group_blacklist WHERE ghana_card_hash = :h"),
                    {"h": row.ghana_card_hash},
                ).fetchone()
                if banned:
                    raise ValueError("ERR_BLACKLISTED_FROM_PUBLIC_GROUPS")
        count = s.execute(
            text("SELECT COUNT(*) AS c FROM group_memberships WHERE group_id = :g"),
            {"g": group_id},
        ).fetchone().c
        if count >= group.target_members:
            raise ValueError("group is full")
        slot = count + 1
        deposit = security_deposit_pesewas(slot, group.target_members, group.deposit_policy,
                                           group.contribution_amount_pesewas)
        s.execute(
            text(
                "INSERT INTO group_memberships (group_id, user_id, slot_number,"
                " security_deposit_pesewas, member_state, joined_at)"
                " VALUES (:g, :u, :s, :d, 'ACTIVE', now())"
            ),
            {"g": group_id, "u": user_id, "s": slot, "d": deposit},
        )
        if room_id:
            s.execute(text("UPDATE savings_groups SET room_id = :r WHERE id = :g"),
                      {"r": room_id, "g": group_id})
        return {"slot_number": slot, "security_deposit_pesewas": deposit}

    if session is not None:
        return _write(session)
    result = serialization_retry(_write)
    audit_log(
        action="GROUP_JOINED", actor_id=user_id, entity_type="savings_group", entity_id=group_id,
        after_state=result,
    )
    return result


def activate_group(*, group_id: str, actor_user_id: str) -> dict:
    """FUNDING_LOCK/DRAFT → ACTIVE. Computes and stores the rule_hash proof,
    locks the rules (DB trigger), posts the GROUP_ACTIVATED receipt (spec §6.1)."""
    def _write(session):
        group = _get_group(session, group_id)
        if not group:
            raise ValueError("ERR_NOT_FOUND")
        if str(group.created_by) != actor_user_id:
            raise PermissionError("only the creator can activate")
        if group.state == "ACTIVE":
            return {"group_id": group_id, "state": "ACTIVE", "rule_hash": group.rule_hash}
        if group.state not in ("DRAFT", "FUNDING_LOCK"):
            raise ValueError(f"cannot activate from state {group.state}")
        rules = {
            "contribution_amount_pesewas": group.contribution_amount_pesewas,
            "cadence_days": group.cadence_days,
            "deposit_policy": group.deposit_policy,
            "target_members": group.target_members,
            "payout_schedule": group.payout_schedule,
            "visibility": group.visibility,
        }
        rule_hash = compute_rule_hash(rules)
        session.execute(
            text(
                "UPDATE savings_groups SET state = 'ACTIVE', rule_hash = :h, current_cycle = 1,"
                " cycle_started_at = now() WHERE id = :g"
            ),
            {"h": rule_hash, "g": group_id},
        )
        return {"group_id": group_id, "state": "ACTIVE", "rule_hash": rule_hash, "rules": rules,
                "room_id": group.room_id}

    result = serialization_retry(_write)
    audit_log(
        action="GROUP_ACTIVATED", actor_id=actor_user_id, entity_type="savings_group",
        entity_id=group_id, after_state={"rule_hash": result["rule_hash"], "state": "ACTIVE"},
    )
    post_receipt(
        type="GROUP_ACTIVATED",
        group_id=group_id,
        room_id=result.get("room_id"),
        rule_hash=result["rule_hash"],
        rules=result["rules"],
        fields=[
            {"label": "State", "value": "ACTIVE — rules locked"},
            {"label": "Contribution", "value": f"GHS {result['rules']['contribution_amount_pesewas'] / 100:.2f}"},
            {"label": "Cadence", "value": f"every {result['rules']['cadence_days']} day(s)"},
            {"label": "Members", "value": str(result["rules"]["target_members"])},
            {"label": "Visibility", "value": result["rules"]["visibility"]},
        ],
    )
    return result


# -------------------------------------------------------------- settlement
def record_contribution(
    *,
    group_id: str,
    user_id: str,
    cycle: int,
    amount_pesewas: int,
    external_ref: str | None = None,
    idempotency_key: str | None = None,
) -> dict:
    """Webhook path for a successful contribution (spec §6). Credits the
    member, records the cycle payment, posts CONTRIBUTION_PAID."""
    ledger.post_transaction(
        kind="CONTRIBUTION",
        entries=[
            ledger.Entry(ledger.escrow(), "DEBIT", amount_pesewas, "contribution", group_id),
            ledger.Entry(ledger.user_deposit(user_id, group_id), "CREDIT", amount_pesewas,
                         "contribution", group_id),
        ],
        idempotency_key=idempotency_key,
        external_ref=external_ref,
        meta={"group_id": group_id, "cycle": cycle},
    )
    with get_engine().begin() as conn:
        conn.execute(
            text(
                "INSERT INTO cycle_contributions (group_id, cycle, user_id, amount_pesewas, source)"
                " VALUES (:g, :c, :u, :a, 'PAYSTACK')"
                " ON CONFLICT (group_id, cycle, user_id) DO NOTHING"
            ),
            {"g": group_id, "c": cycle, "u": user_id, "a": amount_pesewas},
        )
        conn.execute(
            text("UPDATE group_memberships SET paid_contribution_count = paid_contribution_count + 1"
                 " WHERE group_id = :g AND user_id = :u"),
            {"g": group_id, "u": user_id},
        )
        group = _get_group(conn, group_id)
        conn.execute(
            text("UPDATE cycle_contributions SET amount_pesewas = :a WHERE group_id = :g AND cycle = :c AND user_id = :u"),
            {"a": amount_pesewas, "g": group_id, "c": cycle, "u": user_id},
        )
        room_id = group.room_id if group else None
    audit_log(
        action="CONTRIBUTION_PAID", actor_id=user_id, actor_type="USER",
        entity_type="savings_group", entity_id=group_id,
        after_state={"cycle": cycle, "amount_pesewas": amount_pesewas},
    )
    post_receipt(
        type="CONTRIBUTION_PAID",
        group_id=group_id,
        room_id=room_id,
        actor_user_id=_chat_user_id(user_id),
        fields=[
            {"label": "Cycle", "value": str(cycle)},
            {"label": "Amount", "value": f"GHS {amount_pesewas / 100:.2f}"},
        ],
    )
    return {"ok": True}


def settle_due_groups(now: datetime | None = None) -> list[dict]:
    """Celery entrypoint: settle every ACTIVE group whose cycle window elapsed."""
    now = now or datetime.now(timezone.utc)
    grace = timedelta(hours=int(get_setting("grace_period_hours", 24)))
    with get_engine().begin() as conn:
        rows = conn.execute(text("SELECT id FROM savings_groups WHERE state = 'ACTIVE'")).fetchall()
    results = []
    for row in rows:
        try:
            results.append(settle_group_cycle(group_id=str(row.id), now=now, grace=grace))
        except Exception as e:  # noqa: BLE001
            audit_log(action="SETTLEMENT_ERROR", actor_type="SYSTEM",
                      entity_type="savings_group", entity_id=str(row.id),
                      after_state={"error": str(e)})
            results.append({"group_id": str(row.id), "error": str(e)})
    return results


def settle_group_cycle(*, group_id: str, now: datetime | None = None,
                       grace: timedelta | None = None) -> dict:
    """One cycle of the settlement worker (spec §6.2)."""
    now = now or datetime.now(timezone.utc)
    grace = grace or timedelta(hours=int(get_setting("grace_period_hours", 24)))
    with get_engine().begin() as conn:
        group = _get_group(conn, group_id)
        if not group or group.state != "ACTIVE":
            return {"group_id": group_id, "skipped": "not active"}
        cycle = group.current_cycle
        if group.cycle_started_at and now < group.cycle_started_at.replace(tzinfo=timezone.utc) + timedelta(days=group.cadence_days) + grace:
            return {"group_id": group_id, "skipped": "cycle not due"}

    members = _active_members(group_id)
    target = group.target_members
    contribution = group.contribution_amount_pesewas
    recipient_row = _member_by_slot(group_id, cycle)
    late_fee = int(get_setting("late_admin_fee_pesewas", 1000))
    buffer_bps = int(get_setting("group_reserve_buffer_bps", 100))
    report = {"group_id": group_id, "cycle": cycle, "covered": [], "missed_pre": [],
              "missed_post": [], "defaults": [], "payout": None}

    for m in members:
        paid = _has_paid(group_id, cycle, m.user_id)
        if paid:
            continue
        if recipient_row is not None and m.user_id == str(recipient_row.user_id):
            continue  # the recipient of this cycle owes no contribution
        if recipient_row is None or cycle < target:
            # Payout for this cycle has not been disbursed yet → pre-payout miss
            miss_count = m.missed_pre_payout_count
            if miss_count == 0:
                _cover_from_deposit(group_id, m, cycle, contribution, recipient_row)
                _set_member_state(group_id, m.user_id, "WARNING_DELINQUENT",
                                  missed_pre_payout_count=miss_count + 1)
                report["missed_pre"].append({"user_id": str(m.user_id), "covered": True})
            else:
                _opt_out_pre_payout(group_id, m)
                report["defaults"].append({"user_id": str(m.user_id), "state": "OPTED_OUT_PRE_PAYOUT"})
        else:
            # Post-payout miss handling
            miss_count = m.missed_post_payout_count
            if miss_count == 0:
                _post_payout_first_miss(group_id, m, cycle, contribution, late_fee, recipient_row)
                report["missed_post"].append({"user_id": str(m.user_id), "charged": True})
            else:
                _opt_out_default(group_id, m)
                report["defaults"].append({"user_id": str(m.user_id), "state": "OPTED_OUT_DEFAULT"})

    # Reserve buffer on this cycle's paid contributions
    if buffer_bps > 0:
        for m in members:
            if _has_paid(group_id, cycle, m.user_id):
                buffer_amt = contribution * buffer_bps // 10000
                if buffer_amt > 0:
                    ledger.post_transaction(
                        kind="RESERVE_BUFFER",
                        entries=[
                            ledger.Entry(ledger.user_deposit(str(m.user_id), group_id), "DEBIT", buffer_amt,
                                         "reserve_buffer", group_id),
                            ledger.Entry(ledger.group_reserve(group_id), "CREDIT", buffer_amt,
                                         "reserve_buffer", group_id),
                        ],
                        idempotency_key=f"reserve:{group_id}:{cycle}:{m.user_id}",
                        meta={"cycle": cycle},
                    )

    # Payout for the cycle's recipient
    payout = None
    if recipient_row is not None and recipient_row.member_state in ("ACTIVE", "WARNING_DELINQUENT"):
        payout = _disburse_cycle_payout(group_id, cycle, recipient_row, contribution, target)
        report["payout"] = payout

    # Advance or complete
    if cycle >= target:
        _complete_group(group_id)
        report["completed"] = True
    else:
        with get_engine().begin() as conn:
            conn.execute(
                text("UPDATE savings_groups SET current_cycle = :c, cycle_started_at = now(),"
                     " settled_payout_cycles = settled_payout_cycles + 1 WHERE id = :g"),
                {"c": cycle + 1, "g": group_id},
            )
    audit_log(action="CYCLE_SETTLED", actor_type="SYSTEM", entity_type="savings_group",
              entity_id=group_id, after_state=report)
    return report


# ------------------------------------------------------------- internals
def _active_members(group_id):
    with get_engine().begin() as conn:
        return conn.execute(
            text("SELECT * FROM group_memberships WHERE group_id = :g"
                 " AND member_state IN ('ACTIVE', 'WARNING_DELINQUENT')"),
            {"g": group_id},
        ).fetchall()


def _member_by_slot(group_id, slot):
    with get_engine().begin() as conn:
        return conn.execute(
            text("SELECT * FROM group_memberships WHERE group_id = :g AND slot_number = :s"),
            {"g": group_id, "s": slot},
        ).fetchone()


def _has_paid(group_id, cycle, user_id) -> bool:
    with get_engine().begin() as conn:
        row = conn.execute(
            text("SELECT 1 FROM cycle_contributions WHERE group_id = :g AND cycle = :c AND user_id = :u"),
            {"g": group_id, "c": cycle, "u": user_id},
        ).fetchone()
    return row is not None


def _set_member_state(group_id, user_id, state, *, missed_pre_payout_count=None,
                      missed_post_payout_count=None):
    with get_engine().begin() as conn:
        if missed_pre_payout_count is not None:
            conn.execute(
                text("UPDATE group_memberships SET member_state = :s, missed_pre_payout_count = :m"
                     " WHERE group_id = :g AND user_id = :u"),
                {"s": state, "m": missed_pre_payout_count, "g": group_id, "u": user_id},
            )
        elif missed_post_payout_count is not None:
            conn.execute(
                text("UPDATE group_memberships SET member_state = :s, missed_post_payout_count = :m"
                     " WHERE group_id = :g AND user_id = :u"),
                {"s": state, "m": missed_post_payout_count, "g": group_id, "u": user_id},
            )
        else:
            conn.execute(
                text("UPDATE group_memberships SET member_state = :s, left_at = now()"
                     " WHERE group_id = :g AND user_id = :u"),
                {"s": state, "g": group_id, "u": user_id},
            )


def _adjust_trust(user_id, delta):
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE users SET trust_score = GREATEST(0, LEAST(100, trust_score + :d)) WHERE id = :u"),
            {"d": delta, "u": user_id},
        )


def _chat_user_id(user_id):
    with get_engine().begin() as conn:
        row = conn.execute(text("SELECT chat_user_id FROM users WHERE id = :u"), {"u": user_id}).fetchone()
    return row.chat_user_id if row else None


def _room_id(group_id):
    with get_engine().begin() as conn:
        return _get_group(conn, group_id).room_id


def _cover_from_deposit(group_id, member, cycle, contribution, recipient_row):
    """Pre-payout 1st miss: the deposit funds this cycle's contribution
    (direct member→recipient transfer keeps the ledger exact)."""
    if recipient_row is None:
        return
    donor = str(member.user_id)
    recipient = str(recipient_row.user_id)
    ledger.post_transaction(
        kind="DEPOSIT_COVER",
        entries=[
            ledger.Entry(ledger.user_deposit(donor, group_id), "DEBIT", contribution,
                         "deposit_cover", group_id),
            ledger.Entry(ledger.user_deposit(recipient, group_id), "CREDIT", contribution,
                         "deposit_cover", group_id),
        ],
        idempotency_key=f"cover:{group_id}:{cycle}:{donor}",
        meta={"cycle": cycle, "covered_from": "USER_LOCKED_DEPOSIT"},
    )
    with get_engine().begin() as conn:
        conn.execute(
            text("INSERT INTO cycle_contributions (group_id, cycle, user_id, amount_pesewas, source)"
                 " VALUES (:g, :c, :u, :a, 'DEPOSIT_COVER')"
                 " ON CONFLICT (group_id, cycle, user_id) DO NOTHING"),
            {"g": group_id, "c": cycle, "u": donor, "a": contribution},
        )
    post_receipt(
        type="DEPOSIT_DEDUCTED",
        group_id=group_id,
        room_id=_room_id(group_id),
        actor_user_id=_chat_user_id(donor),
        fields=[
            {"label": "Cycle", "value": str(cycle)},
            {"label": "Covered from security deposit", "value": f"GHS {contribution / 100:.2f}"},
            {"label": "Member state", "value": "WARNING_DELINQUENT"},
        ],
    )


def _post_payout_first_miss(group_id, member, cycle, contribution, late_fee, recipient_row):
    """Post-payout 1st miss: contribution + late fee deducted from the locked
    deposit; trust −15; Paystack authorization charge to replenish."""
    donor = str(member.user_id)
    recipient = str(recipient_row.user_id) if recipient_row is not None else None
    entries = [
        ledger.Entry(ledger.user_deposit(donor, group_id), "DEBIT", contribution + late_fee,
                     "late_contribution", group_id),
        ledger.Entry(ledger.platform_revenue(), "CREDIT", late_fee, "late_admin_fee", group_id),
    ]
    if recipient:
        entries.append(
            ledger.Entry(ledger.user_deposit(recipient, group_id), "CREDIT", contribution,
                         "late_contribution", group_id)
        )
    else:
        entries.append(
            ledger.Entry(ledger.group_reserve(group_id), "CREDIT", contribution,
                         "late_contribution", group_id)
        )
    ledger.post_transaction(
        kind="LATE_CONTRIBUTION",
        entries=entries,
        idempotency_key=f"late:{group_id}:{cycle}:{donor}",
        meta={"cycle": cycle, "late_admin_fee_pesewas": late_fee},
    )
    _adjust_trust(donor, -15)
    _set_member_state(group_id, donor, "ACTIVE", missed_post_payout_count=member.missed_post_payout_count + 1)
    audit_log(
        action="MISSED_PAYMENT_POST_PAYOUT", actor_id=donor, actor_type="SYSTEM",
        entity_type="savings_group", entity_id=group_id,
        after_state={"cycle": cycle, "trust_score_delta": -15, "late_fee_pesewas": late_fee},
    )
    _replenish_via_authorization(group_id, donor, contribution + late_fee)
    post_receipt(
        type="DEPOSIT_DEDUCTED",
        group_id=group_id,
        room_id=_room_id(group_id),
        actor_user_id=_chat_user_id(donor),
        fields=[
            {"label": "Missed contribution", "value": f"GHS {contribution / 100:.2f}"},
            {"label": "Late admin fee", "value": f"GHS {late_fee / 100:.2f}"},
            {"label": "Trust score", "value": "−15"},
        ],
    )


def _replenish_via_authorization(group_id, user_id, amount):
    """Best-effort charge of the saved Paystack authorization to replenish
    the deposit (spec §6.2). Failures are recorded, never fatal."""
    from .. import paystack
    try:
        with get_engine().begin() as conn:
            row = conn.execute(
                text("SELECT email, phone_e164, full_name FROM users WHERE id = :u"), {"u": user_id}
            ).fetchone()
            auth = conn.execute(
                text("SELECT meta->>'authorization_code' AS code FROM transactions"
                     " WHERE kind IN ('CONTRIBUTION', 'GOAL_DEPOSIT', 'SECURITY_DEPOSIT')"
                     " AND created_by = :u AND meta ? 'authorization_code'"
                     " ORDER BY created_at DESC LIMIT 1"),
                {"u": user_id},
            ).fetchone()
        if not auth or not auth.code:
            audit_log(action="REPLENISH_SKIPPED", actor_id=user_id, actor_type="SYSTEM",
                      entity_type="savings_group", entity_id=group_id,
                      after_state={"reason": "no saved authorization"})
            return
        client = paystack.PaystackClient()
        ref = paystack.new_reference("replenish")
        client.charge_authorization(
            email=row.email or "member@riqtit.chat",
            authorization_code=auth.code,
            amount_pesewas=amount,
            reference=ref,
            metadata={"purpose": "DEPOSIT_REPLENISH", "group_id": group_id, "user_id": user_id},
        )
        audit_log(action="REPLENISH_CHARGE_INITIATED", actor_id=user_id, actor_type="SYSTEM",
                  entity_type="savings_group", entity_id=group_id,
                  after_state={"reference": ref, "amount_pesewas": amount})
    except Exception as e:  # noqa: BLE001
        audit_log(action="REPLENISH_FAILED", actor_id=user_id, actor_type="SYSTEM",
                  entity_type="savings_group", entity_id=group_id,
                  after_state={"error": str(e)})


def _opt_out_default(group_id, member):
    """Post-payout 2nd consecutive miss → OPTED_OUT_DEFAULT (spec §6.2):
    sweep the remaining deposit to the group reserve, trust = 0, freeze the
    wallet, blacklist the Ghana Card hash from public groups, open takeover."""
    user_id = str(member.user_id)
    remaining = ledger.balance(ledger.user_deposit(user_id, group_id))
    if remaining > 0:
        ledger.post_transaction(
            kind="DEFAULT_SWEEP",
            entries=[
                ledger.Entry(ledger.user_deposit(user_id, group_id), "DEBIT", remaining,
                             "default_sweep", group_id),
                ledger.Entry(ledger.group_reserve(group_id), "CREDIT", remaining,
                             "default_sweep", group_id),
            ],
            idempotency_key=f"sweep:{group_id}:{user_id}",
            meta={"member_state": "OPTED_OUT_DEFAULT"},
        )
    _set_member_state(group_id, user_id, "OPTED_OUT_DEFAULT")
    _adjust_trust(user_id, -1000)  # clamps to 0
    with get_engine().begin() as conn:
        conn.execute(text("UPDATE users SET wallet_frozen = TRUE WHERE id = :u"), {"u": user_id})
        row = conn.execute(text("SELECT ghana_card_hash FROM users WHERE id = :u"), {"u": user_id}).fetchone()
        if row and row.ghana_card_hash:
            conn.execute(
                text("INSERT INTO public_group_blacklist (user_id, ghana_card_hash, reason)"
                     " VALUES (:u, :h, 'consecutive post-payout default')"
                     " ON CONFLICT (ghana_card_hash) DO NOTHING"),
                {"u": user_id, "h": row.ghana_card_hash},
            )
        conn.execute(
            text("UPDATE group_memberships SET member_state = 'REPLACED', left_at = now()"
                 " WHERE group_id = :g AND user_id = :u AND member_state = 'OPTED_OUT_DEFAULT'"),
            {"g": group_id, "u": user_id},
        )
        conn.execute(
            text("INSERT INTO slot_takeover_waitlist (group_id, user_id, position, created_at)"
                 " SELECT :g, :u, COALESCE(MAX(position), 0) + 1, now()"
                 " FROM slot_takeover_waitlist WHERE group_id = :g"
                 " ON CONFLICT (group_id, user_id) DO NOTHING"),
            {"g": group_id, "u": user_id},
        )
    audit_log(action="MEMBER_DEFAULTED", actor_id=user_id, actor_type="SYSTEM",
              entity_type="savings_group", entity_id=group_id,
              after_state={"member_state": "OPTED_OUT_DEFAULT", "swept_pesewas": max(0, remaining),
                           "wallet_frozen": True, "trust_score": 0})
    post_receipt(
        type="MEMBER_OPTED_OUT",
        group_id=group_id,
        room_id=_room_id(group_id),
        actor_user_id=_chat_user_id(user_id),
        fields=[
            {"label": "Member state", "value": "OPTED_OUT_DEFAULT"},
            {"label": "Swept to group reserve", "value": f"GHS {max(0, remaining) / 100:.2f}"},
            {"label": "Wallet", "value": "FROZEN"},
            {"label": "Trust score", "value": "0"},
        ],
    )


def _opt_out_pre_payout(group_id, member):
    """Pre-payout 2nd consecutive miss → OPTED_OUT_PRE_PAYOUT. The refund of
    (paid contributions + remaining deposit) − penalty is paid out on slot
    replacement or completion (spec §6.2)."""
    user_id = str(member.user_id)
    _set_member_state(group_id, user_id, "OPTED_OUT_PRE_PAYOUT")
    penalty_bps = int(get_setting("pre_payout_early_exit_penalty_bps", 1000))
    paid_amount = member.paid_contribution_count
    group = None
    with get_engine().begin() as conn:
        group = _get_group(conn, group_id)
        conn.execute(
            text("INSERT INTO slot_takeover_waitlist (group_id, user_id, position, created_at)"
                 " SELECT :g, :u, COALESCE(MAX(position), 0) + 1, now()"
                 " FROM slot_takeover_waitlist WHERE group_id = :g"
                 " ON CONFLICT (group_id, user_id) DO NOTHING"),
            {"g": group_id, "u": user_id},
        )
    audit_log(action="MEMBER_OPTED_OUT_PRE_PAYOUT", actor_id=user_id, actor_type="SYSTEM",
              entity_type="savings_group", entity_id=group_id,
              after_state={"penalty_bps": penalty_bps, "paid_cycles": paid_amount,
                           "group": str(group.id) if group else None})
    post_receipt(
        type="MEMBER_OPTED_OUT",
        group_id=group_id,
        room_id=_room_id(group_id),
        actor_user_id=_chat_user_id(user_id),
        fields=[
            {"label": "Member state", "value": "OPTED_OUT_PRE_PAYOUT"},
            {"label": "Early-exit penalty", "value": f"{penalty_bps / 100:.2f}%"},
            {"label": "Refund", "value": "Paid on slot replacement or completion"},
        ],
    )


def _disburse_cycle_payout(group_id, cycle, recipient_row, contribution, target) -> dict:
    """Create the payout for the cycle's recipient. The pot is N×contribution
    minus the platform fee; ledger debits the recipient's group balance."""
    fee_bps = int(get_setting("platform_payout_fee_bps", 200))
    pot = contribution * target
    fee = pot * fee_bps // 10000
    amount = pot - fee
    recipient = str(recipient_row.user_id)
    ledger.post_transaction(
        kind="PAYOUT_PRINCIPAL",
        entries=[
            ledger.Entry(ledger.user_deposit(recipient, group_id), "DEBIT", pot,
                         "payout", group_id),
            ledger.Entry(ledger.escrow(), "CREDIT", amount, "payout", group_id),
            ledger.Entry(ledger.platform_revenue(), "CREDIT", fee, "payout_fee", group_id),
        ],
        idempotency_key=f"payout:{group_id}:{cycle}",
        meta={"cycle": cycle, "pot_pesewas": pot, "fee_pesewas": fee},
    )
    threshold = int(get_setting("manual_approval_threshold_pesewas", 5_000_000))
    mode = get_setting("payout_schedule_mode", "INSTANT_ON_POT_FULL")
    needs_approval = amount >= threshold or mode == "MANUAL_ADMIN_APPROVAL_ABOVE_THRESHOLD"
    with get_engine().begin() as conn:
        row = conn.execute(
            text("SELECT full_name FROM users WHERE id = :u"), {"u": recipient}
        ).fetchone()
        existing = conn.execute(
            text("SELECT id FROM payout_queue WHERE group_id = :g AND cycle = :c"
                 " AND status NOT IN ('CANCELLED')"),
            {"g": group_id, "c": cycle},
        ).fetchone()
        if existing:
            return {"payout_id": str(existing.id), "idempotent": True}
        conn.execute(
            text(
                "INSERT INTO payout_queue (group_id, cycle, recipient_user_id, amount_pesewas,"
                " fee_pesewas, status, needs_approval, idempotency_key, created_at, updated_at)"
                " VALUES (:g, :c, :u, :a, :f, :s, :na, :k, now(), now())"
            ),
            {
                "g": group_id, "c": cycle, "u": recipient, "a": amount, "f": fee,
                "s": "ON_HOLD" if needs_approval else "PENDING",
                "na": needs_approval, "k": f"payout:{group_id}:{cycle}",
            },
        )
    audit_log(action="PAYOUT_QUEUED", actor_type="SYSTEM", entity_type="payout",
              entity_id=f"{group_id}:{cycle}",
              after_state={"recipient": recipient, "amount_pesewas": amount,
                           "fee_pesewas": fee, "needs_approval": needs_approval})
    post_receipt(
        type="PAYOUT_DISBURSED",
        group_id=group_id,
        room_id=_room_id(group_id),
        actor_user_id=_chat_user_id(recipient),
        fields=[
            {"label": "Cycle", "value": str(cycle)},
            {"label": "Payout", "value": f"GHS {amount / 100:.2f}"},
            {"label": "Platform fee", "value": f"GHS {fee / 100:.2f}"},
            {"label": "Recipient", "value": row.full_name if row else ""},
            {"label": "Status", "value": "ON_HOLD — admin approval" if needs_approval else "QUEUED for transfer"},
        ],
    )
    return {"amount_pesewas": amount, "fee_pesewas": fee, "needs_approval": needs_approval}


def _complete_group(group_id):
    """COMPLETED: refund the group reserve equally to surviving members and
    settle any pending pre-payout opt-out refunds (penalty to the reserve)."""
    with get_engine().begin() as conn:
        group = _get_group(conn, group_id)
        survivors = conn.execute(
            text("SELECT user_id FROM group_memberships WHERE group_id = :g"
                 " AND member_state IN ('ACTIVE', 'WARNING_DELINQUENT', 'OPTED_OUT_PRE_PAYOUT')"),
            {"g": group_id},
        ).fetchall()
        conn.execute(
            text("UPDATE savings_groups SET state = 'COMPLETED',"
                 " settled_payout_cycles = target_members, cycle_started_at = NULL WHERE id = :g"),
            {"g": group_id},
        )
    reserve = ledger.balance(ledger.group_reserve(group_id))
    penalty_bps = int(get_setting("pre_payout_early_exit_penalty_bps", 1000))
    if survivors and reserve > 0:
        share = reserve // len(survivors)
        for row in survivors:
            if share > 0:
                ledger.post_transaction(
                    kind="RESERVE_REFUND",
                    entries=[
                        ledger.Entry(ledger.group_reserve(group_id), "DEBIT", share,
                                     "reserve_refund", group_id),
                        ledger.Entry(ledger.user_deposit(str(row.user_id), group_id), "CREDIT", share,
                                     "reserve_refund", group_id),
                    ],
                    idempotency_key=f"reserve_refund:{group_id}:{row.user_id}",
                )
    # Pre-payout opt-out refunds: (paid contributions + remaining balance) − penalty
    for row in survivors:
        user_id = str(row.user_id)
        member = None
        with get_engine().begin() as conn:
            member = conn.execute(
                text("SELECT * FROM group_memberships WHERE group_id = :g AND user_id = :u"),
                {"g": group_id, "u": user_id},
            ).fetchone()
        if member is None or member.member_state != "OPTED_OUT_PRE_PAYOUT":
            continue
        bal = ledger.balance(ledger.user_deposit(user_id, group_id))
        if bal <= 0:
            continue
        penalty = bal * penalty_bps // 10000
        refund = bal - penalty
        ledger.post_transaction(
            kind="EARLY_EXIT_REFUND",
            entries=[
                ledger.Entry(ledger.user_deposit(user_id, group_id), "DEBIT", bal,
                             "early_exit_refund", group_id),
                ledger.Entry(ledger.group_reserve(group_id), "CREDIT", penalty,
                             "early_exit_penalty", group_id),
                ledger.Entry(ledger.escrow(), "CREDIT", refund, "early_exit_refund", group_id),
            ],
            idempotency_key=f"exit_refund:{group_id}:{user_id}",
        )
        _enqueue_cash_out(group_id, user_id, refund, "Early-exit refund")
    audit_log(action="GROUP_COMPLETED", actor_type="SYSTEM", entity_type="savings_group",
              entity_id=group_id, after_state={"state": "COMPLETED"})


def _enqueue_cash_out(group_id, user_id, amount, reason):
    with get_engine().begin() as conn:
        conn.execute(
            text(
                "INSERT INTO payout_queue (group_id, recipient_user_id, amount_pesewas, fee_pesewas,"
                " status, idempotency_key, created_at, updated_at)"
                " VALUES (:g, :u, :a, 0, 'PENDING', :k, now(), now())"
                " ON CONFLICT (idempotency_key) DO NOTHING"
            ),
            {"g": group_id, "u": user_id, "a": amount,
             "k": f"cashout:{group_id}:{user_id}:{reason}"},
        )
