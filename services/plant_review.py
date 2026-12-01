"""Revision-persisted provenance and mandatory decisions for Plant & Equipment only."""

from __future__ import annotations
import copy
import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from extraction.plant_records import normalize_notation

VERSION = "plant-reference-173-v1"
STATUSES = [
    "Extracted",
    "Language corrected",
    "Review required",
    "User modified",
    "Nirmaan standard",
    "Approved",
    "Excluded by user",
]
SKIP = {
    "uid",
    "sr_no",
    "vendor_sr_no",
    "item_type",
    "origin",
    "source_reference",
    "original_cell",
    "id",
    "category",
    "sort_order",
    "order",
    "is_default",
    "alternatives",
    "kind",
    "checksum",
    "options",
}
ROOTS = [
    "customer",
    "technical",
    "equipment",
    "client_rows",
    "scope",
    "terms",
    "agreement_terms",
    "custom_sections",
    "introduction",
    "subject",
    "plant_image",
    "pricing_items",
    "pricing",
    "optional_offers",
    "project_notes",
    "optional_offer_text",
    "section_selection",
]


def stamp():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=str).encode()
    ).hexdigest()


def leaves(value, prefix=""):
    if isinstance(value, dict):
        for key, v in value.items():
            if key not in SKIP and not (
                key == "water_characteristics" and value.get("water_grid")
            ):
                yield from leaves(v, f"{prefix}.{key}" if prefix else key)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from leaves(
                v, f"{prefix}.{v.get('uid', i) if isinstance(v, dict) else i}"
            )
    else:
        yield prefix, "" if value is None else str(value)


def locate(snapshot, path):
    parts = path.split(".")
    current = snapshot
    for part in parts[:-1]:
        if isinstance(current, list):
            current = (
                next(
                    (
                        r
                        for r in current
                        if isinstance(r, dict) and r.get("uid") == part
                    ),
                    None,
                )
                if not part.isdigit()
                else current[int(part)]
            )
        else:
            current = current.get(part)
        if current is None:
            raise KeyError(path)
    return current, parts[-1]


def set_value(snapshot, path, value):
    parent, key = locate(snapshot, path)
    if isinstance(parent, list):
        parent[int(key)] = value
    else:
        parent[key] = value


def values(snapshot):
    return dict(pair for root in ROOTS for pair in leaves(snapshot.get(root, {}), root))


def initialize(snapshot, source=None):
    """Attach once. A source copy is immutable; user additions are identified on save."""
    if snapshot.get("plant_review"):
        return snapshot
    ensure_water_grid(snapshot)
    for key in [
        "equipment",
        "client_rows",
        "pricing_items",
        "terms",
        "agreement_terms",
        "custom_sections",
        "optional_offers",
    ]:
        for row in snapshot.get(key, []):
            row.setdefault("uid", uuid.uuid4().hex)
    records = {}
    locations = copy.deepcopy((source or {}).get("source_locations", {}))
    for trace in (source or {}).get("traces", []):
        locations.setdefault(trace["field_name"], trace)
    grid = snapshot.get("technical", {}).get("water_grid", {})
    for ci, col in enumerate(grid.get("columns", [])):
        locations[f"technical.water_grid.columns.{col['uid']}.label"] = locations.get(
            f"technical.water_characteristics.0.{ci}", {}
        )
        for ri, row in enumerate(grid.get("rows", []), 1):
            locations[f"technical.water_grid.rows.{row['uid']}.cells.{col['uid']}"] = (
                locations.get(f"technical.water_characteristics.{ri}.{ci}", {})
            )
    for path, value in values(snapshot).items():
        if not value:
            continue
        derived = bool(source) and path.split(".")[0] in {
            "customer",
            "technical",
            "equipment",
            "client_rows",
            "scope",
        }
        proposal = normalize_notation(value) if derived else value
        trace = locations.get(path, {})
        if not trace and derived:
            paragraphs = [
                p["paragraph_number"]
                for p in (source or {}).get("source_paragraphs", [])
                if value in p["text"]
            ]
            if paragraphs:
                trace = {
                    "source_file": (source or {}).get("source_file", ""),
                    "page_number": None,
                    "paragraph_numbers": paragraphs,
                    "raw_snippet": value,
                    "extraction_method": (source or {}).get(
                        "extraction_method", "direct_docx"
                    ),
                    "confidence_score": 0.95,
                }
        if not trace and derived:
            # Find source excerpt without claiming DOCX pagination.
            trace = {
                "source_file": (source or {}).get("source_file", ""),
                "page_number": None,
                "raw_snippet": value,
                "extraction_method": (source or {}).get("extraction_method", "direct"),
                "confidence_score": 0.7,
            }
        records[path] = {
            "id": uuid.uuid4().hex,
            "path": path,
            "vendor_original": value if derived else None,
            "normalized_proposal": proposal,
            "final_value": value,
            "status": ("Review required" if trace.get("is_uncertain") else "Extracted")
            if derived
            else "User modified",
            "origin": "Vendor-derived" if derived else "User-entered",
            "source": trace,
            "reason": "",
            "approved_by": None,
            "approved_at": None,
            "history": [],
        }
    snapshot["plant_review"] = {
        "version": 1,
        "template_version": VERSION,
        "standard_content_version": "configured-terms-v1",
        "original_extraction": copy.deepcopy(source or {}),
        "records": records,
        "decisions": {},
    }
    return snapshot


