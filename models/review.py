from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional


@dataclass
class Review:
    id: int
    quotation_id: int
    revision_id: Optional[int] = None
    reviewer_id: Optional[int] = None
    status: str = "pending"  # approved, rejected, revision_requested
    comments: Optional[str] = None
    ai_analysis: Optional[str] = None
    created_at: Optional[datetime] = None

    @classmethod
    def from_row(cls, row: Any) -> Review:
        m = row._mapping
        keys = cls.__dataclass_fields__.keys()
        return cls(**{k: m.get(k) for k in keys if k in m})

    def get_ai_analysis(self) -> dict:
        try:
            return json.loads(self.ai_analysis) if self.ai_analysis else {}
        except Exception:
            return {}
