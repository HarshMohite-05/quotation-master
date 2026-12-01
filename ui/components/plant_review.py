"""Plant-only comparison, approval and decision UI."""

import copy
import uuid
import streamlit as st
from services.plant_review import (
    sync,
    decide,
    issues,
    resolve_issue,
    pending,
    field_label,
)


def source_label(trace):
    location = []
    if trace.get("page_number"):
        location.append("page " + str(trace["page_number"]))
    if trace.get("table_number"):
        location.append(
            f"table {trace['table_number']}, row {trace.get('row_number', '?')}"
        )
    if trace.get("paragraph_numbers"):
        location.append("paragraphs " + ", ".join(map(str, trace["paragraph_numbers"])))
    if trace.get("paragraph_reference"):
        location.append(trace["paragraph_reference"])
    return (
        " · ".join([trace.get("source_file", "")] + location).strip(" ·")
        or "User entry / manual review"
    )


def render_source_review(snapshot, actor, revision):
    sync(snapshot)
    review = snapshot["plant_review"]
    records = review["records"]
    st.markdown("#### Vendor original → proposal → approved final")
    st.caption(
        "Language acceptance is separate from technical approval. Changed facts and exclusions require a recorded reason. Save Draft retains all pending decisions."
    )
    with st.expander("Original vendor extraction and retained file"):
        st.json(review.get("original_extraction", {}), expanded=False)
        if snapshot.get("vendor_reference"):
            st.markdown("**Internal vendor conditions and agreements**")
            st.json(snapshot["vendor_reference"], expanded=False)
        from pathlib import Path

        source_path = snapshot.get("source_reference")
        if source_path and Path(source_path).is_file():
            st.download_button(
                "Download unchanged vendor source",
                Path(source_path).read_bytes(),
                file_name=Path(source_path).name,
                key="pe_original_vendor",
            )
    status = st.selectbox(
        "Show records",
        ["Pending", "All", "Approved", "Language proposals"],
        key="pe_review_filter",
    )
    selected = [
        r
        for r in records.values()
        if status == "All"
        or (status == "Pending" and r["status"] not in ["Approved", "Excluded by user"])
        or (status == "Approved" and r["status"] in ["Approved", "Excluded by user"])
        or (
            status == "Language proposals"
            and r["vendor_original"] is not None
            and r["vendor_original"] != r["normalized_proposal"]
        )
    ]
    st.dataframe(
        [
            {
                "Field / Equipment": field_label(snapshot, r["path"]),
                "Source reference": source_label(r["source"]),
                "Vendor original": r["vendor_original"],
                "Normalized proposal": r["normalized_proposal"],
                "Final value": r["final_value"],
                "Status": r["status"],
            }
            for r in selected
        ],
        hide_index=True,
        use_container_width=True,
    )
    if selected:
        path = st.selectbox(
            "Field to review",
            [r["path"] for r in selected],
            format_func=lambda p: field_label(snapshot, p),
            key="pe_review_path",
        )
        rec = records[path]
        st.write("Origin:", rec["origin"])
        if rec["source"]:
            st.json(rec["source"], expanded=False)
        c1, c2 = st.columns(2)
        with c1:
            st.text_area(
                "Vendor original",
                str(rec["vendor_original"] or ""),
                disabled=True,
                key="pe_orig_" + rec["id"],
            )
        with c2:
            st.text_area(
                "Normalized proposal",
                str(rec["normalized_proposal"] or ""),
                disabled=True,
                key="pe_norm_" + rec["id"],
            )
        if rec["vendor_original"] != rec["normalized_proposal"]:
            st.caption("Suggested correction: recognized unit notation or conservative spelling correction. Technical ambiguities remain separate review decisions.")
        # Record identity plus content hash prevents applying an old selection's text.
        from services.plant_review import digest

        final = st.text_area(
            "Final value",
            str(rec["final_value"] or ""),
            key="pe_final_" + rec["id"] + digest(rec["final_value"])[:8],
        )
        reason = st.text_area(
            "Reason / confirmation basis", key="pe_reason_" + rec["id"]
        )
        action = st.selectbox(
            "Review action",
            [
                "Approve final value",
                "Accept language correction",
                "Retain original",
                "Exclude",
            ],
            key="pe_action_" + rec["id"],
        )
        if st.button("Apply review decision", key="pe_apply_" + rec["id"]):
            try:
                decide(snapshot, path, action, actor.id, reason, final, revision)
                # Discard the edited field's old widget state on the next render.
                parts = path.split(".")
                if len(parts) == 3 and parts[0] in [
                    "equipment",
                    "client_rows",
                    "terms",
                    "agreement_terms",
                ]:
                    st.session_state.pop("pe_" + "_".join(parts), None)
                    prefix = {"terms": "pe_ct", "agreement_terms": "pe_at"}.get(parts[0])
                    if prefix:
                        suffix = {"title": "t", "text": "txt", "selected": "sel"}.get(parts[2])
                        if suffix:
                            st.session_state.pop(f"{prefix}_{suffix}_{parts[1]}", None)
                        st.session_state.pop(f"pe_ct_pre_{parts[1]}", None)
                scope_keys = {
                    "scope_of_supply": "pe_scope_supply",
                    "inclusions": "pe_inclusions",
                    "exclusions": "pe_exclusions",
                    "customer_scope": "pe_cust_scope",
                    "installation_commissioning": "pe_inst_comm",
                    "supplier_notes": "pe_supplier_notes",
                }
                if parts[0] == "scope":
                    st.session_state.pop(scope_keys.get(parts[-1], ""), None)
                if parts[:2] == ["technical", "water_grid"]:
                    if parts[2] == "columns":
                        st.session_state.pop("pe_water_col_" + parts[3], None)
                    if parts[2] == "rows":
                        st.session_state.pop(
                            "pe_water_" + parts[3] + "_" + parts[5], None
                        )
                if path == "technical.water_notes":
                    st.session_state.pop("pe_water_notes", None)
                if path == "project_notes":
                    st.session_state.pop("pe_proj_notes", None)
                if path == "optional_offer_text":
                    st.session_state.pop("pe_opt_offers", None)
                st.rerun()
            except (ValueError, KeyError, IndexError) as exc:
                st.error(str(exc))
        with st.expander("Field audit history"):
            st.json(rec["history"])
    if st.button("Approve unchanged vendor values", key="pe_approve_unchanged"):
        # Never approves modifications, uncertain findings, or language proposals.
        for path, rec in list(records.items()):
            if (
                rec["vendor_original"] is not None
                and rec["final_value"] == rec["vendor_original"]
                and rec["status"] == "Extracted"
            ):
                decide(
                    snapshot, path, "Approve final value", actor.id, revision=revision
                )
        st.rerun()
    st.markdown("#### Technical and commercial decisions")
    for issue in issues(snapshot):
        decision = review["decisions"].get(issue["id"], {})
        resolved = decision.get("fingerprint") == issue["fingerprint"] and bool(
            decision.get("user")
        )
        with st.expander(
            ("Approved decision: " if resolved else "REVIEW REQUIRED: ")
            + issue["message"]
        ):
            if resolved:
                st.write(decision["reason"])
            reason = st.text_area(
                "Decision, basis and included/excluded conditions",
                key="pe_issue_reason_" + issue["id"],
            )
            if st.button(
                "Record explicit decision", key="pe_issue_apply_" + issue["id"]
            ):
                try:
                    resolve_issue(snapshot, issue["id"], actor.id, reason, revision)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
    st.caption(f"{len(pending(snapshot))} mandatory review/validation item(s) pending.")