def sync(snapshot, actor_id=None, revision=None, previous=None):
    """Observe changes by stable ID. Save incomplete drafts without inventing approval."""
    for key in [
        "equipment",
        "client_rows",
        "pricing_items",
        "terms",
        "agreement_terms",
        "custom_sections",
        "optional_offers",
    ]:
        for row in snapshot.get(key, []):
            row.setdefault("uid", uuid.uuid4().hex)
    initialize(snapshot)
    records = snapshot["plant_review"]["records"]
    current = values(snapshot)
    old_records = (previous or {}).get("plant_review", {}).get("records", {})
    for path, value in current.items():
        if path not in records and value == "":
            continue
        if path not in records:
            records[path] = {
                "id": uuid.uuid4().hex,
                "path": path,
                "vendor_original": None,
                "normalized_proposal": value,
                "final_value": value,
                "status": "User modified",
                "origin": "User-entered",
                "source": {},
                "reason": "",
                "approved_by": None,
                "approved_at": None,
                "history": [
                    {
                        "action": "Added",
                        "user": actor_id,
                        "timestamp": stamp(),
                        "revision": revision,
                        "new": value,
                    }
                ],
            }
        rec = records[path]
        if actor_id is not None:
            rec.setdefault("created_by", actor_id)
            for event in rec["history"]:
                if event.get("user") is None:
                    event["user"] = actor_id
                if event.get("revision") is None:
                    event["revision"] = revision
        parts = path.split(".")
        if len(parts) > 2 and isinstance(snapshot.get(parts[0]), list):
            row = next(
                (
                    r
                    for r in snapshot[parts[0]]
                    if isinstance(r, dict) and r.get("uid") == parts[1]
                ),
                {},
            )
            if (
                row.get("origin") == "Nirmaan standard"
                and rec["vendor_original"] is None
                and rec["status"] not in ["Approved", "Excluded by user"]
            ):
                rec.update(origin="Nirmaan standard", status="Nirmaan standard")

        # UI-applied decisions already have audit entries; service catches every other edit.
        if rec["final_value"] != value:
            rec["history"].append(
                {
                    "original": rec["final_value"],
                    "new": value,
                    "reason": "Pending reason",
                    "user": actor_id,
                    "timestamp": stamp(),
                    "revision": revision,
                }
            )
            rec.update(
                final_value=value,
                status="User modified",
                origin="User override"
                if rec["vendor_original"] is not None
                else "User-entered",
                approved_by=None,
                approved_at=None,
                reason="",
            )
        if (
            path.startswith("pricing_items.")
            and parts[-1] == "rate"
            and value
            == snapshot.get("internal_costing", {})
            .get("approved_calculation", {})
            .get("selling_price")
        ):
            rec["origin"] = "Derived through an approved conversion or calculation"
        old = old_records.get(path)
        if (
            old
            and old.get("final_value") != value
            and not any(
                h.get("new") == value and h.get("user") == actor_id
                for h in rec["history"]
            )
        ):
            rec["history"].append(
                {
                    "original": old.get("final_value"),
                    "new": value,
                    "reason": rec.get("reason", ""),
                    "user": actor_id,
                    "timestamp": stamp(),
                    "revision": revision,
                }
            )
    for path, rec in records.items():
        if path not in current and rec["status"] != "Excluded by user":
            rec.update(
                status="Review required", final_value=None, approved_by=None, reason=""
            )
    return snapshot


