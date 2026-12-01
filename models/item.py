from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class QuotationItem:
    id: Optional[int] = None
    revision_id: Optional[int] = None
    item_type: str = "pricing"  # equipment, pricing, scope
    sr_no: int = 1
    item_name: Optional[str] = None
    description: Optional[str] = None
    make: Optional[str] = None
    model: Optional[str] = None
    quantity: str = "1"
    unit: str = "Nos"
    rate: str = "0.00"
    discount_percent: str = "0.00"
    tax_percent: str = "18.00"
    amount: str = "0.00"
    remarks: Optional[str] = None
    sort_order: int = 0

    @classmethod
    def from_row(cls, row: Any) -> QuotationItem:
        m = row._mapping
        keys = cls.__dataclass_fields__.keys()
        return cls(**{k: m.get(k) for k in keys if k in m})

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "revision_id": self.revision_id,
            "item_type": self.item_type,
            "sr_no": self.sr_no,
            "item_name": self.item_name,
            "description": self.description,
            "make": self.make,
            "model": self.model,
            "quantity": self.quantity,
            "unit": self.unit,
            "rate": self.rate,
            "discount_percent": self.discount_percent,
            "tax_percent": self.tax_percent,
            "amount": self.amount,
            "remarks": self.remarks,
            "sort_order": self.sort_order,
        }