def render_rows(snapshot, key, label):
    rows = snapshot.setdefault(key, [])
    st.markdown("#### " + label)
    if st.button("Add " + label, key="pe_add_" + key):
        rows.append(
            {
                "uid": uuid.uuid4().hex,
                "item_type": "equipment",
                "item_name": "",
                "description": "",
                "quantity": "",
                "unit": "",
                "make": "",
                "model": "",
                "origin": "User-entered",
            }
        )
        st.rerun()
    action = None
    for index, row in enumerate(rows):
        row.setdefault("uid", uuid.uuid4().hex)
        uid = row["uid"]
        with st.expander(
            f"{index + 1}. {row.get('item_name') or 'Incomplete row'}",
            expanded=not row.get("item_name"),
        ):
            if row.get("vendor_sr_no"):
                st.caption("Original vendor serial: " + str(row["vendor_sr_no"]))
            for field, label2 in [
                ("item_name", "Equipment / responsibility"),
                ("description", "Specifications"),
                ("make", "Make / permitted alternatives"),
                ("model", "Model / size"),
                ("quantity", "Quantity as stated (e.g. 1W + 1S)"),
                ("unit", "Quantity unit"),
                ("remarks", "Accessories / notes"),
            ]:
                fn = (
                    st.text_area
                    if field in ["description", "remarks"]
                    else st.text_input
                )
                row[field] = fn(
                    label2, value=str(row.get(field, "")), key=f"pe_{key}_{uid}_{field}"
                )
            c1, c2, c3 = st.columns(3)
            if c1.button("Move up", key="pe_up_" + uid, disabled=index == 0):
                action = ("up", index)
            if c2.button(
                "Move down", key="pe_down_" + uid, disabled=index == len(rows) - 1
            ):
                action = ("down", index)
            if c3.button("Remove row", key="pe_remove_" + uid):
                action = ("remove", index)
    if action:
        kind, i = action
        if kind == "remove":
            rows.pop(i)
        else:
            j = i - 1 if kind == "up" else i + 1
            rows[i], rows[j] = rows[j], rows[i]
        st.rerun()
    for index, row in enumerate(rows):
        row["sr_no"] = index + 1
    return rows