def decide(snapshot, path, action, actor_id, reason="", final=None, revision=None):
    sync(snapshot)
    rec = snapshot["plant_review"]["records"][path]
    old = rec["final_value"]
    if action == "Accept language correction":
        final = rec["normalized_proposal"]
        status = "Language corrected"
    elif action == "Retain original":
        final = rec["vendor_original"] if rec["vendor_original"] is not None else old
        status = "Extracted"
    elif action == "Exclude":
        if not reason.strip():
            raise ValueError("Record a reason for excluding source content.")
        final = "" if old is not None else None
        status = "Excluded by user"
    else:
        final = old if final is None else final
        status = "Approved"
        changed = rec["vendor_original"] is not None and final not in [
            rec["vendor_original"],
            rec["normalized_proposal"],
        ]
        if changed and not reason.strip():
            raise ValueError("A technical or commercial override requires a reason.")
    if final is not None:
        set_value(snapshot, path, final)
    rec["history"].append(
        {
            "original": old,
            "new": final,
            "reason": reason,
            "user": actor_id,
            "timestamp": stamp(),
            "revision": revision,
            "action": action,
        }
    )
    rec.update(
        final_value=final,
        status=status,
        reason=reason,
        approved_by=actor_id if status in ["Approved", "Excluded by user"] else None,
        approved_at=stamp() if status in ["Approved", "Excluded by user"] else None,
    )
    if final != rec["vendor_original"] and final != rec["normalized_proposal"]:
        rec["origin"] = (
            "User override" if rec["vendor_original"] is not None else "User-entered"
        )


def issues(snapshot):
    findings = []
    source = snapshot.get("plant_review", {}).get("original_extraction", {})

    def add(key, message, basis):
        findings.append({"id": key, "message": message, "fingerprint": digest(basis)})

    tech = snapshot.get("technical", {})
    water = water_matrix(tech)
    for i, row in enumerate(water[1:], 1):
        if row and str(row[0]).strip().upper() == "TN" and len(row) > 1:
            m = re.search(r"(\d+)\s*(?:to|[-–])\s*(\d+)", str(row[1]))
            if m and float(m[1]) > float(m[2]):
                add(
                    "tn-range",
                    "REVIEW REQUIRED: TN range descends (90 to 10 in the reference source). Confirm with the vendor; do not infer 90 to 100.",
                    row,
                )
    srcwater = source.get("technical", {}).get("water_characteristics", [])
    if any(
        "after uf" in str(c).lower() for row in srcwater[:1] + water[:1] for c in row
    ):
        add(
            "uf-stage",
            "Decide whether UF is included, identify the performance outlet stage, and retain or explicitly exclude the UF qualifications.",
            [water, tech.get("water_notes"), snapshot.get("equipment")],
        )
    txt = source.get("source_text", "")
    if source:
        add(
            "source-coverage",
            "Verify all source tables, paragraphs, notes and exclusions have been mapped or explicitly omitted. Record the coverage review and any omissions.",
            {k: snapshot.get(k) for k in ROOTS},
        )
    import json

    visible = {k: snapshot.get(k) for k in ROOTS}
    if re.search(r"\b(?:AWS|Aquawholly|HMW|HM WaterTech)\b", json.dumps(visible), re.I):
        add(
            "vendor-branding",
            "Vendor company branding remains in customer-facing content. Review supplier references separately from equipment manufacturer names.",
            visible,
        )
    if any(
        source.get("customer", {}).get(k) for k in ["company_name", "email", "phone"]
    ):
        add(
            "customer-origin",
            "Confirm extracted customer/contact details belong to the customer rather than the vendor.",
            snapshot.get("customer"),
        )
    if re.search(r"\bSTP\b|sewage treatment", txt, re.I) and re.search(
        r"\bETP\b|effluent treatment", txt, re.I
    ):
        add(
            "plant-type",
            "Source uses both STP and ETP terminology. Confirm plant type and process.",
            [tech.get("plant_name"), tech.get("process")],
        )
    for row in snapshot.get("equipment", []):
        desc = row.get("description", "")
        for key, pattern, message in [
            (
                "coating",
                r"MS Power Coating",
                "Possible intended material finish: MS powder coating. Confirm; no automatic replacement.",
            ),
            (
                "manufacturer",
                r"RR Cable\b",
                "Possible manufacturer discrepancy: RR Cable / RR Kabel. Confirm manufacturer.",
            ),
        ]:
            if re.search(pattern, desc, re.I):
                add(key + "-" + row["uid"], message, [row.get("item_name"), desc])
    # Conditions outside tables cannot disappear merely because a term library is selected.
    if source.get("scope", {}).get("supplier_notes"):
        add(
            "supplier-limits",
            "Review site-dependent equipment ratings/additional costs and the 4–6 ft control-panel battery limit. Record inclusion or exclusion.",
            snapshot.get("scope", {}),
        )
    if source.get("vendor_commercial"):
        add(
            "vendor-commercial",
            "Review vendor taxes, freight, payment, delivery, validity, commissioning and project notes. Confirm intentional omissions and transportation overrides.",
            [
                snapshot.get("terms"),
                snapshot.get("scope"),
                snapshot.get("pricing"),
                snapshot.get("project_notes"),
            ],
        )
    if source.get("vendor_agreement"):
        add(
            "vendor-agreement",
            "Review all supplier warranty conditions, exclusions and obligations against the final agreement clauses. Record omitted conditions.",
            snapshot.get("agreement_terms"),
        )
    terms = [t for t in snapshot.get("terms", []) + snapshot.get("agreement_terms", []) if t.get("selected", True)]
    warranty = [
        t
        for t in terms
        if "warranty" in (t.get("title", "") + " " + t.get("text", "")).lower()
    ]
    if len(warranty) > 1:
        add(
            "warranty-consistency",
            "Confirm a consistent warranty duration and start condition across Commercial and Agreement Terms.",
            warranty,
        )
    if (
        any(
            "extended warranty"
            in (t.get("title", "") + " " + t.get("text", "")).lower()
            for t in terms
        )
        or snapshot.get("optional_offers")
        or snapshot.get("optional_offer_text")
    ):
        add(
            "optional-warranty",
            "Extended warranty is project-specific: confirm the separate price, continuous-operation/O&M conditions and whether explicitly included.",
            [
                warranty,
                snapshot.get("optional_offers"),
                snapshot.get("optional_offer_text"),
            ],
        )
    original_cap = source.get("technical", {}).get("capacity")
    if original_cap and tech.get("capacity") not in [
        original_cap,
        normalize_notation(original_cap),
    ]:
        add(
            "capacity-sizing",
            "Capacity changed. Review equipment sizing and performance claims; no automatic recalculation.",
            [tech, snapshot.get("equipment")],
        )
    return findings


