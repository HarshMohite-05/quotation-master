from __future__ import annotations

from typing import Optional

from sqlalchemy import desc, insert, select

from database.connection import transaction
from database.tables import generated_documents


def record_document(
    *,
    quotation_id: int,
    revision_id: int,
    doc_type: str,
    file_name: str,
    file_path: str,
    file_size: Optional[int] = None,
    checksum: Optional[str] = None,
    generated_by: Optional[int] = None,
) -> int:
    with transaction() as conn:
        res = conn.execute(
            insert(generated_documents).values(
                quotation_id=quotation_id,
                revision_id=revision_id,
                doc_type=doc_type.lower(),
                file_name=file_name,
                file_path=file_path,
                file_size=file_size,
                checksum=checksum,
                generated_by=generated_by,
            )
        )
    return res.inserted_primary_key[0]


def get_by_id(doc_id: int) -> Optional[dict]:
    with transaction() as conn:
        row = conn.execute(
            select(generated_documents).where(generated_documents.c.id == doc_id)
        ).first()
    return dict(row._mapping) if row else None


def list_for_quotation(
    quotation_id: int, revision_id: Optional[int] = None
) -> list[dict]:
    stmt = (
        select(generated_documents)
        .where(generated_documents.c.quotation_id == quotation_id)
        .order_by(desc(generated_documents.c.generated_at))
    )
    if revision_id is not None:
        stmt = stmt.where(generated_documents.c.revision_id == revision_id)
    with transaction() as conn:
        rows = conn.execute(stmt).all()
    return [dict(r._mapping) for r in rows]


def get_latest_for_revision(
    revision_id: int, doc_type: Optional[str] = None
) -> Optional[dict]:
    stmt = (
        select(generated_documents)
        .where(generated_documents.c.revision_id == revision_id)
        .order_by(desc(generated_documents.c.generated_at))
    )
    if doc_type:
        stmt = stmt.where(generated_documents.c.doc_type == doc_type.lower())
    with transaction() as conn:
        row = conn.execute(stmt).first()
    return dict(row._mapping) if row else None
