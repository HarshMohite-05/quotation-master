from __future__ import annotations

from typing import Any

import streamlit as st


def render_item_table(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Generic interactive item table component."""
    if "editor_generic_items" not in st.session_state:
        st.session_state.editor_generic_items = [dict(i) for i in items]

    items_list = st.session_state.editor_generic_items

    with st.expander("+ Add New Item", expanded=(len(items_list) == 0)):
        with st.form("add_generic_item_form", clear_on_submit=True):
            c1, c2 = st.columns([2, 1])
            with c1:
                name = st.text_input("Item Name *", placeholder="e.g. RO Membrane 8040")
                desc = st.text_area("Description / Make / Spec", placeholder="e.g. FilmTec BW30-400 High Rejection", height=68)
            with c2:
                qty = st.text_input("Quantity", value="1")
                unit = st.selectbox("Unit", ["Nos", "Sets", "Bags", "Drums", "Lot", "Kg", "Mtrs"], index=0)
                rate = st.text_input("Unit Rate (₹)", value="0.00")
                tax = st.selectbox("GST %", [0, 5, 12, 18, 28], index=0)

            if st.form_submit_button("Add Item"):
                if name.strip():
                    items_list.append({
                        "item_type": "pricing",
                        "sr_no": len(items_list) + 1,
                        "item_name": name.strip(),
                        "description": desc.strip(),
                        "quantity": qty.strip() or "1",
                        "unit": unit,
                        "rate": rate.strip() or "0.00",
                        "discount_percent": "0.00",
                        "tax_percent": str(tax),
                    })
                    st.session_state.editor_generic_items = items_list
                    st.rerun()

    kept = []
    for idx, it in enumerate(items_list):
        c_idx, c_info, c_fin, c_act = st.columns([0.4, 3, 2, 0.6])
        with c_idx:
            st.markdown(f"**#{idx+1}**")
        with c_info:
            n = st.text_input("Item Name", value=it.get("item_name", ""), key=f"gen_name_{idx}")
            d = st.text_area("Description", value=it.get("description", ""), key=f"gen_desc_{idx}", height=68)
        with c_fin:
            q = st.text_input("Qty", value=str(it.get("quantity", "1")), key=f"gen_qty_{idx}")
            u = st.text_input("Unit", value=str(it.get("unit", "Nos")), key=f"gen_unit_{idx}")
            r = st.text_input("Rate (₹)", value=str(it.get("rate", "0.00")), key=f"gen_rate_{idx}")
            tax_rates = [0, 5, 12, 18, 28]
            stored_tax = float(it.get("tax_percent") or 0)
            if stored_tax not in tax_rates:
                tax_rates.append(stored_tax)
            t = st.selectbox("Tax %", tax_rates, index=tax_rates.index(stored_tax), key=f"gen_tax_{idx}")
        with c_act:
            st.write("")
            st.write("")
            if st.button("🗑️", key=f"gen_del_{idx}"):
                st.session_state.editor_generic_items = [row for position, row in enumerate(items_list) if position != idx]
                for widget_key in list(st.session_state):
                    if widget_key.startswith('gen_'):
                        st.session_state.pop(widget_key, None)
                st.rerun()

        it.update({
            "sr_no": idx + 1,
            "item_name": n,
            "description": d,
            "quantity": q,
            "unit": u,
            "rate": r,
            "tax_percent": str(t),
        })
        kept.append(it)
        st.divider()

    st.session_state.editor_generic_items = kept
    return kept
