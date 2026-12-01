from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt
from PIL import Image

from config.settings import BASE_DIR


def insert_plant_image(doc, image_path: Optional[str], caption: Optional[str] = None) -> None:
    """Inserts plant equipment diagram/photo with constrained dimensions."""
    if not image_path:
        return

    full_path = Path(image_path)
    if not full_path.is_absolute():
        full_path = BASE_DIR / image_path

    if not full_path.exists():
        return

    try:
        with Image.open(full_path) as img:
            w, h = img.size
            aspect = h / float(w)

        # Constrain width to 5.2 inches, height to max 3.2 inches
        target_w = Inches(5.2)
        if aspect * 5.2 > 3.2:
            target_h = Inches(3.2)
            target_w = Inches(3.2 / aspect)
        else:
            target_h = Inches(5.2 * aspect)

        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(str(full_path), width=target_w, height=target_h)

        if caption:
            p_cap = doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.paragraph_format.space_after = Pt(8)
            run = p_cap.add_run(caption)
            run.font.size = Pt(8.5)
            run.font.italic = True
    except Exception:
        pass
