"""§10 checklist: every penny balances; immutability and rule locks are
enforced by the DATABASE, not just the app."""
import uuid

import pytest
from sqlalchemy import text

from app import crypto, ledger
from app.db import get_engine
from app.settlement import engine as settlement_engine

from .conftest import complete_profile


def _mk_tx(group=None, amount=10_000):
    uid = str(uuid.uuid4())
    return [
        ledger.Entry(ledger.escrow(), "DEBIT", amount, "test", group),
        ledger.Entry(ledger.user_savings(uid), "CREDIT", amount, "test", group),
    ]


class TestLedger:
    def test_balanced_group_posts_and_derives_balance(self):
        uid = str(uuid.uuid4())
        escrow_before = ledger.balance(ledger.escrow())
        result = ledger.post_transaction(
            kind="GOAL_DEPOSIT",
            entries=[
                ledger.Entry(ledger.escrow(), "DEBIT", 5000, "t", None),
                ledger.Entry(ledger.user_savings(uid), "CREDIT", 5000, "t", None),
            ],
        )
        assert result["idempotent"] is False
        assert ledger.balance(ledger.user_savings(uid)) == 5000
        assert ledger.balance(ledger.escrow()) == escrow_before + 5000

    def test_unbalanced_group_rejected_in_app(self):
        with pytest.raises(ledger.LedgerError, match="ERR_UNBALANCED_LEDGER_GROUP"):
            ledger.post_transaction(
                kind="BAD",
                entries=[
                    ledger.Entry(ledger.escrow(), "DEBIT", 5000),
                    ledger.Entry(ledger.user_savings(str(uuid.uuid4())), "CREDIT", 4000),
                ],
            )

    def test_unbalanced_group_rejected_by_database(self):
        """Direct SQL insert bypassing the app service is still rejected at
        commit by the deferred constraint trigger."""
        with get_engine().begin() as conn:
            gid = str(uuid.uuid4())
            conn.execute(
                text("INSERT INTO transactions (id, kind, status, created_at)"
                     " VALUES (:id, 'RAW', 'COMPLETED', now())"),
                {"id": gid},
            )
            conn.execute(
                text("INSERT INTO ledger_entries (transaction_group_id, account_code, direction,"
                     " amount_pesewas, created_at) VALUES (:g, 'ESCROW', 'DEBIT', 100, now())"),
                {"g": gid},
            )
            with pytest.raises(Exception, match="ERR_UNBALANCED_LEDGER_GROUP"):
                conn.commit()

    def test_idempotency_key_replays_return_original(self):
        key = f"idem-{uuid.uuid4()}"
        first = ledger.post_transaction(kind="X", entries=_mk_tx(), idempotency_key=key)
        second = ledger.post_transaction(kind="X", entries=_mk_tx(), idempotency_key=key)
        assert first["idempotent"] is False
        assert second["idempotent"] is True
        assert first["transaction_group_id"] == second["transaction_group_id"]
        # Only one group was ever written.
        with get_engine().begin() as conn:
            count = conn.execute(
                text("SELECT COUNT(*) AS c FROM transactions WHERE idempotency_key = :k"),
                {"k": key},
            ).fetchone().c
        assert count == 1

    def test_ledger_update_fails_with_db_exception(self):
        with get_engine().begin() as conn:
            with pytest.raises(Exception, match="ERR_LEDGER_IMMUTABLE"):
                conn.execute(text("UPDATE ledger_entries SET amount_pesewas = 1 WHERE id = 1"))

    def test_ledger_delete_fails_with_db_exception(self):
        with get_engine().begin() as conn:
            with pytest.raises(Exception, match="ERR_LEDGER_IMMUTABLE"):
                conn.execute(text("DELETE FROM ledger_entries WHERE id = 1"))

    def test_revoke_removes_public_update_delete(self):
        with get_engine().begin() as conn:
            privileges = conn.execute(
                text("SELECT privilege_type FROM information_schema.role_table_grants"
                     " WHERE table_name = 'ledger_entries' AND grantee = 'PUBLIC'")
            ).fetchall()
        assert privileges == [], "PUBLIC must have no privileges on ledger_entries"

    def test_audit_events_immutable(self):
        from app.audit import audit_log

        audit_log(action="IMMUTABILITY_PROBE", actor_type="SYSTEM")
        with pytest.raises(Exception, match="ERR_AUDIT_IMMUTABLE"):
            with get_engine().begin() as conn:
                conn.execute(text("UPDATE audit_events SET action = 'tampered'"
                                  " WHERE action = 'IMMUTABILITY_PROBE'"))
        with pytest.raises(Exception, match="ERR_AUDIT_IMMUTABLE"):
            with get_engine().begin() as conn:
                conn.execute(text("DELETE FROM audit_events WHERE action = 'IMMUTABILITY_PROBE'"))


class TestEncryption:
    def test_secret_roundtrip(self):
        secret = "sk_test_" + uuid.uuid4().hex
        encrypted = crypto.encrypt_secret(secret)
        assert secret not in encrypted
        assert crypto.decrypt_secret(encrypted) == secret

    def test_jwt_key_derived_not_equal_master(self):
        assert crypto.jwt_signing_key() != crypto._master_key()
        assert len(crypto.jwt_signing_key()) == 32


class TestGroupGuards:
    def _make_group(self, user):
        complete_profile(user)
        result = user.post("/groups", json={
            "name": "Susu Circle", "visibility": "PRIVATE",
            "contribution_amount_pesewas": 5000, "cadence_days": 7,
            "deposit_policy": "DYNAMIC_SCALED", "target_members": 3,
        })
        assert result.status_code == 201, result.text
        return result.json()["group_id"]

    def test_rule_lock_blocks_changes_after_activation(self, user):
        group_id = self._make_group(user)
        result = user.post(f"/groups/{group_id}/activate")
        assert result.status_code == 200, result.text
        with get_engine().begin() as conn:
            with pytest.raises(Exception, match="ERR_ACTIVE_GROUP_RULES_LOCKED"):
                conn.execute(
                    text("UPDATE savings_groups SET contribution_amount_pesewas = 99999"
                         " WHERE id = :g"),
                    {"g": group_id},
                )

    def test_active_group_delete_forbidden(self, user):
        group_id = self._make_group(user)
        user.post(f"/groups/{group_id}/activate")
        with get_engine().begin() as conn:
            with pytest.raises(Exception, match="ERR_ACTIVE_GROUP_DELETE_FORBIDDEN"):
                conn.execute(text("DELETE FROM savings_groups WHERE id = :g"), {"g": group_id})

    def test_rule_hash_is_sha256_of_canonical_rules(self, user):
        group_id = self._make_group(user)
        result = user.post(f"/groups/{group_id}/activate").json()
        expected = settlement_engine.compute_rule_hash({
            "contribution_amount_pesewas": 5000,
            "cadence_days": 7,
            "deposit_policy": "DYNAMIC_SCALED",
            "target_members": 3,
            "payout_schedule": "ROTATIONAL",
            "visibility": "PRIVATE",
        })
        assert result["rule_hash"] == expected
