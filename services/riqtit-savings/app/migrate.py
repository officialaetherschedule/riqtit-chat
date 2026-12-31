"""Applies db/schema.sql idempotently and seeds default system_settings."""
from pathlib import Path

from sqlalchemy import text

from .db import get_engine

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "db" / "schema.sql"

# Default settings (spec §2.2) — every one editable live from the Admin
# Control Plane; sensitive values are stored AES-256-GCM encrypted.
DEFAULT_SETTINGS: list[tuple[str, str, object, bool, str]] = [
    ("paystack_mode", "string", "TEST", False, "Paystack mode: TEST or LIVE"),
    ("paystack_public_key", "secret", "", True, "Paystack public key (pk_test_… / pk_live_…)"),
    ("paystack_secret_key", "secret", "", True, "Paystack secret key (sk_test_… / sk_live_…)"),
    ("paystack_webhook_secret", "secret", "", True, "Paystack webhook signing secret (whsec_…)"),
    ("bridge_webhook_secret", "secret", "", True, "Shared HMAC-SHA256 secret with the chat bridge app"),
    ("bridge_app_id", "string", "870575fb-6e8a-4639-9bcc-b136792da234", False,
     "Installed id of the Riqtit Bridge app on the chat server (its app API mounts under this id)"),
    ("auto_payout_enabled", "bool", True, False, "Global auto-payout switch"),
    ("payout_schedule_mode", "string", "INSTANT_ON_POT_FULL", False,
     "INSTANT_ON_POT_FULL | SCHEDULED_TIME_GMT | MANUAL_ADMIN_APPROVAL_ABOVE_THRESHOLD"),
    ("manual_approval_threshold_pesewas", "int", 5_000_000, False,
     "Single payouts above this require admin approval (default GHS 50,000)"),
    ("settlement_cutoff_utc", "string", "23:59", False, "Daily settlement cutoff (HH:MM UTC)"),
    ("grace_period_hours", "int", 24, False, "Grace period before a missed payment is acted on"),
    ("platform_payout_fee_bps", "int", 200, False, "Platform payout fee in basis points (200 = 2.00%)"),
    ("group_reserve_buffer_bps", "int", 100, False, "Per-cycle group reserve buffer (100 = 1.00%)"),
    ("late_admin_fee_pesewas", "int", 1000, False, "Late admin fee after a post-payout miss (GHS 10.00)"),
    ("pre_payout_early_exit_penalty_bps", "int", 1000, False, "Early-exit penalty (1000 = 10.00%)"),
    ("instant_payout_express_fee_pesewas", "int", 1000, False, "Optional express fee for instant payouts (GHS 10.00)"),
    ("slot_deposit_multipliers", "json", {"early": 2.5, "middle": 1.5, "late": 1.0}, False,
     "Security-deposit multipliers by slot band"),
    ("public_groups_enabled", "bool", True, False, "Feature flag: public rotating groups"),
    ("private_groups_enabled", "bool", True, False, "Feature flag: private rotating groups"),
    ("individual_savings_enabled", "bool", True, False, "Feature flag: individual goal savings"),
]

MIGRATION_VERSION = "001"


def run_migrations() -> None:
    engine = get_engine()
    schema = SCHEMA_PATH.read_text()
    with engine.begin() as conn:
        conn.execute(text(schema))
        # The schema.sql above is written idempotently; record the version.
        conn.execute(
            text(
                "INSERT INTO schema_migrations (version) VALUES (:v) "
                "ON CONFLICT (version) DO NOTHING"
            ),
            {"v": MIGRATION_VERSION},
        )
        # Seed defaults only when the key does not exist yet.
        for key, vtype, value, is_secret, description in DEFAULT_SETTINGS:
            exists = conn.execute(
                text("SELECT 1 FROM system_settings WHERE key = :k"), {"k": key}
            ).fetchone()
            if exists:
                continue
            if vtype == "string":
                conn.execute(
                    text(
                        "INSERT INTO system_settings (key, value_type, value_text, is_secret, description)"
                        " VALUES (:k, 'string', :v, :s, :d)"
                    ),
                    {"k": key, "v": value, "s": is_secret, "d": description},
                )
            elif vtype == "int":
                conn.execute(
                    text(
                        "INSERT INTO system_settings (key, value_type, value_int, is_secret, description)"
                        " VALUES (:k, 'int', :v, :s, :d)"
                    ),
                    {"k": key, "v": value, "s": is_secret, "d": description},
                )
            elif vtype == "bool":
                conn.execute(
                    text(
                        "INSERT INTO system_settings (key, value_type, value_int, is_secret, description)"
                        " VALUES (:k, 'bool', :v, :s, :d)"
                    ),
                    {"k": key, "v": 1 if value else 0, "s": is_secret, "d": description},
                )
            elif vtype == "json":
                import json

                conn.execute(
                    text(
                        "INSERT INTO system_settings (key, value_type, value_json, is_secret, description)"
                        " VALUES (:k, 'json', CAST(:v AS JSONB), :s, :d)"
                    ),
                    {"k": key, "v": json.dumps(value), "s": is_secret, "d": description},
                )
            elif vtype == "secret":
                conn.execute(
                    text(
                        "INSERT INTO system_settings (key, value_type, value_text, is_secret, description)"
                        " VALUES (:k, 'secret', '', :s, :d)"
                    ),
                    {"k": key, "s": is_secret, "d": description},
                )


def set_secret_raw(conn, key: str, encrypted: str) -> None:
    conn.execute(
        text(
            "UPDATE system_settings SET value_encrypted = :enc, value_text = '', updated_at = now()"
            " WHERE key = :k"
        ),
        {"enc": encrypted, "k": key},
    )
