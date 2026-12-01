from __future__ import annotations

from typing import Optional

from sqlalchemy import delete, insert, or_, select, update

from database.connection import transaction
from database.tables import customers
from models.customer import Customer


def get_by_id(customer_id: int) -> Optional[Customer]:
    with transaction() as conn:
        row = conn.execute(select(customers).where(customers.c.id == customer_id)).first()
    return Customer.from_row(row) if row else None


def list_all(search: Optional[str] = None) -> list[Customer]:
    stmt = select(customers).order_by(customers.c.company_name)
    if search:
        s = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            or_(
                customers.c.company_name.ilike(s),
                customers.c.city.ilike(s),
                customers.c.contact_person.ilike(s),
                customers.c.email.ilike(s),
            )
        )
    with transaction() as conn:
        rows = conn.execute(stmt).all()
    return [Customer.from_row(r) for r in rows]


def create(
    *,
    company_name: str,
    contact_person: Optional[str] = None,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    address: Optional[str] = None,
    city: Optional[str] = None,
    state: Optional[str] = None,
    pincode: Optional[str] = None,
    gstin: Optional[str] = None,
    notes: Optional[str] = None,
    created_by: Optional[int] = None,
) -> int:
    with transaction() as conn:
        res = conn.execute(
            insert(customers).values(
                company_name=company_name.strip(),
                contact_person=contact_person.strip() if contact_person else None,
                email=email.strip().lower() if email else None,
                phone=phone.strip() if phone else None,
                address=address.strip() if address else None,
                city=city.strip() if city else None,
                state=state.strip() if state else None,
                pincode=pincode.strip() if pincode else None,
                gstin=gstin.strip().upper() if gstin else None,
                notes=notes.strip() if notes else None,
                created_by=created_by,
            )
        )
    return res.inserted_primary_key[0]


def update_customer(customer_id: int, **values) -> None:
    clean_vals = {}
    for k, v in values.items():
        if isinstance(v, str):
            clean_vals[k] = v.strip()
        else:
            clean_vals[k] = v
    with transaction() as conn:
        conn.execute(update(customers).where(customers.c.id == customer_id).values(**clean_vals))


def delete_customer(customer_id: int) -> None:
    with transaction() as conn:
        conn.execute(delete(customers).where(customers.c.id == customer_id))
