"""Plant-only cover fields and standard-passage state."""
from datetime import date, datetime
from zoneinfo import ZoneInfo
import re
from services.text_formatting import format_volume_units


def today():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def financial_year(value):
    day = date.fromisoformat(str(value)[:10])
    start = day.year if day.month >= 4 else day.year - 1
    return f"{start % 100:02d}_{(start + 1) % 100:02d}"


def reference(snapshot):
    number = str(snapshot.get("pe_quote_no", "")).strip()
    if number and not re.fullmatch(r"[A-Za-z0-9._-]+", number):
        raise ValueError("Quotation no. may contain letters, numbers, dots, underscores or hyphens.")
    if number.isdigit(): number = number.zfill(3)
    result = f"NWTS/{financial_year(snapshot['date'])}/{number}"
    if len(result) > 100:
        raise ValueError("Quotation reference must be at most 100 characters.")
    return result


def standard_passage(subject, site):
    return (
        "We sincerely thank you for the opportunity to partner with your esteemed organization. "
        "With reference to our recent technical discussions, we are pleased to present our detailed "
        "techno-commercial proposal for the design, engineering, manufacturing, and supply of the "
        f"{format_volume_units(subject.strip())}.\n\n"
        "At Nirmaan, our core focus is on engineering sustainable, high-performance water treatment "
        "infrastructure. This proposed system has been meticulously tailored to align with your "
        "specific influent parameters and operational goals, ensuring optimal efficiency, long-term "
        "reliability, and compliance with the highest industry standards."
    )


def initialize_cover(snapshot):
    snapshot.setdefault("date", today().isoformat())
    snapshot.setdefault("pe_quote_no", "")
    snapshot.setdefault("pe_greeting", "Dear Sir,")
    snapshot.setdefault("pe_passage_mode", "Standard passage")
    if "pe_cover_version" not in snapshot:
        # Keep a previously authored passage instead of discarding it on upgrade.
        old = snapshot.get("introduction", "")
        from quotation_formats.plant_equipment_defaults import build_fixed_introduction
        subject = snapshot.get("plant_name") or snapshot.get("subject", "")
        expected_old = build_fixed_introduction(subject)
        custom = bool(old and old != expected_old)
        snapshot["pe_passage_edited"] = custom
        snapshot["introduction"] = old if custom else standard_passage(subject, snapshot.get("customer", {}).get("site_location", ""))
        snapshot["pe_cover_version"] = 1
    snapshot.setdefault("pe_passage_edited", False)


def update_standard(snapshot):
    if snapshot.get("pe_passage_mode") == "Standard passage" and not snapshot.get("pe_passage_edited"):
        snapshot["introduction"] = standard_passage(snapshot.get("subject", ""), snapshot.get("customer", {}).get("site_location", ""))


def cover_errors(snapshot):
    errors = {}
    for field, value, label in [
        ("number", snapshot.get("pe_quote_no"), "Quotation no."),
        ("client", snapshot.get("customer", {}).get("company_name"), "Client name"),
        ("subject", snapshot.get("subject"), "Subject"),
        ("passage", snapshot.get("introduction"), "Passage"),
    ]:
        if not str(value or "").strip(): errors[field] = f"{label} is required."
    try:
        reference(snapshot)
    except (ValueError, KeyError) as exc:
        errors["number"] = str(exc)
    for key, value in [("number", snapshot.get("pe_quote_no", "")),
                       ("client", snapshot.get("customer", {}).get("company_name", "")),
                       ("subject", snapshot.get("subject", "")),
                       ("passage", snapshot.get("introduction", ""))]:
        if re.search(r"\[|\{\{|\bInput\s|After this keep it variable|From the vendor quotation also access|Terms and condition.*tick box|Financial Year-auto", str(value), re.I):
            errors[key] = "Remove template instructions or unfilled tags from this field."
    if snapshot.get("add_image"):
        from pathlib import Path
        if not Path((snapshot.get("plant_image") or {}).get("path") or "__no_photo__").is_file():
            errors["photo"] = "Choose a photo or select Photo: No."
    return errors
