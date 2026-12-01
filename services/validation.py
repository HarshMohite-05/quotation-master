from __future__ import annotations

import os
from typing import Any

from config.settings import cities
from services.calculations import to_decimal


class ValidationError(Exception):
    pass


def validate_quotation_for_generation(bundle: dict[str, Any]) -> list[str]:
    """Validates that a quotation revision bundle is complete and ready for document generation.

    Returns a list of warning/error messages. Empty list means perfectly valid.
    """
    errors: list[str] = []
    q = bundle.get("quotation")
    rev = bundle.get("revision")
    items = bundle.get("items", [])
    snapshot = bundle.get("snapshot", {})

    if not q:
        return ["Quotation record is missing."]
    if not rev:
        return ["Quotation revision record is missing."]

    # 1. Quotation Number & Date
    if not q.quotation_number:
        errors.append("Quotation number is missing.")
    if not snapshot.get("date"):
        # Not fatal if auto-set to today, but warn
        pass

    # 2. City & Template Verification
    city_key = q.city.lower() if q.city else ""
    all_cities = cities()
    if city_key not in all_cities:
        errors.append(f"Invalid city '{q.city}'. Must be Mumbai or Ahmedabad.")
    else:
        city_cfg = all_cities[city_key]
        tpl_path = city_cfg.get("template")
        if not tpl_path or not os.path.exists(tpl_path):
            errors.append(f"Template file for {city_cfg.get('label')} not found at '{tpl_path}'.")
        seal_path = city_cfg.get("seal")
        if not seal_path or not os.path.exists(seal_path):
            errors.append(f"Official seal for {city_cfg.get('label')} not found at '{seal_path}'.")

    # 3. Customer Info
    cust = snapshot.get("customer") or {}
    if not cust.get("company_name"):
        errors.append("Customer company name is mandatory.")

    # 4. Pricing / Line Items (Plant & Equipment / Misc / Commercial)
    q_format = q.quotation_format
    if q_format in ("plant_equipment", "miscellaneous"):
        pricing_items = [it for it in items if getattr(it, "item_type", "") == "pricing" or (isinstance(it, dict) and it.get("item_type") == "pricing")]
        if not pricing_items:
            # Check if commercial lump-sum is present
            total = to_decimal(rev.total_amount)
            if total <= 0:
                errors.append("At least one pricing line item with a positive amount is required.")
        else:
            for idx, pit in enumerate(pricing_items, 1):
                qty = to_decimal(getattr(pit, "quantity", 0) if hasattr(pit, "quantity") else pit.get("quantity", 0))
                rate = to_decimal(getattr(pit, "rate", 0) if hasattr(pit, "rate") else pit.get("rate", 0))
                if qty <= 0:
                    errors.append(f"Pricing Item #{idx}: Quantity must be greater than zero.")
                if rate < 0 or (q_format == "plant_equipment" and rate == 0):
                    errors.append(f"Pricing Item #{idx}: Rate must be greater than zero." if q_format == "plant_equipment" else f"Pricing Item #{idx}: Rate cannot be negative.")
    elif q_format == "commercial":
        total = to_decimal(rev.total_amount)
        if total <= 0 and not snapshot.get("commercial", {}).get("total_amount"):
            errors.append("Commercial quotation value must be greater than zero.")

    # 5. Terms & Conditions
    if q_format == "plant_equipment":
        subject_val = (
            snapshot.get("plant_name")
            or snapshot.get("subject")
            or snapshot.get("technical", {}).get("plant_name")
            or ""
        ).strip()
        if not subject_val:
            errors.append("Subject / Plant Name is required.")
        if snapshot.get("add_commercial_terms", True):
            c_terms = [
                t for t in (snapshot.get("commercial_terms") or snapshot.get("terms", []))
                if t.get("selected", True)
            ]
            if not c_terms:
                errors.append("At least one commercial term must be selected when Commercial Terms are enabled.")
    else:
        selected_terms = snapshot.get("terms", [])
        if not selected_terms:
            errors.append("At least one commercial term must be selected.")

    # 6. Signatory
    signatory = snapshot.get("signatory", {})
    if q_format != "plant_equipment" and not signatory.get("name"):
        errors.append("Authorized signatory name is required.")

    if q_format == "plant_equipment" and snapshot.get("plant_review"):
        from services.plant_review import pending
        errors.extend(pending(snapshot))
    elif q_format == "plant_equipment":
        from services.plant_content import final_content_errors
        errors.extend(final_content_errors(snapshot))
    return errors
