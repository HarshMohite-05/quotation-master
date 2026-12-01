from __future__ import annotations

from docx.shared import Pt

from documents.pagination import prevent_orphan_heading
from documents.sop_styles import (
    apply_body_style,
    apply_heading_style,
)


def render_custom_content_section(doc, context) -> None:
    """Renders user-defined custom sections."""
    sections = context.custom_sections
    if not sections:
        return

    for sec in sorted(sections, key=lambda s: s.get("order", 0)):
        title = sec.get("title", "")
        content = sec.get("content", "")
        if not title and not content:
            continue

        p_h = doc.add_paragraph()
        prevent_orphan_heading(p_h)
        p_h.add_run(title)
        apply_heading_style(p_h, level=2)

        p_b = doc.add_paragraph()
        apply_body_style(p_b)
        p_b.add_run(content)
