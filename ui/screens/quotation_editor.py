from __future__ import annotations

import streamlit as st

from models.user import User
from services.quotations import get_quotation_bundle
from ui.editors import (
    render_commercial_editor,
    render_miscellaneous_editor,
    render_plant_equipment_editor,
)


def render(user: User) -> None:
    qid = st.session_state.get("edit_quotation_id")
    if not qid:
        st.session_state["page"] = "quotation_history"
        st.rerun()

    rev_num = st.session_state.get("edit_revision_number")

    try:
        bundle = get_quotation_bundle(qid, rev_num, actor=user)
    except Exception as e:
        st.error(f"Failed to load quotation: {e}")
        if st.button("Return to History"):
            st.session_state["page"] = "quotation_history"
            st.rerun()
        return

    q = bundle["quotation"]
    from services.permissions import require_quotation
    try:
        require_quotation(user, q, edit=True)
    except PermissionError as exc:
        st.error(str(exc)); return
    editor_identity = (q.id, bundle["revision"].id)
    if st.session_state.get("editor_identity") != editor_identity:
        for key in list(st.session_state):
            if key.startswith(("editor_", "pr_", "gen_", "eq_", "term_", "custom_terms", "custom_term_", "ai_", "pe_", "new_c_", "csec_")):
                st.session_state.pop(key, None)
        st.session_state["editor_identity"] = editor_identity
    if q.quotation_format == "plant_equipment":
        import copy
        if st.session_state.get("pe_draft_identity") != editor_identity:
            st.session_state["pe_draft"] = copy.deepcopy(bundle["snapshot"])
            st.session_state["pe_draft_identity"] = editor_identity
        bundle["snapshot"] = st.session_state["pe_draft"]
    fmt = q.quotation_format

    if fmt == "plant_equipment":
        render_plant_equipment_editor(user, bundle)
    elif fmt == "miscellaneous":
        render_miscellaneous_editor(user, bundle)
    elif fmt == "commercial":
        render_commercial_editor(user, bundle)
    else:
        render_plant_equipment_editor(user, bundle)
