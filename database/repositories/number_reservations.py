from __future__ import annotations

from typing import Optional

from sqlalchemy import func, insert, select

from database.connection import transaction
from database.tables import number_reservations


def get_next_sequence(financial_year: str, city_code: str, prefix: str) -> int:
    """Finds the maximum sequence number used so far for the given FY and city."""
    with transaction() as conn:
        stmt = (
            select(func.max(number_reservations.c.sequence_number))
            .where(
                number_reservations.c.financial_year == financial_year,
                number_reservations.c.city_code == city_code.upper(),
                number_reservations.c.prefix == prefix.upper(),
            )
        )
        max_seq = conn.execute(stmt).scalar()
        return (max_seq or 0) + 1


def reserve_number(
    *,
    financial_year: str,
    city_code: str,
    prefix: str = "NWT",
    pattern: str = "{prefix}/{city}/{fy}/{seq:04d}",
    user_id: Optional[int] = None,
    serial: Optional[int] = None,
) -> str:
    """Safely increments sequence and reserves the quotation number."""
    fy = financial_year.strip()
    cc = city_code.strip().upper()
    pref = prefix.strip().upper()

    with transaction() as conn:
        if conn.engine.name == "sqlite": conn.exec_driver_sql("BEGIN IMMEDIATE")
        return reserve_in_transaction(conn, financial_year=fy, city_code=cc,
            prefix=pref, pattern=pattern, user_id=user_id, serial=serial)


def reserve_in_transaction(conn, *, financial_year, city_code, prefix="NWTS",
                           pattern="{prefix}/{fy}/{seq:03d}", user_id=None, serial=None):
    from sqlalchemy import text
    fy=financial_year; cc=city_code.upper(); pref=prefix.upper()
    if conn.engine.name != "sqlite":
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": pref+fy})
    maximum=conn.execute(select(func.max(number_reservations.c.sequence_number)).where(
        number_reservations.c.financial_year==fy, number_reservations.c.prefix==pref)).scalar()
    next_seq=serial if serial is not None else (maximum or 0)+1
    if isinstance(next_seq,bool) or not isinstance(next_seq,int) or next_seq<1:
        raise ValueError("Serial must be a positive integer.")
    number=pattern.format(prefix=pref, city=cc, fy=fy, seq=next_seq)
    if conn.execute(select(number_reservations.c.id).where(number_reservations.c.quotation_number==number)).first():
        raise ValueError(f"Quotation reference {number} is already reserved. Choose another serial.")
    conn.execute(insert(number_reservations).values(financial_year=fy, city_code=cc,
        prefix=pref,sequence_number=next_seq,quotation_number=number,reserved_by=user_id))
    return number


def is_number_reserved(quotation_number: str) -> bool:
    with transaction() as conn:
        row = conn.execute(
            select(number_reservations.c.id).where(
                number_reservations.c.quotation_number == quotation_number.strip()
            )
        ).first()
        return row is not None
