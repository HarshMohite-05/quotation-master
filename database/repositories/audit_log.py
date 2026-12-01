from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy import desc, insert, select

from database.connection import transaction
from database.tables import audit_log, users


def record(
    action: str,
    user_id: int | None = None,
    entity: str | None = None,
    entity_id: Any = None,
    details: dict | None = None,
) -> None:
    with transaction() as conn:
        conn.execute(
            insert(audit_log).values(
                user_id=user_id,
                action=action,
                entity=entity,
                entity_id=str(entity_id) if entity_id is not None else None,
                details=json.dumps(details) if details else None,
            )
        )


def list_logs(
    limit: int = 100,
    offset: int = 0,
    user_id: Optional[int] = None,
    action: Optional[str] = None,
    entity: Optional[str] = None,
) -> list[dict]:
    stmt = (
        select(audit_log, users.c.full_name.label("user_name"), users.c.email.label("user_email"))
        .outerjoin(users, audit_log.c.user_id == users.c.id)
        .order_by(desc(audit_log.c.created_at))
    )
    if user_id:
        stmt = stmt.where(audit_log.c.user_id == user_id)
    if action:
        stmt = stmt.where(audit_log.c.action == action)
    if entity:
        stmt = stmt.where(audit_log.c.entity == entity)

    stmt = stmt.limit(limit).offset(offset)
    with transaction() as conn:
        rows = conn.execute(stmt).all()
    return [dict(r._mapping) for r in rows]
