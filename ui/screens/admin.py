from __future__ import annotations

import streamlit as st

from database.repositories import audit_log
from models.user import User
from services.permissions import has_permission, require
from ui.admin import (
    render_employee_management,
    render_image_library,
    render_quotation_register,
    render_seal_management,
    render_standard_terms,
    render_template_management,
)


def render(user: User) -> None:
    # Security requirement: check permissions at service layer too
    if not (has_permission(user, "admin.employees") or has_permission(user, "admin.register")):
        st.error("Access Denied: You do not have permission to view administrator screens.")
        return

    st.markdown("## Administration & Governance")
    st.caption("System administration for Nirmaan WaterTech Solutions Pvt. Ltd.")

    available_tabs = []
    tab_renders = []

    if has_permission(user, "admin.register"):
        available_tabs.append("Quotation Register")
        tab_renders.append(render_quotation_register)

    if has_permission(user, "admin.employees"):
        available_tabs.append("Employees")
        tab_renders.append(render_employee_management)

    if has_permission(user, "admin.templates"):
        available_tabs.append("Word Templates")
        tab_renders.append(render_template_management)

    if has_permission(user, "admin.seals"):
        available_tabs.append("Company Seals")
        tab_renders.append(render_seal_management)

    if has_permission(user, "admin.images"):
        available_tabs.append("Plant Images")
        tab_renders.append(render_image_library)

    if has_permission(user, "admin.terms"):
        available_tabs.append("Standard Terms")
        tab_renders.append(render_standard_terms)

    if has_permission(user, "admin.signatures"):
        from ui.admin.approved_assets import render_approved_assets
        available_tabs.append("Approved Signatories & Agreement")
        tab_renders.append(render_approved_assets)

    if has_permission(user, "admin.audit_log"):
        available_tabs.append("Audit Logs")
        tab_renders.append(None)

    if not available_tabs:
        st.info("No administrative modules accessible for your role.")
        return

    st_tabs = st.tabs(available_tabs)
    for idx, tab_fn in enumerate(tab_renders):
        with st_tabs[idx]:
            if tab_fn:
                tab_fn(user)
            else:
                # Audit Logs
                st.markdown("### System Audit Logs")
                st.caption("Immutable record of system operations, user logins, and quotation lifecycle events.")
                logs = audit_log.list_logs(limit=100)
                if logs:
                    log_data = []
                    for l in logs:
                        log_data.append({
                            "Timestamp": l["created_at"].strftime("%Y-%m-%d %H:%M:%S") if l["created_at"] else "",
                            "User": l.get("user_name") or "System",
                            "Email": l.get("user_email") or "",
                            "Action": l.get("action", "").replace("_", " ").title(),
                            "Target Entity": l.get("entity") or "-",
                            "Target ID": l.get("entity_id") or "-",
                            "Details": l.get("details") or "",
                        })
                    st.dataframe(log_data, use_container_width=True, hide_index=True)
                else:
                    st.info("No audit logs recorded yet.")
