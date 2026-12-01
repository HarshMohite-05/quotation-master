from __future__ import annotations

import streamlit as st

from models.quotation import Quotation
from models.revision import QuotationRevision


def render_quotation_header(quotation: Quotation, revision: QuotationRevision, last_saved: str = "") -> None:
    """Renders prominent status and metadata banner for the quotation editor."""
    status_cls = "badge-draft"
    st_val = quotation.status
    if st_val == "Approved":
        status_cls = "badge-approved"
    elif st_val == "Generated":
        status_cls = "badge-generated"
    elif st_val in ("Under Review", "Revision Requested"):
        status_cls = "badge-review"

    col_title, col_meta = st.columns([2, 1.2])
    with col_title:
        st.markdown(
            f"""
            <div style="display: flex; align-items: baseline; gap: 12px; margin-bottom: 4px;">
                <h2 style="margin: 0; font-size: 24px; color: #004B87;">{quotation.quotation_number}</h2>
                <span style="background: #E2E8F0; color: #1E293B; font-weight: 700; padding: 2px 8px; border-radius: 4px; font-size: 13px;">REV {revision.revision_number}</span>
                <span class="{status_cls}">{quotation.status}</span>
            </div>
            <div style="color: #64748B; font-size: 13px;">
                <strong>Format:</strong> {quotation.quotation_format.replace('_', ' ').title()} &nbsp;|&nbsp;
                <strong>Office:</strong> {quotation.city.title()} &nbsp;|&nbsp;
                <strong>Subject:</strong> {quotation.subject or 'N/A'}
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_meta:
        if last_saved:
            st.markdown(
                f"""
                <div style="text-align: right; color: #059669; font-size: 12px; margin-top: 6px;">
                    ● <strong>Last saved:</strong> {last_saved}
                </div>
                """,
                unsafe_allow_html=True,
            )
    st.divider()
