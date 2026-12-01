from __future__ import annotations

import streamlit as st
import yaml

from config.settings import CONFIG_DIR, commercial_terms
from models.user import User


def render_standard_terms(actor: User) -> None:
    st.markdown("### Master Commercial Terms")
    st.caption(
        "Manage company standard commercial terms. Note: Changes here apply only to future quotations "
        "and do NOT alter historical quotation revision snapshots."
    )

    terms_list = commercial_terms()

    for idx, term in enumerate(terms_list):
        with st.container():
            c1, c2 = st.columns([4, 1])
            with c1:
                st.markdown(f"**{term.get('title')}** `({term.get('id')})`")
                st.write(term.get("text"))
                st.caption(f"Category: {term.get('category')} | Default Included: {term.get('is_default', True)}")
            with c2:
                with st.popover("Edit Term"):
                    e_title = st.text_input("Title", value=term.get("title", ""), key=f"std_t_{idx}")
                    e_text = st.text_area("Wording", value=term.get("text", ""), key=f"std_txt_{idx}", height=100)
                    e_def = st.checkbox("Default Included", value=term.get("is_default", True), key=f"std_d_{idx}")
                    if st.button("Save", key=f"btn_std_save_{idx}"):
                        terms_list[idx]["title"] = e_title
                        terms_list[idx]["text"] = e_text
                        terms_list[idx]["is_default"] = e_def
                        with open(CONFIG_DIR / "commercial_terms.yaml", "w", encoding="utf-8") as f:
                            yaml.dump({"standard_terms": terms_list}, f)
                        from config.settings import load_yaml
                        load_yaml.cache_clear()
                        st.success("Term updated!")
                        st.rerun()
            st.divider()
