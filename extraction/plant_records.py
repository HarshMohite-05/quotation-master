"""Conservative Plant & Equipment extraction. Source values are never normalized in place."""

from __future__ import annotations
import copy
import re
import uuid


def normalize_notation(text):
    # Unit tokens with a numerical context only; model identifiers are untouched.
    text = re.sub(
        r"(?<![\w.])(\d+(?:\.\d+)?)\s*(m3|m2|mm2|kg/cm2)\b",
        lambda m: (
            m[1]
            + " "
            + {"m3": "m³", "m2": "m²", "mm2": "mm²", "kg/cm2": "kg/cm²"}[m[2]]
        ),
        str(text),
    )
    text = re.sub(r"\bNon clog\b", "Non-clog", text, flags=re.I)
    text = re.sub(
        r"Pabbles\s*,?\s*Gravels\s*&\s*Send Media",
        "Pebbles, gravel and sand media",
        text,
        flags=re.I,
    )
    text = re.sub(r"\bMBBR Based technology\b", "MBBR-based technology", text, flags=re.I)
    text = text.replace("STP’s", "STPs").replace("STP's", "STPs")
    text = re.sub(r"\bLightening protection\b", "Lightning protection", text, flags=re.I)
    text = re.sub(r"\bSchneider equipments\b", "Schneider equipment", text, flags=re.I)
    from services.text_formatting import format_engineering_units
    return format_engineering_units(text)


