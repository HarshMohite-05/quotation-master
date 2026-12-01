from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from config.settings import BASE_DIR
from documents.template_resolver import resolve_city_template
from models.user import User
from storage.uploads import save_seal_image


def render_seal_management(actor: User) -> None:
    st.markdown("### Company Seals Management")
    st.caption("Inspect and update official company seals for Mumbai and Ahmedabad offices.")

    cities = ["mumbai", "ahmedabad"]
    tabs = st.tabs([c.title() for c in cities])

    for idx, c_key in enumerate(cities):
        with tabs[idx]:
            info = resolve_city_template(c_key)
            seal_path = Path(info["seal_path"])

            col_curr, col_up = st.columns([1.5, 1.5])
            with col_curr:
                st.markdown(f"#### Current {info['label']} Seal")
                if seal_path.exists():
                    st.image(str(seal_path), width=220, caption=f"Active {info['label']} Official Seal")
                    st.write(f"**Storage Path:** `{info['seal_path']}`")
                else:
                    st.warning("No seal image currently uploaded.")

            with col_up:
                st.markdown("#### Upload New Seal")
                st.caption("Recommended: Transparent PNG, minimum 400x400 pixels.")
                new_seal = st.file_uploader(f"Upload {info['label']} Seal (PNG/JPG)", type=["png", "jpg", "jpeg"], key=f"seal_up_{c_key}")
                if new_seal is not None:
                    if st.button(f"Save New {info['label']} Seal", key=f"btn_seal_{c_key}", type="primary"):
                        content = new_seal.read()
                        save_seal_image(c_key, new_seal.name, content)
                        # Also copy to direct destination
                        dest = BASE_DIR / "assets" / "seals" / f"{c_key}.png"
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        dest.write_bytes(content)
                        st.success(f"{info['label']} seal updated successfully!")
                        st.rerun()
