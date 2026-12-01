from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional


@dataclass
class Asset:
    id: int
    asset_type: str  # seal, signature, logo, plant_image, template
    name: str
    file_path: str
    city: Optional[str] = None
    category: Optional[str] = None
    metadata_json: Optional[str] = None
    is_active: bool = True
    created_at: Optional[datetime] = None

    @classmethod
    def from_row(cls, row: Any) -> Asset:
        m = row._mapping
        keys = cls.__dataclass_fields__.keys()
        return cls(**{k: m.get(k) for k in keys if k in m})

    def get_metadata(self) -> dict:
        try:
            return json.loads(self.metadata_json) if self.metadata_json else {}
        except Exception:
            return {}
