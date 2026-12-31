"""§6.2/§10: the settlement state machine — deposits, misses, opt-outs,
reserves, fees — and every ledger group it produces balances."""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app import ledger
from app.db import get_engine
from app.settlement import engine

from .conftest import complete_profile


def _new_user(client, name):
    payload = {"chat_user_id": f"chat-{uuid.uuid4().hex[:8]}", "full_name": name,
               "email": f"{name.split()[0].lower()}@example.com"}
    response = client.post("/__test__/user", json=payload)
    user_id = response.json()["user_id"]
    _set_session(client, user_id, payload["chat_user_id"])
    complete_profile(client)
    return user_id, payload["chat_user_id"], client


def _set_session(client, user_id, chat_user_id, roles=None):
    from app import auth as auth_mod

    client.cookies.set(auth_mod.COOKIE_NAME,
                       auth_mod.create_session_token(user_id, chat_user_id, roles or []))


def _build_group(client, n_members=4, contribution=10000, policy="DYNAMIC_SCALED"):
    creator_id, creator_chat_id, creator = _new_user(client, "Creator Ama")
    create = creator.post("/groups", json={
        "name": f"Circle {uuid.uuid4().hex[:4]}", "visibility": "PRIVATE",
        "contribution_amount_pesewas": contribution, "cadence_days": 7,
        "deposit_policy": policy, "target_members": n_members,
    })
    group_id = create.json()["group_id"]
    member_ids = [creator_id]
    for i in range(n_members - 1):
        mid, _chat_id, mclient = _new_user(client, f"Member {i}")
        join = mclient.post(f"/groups/{group_id}/join")
        assert join.status_code == 200, join.text
        member_ids.append(mid)
    # All members share one TestClient: restore the creator's session before
    # calling the creator-only activation endpoint.
    _set_session(client, creator_id, creator_chat_id)
    activate = client.post(f"/groups/{group_id}/activate")
    assert activate.status_code == 200, activate.text
    return group_id, member_ids, creator, contribution, n_members


def _pin_fee_settings():
    """Settlement math tests pin the fee settings they assert against."""
    from app.settings_service import set_setting

    set_setting("platform_payout_fee_bps", 200)
    set_setting("group_reserve_buffer_bps", 100)
    set_setting("late_admin_fee_pesewas", 1000)


def _make_due(group_id, days=30):
    """Backdate the cycle window so the settlement worker considers it due."""
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE savings_groups SET cycle_started_at = now() - (:d || ' days')::interval"
                 " WHERE id = :g"),
            {"d": days, "g": group_id},
        )


def _fund_security_deposits(group_id, member_ids, client, contribution, n):
    """Pay each member's slot-scaled security deposit through the ledger the
    same way the webhook does."""
    for slot, uid in enumerate(member_ids, start=1):
        expected = int(contribution * engine.slot_multiplier(slot, n, "DYNAMIC_SCALED"))
        ledger.post_transaction(
            kind="SECURITY_DEPOSIT",
            entries=[
                ledger.Entry(ledger.escrow(), "DEBIT", expected, "security_deposit", group_id),
                ledger.Entry(ledger.user_deposit(uid, group_id), "CREDIT", expected,
                             "security_deposit", group_id),
            ],
            idempotency_key=f"test-deposit:{group_id}:{uid}",
        )


def _pay_cycle(group_id, cycle, member_ids, contribution, skip=()):
    for uid in member_ids:
        if uid in skip:
            continue
        engine.record_contribution(
            group_id=group_id, user_id=uid, cycle=cycle, amount_pesewas=contribution,
            idempotency_key=f"test-contrib:{group_id}:{cycle}:{uid}",
        )


