from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from config.settings import cities, company, sop
from database.repositories import number_reservations


def get_financial_year(dt: datetime | date | None = None) -> str:
    """Calculates Indian Financial Year (April 1 to March 31).

    Examples:
    - 2026-10-06 -> "2026-27"
    - 2027-03-31 -> "2026-27"
    - 2027-04-01 -> "2027-28"
    """
    if dt is None:
        dt = date.today()
    elif isinstance(dt, datetime):
        dt = dt.date()

    year = dt.year
    month = dt.month

    if month >= 4:
        start_year = year
        end_year = (year + 1) % 100
    else:
        start_year = year - 1
        end_year = year % 100

    return f"{start_year}-{end_year:02d}"


def get_city_code(city_key: str) -> str:
    all_cities = cities()
    c_info = all_cities.get(city_key.lower(), {})
    return c_info.get("prefix_code", city_key[:3].upper())


def generate_new_quotation_number(
    city_key: str,
    dt: datetime | date | None = None,
    user_id: Optional[int] = None,
    serial: Optional[int] = None,
) -> str:
    """Atomically generates and reserves the next sequential quotation number."""
    fy_long = get_financial_year(dt)
    fy = fy_long[2:4] + "_" + fy_long[-2:]
    city_code = get_city_code(city_key)
    prefix = "NWTS"
    pattern = "{prefix}/{fy}/{seq:03d}"

    return number_reservations.reserve_number(
        financial_year=fy,
        city_code=city_code,
        prefix=prefix,
        pattern=pattern,
        user_id=user_id,
        serial=serial,
    )
