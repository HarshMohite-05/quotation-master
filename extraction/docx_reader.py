from __future__ import annotations

import io
from typing import Any

import docx


def extract_docx_content(file_bytes: bytes) -> dict[str, Any]:
    """Extracts paragraphs and tables from DOCX files."""
    try:
        doc = docx.Document(io.BytesIO(file_bytes))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]

        tables = []
        for tbl in doc.tables:
            tbl_data = []
            for row in tbl.rows:
                row_cells = [cell.text.strip() for cell in row.cells]
                tbl_data.append(row_cells)
            if tbl_data:
                tables.append(tbl_data)

        full_text = "\n".join(paragraphs)

        return {
            "paragraphs": paragraphs,
            "paragraph_sources": [{"paragraph_number": i+1, "text": p.text.strip()} for i,p in enumerate(doc.paragraphs) if p.text.strip()],
            "tables": tables,
            "full_text": full_text,
            "is_likely_scanned": False,
        }
    except Exception as e:
        return {
            "error": str(e),
            "paragraphs": [],
            "tables": [],
            "full_text": "",
            "is_likely_scanned": False,
        }