def render_costing(snapshot, actor):
    st.markdown("#### Internal vendor cost and pricing basis")
    st.caption(
        "Private costing is excluded from the customer document. Markup = profit / cost; margin = profit / selling price. No rate is inferred from Quotation 173."
    )
    internal = snapshot.setdefault("internal_costing", {})
    if internal.get("vendor_costs"):
        st.json(internal["vendor_costs"], expanded=False)
    for key, label in [
        ("vendor_cost", "Confirmed vendor cost (₹)"),
        ("freight", "Internal freight (₹)"),
        ("installation", "Internal installation / engineering (₹)"),
        ("other", "Other internal costs (₹)"),
    ]:
        internal[key] = st.text_input(
            label, str(internal.get(key, "")), key="pe_cost_" + key
        )
    internal["tax_basis"] = st.selectbox(
        "Vendor tax / charge basis",
        ["Unconfirmed", "Exclusive", "Inclusive"],
        index=["Unconfirmed", "Exclusive", "Inclusive"].index(
            internal.get("tax_basis", "Unconfirmed")
        ),
        key="pe_cost_tax",
    )
    internal["basis"] = st.selectbox(
        "Optional selling-price calculation",
        ["Explicit selling price", "Markup on cost", "Margin on selling price"],
        index=[
            "Explicit selling price",
            "Markup on cost",
            "Margin on selling price",
        ].index(internal.get("basis", "Explicit selling price")),
        key="pe_cost_basis",
    )
    internal["percent"] = st.text_input(
        "Markup or margin %", str(internal.get("percent", "")), key="pe_cost_percent"
    )
    if internal["basis"] != "Explicit selling price":
        from decimal import Decimal, InvalidOperation

        try:
            cost = sum(
                Decimal(internal.get(k) or "0")
                for k in ["vendor_cost", "freight", "installation", "other"]
            )
            pct = Decimal(internal["percent"]) / 100
            if (
                cost <= 0
                or pct < 0
                or (internal["basis"] == "Margin on selling price" and pct >= 1)
            ):
                raise ValueError()
            proposal = (
                cost * (1 + pct)
                if internal["basis"] == "Markup on cost"
                else cost / (1 - pct)
            )
            internal["calculated_selling_price"] = str(
                proposal.quantize(Decimal(".01"))
            )
            st.info(
                "Calculated suggestion ₹ "
                + internal["calculated_selling_price"]
                + ". Enter the approved price in the pricing schedule; this does not change it automatically."
            )
            rows = st.session_state.get(
                "editor_pricing_items", snapshot.get("pricing_items", [])
            )
            if rows:
                selected = st.selectbox(
                    "Apply calculated base price to a single-quantity selling line",
                    list(range(len(rows))),
                    format_func=lambda i: rows[i].get("item_name") or f"Line {i + 1}",
                    key="pe_cost_target",
                )
                if st.button(
                    "Approve calculation and apply base selling price",
                    key="pe_cost_apply",
                    disabled=internal.get("tax_basis") == "Unconfirmed",
                ):
                    if Decimal(str(rows[selected].get("quantity") or "0")) != 1:
                        st.error(
                            "Use a quantity of 1 for this lump-sum cost calculation."
                        )
                    else:
                        from services.plant_review import stamp

                        internal["approved_calculation"] = {
                            "user": actor.id,
                            "timestamp": stamp(),
                            "basis": internal["basis"],
                            "percent": internal["percent"],
                            "cost": str(cost),
                            "selling_price": internal["calculated_selling_price"],
                        }
                        rows[selected]["rate"] = internal["calculated_selling_price"]
                        rows[selected]["amount"] = internal["calculated_selling_price"]
                        rows[selected]["origin"] = (
                            "Derived through an approved conversion or calculation"
                        )
                        snapshot["pricing_items"] = rows
                        st.session_state["editor_pricing_items"] = rows
                        st.session_state.pop(f"pe_pi_{rows[selected]['uid']}_rate", None)
                        st.rerun()
        except (InvalidOperation, ValueError):
            st.info("Enter valid costs and percentage to calculate a suggestion.")