class TestSettlement:
    def test_happy_path_cycle_payout_balances_and_fees(self, client):
        _pin_fee_settings()
        group_id, members, creator, contribution, n = _build_group(client)
        _fund_security_deposits(group_id, members, client, contribution, n)
        _pay_cycle(group_id, 1, members, contribution, skip={members[0]})

        _make_due(group_id)
        report = engine.settle_group_cycle(group_id=group_id)
        assert report["cycle"] == 1
        pot = contribution * n
        fee = pot * 200 // 10000  # 2% default platform fee
        # The recipient (slot 1) got the pot minus fee queued for transfer
        from sqlalchemy import text as t

        with get_engine().begin() as conn:
            row = conn.execute(
                t("SELECT amount_pesewas, fee_pesewas, status FROM payout_queue"
                  " WHERE group_id = :g AND cycle = 1"), {"g": group_id}
            ).fetchone()
        assert row is not None
        assert int(row.amount_pesewas) == pot - fee
        assert int(row.fee_pesewas) == fee
        # Escrow asset equals all liabilities (zero-loss invariant)
        totals = ledger.telemetry_totals()
        assert totals["reconciliation_delta_pesewas"] == 0

    def test_pre_payout_first_miss_covered_from_deposit(self, client):
        group_id, members, creator, contribution, n = _build_group(client)
        _fund_security_deposits(group_id, members, client, contribution, n)
        skip = {members[1]}
        _pay_cycle(group_id, 1, members, contribution, skip=skip)

        _make_due(group_id)
        report = engine.settle_group_cycle(group_id=group_id)
        assert any(m["user_id"] == members[1] and m.get("covered") for m in report["missed_pre"])
        with get_engine().begin() as conn:
            state = conn.execute(
                text("SELECT member_state, missed_pre_payout_count FROM group_memberships"
                     " WHERE group_id = :g AND user_id = :u"),
                {"g": group_id, "u": members[1]},
            ).fetchone()
        assert state.member_state == "WARNING_DELINQUENT"
        assert state.missed_pre_payout_count == 1
        # their deposit paid the contribution: balance dropped by it
        # (the recipient was credited in the same group)
        totals = ledger.telemetry_totals()
        assert totals["reconciliation_delta_pesewas"] == 0

    def test_post_payout_miss_charges_fee_and_reduces_trust(self, client, monkeypatch):
        group_id, members, creator, contribution, n = _build_group(client)
        _fund_security_deposits(group_id, members, client, contribution, n)
        _pay_cycle(group_id, 1, members, contribution, skip={members[0]})
        _make_due(group_id)
        engine.settle_group_cycle(group_id=group_id)  # cycle 1 settled (payout to slot 1)

        # cycle 2: member 2 misses again but payout already happened in cycle 1?
        # Post-payout miss path = the recipient was paid; simulate by settling cycle 2
        # with member 2 missing while marked as post-payout miss via direct state set.
        monkeypatch.setattr(engine, "_replenish_via_authorization", lambda *a, **k: None)
        with get_engine().begin() as conn:
            conn.execute(
                text("UPDATE group_memberships SET missed_post_payout_count = 0,"
                     " member_state = 'ACTIVE' WHERE group_id = :g AND user_id = :u"),
                {"g": group_id, "u": members[2]},
            )
        _pay_cycle(group_id, 2, members, contribution, skip={members[2]})
        # Force the post-payout branch: pretend cycle >= target (payout already out)
        with get_engine().begin() as conn:
            conn.execute(text("UPDATE savings_groups SET current_cycle = :c WHERE id = :g"),
                         {"c": n, "g": group_id})
        _make_due(group_id, days=60)
        report = engine.settle_group_cycle(group_id=group_id)
        assert any(m["user_id"] == members[2] and m.get("charged")
                   for m in report["missed_post"])
        with get_engine().begin() as conn:
            trust = conn.execute(text("SELECT trust_score FROM users WHERE id = :u"),
                                 {"u": members[2]}).fetchone().trust_score
        assert trust == 85  # 100 − 15
        totals = ledger.telemetry_totals()
        assert totals["reconciliation_delta_pesewas"] == 0

    def test_second_post_payout_miss_defaults_and_freezes(self, client, monkeypatch):
        group_id, members, creator, contribution, n = _build_group(client)
        _fund_security_deposits(group_id, members, client, contribution, n)
        monkeypatch.setattr(engine, "_replenish_via_authorization", lambda *a, **k: None)
        delinquent = members[2]
        with get_engine().begin() as conn:
            conn.execute(
                text("UPDATE group_memberships SET missed_post_payout_count = 1,"
                     " member_state = 'ACTIVE' WHERE group_id = :g AND user_id = :u"),
                {"g": group_id, "u": delinquent},
            )
            conn.execute(text("UPDATE users SET ghana_card_hash = :h WHERE id = :u"),
                         {"h": "hash-" + uuid.uuid4().hex, "u": delinquent})
        _pay_cycle(group_id, 1, members, contribution, skip={delinquent, members[0]})
        with get_engine().begin() as conn:
            conn.execute(text("UPDATE savings_groups SET current_cycle = :c WHERE id = :g"),
                         {"c": n, "g": group_id})
        _make_due(group_id, days=60)
        report = engine.settle_group_cycle(group_id=group_id)
        assert any(d["user_id"] == delinquent and d["state"] == "OPTED_OUT_DEFAULT"
                   for d in report["defaults"])
        with get_engine().begin() as conn:
            row = conn.execute(text("SELECT trust_score, wallet_frozen FROM users WHERE id = :u"),
                               {"u": delinquent}).fetchone()
        assert row.trust_score == 0
        assert row.wallet_frozen is True
        # swept: their group deposit balance is zero
        assert ledger.balance(ledger.user_deposit(delinquent, group_id)) == 0
        totals = ledger.telemetry_totals()
        assert totals["reconciliation_delta_pesewas"] == 0

    def test_reserve_buffer_accrues_and_group_completes(self, client):
        group_id, members, creator, contribution, n = _build_group(client, n_members=2)
        _fund_security_deposits(group_id, members, client, contribution, n)
        # cycle 1: recipient = slot 1 = members[0]
        _pay_cycle(group_id, 1, members, contribution, skip={members[0]})
        _make_due(group_id)
        engine.settle_group_cycle(group_id=group_id)
        assert ledger.balance(ledger.group_reserve(group_id)) > 0
        # cycle 2: recipient = slot 2 = members[1]
        _pay_cycle(group_id, 2, members, contribution, skip={members[1]})
        _make_due(group_id)
        report = engine.settle_group_cycle(group_id=group_id)
        assert report.get("completed") is True
        with get_engine().begin() as conn:
            state = conn.execute(text("SELECT state, settled_payout_cycles FROM savings_groups"
                                      " WHERE id = :g"), {"g": group_id}).fetchone()
        assert state.state == "COMPLETED"
        assert state.settled_payout_cycles == 2
        # reserve refunded equally → group reserve back to (near) zero
        assert abs(ledger.balance(ledger.group_reserve(group_id))) < contribution
        totals = ledger.telemetry_totals()
        assert totals["reconciliation_delta_pesewas"] == 0

    def test_slot_multipliers(self, client):
        # 6 members: slots 1-2 early (2.5x), 3-4 middle (1.5x), 5-6 late (1.0x)
        assert engine.slot_multiplier(1, 6, "DYNAMIC_SCALED") == 2.5
        assert engine.slot_multiplier(3, 6, "DYNAMIC_SCALED") == 1.5
        assert engine.slot_multiplier(6, 6, "DYNAMIC_SCALED") == 1.0
        assert engine.slot_multiplier(4, 6, "FLAT_1X") == 1.0
