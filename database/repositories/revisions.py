from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy import delete, desc, insert, select, update

from database.connection import transaction
from database.tables import quotation_items, quotation_revisions
from models.item import QuotationItem
from models.revision import QuotationRevision


def get_by_id(revision_id: int) -> Optional[QuotationRevision]:
    with transaction() as conn:
        row = conn.execute(
            select(quotation_revisions).where(quotation_revisions.c.id == revision_id)
        ).first()
    return QuotationRevision.from_row(row) if row else None


def get_by_quotation_and_revision_number(
    quotation_id: int, revision_number: int
) -> Optional[QuotationRevision]:
    with transaction() as conn:
        row = conn.execute(
            select(quotation_revisions).where(
                quotation_revisions.c.quotation_id == quotation_id,
                quotation_revisions.c.revision_number == revision_number,
            )
        ).first()
    return QuotationRevision.from_row(row) if row else None


def get_latest_for_quotation(quotation_id: int) -> Optional[QuotationRevision]:
    with transaction() as conn:
        row = conn.execute(
            select(quotation_revisions)
            .where(quotation_revisions.c.quotation_id == quotation_id)
            .order_by(desc(quotation_revisions.c.revision_number))
        ).first()
    return QuotationRevision.from_row(row) if row else None


def list_for_quotation(quotation_id: int) -> list[QuotationRevision]:
    with transaction() as conn:
        rows = conn.execute(
            select(quotation_revisions)
            .where(quotation_revisions.c.quotation_id == quotation_id)
            .order_by(desc(quotation_revisions.c.revision_number))
        ).all()
    return [QuotationRevision.from_row(r) for r in rows]


def create(
    *,
    quotation_id: int,
    revision_number: int,
    snapshot_data: dict | str,
    subtotal: str = "0.00",
    discount: str = "0.00",
    tax_amount: str = "0.00",
    total_amount: str = "0.00",
    currency: str = "INR",
    signatory_name: Optional[str] = None,
    signatory_designation: Optional[str] = None,
    plant_image_path: Optional[str] = None,
    notes: Optional[str] = None,
    created_by: Optional[int] = None,
) -> int:
    snap_str = (
        json.dumps(snapshot_data) if isinstance(snapshot_data, dict) else str(snapshot_data)
    )
    with transaction() as conn:
        res = conn.execute(
            insert(quotation_revisions).values(
                quotation_id=quotation_id,
                revision_number=revision_number,
                snapshot_data=snap_str,
                subtotal=str(subtotal),
                discount=str(discount),
                tax_amount=str(tax_amount),
                total_amount=str(total_amount),
                currency=currency,
                signatory_name=signatory_name,
                signatory_designation=signatory_designation,
                plant_image_path=plant_image_path,
                notes=notes,
                created_by=created_by,
            )
        )
    return res.inserted_primary_key[0]


def update_revision_snapshot(
    revision_id: int,
    snapshot_data: dict | str,
    subtotal: Optional[str] = None,
    discount: Optional[str] = None,
    tax_amount: Optional[str] = None,
    total_amount: Optional[str] = None,
    **kwargs: Any,
) -> None:
    vals: dict[str, Any] = {}
    if isinstance(snapshot_data, dict):
        vals["snapshot_data"] = json.dumps(snapshot_data)
    else:
        vals["snapshot_data"] = str(snapshot_data)

    if subtotal is not None:
        vals["subtotal"] = str(subtotal)
    if discount is not None:
        vals["discount"] = str(discount)
    if tax_amount is not None:
        vals["tax_amount"] = str(tax_amount)
    if total_amount is not None:
        vals["total_amount"] = str(total_amount)
    vals.update(kwargs)

    with transaction() as conn:
        conn.execute(
            update(quotation_revisions)
            .where(quotation_revisions.c.id == revision_id)
            .values(**vals)
        )


def save_items(revision_id: int, items: list[dict | QuotationItem]) -> None:
    with transaction() as conn:
        conn.execute(delete(quotation_items).where(quotation_items.c.revision_id == revision_id))
        if not items:
            return

        to_insert = []
        for i, item in enumerate(items, 1):
            d = item.to_dict() if isinstance(item, QuotationItem) else dict(item)
            to_insert.append({
                "revision_id": revision_id,
                "item_type": d.get("item_type", "pricing"),
                "sr_no": d.get("sr_no", i),
                "item_name": d.get("item_name"),
                "description": d.get("description"),
                "make": d.get("make"),
                "model": d.get("model"),
                "quantity": str(d.get("quantity", "1")),
                "unit": str(d.get("unit", "Nos")),
                "rate": str(d.get("rate", "0.00")),
                "discount_percent": str(d.get("discount_percent", "0.00")),
                "tax_percent": str(d.get("tax_percent", "18.00")),
                "amount": str(d.get("amount", "0.00")),
                "remarks": d.get("remarks"),
                "sort_order": i,
            })

        conn.execute(insert(quotation_items), to_insert)


def get_items(
    revision_id: int, item_type: Optional[str] = None
) -> list[QuotationItem]:
    stmt = (
        select(quotation_items)
        .where(quotation_items.c.revision_id == revision_id)
        .order_by(quotation_items.c.sort_order, quotation_items.c.sr_no)
    )
    if item_type:
        stmt = stmt.where(quotation_items.c.item_type == item_type)
    with transaction() as conn:
        rows = conn.execute(stmt).all()
    return [QuotationItem.from_row(r) for r in rows]