def render_terms(snapshot, key, master, label):
    rows = snapshot.setdefault(key, [])
    st.markdown("#### " + label)
    if st.button("Add " + label + " clause", key="pe_add_" + key):
        rows.append(
            {"uid": uuid.uuid4().hex, "title": "", "text": "", "origin": "User-entered"}
        )
        st.rerun()
    with st.expander("Approved Nirmaan master clauses"):
        options = {str(t.get("id", i)): t for i, t in enumerate(master)}
        if options:
            selected = st.selectbox(
                "Master clause",
                list(options),
                format_func=lambda k: options[k].get("title", k),
                key="pe_master_" + key,
            )
            term = options[selected]
            alternatives = term.get("alternatives") or [term.get("text", "")]
            wording = st.selectbox(
                "Applicable wording", alternatives, key="pe_master_wording_" + key
            )
            if st.button("Add master clause for review", key="pe_master_add_" + key):
                row = copy.deepcopy(term)
                row.update(
                    uid=uuid.uuid4().hex, text=wording, origin="Nirmaan standard"
                )
                rows.append(row)
                st.rerun()
    removed = None
    for i, row in enumerate(rows):
        row.setdefault("uid", uuid.uuid4().hex)
        uid = row["uid"]
        with st.expander(row.get("title") or "Untitled clause"):
            row["title"] = st.text_input(
                "Clause heading",
                value=row.get("title", ""),
                key=f"pe_{key}_{uid}_title",
            )
            row["text"] = st.text_area(
                "Clause wording", value=row.get("text", ""), key=f"pe_{key}_{uid}_text"
            )
            if st.button("Remove clause", key="pe_term_remove_" + uid):
                removed = i
    if removed is not None:
        rows.pop(removed)
        st.rerun()
    return rows


def render_blocks(snapshot):
    rows = snapshot.setdefault("custom_sections", [])
    st.caption(
        "User additions remain separate from vendor facts. Blocks appear before the pricing page."
    )
    kind = st.selectbox(
        "Content type",
        ["Paragraph", "Heading", "Bullets", "Image"],
        key="pe_block_kind",
    )
    if st.button("Add content block", key="pe_block_add"):
        rows.append(
            {
                "uid": uuid.uuid4().hex,
                "kind": kind,
                "title": "",
                "content": "",
                "origin": "User-entered",
            }
        )
        st.rerun()
    action = None
    for i, row in enumerate(rows):
        row.setdefault("uid", uuid.uuid4().hex)
        uid = row["uid"]
        with st.expander(
            f"{i + 1}. {row.get('kind', 'Paragraph')} {row.get('title', '')}"
        ):
            row["title"] = st.text_input(
                "Heading / caption", row.get("title", ""), key="pe_block_title_" + uid
            )
            if row.get("kind") == "Image":
                upload = st.file_uploader(
                    "Image", type=["png", "jpg", "jpeg"], key="pe_block_image_" + uid
                )
                if upload:
                    from storage.local import default_storage
                    from storage.paths import sanitize_filename
                    import hashlib

                    b = upload.getvalue()
                    row["path"] = default_storage.save(
                        "plant_content/"
                        + hashlib.sha256(b).hexdigest()
                        + "-"
                        + sanitize_filename(upload.name),
                        b,
                    )
                row["caption"] = row["title"]
            else:
                row["content"] = st.text_area(
                    "Content (one bullet per line for Bullets)",
                    row.get("content", ""),
                    key="pe_block_content_" + uid,
                )
            c1, c2, c3 = st.columns(3)
            if c1.button("Move up", key="pe_block_up_" + uid, disabled=i == 0):
                action = ("up", i)
            if c2.button(
                "Move down", key="pe_block_down_" + uid, disabled=i == len(rows) - 1
            ):
                action = ("down", i)
            if c3.button("Remove block", key="pe_block_remove_" + uid):
                action = ("remove", i)
    if action:
        kind, i = action
        if kind == "remove":
            rows.pop(i)
        else:
            j = i - 1 if kind == "up" else i + 1
            rows[i], rows[j] = rows[j], rows[i]
        st.rerun()
    return rows


