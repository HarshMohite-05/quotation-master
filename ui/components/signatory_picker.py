from __future__ import annotations

from typing import Any

import streamlit as st

from services.assets import get_signatories


def render_signatory_picker(current_signatory: dict[str, Any], *, editable: bool = True, key_prefix: str = "signatory", optional: bool = False) -> dict[str, Any]:
    """Renders authorized signatory picker component."""
    current = current_signatory or {}
    st.markdown("#### Signatory Details")
    if not editable:
        st.write(current.get("name", ""))
        st.caption(current.get("email", ""))
        return dict(current)
    name = st.text_input("Signatory Name", value=current.get("name", ""), key=key_prefix+"_name")
    email = st.text_input("Signatory Email", value=current.get("email", "info@nirmaanwatertech.com"), key=key_prefix+"_email")
    designation = st.text_input("Signatory Designation", value=current.get("designation", "Authorized Signatory"), key=key_prefix+"_designation")
    return {**current, "name": name, "email": email, "designation": designation}
