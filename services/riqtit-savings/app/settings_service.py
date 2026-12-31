"""Admin-first settings engine (spec §2.2).

Reads live from system_settings; secrets are AES-256-GCM encrypted on write
and never returned in plaintext (only '__SET__' markers). Every mutation
writes an immutable audit_events entry.
"""
import json
from datetime import datetime, timezone

from sqlalchemy import text

from . import crypto
from .audit import audit_log
from .db import get_engine

MASK = "__SET__"


def _row_to_value(row):
    vtype, vtext, vint, vjson, venc, is_secret = (
        row.value_type, row.value_text, row.value_int, row.value_json, row.value_encrypted, row.is_secret,
    )
    if vtype == "secret":
        return decrypt_setting_value(venc) if venc else None
    if vtype == "bool":
        return bool(vint)
    if vtype == "int":
        return vint
    if vtype == "json":
        return vjson
    return vtext


def get_setting(key: str, default=None):
    with get_engine().begin() as conn:
        row = conn.execute(
            text("SELECT * FROM system_settings WHERE key = :k"), {"k": key}
        ).fetchone()
    if not row:
        return default
    value = _row_to_value(row)
    return default if value is None else value


def get_secret(key: str, default=None):
    """Plaintext secret for internal use only (never serialized to clients)."""
    value = get_setting(key, None)
    return default if value is None else value


def all_settings(masked: bool = True):
    """Every setting as {key, value_type, value, is_secret, description, updated_at}."""
    out = []
    with get_engine().begin() as conn:
        rows = conn.execute(
            text("SELECT * FROM system_settings ORDER BY key")
        ).fetchall()
    for row in rows:
        value = _row_to_value(row)
        if masked and row.is_secret:
            value = MASK if value else ""
        if isinstance(value, (dict, list)):
            value = json.dumps(value)
        out.append(
            {
                "key": row.key,
                "value_type": row.value_type,
                "value": value,
                "is_secret": row.is_secret,
                "description": row.description,
                "updated_at": row.updated_at.isoformat() if row.updated_at else None,
            }
        )
    return out


def set_setting(key: str, value, *, actor_id=None, ip_address=None, user_agent=None):
    """Write one setting. Secrets (non-empty string to a secret key) are
    encrypted; passing an empty string to a set secret clears it."""
    with get_engine().begin() as conn:
        row = conn.execute(
            text("SELECT * FROM system_settings WHERE key = :k"), {"k": key}
        ).fetchone()
        if not row:
            raise KeyError(f"unknown setting: {key}")
        old_value = _row_to_value(row)
        old_display = ("__SET__" if old_value else "") if row.is_secret else old_value

        vtype = row.value_type
        if vtype == "secret":
            if not isinstance(value, str):
                raise ValueError("secret value must be a string")
            enc = crypto.encrypt_secret(value) if value else None
            conn.execute(
                text(
                    "UPDATE system_settings SET value_encrypted = :enc, value_text = '',"
                    " updated_by = :u, updated_at = now() WHERE key = :k"
                ),
                {"enc": enc, "u": actor_id, "k": key},
            )
            new_display = "__SET__" if value else ""
        elif vtype == "bool":
            conn.execute(
                text(
                    "UPDATE system_settings SET value_int = :v, updated_by = :u, updated_at = now()"
                    " WHERE key = :k"
                ),
                {"v": 1 if value in (True, "true", "1", 1) else 0, "u": actor_id, "k": key},
            )
            new_display = bool(value)
        elif vtype == "int":
            conn.execute(
                text(
                    "UPDATE system_settings SET value_int = :v, updated_by = :u, updated_at = now()"
                    " WHERE key = :k"
                ),
                {"v": int(value), "u": actor_id, "k": key},
            )
            new_display = int(value)
        elif vtype == "json":
            parsed = value if isinstance(value, (dict, list)) else json.loads(value)
            conn.execute(
                text(
                    "UPDATE system_settings SET value_json = CAST(:v AS JSONB),"
                    " updated_by = :u, updated_at = now() WHERE key = :k"
                ),
                {"v": json.dumps(parsed), "u": actor_id, "k": key},
            )
            new_display = parsed
        else:  # string
            if not isinstance(value, str):
                value = str(value)
            if key == "paystack_mode" and value not in ("TEST", "LIVE"):
                raise ValueError("paystack_mode must be TEST or LIVE")
            conn.execute(
                text(
                    "UPDATE system_settings SET value_text = :v, updated_by = :u, updated_at = now()"
                    " WHERE key = :k"
                ),
                {"v": value, "u": actor_id, "k": key},
            )
            new_display = value

    # Immutable audit trail: secret values are masked (spec §2.2).
    audit_log(
        action="SETTING_UPDATED",
        actor_id=actor_id,
        actor_type="ADMIN" if actor_id else "SYSTEM",
        entity_type="system_setting",
        entity_id=key,
        ip_address=ip_address,
        user_agent=user_agent,
        before_state={"key": key, "value": old_display},
        after_state={"key": key, "value": new_display},
    )


def decrypt_setting_value(payload):
    return crypto.decrypt_secret(payload)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)
