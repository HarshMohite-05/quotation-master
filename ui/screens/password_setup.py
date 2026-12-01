import streamlit as st

from services.authentication import AuthError, set_initial_password


def render() -> None:
    identifier = st.session_state.get("setup_identifier")
    if not identifier:
        st.session_state["page"] = "login"
        st.rerun()
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        st.title("Set your password")
        st.caption(f"Account: {identifier}")
        with st.form("setup"):
            p1 = st.text_input("New password", type="password")
            p2 = st.text_input("Confirm password", type="password")
            ok = st.form_submit_button("Save and sign in", type="primary", use_container_width=True)
        if ok:
            if p1 != p2:
                st.error("Passwords do not match.")
                return
            try:
                user = set_initial_password(identifier, p1)
            except AuthError as e:
                st.error(str(e))
                return
            st.session_state.pop("setup_identifier", None)
            st.session_state["user_id"] = user.id
            st.session_state["page"] = "dashboard"
            st.rerun()
        if st.button("Back to sign in"):
            st.session_state["page"] = "login"
            st.rerun()
