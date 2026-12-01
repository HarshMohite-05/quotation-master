from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st


def render_equipment_table(equipment_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Renders interactive bill of quantity / equipment table with add/edit/delete/reorder support."""
    st.markdown("#### Equipment Bill of Quantities (BOM)")

    # Session state key for equipment
    if "editor_equipment" not in st.session_state:
        st.session_state.editor_equipment = [e.to_dict() if hasattr(e, "to_dict") else dict(e) for e in equipment_items]

    eq_list = st.session_state.editor_equipment

    # Quick Add Row Expandable
    with st.expander("+ Add Equipment Line Item", expanded=(len(eq_list) == 0)):
        with st.form("add_equipment_form", clear_on_submit=True):
            c1, c2, c3 = st.columns([1.5, 2, 1])
            with c1:
                item_name = st.text_input("Equipment Name *", placeholder="e.g. High Pressure RO Feed Pump")
                make = st.text_input("Make / Brand", placeholder="e.g. Grundfos / CNP")
                model = st.text_input("Model", placeholder="e.g. CRN 5-24")
            with c2:
                description = st.text_area("Detailed Specifications", placeholder="e.g. Vertical multistage pump, SS316 wetted parts, with TEFC IE3 motor", height=130)
            with c3:
                qty = st.text_input("Quantity", value="1")
                unit = st.selectbox("Unit", ["Nos", "Sets", "Lot", "Mtrs", "Kg"], index=0)
                remarks = st.text_input("Remarks", placeholder="e.g. 1 Working + 1 Standby")

            submitted = st.form_submit_button("Add Item", type="secondary")
            if submitted and item_name.strip():
                new_item = {
                    "item_type": "equipment",
                    "sr_no": len(eq_list) + 1,
                    "item_name": item_name.strip(),
                    "description": description.strip(),
                    "make": make.strip(),
                    "model": model.strip(),
                    "quantity": qty.strip() or "1",
                    "unit": unit,
                    "remarks": remarks.strip(),
                }
                eq_list.append(new_item)
                st.session_state.editor_equipment = eq_list
                st.rerun()

    if not eq_list:
        st.info("No equipment items added yet. Click above to add items.")
        return []

    # Display editable list of items
    items_to_keep = []
    for idx, it in enumerate(eq_list):
        with st.container():
            c_sr, c_main, c_qty, c_del = st.columns([0.5, 3.5, 1.2, 0.8])
            with c_sr:
                st.markdown(f"**#{idx + 1}**")
            with c_main:
                e_name = st.text_input(f"Item #{idx+1} Name", value=it.get("item_name", ""), key=f"eq_name_{idx}")
                e_desc = st.text_area(f"Specifications", value=it.get("description", ""), key=f"eq_desc_{idx}", height=68)
                c_sub1, c_sub2 = st.columns(2)
                with c_sub1:
                    e_make = st.text_input(f"Make", value=it.get("make", ""), key=f"eq_make_{idx}")
                with c_sub2:
                    e_model = st.text_input(f"Model", value=it.get("model", ""), key=f"eq_model_{idx}")
            with c_qty:
                e_qty = st.text_input(f"Qty", value=str(it.get("quantity", "1")), key=f"eq_qty_{idx}")
                e_unit = st.text_input(f"Unit", value=str(it.get("unit", "Nos")), key=f"eq_unit_{idx}")
                e_rem = st.text_input(f"Remarks", value=str(it.get("remarks", "")), key=f"eq_rem_{idx}")
            with c_del:
                st.write("")
                st.write("")
                if st.button("🗑️", key=f"eq_del_{idx}", help="Delete item"):
                    st.session_state.editor_equipment = [row for position, row in enumerate(eq_list) if position != idx]
                    for widget_key in list(st.session_state):
                        if widget_key.startswith('eq_'):
                            st.session_state.pop(widget_key, None)
                    st.rerun()

            it.update({
                "sr_no": idx + 1,
                "item_name": e_name,
                "description": e_desc,
                "make": e_make,
                "model": e_model,
                "quantity": e_qty,
                "unit": e_unit,
                "remarks": e_rem,
            })
            items_to_keep.append(it)
            st.divider()

    st.session_state.editor_equipment = items_to_keep
    return items_to_keep
