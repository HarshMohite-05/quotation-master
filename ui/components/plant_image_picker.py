from __future__ import annotations

from typing import Any, Optional

import streamlit as st
from pathlib import Path

from services.assets import add_plant_image_to_catalog, search_plant_images
from storage.uploads import save_plant_image


def render_plant_image_picker(current_image: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """Renders plant image selector supporting catalog selection and custom image uploads."""
    st.markdown("#### Plant Image & 3D Render Selection")

    mode = st.radio(
        "Image Source",
        ["Select from Plant Image Catalog", "Upload Custom Image from Device", "No Image"],
        horizontal=True,
    )

    if mode == "No Image":
        return None

    if mode == "Select from Plant Image Catalog":
        q = st.text_input("Search Plant Images (by name, plant type, tag)", placeholder="e.g. RO, DM, 5000 LPH")
        results = search_plant_images(q)

        if not results:
            st.info("No matching plant images found in catalog.")
            return current_image

        options = {item["id"]: f"{item['name']} ({item.get('capacity_range', '')})" for item in results}
        current_id = current_image.get("id") if current_image else None
        sel_id = st.selectbox(
            "Choose Equipment Image",
            list(options.keys()),
            format_func=lambda i: options[i],
            index=list(options.keys()).index(current_id) if current_id in options else 0,
        )

        chosen = next((item for item in results if item["id"] == sel_id), None)
        if chosen:
            if not Path(chosen.get('file_path') or '').is_file():
                st.warning('This catalog image is unavailable. Select another image or upload a replacement.')
                return current_image
            st.image(chosen["file_path"], caption=f"Selected: {chosen['name']}", width=450)
            return {
                "id": chosen["id"],
                "name": chosen["name"],
                "path": chosen["file_path"],
                "category": chosen.get("category", ""),
            }

    if mode == "Upload Custom Image from Device":
        uploaded_file = st.file_uploader(
            "Upload Plant Layout / 3D Skid Render (PNG, JPG)",
            type=["png", "jpg", "jpeg", "webp"],
            key="plant_img_upload",
        )
        if uploaded_file is not None:
            file_bytes = uploaded_file.read()
            # Save and display
            path = save_plant_image(uploaded_file.name, file_bytes)
            st.image(path, caption="Uploaded Equipment Diagram", width=450)
            return {
                "id": "uploaded_custom",
                "name": uploaded_file.name,
                "path": path,
                "category": "Custom Upload",
            }
        elif current_image and current_image.get("path") and Path(current_image["path"]).is_file():
            st.image(current_image.get("path"), caption="Currently Attached Image", width=450)
            return current_image

    return current_image
