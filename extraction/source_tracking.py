from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class SourceTrace:
    field_name: str
    value: Any
    source_file: str
    page_number: Optional[int] = None
    extraction_method: str = "direct"  # direct_text, direct_table, ocr, ai_assisted, user_entered
    confidence_score: float = 1.0  # 0.0 to 1.0
    raw_snippet: Optional[str] = None
    is_uncertain: bool = False
    status: str = "pending"  # pending, accepted, edited, rejected

    def to_dict(self) -> dict[str, Any]:
        return {
            "field_name": self.field_name,
            "value": self.value,
            "source_file": self.source_file,
            "page_number": self.page_number,
            "extraction_method": self.extraction_method,
            "confidence_score": round(self.confidence_score, 2),
            "raw_snippet": self.raw_snippet,
            "is_uncertain": self.is_uncertain or self.confidence_score < 0.7,
            "status": self.status,
        }
