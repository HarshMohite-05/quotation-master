from __future__ import annotations

from typing import Optional

from sqlalchemy import desc, func, insert, or_, select, update

from database.connection import transaction
from database.tables import customers, quotation_revisions, quotations, users
from models.quotation import Quotation


def get_by_id(quotation_id: int) -> Optional[Quotation]:
    with transaction() as conn:
        row = conn.execute(select(quotations).where(quotations.c.id == quotation_id)).first()
    return Quotation.from_row(row) if row else None


def get_by_number(quotation_number: str) -> Optional[Quotation]:
    with transaction() as conn:
        row = conn.execute(
            select(quotations).where(quotations.c.quotation_number == quotation_number.strip())
        ).first()
    return Quotation.from_row(row) if row else None


def create(
    *,
    quotation_number: str,
    quotation_format: str,
    city: str,
    customer_id: Optional[int] = None,
    project_id: Optional[int] = None,
    subject: Optional[str] = None,
    current_revision_number: int = 0,
    status: str = "Draft",
    created_by: Optional[int] = None,
) -> int:
    with transaction() as conn:
        res = conn.execute(
            insert(quotations).values(
                quotation_number=quotation_number.strip(),
                quotation_format=quotation_format.strip(),
                city=city.strip().lower(),
                customer_id=customer_id,
                project_id=project_id,
                subject=subject.strip() if subject else None,
                current_revision_number=current_revision_number,
                status=status,
                created_by=created_by,
                updated_by=created_by,
                is_archived=False,
                version=1,
            )
        )
    return res.inserted_primary_key[0]


def update_quotation(quotation_id: int, expected_version: Optional[int] = None, **values) -> bool:
    """Updates quotation fields with optimistic locking support."""
    with transaction() as conn:
        stmt = update(quotations).where(quotations.c.id == quotation_id)
        if expected_version is not None:
            stmt = stmt.where(quotations.c.version == expected_version)
            values["version"] = expected_version + 1
        res = conn.execute(stmt.values(**values))
        return res.rowcount > 0


def update_status(quotation_id: int, status: str, updated_by: Optional[int] = None) -> None:
    with transaction() as conn:
        conn.execute(
            update(quotations)
            .where(quotations.c.id == quotation_id)
            .values(status=status, updated_by=updated_by)
        )


def set_current_revision(quotation_id: int, revision_number: int, updated_by: Optional[int] = None) -> None:
    with transaction() as conn:
        conn.execute(
            update(quotations)
            .where(quotations.c.id == quotation_id)
            .values(current_revision_number=revision_number, updated_by=updated_by)
        )


def list_quotations(
    *,
    search: Optional[str] = None,
    quotation_format: Optional[str] = None,
    city: Optional[str] = None,
    status: Optional[str] = None,
    user_id: Optional[int] = None,
    include_archived: bool = False,
    limit: int = 100,
    offset: int = 0,
) -> list[dict]:
    """Returns quotation summary rows joined with customer and creator info."""
    stmt = (
        select(
            quotations,
            customers.c.company_name.label("customer_name"),
            customers.c.city.label("customer_city"),
            users.c.full_name.label("created_by_name"),
        )
        .outerjoin(customers, quotations.c.customer_id == customers.c.id)
        .outerjoin(users, quotations.c.created_by == users.c.id)
        .order_by(desc(quotations.c.updated_at))
    )

    if not include_archived:
        stmt = stmt.where(quotations.c.is_archived == False)
    if quotation_format:
        stmt = stmt.where(quotations.c.quotation_format == quotation_format)
    if city:
        stmt = stmt.where(quotations.c.city == city.lower())
    if status:
        stmt = stmt.where(quotations.c.status == status)
    if user_id:
        stmt = stmt.where(quotations.c.created_by == user_id)
    if search:
        s = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            or_(
                quotations.c.quotation_number.ilike(s),
                quotations.c.subject.ilike(s),
                customers.c.company_name.ilike(s),
            )
        )

    stmt = stmt.limit(limit).offset(offset)
    with transaction() as conn:
        rows = conn.execute(stmt).all()

    return [dict(r._mapping) for r in rows]


def count_quotations(
    *,
    quotation_format: Optional[str] = None,
    city: Optional[str] = None,
    status: Optional[str] = None,
    user_id: Optional[int] = None,
) -> int:
    stmt = select(func.count(quotations.c.id)).where(quotations.c.is_archived == False)
    if quotation_format:
        stmt = stmt.where(quotations.c.quotation_format == quotation_format)
    if city:
        stmt = stmt.where(quotations.c.city == city.lower())
    if status:
        stmt = stmt.where(quotations.c.status == status)
    if user_id:
        stmt = stmt.where(quotations.c.created_by == user_id)
    with transaction() as conn:
        return conn.execute(stmt).scalar() or 0
