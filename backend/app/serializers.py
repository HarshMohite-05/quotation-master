"""Plain-JSON views of core models. Internal fields (password hashes, vendor costs) never leave."""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from decimal import Decimal


def jsonable(value):
    if is_dataclass(value):
        value = asdict(value)
    if isinstance(value, dict):
        return {k: jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def user(u) -> dict:
    from config.settings import roles
    from services.permissions import has_permission

    permissions = sorted(roles().get(u.role, {}).get("permissions", []))
    return {
        "id": u.id, "employee_id": u.employee_id, "email": u.email, "full_name": u.full_name,
        "role": u.role, "city": u.city, "is_active": u.is_active,
        "must_set_password": u.must_set_password,
        "permissions": [p for p in permissions if has_permission(u, p)],
    }


def customer(c) -> dict | None:
    return jsonable(c) if c else None


def quotation(q) -> dict:
    return jsonable(q)
