
from sqlalchemy.orm import Session

from backend.database.models import AuditLog


def log_audit_event(
    db: Session,
    action: str,
    user_id: int | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    details: str | None = None,
    commit: bool = True,
) -> AuditLog | None:
    """Persist a non-sensitive security or administrative audit log entry."""
    try:
        entry = AuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id is not None else None,
            details=details,
        )
        db.add(entry)
        if commit:
            db.commit()
            db.refresh(entry)
        return entry
    except Exception as exc:  # noqa: BLE001 - Audit logging must not break the primary request
        if commit:
            db.rollback()
        print(f"Warning: failed to record audit event {action!r}: {type(exc).__name__}")
        return None
