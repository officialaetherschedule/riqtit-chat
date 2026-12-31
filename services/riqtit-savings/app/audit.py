"""Append-only audit logging (spec §5.5): every user, admin, system,
webhook and cron action lands here. The table rejects UPDATE/DELETE."""
import json
from datetime import datetime, timezone

from sqlalchemy import text

from .db import get_engine


def audit_log(
    *,
    action: str,
    actor_id=None,
    actor_type: str = "USER",
    entity_type: str | None = None,
    entity_id: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    before_state=None,
    after_state=None,
) -> None:
    def _j(v):
        if v is None:
            return None
        if isinstance(v, (dict, list, int, float, bool, str)):
            return json.dumps(v, default=str)
        return json.dumps(v, default=str)

    with get_engine().begin() as conn:
        conn.execute(
            text(
                "INSERT INTO audit_events"
                " (actor_id, actor_type, action, entity_type, entity_id, ip_address,"
                "  user_agent, before_state, after_state, created_at)"
                " VALUES (:a, :at, :ac, :et, :ei, :ip, :ua,"
                "  CAST(:bs AS JSONB), CAST(:fs AS JSONB), :ts)"
            ),
            {
                "a": actor_id,
                "at": actor_type,
                "ac": action,
                "et": entity_type,
                "ei": entity_id,
                "ip": ip_address,
                "ua": user_agent,
                "bs": _j(before_state),
                "fs": _j(after_state),
                "ts": datetime.now(timezone.utc),
            },
        )
