from __future__ import annotations

from typing import Any

import streamlit as st


def render_custom_sections(sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Renders custom user-defined sections manager."""
    st.markdown("#### Custom Document Sections")
    st.caption("Add specialized technical notes, battery limit clarifications, warranty caveats, or delivery notes:")

    if "editor_custom_sections" not in st.session_state:
        st.session_state.editor_custom_sections = [dict(s) for s in sections]

    sec_list = st.session_state.editor_custom_sections

    with st.expander("+ Add New Custom Section"):
        with st.form("add_custom_sec_form", clear_on_submit=True):
            title = st.text_input("Section Title *", placeholder="e.g. Special Operational Warranty Note")
            content = st.text_area("Section Content *", placeholder="Enter technical/commercial text...", height=130)
            if st.form_submit_button("Add Section"):
                if title.strip() and content.strip():
                    sec_list.append({
                        "title": title.strip(),
                        "content": content.strip(),
                        "order": len(sec_list) + 1,
                    })
                    st.session_state.editor_custom_sections = sec_list
                    st.rerun()

    kept = []
    for idx, s in enumerate(sec_list):
        with st.container():
            c1, c2 = st.columns([5, 1])
            with c1:
                t = st.text_input(f"Section #{idx+1} Title", value=s.get("title", ""), key=f"csec_t_{idx}")
                c = st.text_area(f"Content", value=s.get("content", ""), key=f"csec_c_{idx}", height=100)
            with c2:
                st.write("")
                st.write("")
                if st.button("🗑️ Remove", key=f"csec_del_{idx}"):
                    st.session_state.editor_custom_sections = [section for position, section in enumerate(sec_list) if position != idx]
                    for widget_key in list(st.session_state):
                        if widget_key.startswith('csec_'):
                            st.session_state.pop(widget_key, None)
                    st.rerun()

            s["title"] = t
            s["content"] = c
            s["order"] = idx + 1
            kept.append(s)
            st.divider()

    st.session_state.editor_custom_sections = kept
    return kept
