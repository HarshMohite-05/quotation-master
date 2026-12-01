from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class Term:
    id: int
    term_code: Optional[str] = None
    title: str = ""
    category: str = "commercial"
    text: str = ""
    is_default: bool = True
    sort_order: int = 0
    is_active: bool = True

    @classmethod
    def from_row(cls, row: Any) -> Term:
        m = row._mapping
        keys = cls.__dataclass_fields__.keys()
        return cls(**{k: m.get(k) for k in keys if k in m})
