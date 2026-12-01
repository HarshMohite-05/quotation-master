from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional


@dataclass
class Project:
    id: int
    customer_id: int
    name: str
    site_location: Optional[str] = None
    city: Optional[str] = None
    description: Optional[str] = None
    created_at: Optional[datetime] = None

    @classmethod
    def from_row(cls, row: Any) -> Project:
        m = row._mapping
        keys = cls.__dataclass_fields__.keys()
        return cls(**{k: m.get(k) for k in keys if k in m})
