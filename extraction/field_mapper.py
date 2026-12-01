from __future__ import annotations

import re
from typing import Any, Optional

from extraction.source_tracking import SourceTrace


def _clean_str(val: Optional[str]) -> str:
    return val.strip() if val else ""


def extract_regex_field(pattern: str, text: str, group: int = 1) -> tuple[Optional[str], Optional[str]]:
    """Returns (matched_value, raw_snippet)."""
    match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    if match:
        val = match.group(group).strip()
        start = max(0, match.start() - 20)
        end = min(len(text), match.end() + 20)
        snippet = text[start:end].replace("\n", " ").strip()
        return val, snippet
    return None, None


def map_raw_content_to_plant_equipment(
    filename: str,
    full_text: str,
    tables: list[list[list[str]]],
    method: str = "direct_text",
    base_confidence: float = 0.9,
) -> dict[str, Any]:
    """Extracts structured industrial water treatment fields deterministically without hallucination."""
    traces: list[SourceTrace] = []

    # 1. Customer Information
    cust_val, cust_snip = extract_regex_field(r"^[ \t]*(?:Client|Customer|M/s|To)[ \t]*[:\-][ \t]*([^\r\n]{3,60})", full_text)
    traces.append(SourceTrace(
        field_name="customer.company_name",
        value=cust_val or "",
        source_file=filename,
        extraction_method=method,
        confidence_score=base_confidence if cust_val else 0.0,
        raw_snippet=cust_snip,
        is_uncertain=bool(cust_val is None),
    ))

    email_val, email_snip = extract_regex_field(r"([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", full_text)
    # Ignore internal/sample email if it matches nirmaan
    if email_val and "nirmaan" in email_val.lower():
        email_val, email_snip = None, None
    traces.append(SourceTrace(
        field_name="customer.email",
        value=email_val or "",
        source_file=filename,
        extraction_method=method,
        confidence_score=base_confidence if email_val else 0.0,
        raw_snippet=email_snip,
        is_uncertain=bool(email_val is None),
    ))

    phone_val, phone_snip = extract_regex_field(r"(?:Ph|Phone|Mobile|Tel|Contact)\s*[:\-]?\s*(\+?[0-9\s\-]{10,15})", full_text)
    traces.append(SourceTrace(
        field_name="customer.phone",
        value=phone_val or "",
        source_file=filename,
        extraction_method=method,
        confidence_score=base_confidence if phone_val else 0.0,
        raw_snippet=phone_snip,
        is_uncertain=bool(phone_val is None),
    ))

    city_val, city_snip = extract_regex_field(r"(?:Site\s+Location|Location|City|Site)\s*[:\-]?\s*([A-Za-z\s,]{3,30})", full_text)
    traces.append(SourceTrace(
        field_name="customer.city",
        value=city_val or "",
        source_file=filename,
        extraction_method=method,
        confidence_score=base_confidence if city_val else 0.0,
        raw_snippet=city_snip,
        is_uncertain=bool(city_val is None),
    ))

    # 2. Plant Information
    cap_val, cap_snip = extract_regex_field(r"(\d+(?:\.\d+)?\s*(?:LPH|m3/hr|m³/hr|KLD|m3/day|m³/day|GPD|TPH))", full_text)
    traces.append(SourceTrace(
        field_name="technical.capacity",
        value=cap_val or "",
        source_file=filename,
        extraction_method=method,
        confidence_score=base_confidence if cap_val else 0.0,
        raw_snippet=cap_snip,
        is_uncertain=bool(cap_val is None),
    ))

    # Plant Type Identification
    plant_name = ""
    text_lower = full_text.lower()
    if "ro plant" in text_lower or "reverse osmosis" in text_lower:
        plant_name = "Reverse Osmosis (RO) Plant"
    elif "dm plant" in text_lower or "demineraliz" in text_lower:
        plant_name = "Demineralization (DM) Plant"
    elif "softener" in text_lower or "softening" in text_lower:
        plant_name = "Water Softening Plant"
    elif "ultrafiltration" in text_lower or "uf system" in text_lower:
        plant_name = "Ultrafiltration (UF) System"
    elif "etp" in text_lower or "effluent treatment" in text_lower:
        plant_name = "Effluent Treatment Plant (ETP)"
    elif "stp" in text_lower or "sewage treatment" in text_lower:
        plant_name = "Sewage Treatment Plant (STP)"

    traces.append(SourceTrace(
        field_name="technical.plant_name",
        value=plant_name or "Water Treatment System",
        source_file=filename,
        extraction_method=method,
        confidence_score=base_confidence if plant_name else 0.5,
        raw_snippet=f"Detected from keywords in document",
        is_uncertain=not bool(plant_name),
    ))

    # Technical Parameters
    tds_val, tds_snip = extract_regex_field(r"(?:Feed|Raw Water)\s*TDS\s*[:\-]?\s*(\d+\s*(?:ppm|mg/l)?)", full_text)
    rec_val, rec_snip = extract_regex_field(r"(?:Recovery|Recovery Rate)\s*[:\-]?\s*(\d+(?:-\d+)?\s*%)", full_text)
    press_val, press_snip = extract_regex_field(r"(?:Operating Pressure|Pressure)\s*[:\-]?\s*(\d+(?:-\d+)?\s*(?:kg/cm2|bar|psi))", full_text)

    # 3. Equipment Table Extraction
    equipment_items: list[dict[str, Any]] = []
    sr = 1

    # Check extracted tables for bill of quantity
    for tbl in tables:
        if len(tbl) < 2:
            continue
        header = [c.lower() for c in tbl[0]]
        # Check if table looks like an equipment table
        is_equip_tbl = any("item" in c or "equipment" in c or "description" in c for c in header)
        if any("civil" in c for c in header):
            continue
        if any("price" in c or "amount" in c for c in header):
            continue
        if not any("qty" in c or "quantity" in c for c in header):
            continue
        if not is_equip_tbl:
            continue

        name_idx = -1
        desc_idx = -1
        qty_idx = -1
        make_idx = -1
        model_idx = -1

        for idx, col in enumerate(header):
            if "equipment" in col or "item" in col:
                name_idx = idx
            elif "description" in col or "specification" in col:
                desc_idx = idx
            elif "qty" in col or "quantity" in col:
                qty_idx = idx
            elif "make" in col or "brand" in col:
                make_idx = idx
            elif "model" in col:
                model_idx = idx

        for row in tbl[1:]:
            if not any(row):
                continue
            item_name = row[name_idx] if name_idx >= 0 and name_idx < len(row) else ""
            item_desc = row[desc_idx] if desc_idx >= 0 and desc_idx < len(row) else ""
            item_qty = row[qty_idx] if qty_idx >= 0 and qty_idx < len(row) else "1"
            item_make = row[make_idx] if make_idx >= 0 and make_idx < len(row) else ""
            item_model = row[model_idx] if model_idx >= 0 and model_idx < len(row) else ""

            if item_name or item_desc:
                # Do NOT import vendor prices
                equipment_items.append({
                    "item_type": "equipment",
                    "sr_no": sr,
                    "item_name": item_name or item_desc[:40],
                    "description": item_desc or item_name,
                    "make": item_make,
                    "model": item_model,
                    "quantity": item_qty,
                    "unit": "Nos",
                    "remarks": "Extracted from vendor document",
                })
                sr += 1

    # Optional conservative rule overrides, maintained locally by the company.
    import yaml
    from pathlib import Path
    rules = yaml.safe_load((Path(__file__).parent / "rules/plant_equipment.yaml").read_text()) or {}
    for field, pattern in rules.get("regex_overrides", {}).items():
        value, snippet = extract_regex_field(pattern, full_text)
        if field == "capacity" and value: cap_val = value
        if field == "plant_name" and value: plant_name = value
    # 4. Assembling reviewable payload
    extracted_data = {
        "customer": {
            "company_name": cust_val or "",
            "contact_person": "",
            "email": email_val or "",
            "phone": phone_val or "",
            "city": city_val or "",
            "site_location": city_val or "",
        },
        "technical": {
            "plant_name": plant_name or "Water Treatment Plant",
            "capacity": cap_val or "",
            "application": "",
            "process": "",
            "design_parameters": {
                "raw_water_tds": tds_val or "",
                "product_water_tds": "",
                "recovery_rate": rec_val or "",
                "operating_pressure": press_val or "",
                "moc_high_pressure": "",
                "moc_low_pressure": "",
            },
        },
        "equipment": equipment_items,
        "scope": {
            "scope_of_supply": "",
            "inclusions": "",
            "exclusions": "",
        },
        "traces": [t.to_dict() for t in traces],
    }

    extracted_data["source_tables"] = tables
    extracted_data["source_text"] = full_text
    extracted_data["review_warnings"] = [
        "Vendor pricing is not a selling price; enter your approved selling price independently.",
        "Review every quantity and water parameter against the source; no corrections or column omissions are automatic."]
    for table in tables:
        if table and any("civil" in cell.lower() for cell in table[0]):
            extracted_data["scope"]["customer_scope"] = "\n".join(" | ".join(row) for row in table[1:])
        if table and any("raw" in cell.lower() for cell in table[0]):
            extracted_data["technical"]["water_characteristics"] = table
    from extraction.plant_records import enrich
    return enrich(extracted_data, filename, full_text, tables, method, base_confidence)
