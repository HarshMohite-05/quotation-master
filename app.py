"""Entry point: streamlit run app.py"""
import streamlit as st

from database.connection import init_schema
from ui import navigation, theme

theme.apply()


@st.cache_resource
def _bootstrap() -> bool:
    init_schema()
    from services.account_bootstrap import bootstrap_accounts
    bootstrap_accounts()
    return True


_bootstrap()
navigation.route()
