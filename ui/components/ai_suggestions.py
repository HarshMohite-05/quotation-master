from __future__ import annotations

from typing import Callable, Optional

import streamlit as st

from ai.language_review import improve_quotation_language


def render_ai_language_enhancer(
    field_label: str,
    current_value: str,
    on_accept: Optional[Callable[[str], None]] = None,
    key_prefix: str = "ai_lang",
) -> Optional[str]:
    """Provides an AI language improvement assist button with side-by-side comparison and accept/reject controls."""
    with st.expander(f"✨ AI Language Assistant ({field_label})", expanded=False):
        st.caption(
            "This action sends the displayed text to the configured external AI provider. Improve grammar and professional wording while strictly preserving technical parameters, prices, and scope."
        )

        trigger_key = f"{key_prefix}_trigger"
        if st.button(f"Generate Phrasing Suggestion", key=trigger_key, type="secondary"):
            with st.spinner("Analyzing text and drafting professional phrasing..."):
                res = improve_quotation_language(current_value, context_label=field_label)
                st.session_state[f"{key_prefix}_result"] = res

        res = st.session_state.get(f"{key_prefix}_result")
        if res:
            if not res.get("success"):
                st.warning(res.get("message", "AI suggestions are currently unavailable."))
                return None

            st.markdown(f"**Changes Summary:** *{res.get('changes_summary', '')}*")

            col_orig, col_sugg = st.columns(2)
            with col_orig:
                st.markdown("**Original Text:**")
                st.info(res.get("original", ""))
            with col_sugg:
                st.markdown("**Suggested Phrasing:**")
                st.success(res.get("suggested", ""))

            col_acc, col_rej = st.columns(2)
            with col_acc:
                if st.button("✅ Accept & Apply Suggestion", key=f"{key_prefix}_accept", type="primary"):
                    accepted_val = res.get("suggested")
                    st.session_state.pop(f"{key_prefix}_result", None)
                    if on_accept:
                        on_accept(accepted_val)
                    return accepted_val
            with col_rej:
                if st.button("❌ Reject Suggestion", key=f"{key_prefix}_reject"):
                    st.session_state.pop(f"{key_prefix}_result", None)
                    st.rerun()

    return None
