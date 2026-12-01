"""Plant-only separation, repair and customer-output checks."""
from __future__ import annotations
import copy
import re
import uuid

from quotation_formats.plant_equipment_defaults import STANDARD_AGREEMENT_TERMS, STANDARD_COMMERCIAL_TERMS
from services.plant_review import stamp

VENDOR_TITLES = {"vendor agreement — review", "vendor condition — review"}
SECTION_NAMES = {
    "design": "Design Description", "process": "Technical Information", "water": "Raw and Treated Water Characteristics",
    "assumptions": "Assumptions", "equipment": "Scope of Supply", "client": "Client Scope", "exclusions": "Exclusions",
}


def imported_vendor_row(row):
    return str(row.get("title", "")).strip().casefold() in VENDOR_TITLES


def repair_candidates(snapshot):
    return [(key, row) for key in ("agreement_terms", "terms", "commercial_terms")
            for row in snapshot.get(key, []) if imported_vendor_row(row)]


def repair_vendor_terms(snapshot, actor_id, reason):
    """Prepare an editable repair; caller saves through the normal revision path."""
    if not reason.strip():
        raise ValueError("Enter a reason for the repair.")
    result = copy.deepcopy(snapshot)
    candidates = repair_candidates(result)
    if not candidates:
        return result
    reference = result.setdefault("vendor_reference", {})
    for key, row in candidates:
        target = "agreement" if key == "agreement_terms" else "commercial"
        archive = reference.setdefault(target, [])
        if not any(existing.get("uid") == row.get("uid") and existing.get("text") == row.get("text") for existing in archive):
            archive.append(copy.deepcopy(row))
    for key, master in [("agreement_terms", STANDARD_AGREEMENT_TERMS), ("terms", STANDARD_COMMERCIAL_TERMS), ("commercial_terms", STANDARD_COMMERCIAL_TERMS)]:
        rows = result.get(key, [])
        if not any(imported_vendor_row(row) for row in rows):
            continue
        retained = [row for row in rows if not imported_vendor_row(row)]
        for row in rows:
            if not imported_vendor_row(row):
                continue
            record = result.get("plant_review", {}).get("records", {}).get(f"{key}.{row.get('uid')}.text", {})
            original = record.get("vendor_original")
            edited = original is not None and row.get("text") != original
            if edited or row.get("origin") in {"User-entered", "User override"}:
                retained.append(dict(copy.deepcopy(row), uid=uuid.uuid4().hex,
                                     title="Custom clause" if key == "agreement_terms" else "Custom term",
                                     selected=False, origin="User-entered"))
        # A renamed/custom row remains intact. Do not overwrite its matching standard clause.
        ids = {row.get("id") for row in retained}
        titles = {row.get("title", "").casefold() for row in retained}
        restored = [dict(copy.deepcopy(row), uid=uuid.uuid4().hex, origin="Nirmaan standard") for row in master
                    if row.get("id") not in ids and row["title"].casefold() not in titles]
        result[key] = restored + retained
    result.setdefault("content_repairs", []).append({
        "kind": "vendor-terms-separation-v1", "user": actor_id, "timestamp": stamp(),
        "reason": reason.strip(), "archived_entries": len(candidates),
    })
    # Archived source fields remain in the immutable extraction/audit but are no longer approval targets.
    review = result.get("plant_review", {})
    for key, row in candidates:
        for path, record in review.get("records", {}).items():
            if path.startswith(f"{key}.{row.get('uid')}."):
                record.update(status="Excluded by user", reason=reason.strip(), approved_by=actor_id, approved_at=stamp())
                record.setdefault("history", []).append({"action": "Archive vendor reference", "user": actor_id, "reason": reason.strip(), "timestamp": stamp()})
    return result


def customer_label(value):
    """Approved water labels only; never replace vendor names in arbitrary prose."""
    label = str(value)
    if re.search(r"\bAWS\b", label, re.I):
        if "after uf" in label.casefold():
            return "Treated Water After UF"
        if "raw" in label.casefold():
            return "Raw Sewage Water — Inlet"
        if "treated" in label.casefold():
            return "Treated Water — Outlet"
    return label


def final_content_errors(snapshot):
    errors = []
    if repair_candidates(snapshot):
        errors.append("Repair imported vendor terms before final export; vendor source clauses are internal reference only.")
    customer = snapshot.get("customer") or {}
    if not (customer.get("site_location") or customer.get("site")) and not customer.get("omit_site"):
        errors.append("Enter the project site or explicitly select Omit Site.")
    subject = (snapshot.get("plant_name") or snapshot.get("subject") or "").strip().casefold()
    if subject in {"industrial water treatment solution", "water treatment system"}:
        errors.append("Enter a project-specific subject; the default placeholder cannot be finalized.")
    for i, row in enumerate(snapshot.get("pricing_items", []), 1):
        description = (row.get("description") or row.get("item_name") or "").strip()
        if not description or description.casefold() in {"industrial water treatment solution", "water treatment system"}:
            errors.append(f"Pricing Item #{i}: enter a project-specific selling description.")
    for row in snapshot.get("commercial_terms", snapshot.get("terms", [])):
        if not row.get("selected", True):
            continue
        text = str(row.get("text", "")).strip()
        if not text:
            errors.append(f"Commercial term {row.get('title', '')}: select one option or enter approved details.")
        if re.search(r"included.*(?:/|\bor\b).*extra|extra.*(?:/|\bor\b).*included", text, re.I | re.S):
            errors.append(f"Commercial term {row.get('title', '')}: Included and Extra are alternatives; select one.")
    for key in ("agreement_terms", "commercial_terms", "terms"):
        for row in snapshot.get(key, []):
            if row.get("selected", True) and re.search(r"Aquawholly|Vendor (?:agreement|condition).*review", str(row.get("text", "")), re.I):
                errors.append("Vendor legal/closing content remains in customer terms; retain it in internal reference instead.")
    for key, label in SECTION_NAMES.items():
        setting = snapshot.get("section_selection", {}).get(key, {})
        if setting.get("included") is False and not str(setting.get("reason", "")).strip():
            errors.append(f"{label}: record a reason for exclusion.")
    return errors


def approved_section_exclusion(snapshot, path):
    prefixes = {
        "design": ("technical.design_rows.", "technical.design_parameters.", "technical.capacity", "technical.plant_name"),
        "process": ("technical.process",), "water": ("technical.water_grid.", "technical.water_characteristics.", "technical.water_notes"),
        "assumptions": ("technical.assumptions",), "equipment": ("equipment.", "scope.scope_of_supply", "scope.inclusions", "scope.supplier_notes"),
        "client": ("client_rows.", "scope.customer_scope"), "exclusions": ("scope.exclusions",),
    }
    records = snapshot.get("plant_review", {}).get("records", {})
    for section, setting in snapshot.get("section_selection", {}).items():
        if setting.get("included") is not False or not setting.get("reason", "").strip():
            continue
        if not all(records.get(f"section_selection.{section}.{field}", {}).get("status") == "Approved" for field in ("included", "reason")):
            continue
        if any(path == prefix or (prefix.endswith(".") and path.startswith(prefix)) for prefix in prefixes.get(section, ())):
            return True
    return False
