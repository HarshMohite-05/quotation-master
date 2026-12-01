from __future__ import annotations

import os
from pathlib import Path

import docx
import streamlit as st

from documents.template_resolver import resolve_city_template
from models.user import User


def render_template_management(actor: User) -> None:
    st.markdown("### Document Template Management")
    st.caption("Inspect and manage company Letterhead Word base templates for Mumbai and Ahmedabad.")

    cities = ["mumbai", "ahmedabad"]
    tabs = st.tabs([c.title() for c in cities])

    for idx, c_key in enumerate(cities):
        with tabs[idx]:
            info = resolve_city_template(c_key)
            tpl_path = Path(info["template_path"])

            col_stat, col_up = st.columns([1.5, 1.5])
            with col_stat:
                st.markdown(f"#### {info['label']} Letterhead Template")
                st.write(f"**Template File Path:** `{info['template_path']}`")
                exists = tpl_path.exists()
                if exists:
                    st.success("✅ Base template is registered and present on filesystem.")
                    size_kb = tpl_path.stat().st_size / 1024
                    st.write(f"**File Size:** {size_kb:.1f} KB")

                    # Inspect Word Document structure
                    try:
                        d = docx.Document(str(tpl_path))
                        st.write(f"**Document Sections:** {len(d.sections)}")
                        st.write(f"**Headers Configured:** {'Yes' if any(s.header for s in d.sections) else 'No'}")
                        st.write(f"**Footers Configured:** {'Yes' if any(s.footer for s in d.sections) else 'No'}")
                    except Exception as e:
                        st.error(f"Error inspecting DOCX: {e}")
                else:
                    st.error("❌ Base template file is missing.")

                st.markdown("##### Office Contact Info")
                st.write(f"**Address:** {info.get('office_address')}")
                st.write(f"**Phone:** {info.get('phone')}")
                st.write(f"**Email:** {info.get('email')}")
                st.write(f"**GSTIN:** {info.get('gstin')}")

            with col_up:
                st.markdown("#### Replace Base Template")
                st.caption("Upload an updated `.docx` letterhead. The previous file will be backed up.")
                up_file = st.file_uploader(f"Upload new {info['label']} Template (.docx)", type=["docx"], key=f"tpl_up_{c_key}")
                if up_file is not None:
                    if st.button(f"Save & Replace {info['label']} Template", key=f"btn_save_tpl_{c_key}", type="primary"):
                        content = up_file.read()
                        try:
                            # Validate DOCX integrity
                            _ = docx.Document(up_file)
                            # Backup existing
                            if tpl_path.exists():
                                backup_path = tpl_path.with_suffix(".docx.bak")
                                backup_path.write_bytes(tpl_path.read_bytes())

                            tpl_path.parent.mkdir(parents=True, exist_ok=True)
                            tpl_path.write_bytes(content)
                            st.success(f"{info['label']} template updated successfully!")
                            st.rerun()
                        except Exception as ex:
                            st.error(f"Invalid DOCX file: {ex}")
