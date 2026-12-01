from __future__ import annotations

import csv
import io
from typing import Optional

from database.repositories import audit_log, customers as customers_repo
from models.customer import Customer
from models.user import User


def get_customer(customer_id: int) -> Optional[Customer]:
    return customers_repo.get_by_id(customer_id)


def list_customers(search: Optional[str] = None) -> list[Customer]:
    return customers_repo.list_all(search)


def create_customer(
    actor: User,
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
) -> int:
    if not company_name or not company_name.strip():
        raise ValueError("Company name is required.")

    cid = customers_repo.create(
        company_name=company_name,
        contact_person=contact_person,
        email=email,
        phone=phone,
        address=address,
        city=city,
        state=state,
        pincode=pincode,
        gstin=gstin,
        notes=notes,
        created_by=actor.id,
    )
    audit_log.record(
        "customer_created",
        actor.id,
        entity="customer",
        entity_id=cid,
        details={"company_name": company_name},
    )
    return cid


def update_customer(
    actor: User,
    customer_id: int,
    **values,
) -> None:
    customers_repo.update_customer(customer_id, **values)
    audit_log.record(
        "customer_updated",
        actor.id,
        entity="customer",
        entity_id=customer_id,
        details=values,
    )


def import_customers_from_csv(actor: User, csv_content: str | bytes) -> tuple[int, list[str]]:
    if isinstance(csv_content, bytes):
        text = csv_content.decode("utf-8-sig", errors="replace")
    else:
        text = csv_content

    reader = csv.DictReader(io.StringIO(text))
    created = 0
    errors = []

    for idx, row in enumerate(reader, start=2):
        company_name = row.get("company_name", "").strip()
        if not company_name:
            errors.append(f"Row {idx}: Company name missing.")
            continue
        try:
            customers_repo.create(
                company_name=company_name,
                contact_person=row.get("contact_person", "").strip() or None,
                email=row.get("email", "").strip() or None,
                phone=row.get("phone", "").strip() or None,
                address=row.get("address", "").strip() or None,
                city=row.get("city", "").strip() or None,
                state=row.get("state", "").strip() or None,
                pincode=row.get("pincode", "").strip() or None,
                gstin=row.get("gstin", "").strip() or None,
                notes=row.get("notes", "").strip() or None,
                created_by=actor.id,
            )
            created += 1
        except Exception as e:
            errors.append(f"Row {idx}: Error importing {company_name}: {e}")

    audit_log.record(
        "customers_imported_csv",
        actor.id,
        details={"created": created, "errors_count": len(errors)},
    )
    return created, errors
