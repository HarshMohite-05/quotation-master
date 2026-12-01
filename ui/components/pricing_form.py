from __future__ import annotations

from typing import Any

import streamlit as st

from services.calculations import calculate_quotation_totals, format_inr


def render_pricing_form(
    pricing_items: list[dict[str, Any]], pricing_settings: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Renders interactive pricing schedule editor with real-time deterministic calculations."""
    st.markdown("#### Commercial Offer & Pricing Schedule")
    st.caption("GST is stated as extra by default. A nonzero GST rate explicitly adds tax to the total.")

    if "editor_pricing_items" not in st.session_state:
        st.session_state.editor_pricing_items = [p.to_dict() if hasattr(p, "to_dict") else dict(p) for p in pricing_items]

    items = st.session_state.editor_pricing_items
    settings = dict(pricing_settings or {})

    with st.expander("+ Add Commercial Line Item", expanded=(len(items) == 0)):
        with st.form("add_pricing_item_form", clear_on_submit=True):
            col_a, col_b = st.columns([2.5, 1.5])
            with col_a:
                item_name = st.text_input("Scope / Item Description *", placeholder="e.g. Design & Supply of 5000 LPH RO System Skid")
                description = st.text_area("Scope Inclusions", placeholder="Detailed commercial description...", height=68)
            with col_b:
                qty = st.text_input("Quantity", value="1")
                unit = st.selectbox("Unit", ["Lot", "Job", "Set", "Nos", "Package"], index=0)
                rate = st.text_input("Basic Rate (₹) *", value="0.00")
                disc = st.text_input("Discount %", value="0.00")
                tax = st.selectbox("GST Rate %", [0, 5, 12, 18, 28], index=0)

            if st.form_submit_button("Add Commercial Line Item"):
                if item_name.strip():
                    items.append({
                        "item_type": "pricing",
                        "sr_no": len(items) + 1,
                        "item_name": item_name.strip(),
                        "description": description.strip(),
                        "quantity": qty.strip() or "1",
                        "unit": unit,
                        "rate": rate.strip() or "0.00",
                        "discount_percent": disc.strip() or "0.00",
                        "tax_percent": str(tax),
                    })
                    st.session_state.editor_pricing_items = items
                    st.rerun()

    if len(items) > 1:
        order = st.text_input("Line order (comma-separated serials)", value=",".join(str(i+1) for i in range(len(items))))
        if st.button("Apply line order"):
            try:
                positions = [int(value.strip()) - 1 for value in order.split(",")]
                if sorted(positions) != list(range(len(items))): raise ValueError()
                st.session_state.editor_pricing_items = [items[i] for i in positions]
                for key in list(st.session_state):
                    if key.startswith("pr_"): st.session_state.pop(key, None)
                st.rerun()
            except ValueError: st.error("Enter every serial exactly once.")
    kept_items = []
    for idx, it in enumerate(items):
        with st.container():
            c1, c2, c3, c4 = st.columns([0.4, 3, 2, 0.6])
            with c1:
                st.markdown(f"**#{idx+1}**")
            with c2:
                n = st.text_input("Scope Item Title", value=it.get("item_name", ""), key=f"pr_name_{idx}")
                d = st.text_area("Scope Description", value=it.get("description", ""), key=f"pr_desc_{idx}", height=68)
            with c3:
                c_q, c_u = st.columns(2)
                with c_q:
                    q = st.text_input("Qty", value=str(it.get("quantity", "1")), key=f"pr_qty_{idx}")
                with c_u:
                    u = st.text_input("Unit", value=str(it.get("unit", "Lot")), key=f"pr_unit_{idx}")
                c_r, c_d = st.columns(2)
                with c_r:
                    r = st.text_input("Rate (₹)", value=str(it.get("rate", "0.00")), key=f"pr_rate_{idx}")
                with c_d:
                    disc_p = st.text_input("Disc %", value=str(it.get("discount_percent", "0.00")), key=f"pr_disc_{idx}")
                tax_rates = [0, 5, 12, 18, 28]
                stored_tax = float(it.get("tax_percent") or 0)
                if stored_tax not in tax_rates:
                    tax_rates.append(stored_tax)
                tx = st.selectbox("GST %", tax_rates, index=tax_rates.index(stored_tax), key=f"pr_tx_{idx}")
            with c4:
                st.write("")
                st.write("")
                if st.button("🗑️", key=f"pr_del_{idx}"):
                    st.session_state.editor_pricing_items = [row for position, row in enumerate(items) if position != idx]
                    for widget_key in list(st.session_state):
                        if widget_key.startswith('pr_'):
                            st.session_state.pop(widget_key, None)
                    st.rerun()

            it.update({
                "sr_no": idx + 1,
                "item_name": n,
                "description": d,
                "quantity": q,
                "unit": u,
                "rate": r,
                "discount_percent": disc_p,
                "tax_percent": str(tx),
            })
            kept_items.append(it)
            st.divider()

    st.session_state.editor_pricing_items = kept_items

    # Commercial Overheads & Discount Adjustments
    st.markdown("##### Commercial Adjustments")
    c_ov1, c_ov2 = st.columns(2)
    with c_ov1:
        settings["overall_discount"] = st.text_input(
            "Overall Commercial Discount (₹ Lump-Sum)",
            value=str(settings.get("overall_discount", "0.00")),
        )
    with c_ov2:
        settings["additional_charges"] = st.text_input(
            "Additional Charges (Freight / Wooden Packing / Insurance)",
            value=str(settings.get("additional_charges", "0.00")),
        )

    # Calculate Totals Deterministically
    totals = calculate_quotation_totals(
        kept_items,
        overall_discount=settings.get("overall_discount", 0),
        additional_charges=settings.get("additional_charges", 0),
    )

    # Financial Summary Dashboard Card
    col_w, col_s = st.columns([1.5, 1])
    with col_s:
        st.markdown(
            f"""
            <div style="background: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 6px; padding: 16px; margin-top: 10px;">
                <div style="display: flex; justify-content: space-between; margin-bottom: 6px; font-size: 13px;">
                    <span>Basic Subtotal:</span>
                    <strong>{format_inr(totals['subtotal'])}</strong>
                </div>
                <div style="display: flex; justify-content: space-between; margin-bottom: 6px; font-size: 13px;">
                    <span>Total GST / Tax:</span>
                    <strong>{format_inr(totals['tax_amount'])}</strong>
                </div>
                <div style="display: flex; justify-content: space-between; margin-bottom: 6px; font-size: 13px;">
                    <span>Additional Charges:</span>
                    <strong>{format_inr(totals['additional_charges'])}</strong>
                </div>
                <div style="display: flex; justify-content: space-between; margin-bottom: 6px; font-size: 13px;">
                    <span>Round Off:</span>
                    <strong>{format_inr(totals['round_off'])}</strong>
                </div>
                <hr style="margin: 8px 0; border: 0; border-top: 2px solid #004B87;">
                <div style="display: flex; justify-content: space-between; font-size: 16px; color: #004B87;">
                    <strong>Grand Total:</strong>
                    <strong>{totals['formatted_grand_total']}</strong>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_w:
        st.info(f"**Amount in Words:**\n{totals['grand_total_in_words']}")

    return kept_items, settings, totals
