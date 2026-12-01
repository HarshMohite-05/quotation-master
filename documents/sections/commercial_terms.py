from __future__ import annotations

from docx.shared import Pt

from documents.pagination import prevent_orphan_heading
from documents.sop_styles import (
    COLOR_DARK,
    COLOR_PRIMARY,
    FONT_FAMILY,
    apply_body_style,
    apply_heading_style,
)


def render_commercial_terms_section(doc, context) -> None:
    """Renders selected commercial terms & conditions."""
    terms = context.commercial_terms
    if not terms:
        return

    sec_num = "5" if context.quotation_format == "plant_equipment" else "2"
    p_h = doc.add_paragraph()
    prevent_orphan_heading(p_h)
    p_h.add_run(f"{sec_num}. COMMERCIAL TERMS & CONDITIONS")
    apply_heading_style(p_h, level=1)

    for idx, term in enumerate(terms, 1):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.15
        prevent_orphan_heading(p)

        title = term.get("title", f"Term {idx}")
        text = term.get("text", "")

        r_num = p.add_run(f"{sec_num}.{idx} {title}: ")
        r_num.font.name = FONT_FAMILY
        r_num.font.bold = True
        r_num.font.size = Pt(9.5)
        r_num.font.color.rgb = COLOR_PRIMARY

        r_txt = p.add_run(text)
        r_txt.font.name = FONT_FAMILY
        r_txt.font.size = Pt(9.5)
        r_txt.font.color.rgb = COLOR_DARK