def render_water(snapshot):
    from services.plant_review import ensure_water_grid

    ensure_water_grid(snapshot)
    tech = snapshot["technical"]
    grid = tech.setdefault("water_grid", {"columns": [], "rows": []})
    st.markdown("#### Water characteristics and treatment stages")
    st.caption(
        "Keep inequalities, ranges, units and testing conditions as stated. A dash remains unspecified. Every row and stage has a stable ID."
    )
    if st.button("Add treatment-stage column", key="pe_water_add_col"):
        grid["columns"].append({"uid": uuid.uuid4().hex, "label": ""})
        st.rerun()
    if st.button("Add water parameter", key="pe_water_add_row"):
        grid["rows"].append(
            {"uid": uuid.uuid4().hex, "cells": {c["uid"]: "" for c in grid["columns"]}}
        )
        st.rerun()
    removed_col = None
    removed_row = None
    for col in grid["columns"]:
        c1, c2 = st.columns([5, 1])
        col["label"] = c1.text_input(
            "Stage / parameter heading", col["label"], key="pe_water_col_" + col["uid"]
        )
        if c2.button("Remove column", key="pe_water_remove_col_" + col["uid"]):
            removed_col = col["uid"]
    for row in grid["rows"]:
        with st.expander("Water parameter " + next(iter(row["cells"].values()), "")):
            for col in grid["columns"]:
                row["cells"][col["uid"]] = st.text_input(
                    col["label"] or "Unspecified stage",
                    row["cells"].get(col["uid"], ""),
                    key="pe_water_" + row["uid"] + "_" + col["uid"],
                )
            if st.button("Remove parameter", key="pe_water_remove_" + row["uid"]):
                removed_row = row["uid"]
    if removed_col:
        grid["columns"] = [c for c in grid["columns"] if c["uid"] != removed_col]
        for row in grid["rows"]:
            row["cells"].pop(removed_col, None)
    if removed_row:
        grid["rows"] = [r for r in grid["rows"] if r["uid"] != removed_row]
    if removed_col or removed_row:
        st.rerun()
    tech["water_notes"] = st.text_area(
        "Water-stage notes and qualifications",
        tech.get("water_notes", ""),
        key="pe_water_notes",
    )


def render_image(snapshot):
    from pathlib import Path
    from storage.local import default_storage
    from storage.paths import sanitize_filename
    import hashlib

    current = snapshot.get("plant_image") or {}
    source=st.radio('Image source',['Upload from device','Plant image library'],horizontal=True,key='pe_image_source')
    if source=='Plant image library':
        from ui.components.library_image_selector import render_library_image_selector
        if not isinstance(snapshot.get('plant_image'),dict):snapshot['plant_image']={}
        render_library_image_selector(snapshot['plant_image'],'pe_image')
    upload = st.file_uploader(
        "Upload image from device",
        type=["png", "jpg", "jpeg"],
        key="pe_image_upload",
    ) if source=="Upload from device" else None
    if upload:
        b = upload.getvalue()
        fingerprint = hashlib.sha256(b).hexdigest()
        if current.get("checksum") != fingerprint:
            saved_path = default_storage.save(
                "plant_content/"
                + fingerprint
                + "-"
                + sanitize_filename(upload.name),
                b,
            )
            snapshot["plant_image"] = {
                "id": "uploaded_custom",
                "name": upload.name,
                "path": saved_path,
                "checksum": fingerprint,
                "origin": "User-entered",
            }
            st.rerun()

    current = snapshot.get("plant_image") or {}
    if current and current.get("path") and Path(current["path"]).is_file():
        st.image(current["path"], width=450)
        if st.button("Remove opening-page image", key="pe_image_remove"):
            snapshot["plant_image"] = None
            snapshot["add_image"] = False
            st.session_state.pop("pe_image_upload", None)
            st.session_state.pop("pe_add_image_radio", None)
            st.rerun()
