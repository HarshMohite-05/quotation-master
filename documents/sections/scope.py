from __future__ import annotations

from docx.shared import Pt

from documents.pagination import prevent_orphan_heading
from documents.sop_styles import (
    COLOR_PRIMARY,
    FONT_FAMILY,
    apply_body_style,
    apply_heading_style,
)
from documents.tables import build_equipment_table


def render_scope_section(doc, context) -> None:
    """Renders equipment bill of quantity table and detailed scope boundaries."""
    # 1. Equipment Table
    if context.equipment:
        p_eq_h = doc.add_paragraph()
        prevent_orphan_heading(p_eq_h)
        p_eq_h.add_run("2. BILL OF QUANTITIES & MAJOR EQUIPMENT")
        apply_heading_style(p_eq_h, level=1)

        build_equipment_table(doc, context.equipment)

    # 2. Scope Matrix
    scope = context.scope or {}
    if not scope:
        return

    p_sc_h = doc.add_paragraph()
    prevent_orphan_heading(p_sc_h)
    p_sc_h.add_run("3. SCOPE OF SUPPLY & BATTERY LIMITS")
    apply_heading_style(p_sc_h, level=1)

    sections = [
        ("3.1 Scope of Supply", scope.get("scope_of_supply")),
        ("3.2 Technical Inclusions", scope.get("inclusions")),
        ("3.3 Explicit Exclusions", scope.get("exclusions")),
        ("3.4 Customer Scope & Site Obligations", scope.get("customer_scope")),
        ("3.5 Erection, Testing & Commissioning", scope.get("installation_commissioning")),
    ]

    for title, content in sections:
        if not content:
            continue
        p_h = doc.add_paragraph()
        prevent_orphan_heading(p_h)
        p_h.add_run(title)
        apply_heading_style(p_h, level=2)

        p_b = doc.add_paragraph()
        apply_body_style(p_b)
        p_b.add_run(content)
