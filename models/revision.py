from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional


@dataclass
class QuotationRevision:
    id: int
    quotation_id: int
    revision_number: int = 0
    snapshot_data: str = "{}"
    subtotal: str = "0.00"
    discount: str = "0.00"
    tax_amount: str = "0.00"
    total_amount: str = "0.00"
    currency: str = "INR"
    signatory_name: Optional[str] = None
    signatory_designation: Optional[str] = None
    plant_image_path: Optional[str] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None

    @classmethod
    def from_row(cls, row: Any) -> QuotationRevision:
        m = row._mapping
        keys = cls.__dataclass_fields__.keys()
        return cls(**{k: m.get(k) for k in keys if k in m})

    def get_snapshot(self) -> dict:
        try:
            return json.loads(self.snapshot_data) if self.snapshot_data else {}
        except Exception:
            return {}
