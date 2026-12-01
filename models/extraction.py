from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional


@dataclass
class ExtractionJob:
    id: int
    file_name: str
    file_type: str
    storage_path: str
    status: str = "pending"  # pending, completed, failed
    extraction_method: Optional[str] = None
    confidence_score: float = 1.0
    extracted_data: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None

    @classmethod
    def from_row(cls, row: Any) -> ExtractionJob:
        m = row._mapping
        keys = cls.__dataclass_fields__.keys()
        return cls(**{k: m.get(k) for k in keys if k in m})

    def get_data(self) -> dict:
        try:
            return json.loads(self.extracted_data) if self.extracted_data else {}
        except Exception:
            return {}
