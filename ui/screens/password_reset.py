from __future__ import annotations

import streamlit as st

from config.settings import APP_ENV
from services.authentication import (
    AuthError,
    request_password_recovery,
    reset_password_with_token,
)


def render() -> None:
    _, mid, _ = st.columns([1, 1.4, 1])
    with mid:
        st.markdown(
            """
            <div style="text-align: center; margin-bottom: 20px;">
                <h2 style="color: #004B87; margin: 0;">Reset Your Password</h2>
                <div style="color: #64748B; font-size: 13px;">Nirmaan Quotation Master Security</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        stage = st.session_state.get("reset_stage", "request")

        if stage == "request":
            with st.form("request_reset_form"):
                ident = st.text_input("Enter your Email or Employee ID")
                submitted = st.form_submit_button("Request Password Reset", type="primary", use_container_width=True)

            if submitted:
                if not ident.strip():
                    st.error("Please provide your email or employee ID.")
                else:
                    try:
                        request_password_recovery(ident)
                        st.session_state["reset_stage"] = "enter_token"
                        st.rerun()
                    except AuthError as e:
                        st.error(str(e))

            if st.button("Back to Sign In", use_container_width=True):
                st.session_state["page"] = "login"
                st.rerun()

        elif stage == "enter_token":
            with st.form("submit_reset_form"):
                st.info("If the account is active, a token was sent to its registered email.")
                default_token = ""
                token_val = st.text_input("Reset Token", value=default_token)
                p1 = st.text_input("New Password", type="password")
                p2 = st.text_input("Confirm New Password", type="password")
                ok = st.form_submit_button("Save New Password", type="primary", use_container_width=True)

            if ok:
                if p1 != p2:
                    st.error("Passwords do not match.")
                else:
                    try:
                        user = reset_password_with_token(token_val, p1)
                        st.success("Password reset successfully! Please sign in.")
                        st.session_state["reset_stage"] = "request"
                        st.session_state.pop("active_reset_token", None)
                        st.session_state["page"] = "login"
                        st.rerun()
                    except AuthError as e:
                        st.error(str(e))

            if st.button("Cancel", use_container_width=True):
                st.session_state["reset_stage"] = "request"
                st.session_state["page"] = "login"
                st.rerun()
