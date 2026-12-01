from __future__ import annotations

from typing import Any

from services.calculations import to_decimal


def generate_quotation_review_report(bundle: dict[str, Any]) -> dict[str, Any]:
    """Inspects quotation revision bundle and generates a structured health-check report."""
    q = bundle.get("quotation")
    rev = bundle.get("revision")
    items = bundle.get("items", [])
    snapshot = bundle.get("snapshot", {})

    checklist = []
    warnings = []
    suggestions = []

    # 1. Customer Details
    cust = snapshot.get("customer", {})
    if cust and cust.get("company_name"):
        checklist.append({"item": "Customer Company Name", "status": "passed", "detail": cust.get("company_name")})
    else:
        checklist.append({"item": "Customer Company Name", "status": "failed", "detail": "Missing company name"})
        warnings.append("Customer name has not been specified.")

    if cust and (cust.get("city") or cust.get("address")):
        checklist.append({"item": "Customer Location / Address", "status": "passed", "detail": cust.get("city") or "Address provided"})
    else:
        checklist.append({"item": "Customer Location / Address", "status": "warning", "detail": "Location not specified"})
        suggestions.append("Add customer city and address for a complete formal quotation header.")

    # 2. Quotation Format & City
    checklist.append({"item": "Issuing City & Office", "status": "passed", "detail": (q.city.title() if q else "")})
    checklist.append({"item": "Quotation Format", "status": "passed", "detail": (q.quotation_format.replace("_", " ").title() if q else "")})

    # 3. Technical Section (for Plant & Equipment)
    if q and q.quotation_format == "plant_equipment":
        tech = snapshot.get("technical", {})
        if tech.get("capacity"):
            checklist.append({"item": "Plant Capacity", "status": "passed", "detail": tech.get("capacity")})
        else:
            checklist.append({"item": "Plant Capacity", "status": "warning", "detail": "Not specified"})
            warnings.append("Plant capacity is blank. Industrial water treatment quotations require clear capacity parameters.")

        eq_items = [it for it in items if getattr(it, "item_type", "") == "equipment" or (isinstance(it, dict) and it.get("item_type") == "equipment")]
        if eq_items:
            checklist.append({"item": "Equipment Bill of Quantity", "status": "passed", "detail": f"{len(eq_items)} equipment line(s)"})
        else:
            checklist.append({"item": "Equipment Bill of Quantity", "status": "warning", "detail": "No equipment rows listed"})
            suggestions.append("Consider adding items to the structured equipment table.")

        if (snapshot.get("plant_image") or {}).get("path"):
            checklist.append({"item": "Plant Diagram / Photo", "status": "passed", "detail": "Selected"})
        else:
            checklist.append({"item": "Plant Diagram / Photo", "status": "warning", "detail": "No image attached"})
            suggestions.append("Attaching a 3D skid render or P&ID diagram makes the quotation look significantly more professional.")

    # 4. Pricing & Commercials
    pricing_items = [it for it in items if getattr(it, "item_type", "") == "pricing" or (isinstance(it, dict) and it.get("item_type") == "pricing")]
    if pricing_items:
        checklist.append({"item": "Commercial Line Items", "status": "passed", "detail": f"{len(pricing_items)} pricing item(s)"})
        has_zero_rate = any(to_decimal(getattr(it, "rate", 0) if hasattr(it, "rate") else it.get("rate", 0)) == 0 for it in pricing_items)
        if has_zero_rate:
            warnings.append("One or more pricing items have a rate of ₹ 0.00.")
    else:
        total = to_decimal(rev.total_amount if rev else 0)
        if total > 0:
            checklist.append({"item": "Commercial Value", "status": "passed", "detail": f"₹ {total}"})
        else:
            checklist.append({"item": "Commercial Value", "status": "failed", "detail": "Total is ₹ 0.00"})
            warnings.append("Commercial value has not been configured.")

    # 5. Terms & Conditions
    terms = snapshot.get("terms", [])
    if terms:
        checklist.append({"item": "Commercial Terms", "status": "passed", "detail": f"{len(terms)} term(s) selected"})
    else:
        checklist.append({"item": "Commercial Terms", "status": "failed", "detail": "No terms selected"})
        warnings.append("No commercial terms selected. Standard validity, payment, and delivery terms must be included.")

    # 6. Signatory
    sig = snapshot.get("signatory", {})
    if sig.get("name"):
        checklist.append({"item": "Authorized Signatory", "status": "passed", "detail": sig.get("name")})
    else:
        checklist.append({"item": "Authorized Signatory", "status": "failed", "detail": "Not selected"})
        warnings.append("Authorized signatory is required before quotation generation.")

    source = snapshot.get("source_data", {})
    originals = source.get("equipment", [])
    current_equipment = [item.to_dict() if hasattr(item, "to_dict") else item for item in items]
    current_equipment = [item for item in current_equipment if item.get("item_type") == "equipment"]
    for index, original in enumerate(originals):
        if index >= len(current_equipment):
            warnings.append(f"Source equipment row {index + 1} has been removed; verify the omission.")
            continue
        current = current_equipment[index]
        for key in ["description", "quantity", "make", "model"]:
            if str(original.get(key, "")) != str(current.get(key, "")):
                warnings.append(f"Equipment row {index + 1} {key} differs from source: {original.get(key, '')!s} → {current.get(key, '')!s}")
    source_water = source.get("technical", {}).get("water_characteristics", [])
    if source_water and source_water != snapshot.get("technical", {}).get("water_characteristics", []):
        warnings.append("Water characteristics or column structure differ from the source. Verify each change; TN values and After UF omissions are not automatic.")
    import re, json
    output_data = {key: snapshot.get(key) for key in ["subject", "introduction", "technical", "scope", "terms"]}
    output_data["items"] = current_equipment
    if re.search(r"\b(?:AWS|Aquawholly|HMW|HM WaterTech)\b", json.dumps(output_data), re.I):
        warnings.append("Possible quotation-vendor branding remains. Review it before sending; preserve equipment manufacturer names.")
    if q and q.quotation_format == "plant_equipment" and snapshot.get("plant_review"):
        from services.plant_review import pending
        mandatory = pending(snapshot)
        checklist.append({"item": "Source approvals and mandatory decisions", "status": "failed" if mandatory else "passed", "detail": f"{len(mandatory)} pending"})
        warnings.extend(mandatory)
    is_ready = not any(c["status"] == "failed" for c in checklist)

    return {
        "is_ready": is_ready,
        "checklist": checklist,
        "warnings": warnings,
        "suggestions": suggestions,
    }
