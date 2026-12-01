from __future__ import annotations

import csv
import io
from typing import Any, Optional

from database.repositories import quotations as quotations_repo


def export_quotation_register_csv(
    actor,
    search: Optional[str] = None,
    quotation_format: Optional[str] = None,
    city: Optional[str] = None,
    status: Optional[str] = None,
) -> str:
    """Exports quotation register rows as CSV string."""
    from services.permissions import require
    require(actor, "admin.register")
    rows = quotations_repo.list_quotations(
        search=search,
        quotation_format=quotation_format,
        city=city,
        status=status,
        limit=10000,
        offset=0,
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Quotation Number",
        "Revision",
        "Date",
        "Format",
        "City",
        "Customer Name",
        "Customer Location",
        "Subject",
        "Status",
        "Created By",
    ])

    for r in rows:
        writer.writerow([
            r.get("quotation_number"),
            f"R{r.get('current_revision_number', 0)}",
            r.get("created_at").strftime("%d-%b-%Y") if r.get("created_at") else "",
            r.get("quotation_format", "").replace("_", " ").title(),
            r.get("city", "").title(),
            r.get("customer_name") or "",
            r.get("customer_city") or "",
            r.get("subject") or "",
            r.get("status") or "",
            r.get("created_by_name") or "",
        ])

    return output.getvalue()
