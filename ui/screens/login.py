from __future__ import annotations

import streamlit as st
from html import escape

from config.settings import company
from services.authentication import AuthError, authenticate


def render() -> None:
    _, mid, _ = st.columns([1, 1.4, 1])
    with mid:
        st.markdown(
            f"""
            <div class="login-brand">
                <div class="brand-symbol">💧</div>
                <h1 style="color: #004B87; margin: 0; font-size: 30px;">{escape(company()['name'])}</h1>
                <div class="product-name">QUOTATION MASTER</div>
                <div class="tagline">{escape(company().get('tagline', ''))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.container():
            with st.form("login_form"):
                st.markdown("#### Sign In")
                identifier = st.text_input("Email or Employee ID", placeholder="e.g. admin@nirmaanwatertech.com or ADMIN001")
                password = st.text_input("Password", type="password", placeholder="Enter your password")
                submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)

            if submitted:
                if not identifier.strip():
                    st.error("Please enter your email or employee ID.")
                    return
                try:
                    user = authenticate(identifier, password)
                except AuthError as e:
                    st.error(str(e))
                    return

                if user.password_hash is None or user.must_set_password:
                    st.session_state["setup_identifier"] = identifier
                    st.session_state["page"] = "password_setup"
                else:
                    st.session_state["user_id"] = user.id
                    st.session_state["page"] = "dashboard"
                st.rerun()

            c_reset, _ = st.columns([1, 1])
            with c_reset:
                if st.button("Forgot password?", type="tertiary"):
                    st.session_state["page"] = "password_reset"
                    st.rerun()
