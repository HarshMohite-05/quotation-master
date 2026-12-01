from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional


@dataclass
class Quotation:
    id: int
    quotation_number: str
    quotation_format: str  # plant_equipment, miscellaneous, commercial
    city: str  # mumbai, ahmedabad
    customer_id: Optional[int] = None
    project_id: Optional[int] = None
    subject: Optional[str] = None
    current_revision_number: int = 0
    status: str = "Draft"  # Draft, Under Review, Approved, Generated, Sent, Revised, Cancelled
    created_by: Optional[int] = None
    updated_by: Optional[int] = None
    is_archived: bool = False
    version: int = 1
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_row(cls, row: Any) -> Quotation:
        m = row._mapping
        keys = cls.__dataclass_fields__.keys()
        return cls(**{k: m.get(k) for k in keys if k in m})
