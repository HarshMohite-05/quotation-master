from __future__ import annotations

import io
from typing import Any

import pdfplumber


def extract_pdf_content(file_bytes: bytes) -> dict[str, Any]:
    """Extracts text and tables from PDF using pdfplumber.

    Returns:
        {
            "pages_text": {page_num: str},
            "pages_tables": {page_num: list[list[list[str]]]},
            "full_text": str,
            "total_pages": int,
            "is_likely_scanned": bool
        }
    """
    pages_text: dict[int, str] = {}
    pages_tables: dict[int, list[list[list[str]]]] = {}
    full_text_parts = []

    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            total_pages = len(pdf.pages)
            for idx, page in enumerate(pdf.pages, 1):
                p_text = page.extract_text() or ""
                pages_text[idx] = p_text
                if p_text:
                    full_text_parts.append(p_text)

                p_tables = page.extract_tables() or []
                clean_tables = []
                for tbl in p_tables:
                    # Clean None and extra spaces
                    clean_tbl = [
                        [str(cell).strip() if cell is not None else "" for cell in row]
                        for row in tbl
                    ]
                    clean_tables.append(clean_tbl)
                pages_tables[idx] = clean_tables

    except Exception as e:
        return {
            "error": str(e),
            "pages_text": {},
            "pages_tables": {},
            "full_text": "",
            "total_pages": 0,
            "is_likely_scanned": True,
        }

    full_text = "\n\n".join(full_text_parts)
    is_scanned = len(full_text.strip()) < 30 and total_pages > 0

    return {
        "pages_text": pages_text,
        "pages_tables": pages_tables,
        "full_text": full_text,
        "total_pages": total_pages,
        "is_likely_scanned": is_scanned,
    }
