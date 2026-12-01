from __future__ import annotations

import streamlit as st
from pathlib import Path

from config.settings import sop, BASE_DIR, STORAGE_ROOT
from models.user import User
from services.assets import (
    add_plant_image_to_catalog,
    get_plant_images_catalog,
)


def gallery_images():
    """Show actual library files, including images placed directly in the folder."""
    paths=[];seen=set()
    candidates=[Path(item.get('file_path','')) for item in get_plant_images_catalog() if item.get('file_path')]
    for directory in [BASE_DIR/'assets'/'plant_images',STORAGE_ROOT/'plant_images']:
        if directory.is_dir():candidates.extend(sorted(directory.iterdir(),key=lambda p:p.name.casefold()))
    for path in candidates:
        if not path.is_absolute():path=BASE_DIR/path
        if path.is_file() and path.suffix.lower() in {'.png','.jpg','.jpeg','.webp'} and path.resolve() not in seen:
            seen.add(path.resolve());paths.append(path)
    return paths


def render_image_library(actor: User) -> None:
    st.markdown("### Plant Images")
    images=gallery_images()
    if not images:st.info("Add a plant image to start your library.")
    for i in range(0,len(images),2):
        columns=st.columns(2)
        for column,path in zip(columns,images[i:i+2]):
            with column:st.image(str(path),width='stretch')
    categories = sop().get("plant_categories", [])
    tab_add=st.expander("Add new plant image",expanded=False)
    with tab_add:
        with st.form("add_plant_img_form"):
            col1, col2 = st.columns(2)
            with col1:
                name = st.text_input("Image Title *", placeholder="e.g. Ultrafiltration Skid - 20 m3/hr")
                cat = st.selectbox("Plant Type / Category", categories)
                cap = st.text_input("Capacity Range", placeholder="e.g. 10 - 25 m3/hr")
            with col2:
                desc = st.text_area("Description", placeholder="Engineered skid configuration...", height=100)
                tags = st.text_input("Tags (comma separated)", placeholder="ro, skid, industrial, stainless steel")

            up_img = st.file_uploader("Upload Image File (PNG, JPG)", type=["png", "jpg", "jpeg", "webp"])

            if st.form_submit_button("Upload & Add to Catalog", type="primary"):
                if not name.strip() or up_img is None:
                    st.error("Title and image file are required.")
                else:
                    tag_list = [t.strip().lower() for t in tags.split(",") if t.strip()]
                    add_plant_image_to_catalog(
                        name=name,
                        category=cat,
                        file_bytes=up_img.read(),
                        original_filename=up_img.name,
                        capacity_range=cap,
                        description=desc,
                        tags=tag_list,
                    )
                    st.success("Plant image added to library successfully!")
                    st.rerun()
