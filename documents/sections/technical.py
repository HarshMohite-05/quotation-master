from __future__ import annotations

from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

from documents.images import insert_plant_image
from documents.pagination import (
    prevent_orphan_heading,
    set_cell_background,
    set_cell_margins,
    set_table_row_cant_split,
)
from documents.sop_styles import (
    COLOR_DARK,
    COLOR_LIGHT_BG_HEX,
    COLOR_PRIMARY,
    COLOR_PRIMARY_HEX,
    FONT_FAMILY,
    apply_body_style,
    apply_heading_style,
)


def render_technical_section(doc, context) -> None:
    """Renders plant parameters, process description, and technical design data."""
    tech = context.technical
    if not tech and not context.equipment:
        return

    # Section Heading
    p_h = doc.add_paragraph()
    prevent_orphan_heading(p_h)
    p_h.add_run("1. TECHNICAL SPECIFICATIONS & SYSTEM DESIGN")
    apply_heading_style(p_h, level=1)

    # Narrative Summary
    p_desc = doc.add_paragraph()
    apply_body_style(p_desc)
    plant_name = tech.get("plant_name", "Industrial Water Treatment System")
    cap = tech.get("capacity", "")
    cap_text = f" with design capacity of {cap}" if cap else ""
    p_desc.add_run(f"Proposed system: {plant_name}{cap_text}.")

    # Insert Plant Image if available
    if context.plant_image and context.plant_image.get("path"):
        insert_plant_image(
            doc,
            context.plant_image.get("path"),
            caption=f"Schematic Overview: {plant_name} ({cap})" if cap else f"Schematic Overview: {plant_name}",
        )

    # Design Parameters Table
    design_params = tech.get("design_parameters", {})
    if isinstance(design_params, dict) and design_params:
        p_sub = doc.add_paragraph()
        prevent_orphan_heading(p_sub)
        p_sub.add_run("1.1 Design Operating Parameters")
        apply_heading_style(p_sub, level=2)

        tbl = doc.add_table(rows=1, cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False

        # Header
        hdr = tbl.rows[0]
        set_table_row_cant_split(hdr)
        hdr.cells[0].width = Inches(3.2)
        hdr.cells[1].width = Inches(3.8)

        set_cell_background(hdr.cells[0], COLOR_PRIMARY_HEX)
        set_cell_background(hdr.cells[1], COLOR_PRIMARY_HEX)
        set_cell_margins(hdr.cells[0], top=100, bottom=100, left=120, right=120)
        set_cell_margins(hdr.cells[1], top=100, bottom=100, left=120, right=120)

        for idx, title in enumerate(["Parameter / Specification", "Design Basis / Value"]):
            p = hdr.cells[idx].paragraphs[0]
            run = p.add_run(title)
            run.font.name = FONT_FAMILY
            run.font.bold = True
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(255, 255, 255)

        # Rows
        r_idx = 0
        for k, v in design_params.items():
            if not v:
                continue
            row = tbl.add_row()
            set_table_row_cant_split(row)
            row.cells[0].width = Inches(3.2)
            row.cells[1].width = Inches(3.8)
            bg = "FFFFFF" if r_idx % 2 == 0 else COLOR_LIGHT_BG_HEX
            r_idx += 1

            label = k.replace("_", " ").title()
            for idx, text_val in enumerate([label, str(v)]):
                cell = row.cells[idx]
                set_cell_background(cell, bg)
                set_cell_margins(cell, top=60, bottom=60, left=100, right=100)
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                p = cell.paragraphs[0]
                run = p.add_run(text_val)
                run.font.name = FONT_FAMILY
                run.font.size = Pt(8.5)
                run.font.bold = (idx == 0)
                run.font.color.rgb = COLOR_DARK

        doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # Process Description
    if tech.get("process"):
        p_proc_h = doc.add_paragraph()
        prevent_orphan_heading(p_proc_h)
        p_proc_h.add_run("1.2 Process Flow Description")
        apply_heading_style(p_proc_h, level=2)

        p_proc_body = doc.add_paragraph()
        apply_body_style(p_proc_body)
        p_proc_body.add_run(tech.get("process"))

    characteristics = tech.get("water_characteristics", [])
    if characteristics:
        p = doc.add_paragraph("Raw and Treated Water Characteristics")
        apply_heading_style(p, level=2)
        table = doc.add_table(rows=0, cols=len(characteristics[0]))
        for values in characteristics:
            cells = table.add_row().cells
            for cell, value in zip(cells, values): cell.text = str(value)
    if tech.get("assumptions"):
        p = doc.add_paragraph("Assumptions")
        apply_heading_style(p, level=2)
        doc.add_paragraph(str(tech["assumptions"]))
