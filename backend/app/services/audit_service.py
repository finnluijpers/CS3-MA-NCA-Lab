import re
from typing import Any

from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.enums import Outcome

_SENSITIVE_KEY = re.compile(r"(?i)pass|secret|token|credential|key")
_MAX_VALUE_LEN = 300


def sanitize_detail(detail: dict[str, Any] | None) -> dict[str, Any] | None:
    """Drop anything that looks like a secret and cap value sizes before storing."""
    if not detail:
        return None
    clean: dict[str, Any] = {}
    for key, value in detail.items():
        if _SENSITIVE_KEY.search(key):
            continue
        clean[key] = value[:_MAX_VALUE_LEN] if isinstance(value, str) else value
    return clean


def record(
    db: Session,
    *,
    actor: str,
    action: str,
    target_type: str,
    target_id: str | None,
    outcome: Outcome,
    detail: dict[str, Any] | None = None,
) -> AuditLog:
    """Adds an audit row to the session. The caller commits, so the entry is written
    atomically with the state change it describes."""
    entry = AuditLog(
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=target_id,
        outcome=outcome,
        detail=sanitize_detail(detail),
    )
    db.add(entry)
    return entry
