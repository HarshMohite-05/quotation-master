from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path


def sanitize_filename(name: str) -> str:
    """Sanitizes filename for secure filesystem usage."""
    # Remove path traversal and illegal characters
    cleaned = re.sub(r'[\\/*?:"<>|]', "", name)
    cleaned = cleaned.replace(" ", "_")
    return cleaned.strip("._") or f"file_{int(datetime.utcnow().timestamp())}"


def vendor_upload_path(filename: str) -> str:
    clean = sanitize_filename(filename)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    return f"vendor_uploads/{ts}_{clean}"


def generated_document_path(quotation_number: str, filename: str) -> str:
    clean_q = sanitize_filename(quotation_number)
    clean_f = sanitize_filename(filename)
    return f"generated/{clean_q}/{clean_f}"


def plant_image_path(filename: str) -> str:
    clean = sanitize_filename(filename)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    return f"plant_images/{ts}_{clean}"


def asset_upload_path(asset_type: str, filename: str) -> str:
    clean = sanitize_filename(filename)
    return f"assets/{asset_type}/{clean}"


def quotation_outward_path(context, filename):
    match = re.fullmatch(r'NWTS/(\d{2}_\d{2})/\d+', context.quotation_number)
    if match:
        fy = match[1]
    else:
        parsed = datetime.strptime(context.quotation_date, '%d/%m/%Y')
        start = parsed.year if parsed.month >= 4 else parsed.year-1
        fy = f'{start}_{str(start+1)[-2:]}' 
    if "_" in fy: fy = "20" + fy.replace("_", "-")
    customer = sanitize_filename(context.customer.get("company_name", "Client"))
    project = sanitize_filename(context.customer.get("site_location") or context.subject or "Project")
    return f"customers/{customer}/{fy}/{project}/Quotation Outward/{sanitize_filename(filename)}"


def quotation_master_path(context, filename):
    return quotation_outward_path(context, filename).replace("customers/", "Quotation Master/", 1).replace("/Quotation Outward/", "/")