def enrich(payload, filename, text, tables, method, confidence):
    """Recognize tables by multiple header rows, preserving every cell and source locator."""
    data = copy.deepcopy(payload)
    tech = data["technical"]
    scope = data["scope"]
    equipment = []
    client = []
    vendor_costs = []
    locations = {}

    def loc(path, table, row, excerpt):
        locations[path] = {
            "source_file": filename,
            "page_number": None,
            "table_number": table,
            "row_number": row,
            "raw_snippet": excerpt,
            "extraction_method": method,
            "confidence_score": confidence,
        }

    for ti, table in enumerate(tables, 1):
        if not table:
            continue
        joined = " ".join(" ".join(r) for r in table[:2]).lower()
        # Merged title followed by an actual multi-stage header.
        if (
            "raw" in joined
            and ("treated" in joined or "sewage" in joined)
            and len(table[0]) >= 3
        ):
            hi = next(
                (
                    i
                    for i, r in enumerate(table[:3])
                    if any("raw" in c.lower() for c in r) and len(set(r)) > 1
                ),
                0,
            )
            rows = copy.deepcopy(table[hi:])
            rows[0][0] = rows[0][0] or "Parameter"
            tech["water_characteristics"] = rows
            for ri, row in enumerate(rows):
                for ci, value in enumerate(row):
                    loc(
                        f"technical.water_characteristics.{ri}.{ci}",
                        ti,
                        hi + ri + 1,
                        value,
                    )
            continue
        if len(table[0]) == 2 and any(
            "operating" in r[0].lower() or "nature of waste" in r[0].lower()
            for r in table
        ):
            design_sources = [
                (i, r) for i, r in enumerate(copy.deepcopy(table), 1) if any(r)
            ]
            tech["design_rows"] = [r for _, r in design_sources]
            for ri, (source_row, row) in enumerate(design_sources):
                for ci, value in enumerate(row):
                    loc(f"technical.design_rows.{ri}.{ci}", ti, source_row, value)
            for row in table:
                key = row[0].lower()
                if "operating" in key:
                    tech["operating_hours"] = row[1]
                if "nature" in key:
                    tech["wastewater_type"] = row[1]
            continue
        hi = next(
            (
                i
                for i, r in enumerate(table[:3])
                if any("quantity" in c.lower() or "qty" in c.lower() for c in r)
            ),
            None,
        )
        if hi is not None and not any(
            re.search("price|amount", c, re.I) for c in table[hi]
        ):
            header = table[hi]
            civil = any("civil" in c.lower() for c in header)
            qi = next(
                i
                for i, c in enumerate(header)
                if "quantity" in c.lower() or "qty" in c.lower()
            )
            ni = next(
                (
                    i
                    for i, c in enumerate(header)
                    if re.search("equipment|specification|description|item", c, re.I)
                ),
                1,
            )
            for ri, row in enumerate(table[hi + 1 :], hi + 2):
                if len(row) <= max(ni, qi) or not row[ni].strip():
                    continue
                full = row[ni].strip()
                di = next(
                    (
                        i
                        for i, c in enumerate(header)
                        if i != ni and re.search("description|specification", c, re.I)
                    ),
                    None,
                )
                if di is not None and di < len(row) and row[di]:
                    full += "\n" + row[di]
                lines = full.splitlines()
                name = lines[0].strip()
                if lines:
                    match = re.search(
                        r"(?i)(?:\(|\bwith\b|;|\bMOC\s*:|\bMake\s*[:\-])", lines[0]
                    )
                    if match and match.start() > 2:
                        name = full[: match.start()].strip(" ,;")
                desc = full[len(name) :].strip()
                uid = uuid.uuid4().hex
                item = {
                    "uid": uid,
                    "item_type": "equipment",
                    "vendor_sr_no": row[0],
                    "sr_no": len(client if civil else equipment) + 1,
                    "item_name": name,
                    "description": desc,
                    "quantity": row[qi],
                    "unit": "",
                    "make": "",
                    "model": "",
                    "source_reference": {
                        "source_file": filename,
                        "table_number": ti,
                        "row_number": ri,
                        "page_number": None,
                    },
                    "original_cell": full,
                    "origin": "Vendor-derived",
                }
                for key, pattern in [
                    ("make", r"\bMake\s*[:–\-]\s*([^,;\n]+)"),
                    ("model", r"\b(?:Model|Size)\s*[:–\-]\s*([^,;\n]+)"),
                    ("moc", r"\bMOC\s*[:–\-]\s*([^,;\n]+)"),
                    ("flow", r"(\d+(?:\.\d+)?\s*m[3³]/h(?:r)?)"),
                    ("head", r"(\d+(?:-\d+)?\s*(?:mtr|m)\s*head)"),
                    ("rating", r"(\d+(?:\.\d+)?\s*(?:kW|HP|rpm))"),
                ]:
                    m = re.search(pattern, full, re.I)
                    if m:
                        item[key] = m[1].strip()
                for field, pattern in [
                    ("make", "make|brand"),
                    ("model", "model"),
                    ("moc", "moc|material"),
                ]:
                    ci = next(
                        (
                            i
                            for i, c in enumerate(header)
                            if re.search(pattern, c, re.I)
                        ),
                        None,
                    )
                    if ci is not None and ci < len(row):
                        item[field] = row[ci]
                target = client if civil else equipment
                target.append(item)
                prefix = f"{'client_rows' if civil else 'equipment'}.{uid}"
                for key in [
                    "item_name",
                    "description",
                    "quantity",
                    "unit",
                    "make",
                    "model",
                    "moc",
                    "flow",
                    "head",
                    "rating",
                ]:
                    if key in item:
                        loc(f"{prefix}.{key}", ti, ri, full)
            continue
        if any(re.search("price|amount", c, re.I) for c in table[0]):
            vendor_costs.append(
                {
                    "table_number": ti,
                    "rows": copy.deepcopy(table),
                    "tax_basis": "Unconfirmed",
                }
            )
    data["equipment"] = equipment
    data["client_rows"] = client
    if client:
        scope["customer_scope"] = ""
    data["vendor_costs"] = vendor_costs
    # Keep all non-table paragraphs; classify sections without discarding unclassified text.
    sections = {
        "assumptions": [],
        "exclusions": [],
        "supplier_notes": [],
        "project_notes": [],
        "vendor_agreement": [],
        "vendor_commercial": [],
        "process": [],
    }
    section = None
    for pi, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped:
            continue
        lower = stripped.lower().strip(": ")
        if lower.startswith("assumptions"):
            section = "assumptions"
            continue
        if "list of exclusions" in lower:
            section = "exclusions"
            continue
        if lower.startswith("scope of supply"):
            section = "supplier_notes"
            continue
        if lower.startswith("client scope"):
            section = None
            continue
        if lower in ["price", "price schedule"]:
            section = "vendor_commercial"
            continue
        if lower in ["terms and conditions", "agreement terms"]:
            section = "vendor_agreement"
            continue
        if lower in ["technical details", "technical information"]:
            section = "process"
            continue
        if lower in ["design parameters", "design description"]:
            section = None
            continue
        if section == "vendor_commercial" and (
            re.search(
                r"(?i)(?:vendor price|total price|total amount|basic price|cost)\s*[:–-]?\s*(?:Rs\.?|₹|INR)?\s*\d",
                stripped,
            )
            or re.match(r"(?i)^(?:₹|Rs\.?|INR)?\s*\d[\d,]*(?:\.\d+)?\s*/-", stripped)
            or re.search(r"(?i)\b(?:IFSC|bank details|bank account|A/c)\b", stripped)
        ):
            vendor_costs.append(
                {"paragraph_line": pi, "original": stripped, "tax_basis": "Unconfirmed"}
            )
            continue
        if section:
            sections[section].append((pi, stripped))
    for key, target in [
        ("assumptions", "technical.assumptions"),
        ("process", "technical.process"),
        ("exclusions", "scope.exclusions"),
        ("supplier_notes", "scope.supplier_notes"),
    ]:
        values = sections[key]
        value = "\n".join(v for _, v in values)
        parent, field = target.split(".")
        data[parent][field] = value
        if values:
            locations[target] = {
                "source_file": filename,
                "page_number": None,
                "paragraph_reference": f"Extracted text lines {values[0][0]}–{values[-1][0]}",
                "raw_snippet": value,
                "extraction_method": method,
                "confidence_score": confidence,
            }
    data["vendor_commercial"] = [
        {"uid": uuid.uuid4().hex, "text": v, "line": pi}
        for pi, v in sections["vendor_commercial"]
    ]
    data["vendor_agreement"] = [
        {"uid": uuid.uuid4().hex, "text": v, "line": pi}
        for pi, v in sections["vendor_agreement"]
    ]
    tech["water_notes"] = "\n".join(
        l for l in text.splitlines() if "above treated water" in l.lower()
    )
    # Prefer the offer subject; contradictory STP/ETP prose remains an explicit issue.
    subject = next(
        (l for l in text.splitlines() if re.match(r"\s*Sub\s*:", l, re.I)), ""
    )
    if re.search(r"\bSTP\b|sewage treatment", subject, re.I):
        tech["plant_name"] = "Sewage Treatment Plant (STP)"
    tech["technology"] = "MBBR" if re.search(r"\bMBBR\b", text, re.I) else ""
    for trace in data.get("traces", []):
        if trace.get("field_name") == "technical.plant_name":
            trace["value"] = tech["plant_name"]
            if subject:
                trace["raw_snippet"] = subject
            if re.search(r"\bSTP\b|sewage treatment", text, re.I) and re.search(
                r"\bETP\b|effluent treatment", text, re.I
            ):
                trace.update(is_uncertain=True, confidence_score=0.6)
    data["source_file"] = filename
    data["extraction_method"] = method
    data["source_locations"] = locations
    data["source_text"] = text
    data["source_tables"] = copy.deepcopy(tables)
    return data
