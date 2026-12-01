from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import insert, or_, select, update

from database.connection import transaction
from database.tables import users
from models.user import User


def get_by_login(identifier: str) -> Optional[User]:
    ident = identifier.strip().lower()
    with transaction() as conn:
        row = conn.execute(
            select(users).where(
                or_(users.c.email == ident, users.c.employee_id == identifier.strip().upper())
            )
        ).first()
    return User.from_row(row) if row else None


def get_by_id(user_id: int) -> Optional[User]:
    with transaction() as conn:
        row = conn.execute(select(users).where(users.c.id == user_id)).first()
    return User.from_row(row) if row else None


def list_all() -> list[User]:
    with transaction() as conn:
        rows = conn.execute(select(users).order_by(users.c.full_name)).all()
    return [User.from_row(r) for r in rows]


def create(*, employee_id: str, email: str, full_name: str, role: str = "employee",
           city: str | None = None, password_hash: str | None = None) -> int:
    with transaction() as conn:
        res = conn.execute(insert(users).values(
            employee_id=employee_id.strip().upper(),
            email=email.strip().lower(),
            full_name=full_name.strip(),
            role=role, city=city,
            password_hash=password_hash,
            must_set_password=password_hash is None,
        ))
    return res.inserted_primary_key[0]


def set_password_hash(user_id: int, password_hash: str) -> None:
    with transaction() as conn:
        conn.execute(update(users).where(users.c.id == user_id).values(
            password_hash=password_hash, must_set_password=False,
            failed_attempts=0, locked_until=None))


def record_failure(user_id: int, attempts: int, locked_until: datetime | None) -> None:
    with transaction() as conn:
        conn.execute(update(users).where(users.c.id == user_id).values(
            failed_attempts=attempts, locked_until=locked_until))


def reset_failures(user_id: int) -> None:
    record_failure(user_id, 0, None)


def set_active(user_id: int, active: bool) -> None:
    with transaction() as conn:
        conn.execute(update(users).where(users.c.id == user_id).values(is_active=active))
