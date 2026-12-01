from __future__ import annotations

from typing import Any

import streamlit as st

from ai.quotation_analysis import analyze_quotation_content
from services.review import generate_quotation_review_report


def render_review_checklist(bundle: dict[str, Any]) -> bool:
    """Renders quotation health check and validation checklist before generation.

    Returns True if quotation passes all mandatory criteria.
    """
    report = generate_quotation_review_report(bundle)
    checklist = report["checklist"]
    warnings = report["warnings"]
    suggestions = report["suggestions"]

    st.markdown("#### Quotation Pre-Generation Review")

    if report["is_ready"]:
        st.success("✅ Quotation meets all essential generation criteria and is ready for export!")
    else:
        st.error("⚠️ Quotation has incomplete mandatory items. Please correct them before final generation.")

    col_chk, col_ai = st.columns([1.4, 1.2])

    with col_chk:
        st.markdown("##### System Quality Checklist")
        for c in checklist:
            stt = c["status"]
            icon = "✅" if stt == "passed" else ("⚠️" if stt == "warning" else "❌")
            bg = "#F0FDF4" if stt == "passed" else ("#FFFBEB" if stt == "warning" else "#FEF2F2")
            border = "#BBF7D0" if stt == "passed" else ("#FDE68A" if stt == "warning" else "#FECACA")
            st.markdown(
                f"""
                <div style="background: {bg}; border: 1px solid {border}; border-radius: 6px; padding: 8px 12px; margin-bottom: 6px; font-size: 13px;">
                    {icon} <strong>{c['item']}:</strong> {c['detail']}
                </div>
                """,
                unsafe_allow_html=True,
            )

        if warnings:
            st.markdown("##### Action Required:")
            for w in warnings:
                st.warning(f"• {w}")

        if suggestions:
            st.markdown("##### Professional Recommendations:")
            for s in suggestions:
                st.info(f"💡 {s}")

    with col_ai:
        st.markdown("##### AI Quality & Risk Audit")
        st.caption("This action sends quotation content to the configured external AI provider. Suggestions require human review.")

        if st.button("Run AI Quotation Audit", type="secondary"):
            with st.spinner("Analyzing quotation specs, scope, and pricing..."):
                ai_res = analyze_quotation_content(bundle)
                st.session_state["ai_audit_res"] = ai_res

        ai_res = st.session_state.get("ai_audit_res")
        if ai_res:
            if not ai_res.get("success"):
                st.info(ai_res.get("message", "AI suggestions are currently unavailable."))
            else:
                score = ai_res.get("score", 8)
                st.metric("Quotation Quality Score", f"{score}/10")

                if getattr(bundle.get("quotation"), "quotation_format", "") == "plant_equipment" and ai_res.get("language_suggestions"):
                    st.markdown("**Language corrections for review:**")
                    st.dataframe(ai_res["language_suggestions"], hide_index=True, use_container_width=True)

                if ai_res.get("critical_warnings"):
                    st.markdown("**Critical Risks Detected:**")
                    for cw in ai_res["critical_warnings"]:
                        st.error(f"• {cw}")

                if ai_res.get("technical_suggestions"):
                    st.markdown("**Technical Recommendations:**")
                    for ts in ai_res["technical_suggestions"]:
                        st.info(f"• {ts}")

                if ai_res.get("commercial_suggestions"):
                    st.markdown("**Commercial Recommendations:**")
                    for cs in ai_res["commercial_suggestions"]:
                        st.write(f"• {cs}")

    return report["is_ready"]
