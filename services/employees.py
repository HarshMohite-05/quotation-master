from __future__ import annotations

import csv
import io
from typing import Optional

from database.repositories import audit_log, users as users_repo
from models.user import User
from services.authentication import hash_password, validate_new_password
from services.permissions import require


def create_employee(
    actor: User,
    *,
    employee_id: str,
    email: str,
    full_name: str,
    role: str = "employee",
    city: Optional[str] = None,
    password: Optional[str] = None,
) -> int:
    require(actor, "admin.employees")
    pwd_hash = None
    if password:
        validate_new_password(password)
        pwd_hash = hash_password(password)

    user_id = users_repo.create(
        employee_id=employee_id,
        email=email,
        full_name=full_name,
        role=role,
        city=city,
        password_hash=pwd_hash,
    )
    audit_log.record(
        "employee_created",
        actor.id,
        entity="user",
        entity_id=user_id,
        details={"employee_id": employee_id, "email": email, "role": role},
    )
    return user_id


def set_employee_status(actor: User, user_id: int, active: bool) -> None:
    require(actor, "admin.employees")
    users_repo.set_active(user_id, active)
    audit_log.record(
        "employee_status_changed",
        actor.id,
        entity="user",
        entity_id=user_id,
        details={"is_active": active},
    )


def reset_employee_password(actor: User, user_id: int, new_password: str) -> None:
    require(actor, "admin.employees")
    validate_new_password(new_password)
    users_repo.set_password_hash(user_id, hash_password(new_password))
    audit_log.record(
        "admin_password_reset",
        actor.id,
        entity="user",
        entity_id=user_id,
    )


def list_employees() -> list[User]:
    return users_repo.list_all()


def import_employees_from_csv(actor: User, csv_content: str | bytes) -> tuple[int, list[str]]:
    require(actor, "admin.employees")
    if isinstance(csv_content, bytes):
        text = csv_content.decode("utf-8-sig", errors="replace")
    else:
        text = csv_content

    reader = csv.DictReader(io.StringIO(text))
    created_count = 0
    errors = []

    for row_idx, row in enumerate(reader, start=2):
        emp_id = row.get("employee_id", "").strip().upper()
        email = row.get("email", "").strip().lower()
        full_name = row.get("full_name", "").strip()
        role = row.get("role", "employee").strip().lower() or "employee"
        city = row.get("city", "").strip() or None

        if not emp_id or not email or not full_name:
            errors.append(f"Row {row_idx}: Missing required fields (employee_id, email, full_name).")
            continue

        existing = users_repo.get_by_login(email) or users_repo.get_by_login(emp_id)
        if existing:
            errors.append(f"Row {row_idx}: User {email} or {emp_id} already exists.")
            continue

        try:
            users_repo.create(
                employee_id=emp_id,
                email=email,
                full_name=full_name,
                role=role,
                city=city,
                password_hash=None,
            )
            created_count += 1
        except Exception as e:
            errors.append(f"Row {row_idx}: Error creating {email}: {e}")

    audit_log.record(
        "employees_imported_csv",
        actor.id,
        details={"created": created_count, "errors_count": len(errors)},
    )
    return created_count, errors