def resolve_issue(snapshot, issue_id, actor_id, reason, revision=None):
    if not reason.strip():
        raise ValueError("Enter the decision, its basis, and any omitted conditions.")
    issue = next(i for i in issues(snapshot) if i["id"] == issue_id)
    snapshot["plant_review"]["decisions"][issue_id] = {
        "fingerprint": issue["fingerprint"],
        "reason": reason,
        "user": actor_id,
        "timestamp": stamp(),
        "revision": revision,
    }


def pending(snapshot):
    snapshot = copy.deepcopy(snapshot)
    sync(snapshot)
    errors = []
    from services.plant_content import approved_section_exclusion
    for rec in snapshot["plant_review"]["records"].values():
        if approved_section_exclusion(snapshot, rec["path"]):
            continue
        if rec["status"] not in ["Approved", "Excluded by user"] or not rec.get(
            "approved_by"
        ):
            errors.append(f"{rec['path']}: {rec['status']} — approval required")
        if rec["status"] == "Excluded by user" and not rec.get("reason"):
            errors.append(f"{rec['path']}: exclusion reason required")
    for issue in issues(snapshot):
        decision = snapshot["plant_review"]["decisions"].get(issue["id"], {})
        if (
            decision.get("fingerprint") != issue["fingerprint"]
            or not decision.get("user")
            or not decision.get("reason")
        ):
            errors.append(issue["message"])
    for row in snapshot.get("equipment", []) + snapshot.get("client_rows", []):
        if not row.get("item_name"):
            errors.append("Incomplete equipment/client row: name required.")
        if not str(row.get("quantity", "")).strip() and row in snapshot.get(
            "equipment", []
        ):
            errors.append(f"{row.get('item_name')}: quantity unspecified.")
    names = [r.get("item_name", "").casefold() for r in snapshot.get("equipment", [])]
    if len(names) != len(set(names)):
        errors.append(
            "Duplicate equipment names require correction or distinct descriptions/names."
        )
    if not snapshot.get("technical", {}).get("capacity"):
        errors.append("Plant design capacity is required.")
    from decimal import Decimal, InvalidOperation

    price_rows = snapshot.get("pricing_items", [])
    for row in price_rows:
        try:
            qty = Decimal(str(row.get("quantity", "")))
            rate = Decimal(str(row.get("rate", "")).replace(",", "").replace("₹", "").replace("INR", "").strip())
            tax = Decimal(str(row.get("tax_percent") or "0"))
            discount = Decimal(str(row.get("discount_percent") or "0"))
            if (
                not all(n.is_finite() for n in [qty, rate, tax, discount])
                or qty <= 0
                or rate <= 0
                or not 0 <= tax <= 100
                or not 0 <= discount <= 100
            ):
                raise ValueError()
        except (InvalidOperation, ValueError):
            errors.append(
                "Pricing requires a positive numeric quantity/rate and valid tax/discount percentages."
            )
    from pathlib import Path

    for image in [snapshot.get("plant_image") or {}] + [
        b for b in snapshot.get("custom_sections", []) if b.get("kind") == "Image"
    ]:
        if image and (not image.get("path") or not Path(image["path"]).is_file()):
            errors.append(
                "Selected image is missing; attach a valid image or explicitly remove it."
            )
    internal = snapshot.get("internal_costing", {})
    if (
        internal.get("basis") in ["Markup on cost", "Margin on selling price"]
        and internal.get("tax_basis", "Unconfirmed") == "Unconfirmed"
    ):
        errors.append(
            "Confirm vendor tax and charge basis before using markup/margin calculations."
        )
    from services.plant_content import final_content_errors
    errors.extend(final_content_errors(snapshot))
    return errors


