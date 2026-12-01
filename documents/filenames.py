from __future__ import annotations

import re


def sanitize_filename_part(text: str) -> str:
    """Removes or replaces characters unsafe for filesystems and URLs."""
    if not text:
        return ""
    # Replace slashes and hyphens with underscores
    cleaned = re.sub(r'[/\\:*?"<>|]', "_", text)
    cleaned = re.sub(r"\s+", "_", cleaned)
    cleaned = re.sub(r"_+", "_", cleaned)
    return cleaned.strip("._")


def generate_quotation_filename(
    quotation_number: str,
    customer_name: str,
    revision_number: int = 0,
    extension: str = "docx",
    *, subject: str = "", quotation_date: str = "", customer_count: int = 1,
) -> str:
    """Generates standardized filenames, e.g.

    Nirmaan_Quotation_NWT_MUM_2026-27_0001_ABC_Pvt_Ltd_R0.docx
    """
    clean_q = sanitize_filename_part(quotation_number)
    clean_c = sanitize_filename_part(customer_name or "Client")[:30]
    ext = extension.lstrip(".")
    if subject and quotation_date:
        serial = quotation_number.rsplit("/", 1)[-1].zfill(3)
        safe = lambda text: re.sub(r'[/\\:*?"<>|]', "_", text).strip()
        return f"{customer_count}. Quotation ({serial}) - {safe(subject)} - {safe(customer_name)} ({quotation_date.replace('/', '-')}) - R{revision_number}.{ext}"
    return f"Nirmaan_Quotation_{clean_q}_{clean_c}_R{revision_number}.{ext}"
