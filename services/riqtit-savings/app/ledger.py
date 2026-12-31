"""Double-entry append-only ledger (spec §5).

- Integer minor units only; no mutable balance columns anywhere.
- Every financial event inserts >= 2 rows sharing a transaction_group_id
  where SUM(DEBIT) == SUM(CREDIT) (enforced again by a deferred DB trigger).
- Idempotent by transactions.idempotency_key — replaying the same key
  returns the original group without inserting anything.
"""
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import text

from .db import get_engine, serialization_retry


class LedgerError(Exception):
    pass


@dataclass(frozen=True)
class Entry:
    account_code: str
    direction: str  # "DEBIT" | "CREDIT"
    amount_pesewas: int
    ref_type: str | None = None
    ref_id: str | None = None
    memo: str | None = None


def escrow() -> str:
    return "ESCROW"


def platform_revenue() -> str:
    return "PLATFORM_REVENUE"


def user_deposit(user_id: str, group_id: str) -> str:
    return f"USER_DEPOSIT:{user_id}:{group_id}"


def user_savings(user_id: str) -> str:
    return f"USER_SAVINGS:{user_id}"


def group_reserve(group_id: str) -> str:
    return f"GROUP_RESERVE:{group_id}"


def merchant(merchant_id: str) -> str:
    return f"MERCHANT:{merchant_id}"


def post_transaction(
    *,
    kind: str,
    entries: list[Entry],
    idempotency_key: str | None = None,
    external_ref: str | None = None,
    meta: dict | None = None,
    created_by=None,
) -> dict:
    """Insert one balanced transaction group. Returns
    {transaction_group_id, idempotent: bool}. Raises LedgerError when the
    entries do not balance."""
    debits = sum(e.amount_pesewas for e in entries if e.direction == "DEBIT")
    credits = sum(e.amount_pesewas for e in entries if e.direction == "CREDIT")
    if debits != credits:
        raise LedgerError(
            f"ERR_UNBALANCED_LEDGER_GROUP: debits={debits} credits={credits} kind={kind}"
        )
    if not entries:
        raise LedgerError("ERR_EMPTY_LEDGER_GROUP")

    group_id = str(uuid.uuid4())

    def _write(session):
        if idempotency_key:
            existing = session.execute(
                text("SELECT id FROM transactions WHERE idempotency_key = :k"),
                {"k": idempotency_key},
            ).fetchone()
            if existing:
                return {"transaction_group_id": str(existing.id), "idempotent": True}
        session.execute(
            text(
                "INSERT INTO transactions (id, kind, status, idempotency_key, external_ref,"
                " meta, created_by, created_at) VALUES (:id, :kind, 'COMPLETED', :k, :ref,"
                " CAST(:meta AS JSONB), :by, :ts)"
            ),
            {
                "id": group_id,
                "kind": kind,
                "k": idempotency_key,
                "ref": external_ref,
                "meta": _json(meta),
                "by": created_by,
                "ts": datetime.now(timezone.utc),
            },
        )
        for e in entries:
            session.execute(
                text(
                    "INSERT INTO ledger_entries"
                    " (transaction_group_id, account_code, direction, amount_pesewas,"
                    "  ref_type, ref_id, memo, created_by, created_at)"
                    " VALUES (:g, :acc, :dir, :amt, :rt, :ri, :memo, :by, :ts)"
                ),
                {
                    "g": group_id,
                    "acc": e.account_code,
                    "dir": e.direction,
                    "amt": e.amount_pesewas,
                    "rt": e.ref_type,
                    "ri": e.ref_id,
                    "memo": e.memo,
                    "by": created_by,
                    "ts": datetime.now(timezone.utc),
                },
            )
        return {"transaction_group_id": group_id, "idempotent": False}

    return serialization_retry(_write)


# Asset accounts are debit-normal (their balance is debits - credits);
# every other account is liability/revenue-normal (credits - debits).
ASSET_ACCOUNTS = {"ESCROW"}


def _sign(account_code: str) -> int:
    return -1 if account_code in ASSET_ACCOUNTS else 1


def balance(account_code: str) -> int:
    """Derived balance — never stored. Assets read debit-normal (money held);
    user/reserve/revenue accounts read credit-normal (what we owe/earned)."""
    with get_engine().begin() as conn:
        row = conn.execute(
            text(
                "SELECT COALESCE(SUM(CASE WHEN direction = 'CREDIT' THEN amount_pesewas"
                " ELSE -amount_pesewas END), 0) AS bal FROM ledger_entries"
                " WHERE account_code = :a"
            ),
            {"a": account_code},
        ).fetchone()
    return _sign(account_code) * int(row.bal)


def balances_by_prefix(prefix: str) -> dict[str, int]:
    """All account balances whose code starts with `prefix` (e.g. 'USER_DEPOSIT:')."""
    with get_engine().begin() as conn:
        rows = conn.execute(
            text(
                "SELECT account_code,"
                " COALESCE(SUM(CASE WHEN direction = 'CREDIT' THEN amount_pesewas"
                " ELSE -amount_pesewas END), 0) AS bal"
                " FROM ledger_entries WHERE account_code LIKE :p"
                " GROUP BY account_code"
            ),
            {"p": f"{prefix}%"},
        ).fetchall()
    return {r.account_code: _sign(r.account_code) * int(r.bal) for r in rows}


def telemetry_totals() -> dict:
    """Dashboard figures, all derived from the ledger."""
    deposits = balances_by_prefix("USER_DEPOSIT:")
    savings = balances_by_prefix("USER_SAVINGS:")
    reserves = balances_by_prefix("GROUP_RESERVE:")
    merchants = balances_by_prefix("MERCHANT:")
    escrow_bal = balance(escrow())
    revenue = balance(platform_revenue())
    # Display figures: positive balances only.
    locked = sum(v for v in deposits.values() if v > 0)
    available = sum(v for v in savings.values() if v > 0)
    reserve_total = sum(v for v in reserves.values() if v > 0)
    merchant_total = sum(v for v in merchants.values() if v > 0)
    # Zero-loss invariant (signed): the escrow asset equals the NET of all
    # liabilities. A cycle recipient temporarily carries a negative group
    # balance — they have received the pot and repay it through their future
    # contributions — so the reconciliation delta must net member balances
    # with their sign, exactly like a real ROSCA.
    net_liabilities = (
        sum(deposits.values()) + sum(savings.values())
        + sum(reserves.values()) + sum(merchants.values()) + revenue
    )
    return {
        "escrow_float_pesewas": escrow_bal,
        "locked_deposits_pesewas": locked,
        "available_deposits_pesewas": available,
        "platform_revenue_pesewas": revenue,
        "reserve_pesewas": reserve_total,
        "merchant_payable_pesewas": merchant_total,
        "reconciliation_delta_pesewas": escrow_bal - net_liabilities,
    }


def _json(v):
    import json

    return json.dumps(v, default=str) if v else None
