from __future__ import annotations

from typing import Any

import streamlit as st

from config.settings import commercial_terms


def render_terms_selector(selected_terms: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Renders commercial terms selector allowing inclusion, exclusion, and custom edits."""
    st.markdown("#### Commercial Terms & Conditions")
    all_std = commercial_terms()

    # Build active map from current revision snapshot
    current_map = {t.get("id"): t.get("text") for t in selected_terms if t.get("id")}

    final_terms = []
    if "custom_terms" not in st.session_state:
        st.session_state["custom_terms"] = [t for t in selected_terms if str(t.get("id", "")).startswith("custom_")]

    for std in all_std:
        t_id = std.get("id")
        t_title = std.get("title", t_id)
        default_text = std.get("text", "")

        is_selected = t_id in current_map if current_map else std.get("is_default", True)
        current_text = current_map.get(t_id, default_text)

        with st.container():
            inc = st.checkbox(f"**{t_title}**", value=is_selected, key=f"term_inc_{t_id}")
            if inc:
                if std.get("alternatives"):
                    current_text = st.selectbox("Select applicable alternative", std["alternatives"], index=std["alternatives"].index(current_text) if current_text in std["alternatives"] else 0, key=f"term_alt_{t_id}")
                edited_text = st.text_area(
                    f"Wording for {t_title}",
                    value=current_text,
                    key=f"term_txt_{t_id}",
                    height=68,
                    label_visibility="collapsed",
                )
                final_terms.append({
                    "id": t_id,
                    "title": t_title,
                    "category": std.get("category", "commercial"),
                    "text": edited_text.strip(),
                    "sort_order": std.get("sort_order", 0),
                })
        st.divider()

    # Allow adding a custom term
    with st.expander("+ Add Additional Commercial Condition"):
        with st.form("add_custom_term_form", clear_on_submit=True):
            ct_title = st.text_input("Term Title", placeholder="e.g. Special Inspection Terms")
            ct_text = st.text_area("Term Condition Text", placeholder="Detailed commercial clause...", height=68)
            if st.form_submit_button("Add Condition"):
                if ct_title.strip() and ct_text.strip():
                    st.session_state["custom_terms"].append({
                        "id": f"custom_{len(final_terms)+1}",
                        "title": ct_title.strip(),
                        "category": "commercial",
                        "text": ct_text.strip(),
                        "sort_order": len(final_terms) * 10,
                    })
                    st.rerun()

    for index, term in enumerate(st.session_state["custom_terms"]):
        term["text"] = st.text_area(term["title"], value=term["text"], key=f"custom_term_{index}")
    return final_terms + st.session_state["custom_terms"]