def water_matrix(technical):
    grid = technical.get("water_grid")
    if not grid:
        return technical.get("water_characteristics", [])
    columns = grid["columns"]
    return [[c["label"] for c in columns]] + [
        [row["cells"].get(c["uid"], "") for c in columns] for row in grid["rows"]
    ]


def ensure_water_grid(snapshot):
    tech = snapshot.get("technical", {})
    matrix = tech.get("water_characteristics", [])
    if tech.get("water_grid") or not matrix:
        return
    columns = [{"uid": uuid.uuid4().hex, "label": str(label)} for label in matrix[0]]
    tech["water_grid"] = {
        "columns": columns,
        "rows": [
            {
                "uid": uuid.uuid4().hex,
                "cells": {
                    c["uid"]: str(row[i]) if i < len(row) else ""
                    for i, c in enumerate(columns)
                },
            }
            for row in matrix[1:]
        ],
    }


def field_label(snapshot, path):
    parts = path.split(".")
    if len(parts) > 2 and parts[0] in [
        "equipment",
        "client_rows",
        "terms",
        "agreement_terms",
        "custom_sections",
        "pricing_items",
    ]:
        rows = snapshot.get(parts[0], [])
        row = next((r for r in rows if r.get("uid") == parts[1]), {})
        if not row:
            row = next(
                (
                    r
                    for r in snapshot.get("plant_review", {})
                    .get("original_extraction", {})
                    .get(parts[0], [])
                    if r.get("uid") == parts[1]
                ),
                {},
            )
        return (
            parts[0].replace("_", " ").title()
            + " / "
            + (row.get("item_name") or row.get("title") or "Removed row")
            + " / "
            + parts[-1].replace("_", " ")
        )
    if parts[:2] == ["technical", "water_grid"]:
        grid = snapshot.get("technical", {}).get("water_grid", {})
        if parts[2] == "columns":
            col = next((c for c in grid.get("columns", []) if c["uid"] == parts[3]), {})
            return "Water stage / " + col.get("label", "Removed stage")
        if parts[2] == "rows":
            row = next((r for r in grid.get("rows", []) if r["uid"] == parts[3]), {})
            col = next(
                (c for c in grid.get("columns", []) if c["uid"] == parts[-1]), {}
            )
            first = (
                grid.get("columns", [{}])[0].get("uid") if grid.get("columns") else None
            )
            return (
                "Water / "
                + row.get("cells", {}).get(first, "Removed parameter")
                + " / "
                + col.get("label", "Removed stage")
            )
    return path.replace("_", " ").replace(".", " / ")
