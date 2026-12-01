from __future__ import annotations

import os
from pathlib import Path

from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

from config.settings import BASE_DIR
from documents.pagination import (
    prevent_orphan_heading,
    set_table_row_cant_split,
)
from documents.sop_styles import (
    COLOR_DARK,
    COLOR_MUTED,
    COLOR_PRIMARY,
    FONT_FAMILY,
)


def render_signoff_section(doc, context) -> None:
    """Renders the official closing signoff block with company seal, signature, and client acceptance."""
    p_close = doc.add_paragraph()
    p_close.paragraph_format.space_before = Pt(12)
    p_close.paragraph_format.space_after = Pt(8)
    prevent_orphan_heading(p_close)

    r_c = p_close.add_run(
        "We trust our offer meets your expectations and look forward to the pleasure of receiving your valuable order. "
        "Please feel free to contact us should you need any further clarifications."
    )
    r_c.font.name = FONT_FAMILY
    r_c.font.size = Pt(9.5)
    r_c.font.color.rgb = COLOR_DARK

    # Table with two columns: Nirmaan Signoff (Left) and Customer Acceptance (Right)
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    row = tbl.rows[0]
    set_table_row_cant_split(row)
    c_left = row.cells[0]
    c_right = row.cells[1]
    c_left.width = Inches(3.6)
    c_right.width = Inches(3.4)

    # LEFT: Nirmaan Signoff
    p_left_hdr = c_left.paragraphs[0]
    p_left_hdr.paragraph_format.space_after = Pt(2)
    r_firm = p_left_hdr.add_run(f"For {context.company_name}\n")
    r_firm.font.name = FONT_FAMILY
    r_firm.font.bold = True
    r_firm.font.size = Pt(10)
    r_firm.font.color.rgb = COLOR_PRIMARY

    # Add Seal & Signature images if available
    p_sig_img = c_left.add_paragraph()
    p_sig_img.paragraph_format.space_before = Pt(2)
    p_sig_img.paragraph_format.space_after = Pt(2)

    seal_inserted = False
    if context.seal_path:
        sp = Path(context.seal_path)
        if not sp.is_absolute():
            sp = BASE_DIR / context.seal_path
        if sp.exists():
            try:
                p_sig_img.add_run().add_picture(str(sp), width=Inches(1.2))
                seal_inserted = True
            except Exception:
                pass

    sig_inserted = False
    sig_file = context.signatory.get("file_path")
    if sig_file:
        sfp = Path(sig_file)
        if not sfp.is_absolute():
            sfp = BASE_DIR / sig_file
        if sfp.exists():
            try:
                p_sig_img.add_run().add_picture(str(sfp), width=Inches(1.2))
                sig_inserted = True
            except Exception:
                pass

    if not seal_inserted and not sig_inserted:
        # Placeholder spacing for manual physical signing
        for _ in range(3):
            c_left.add_paragraph().paragraph_format.space_after = Pt(0)

    p_left_name = c_left.add_paragraph()
    p_left_name.paragraph_format.space_before = Pt(2)
    p_left_name.paragraph_format.space_after = Pt(0)
    sig_name = context.signatory.get("name") or "Authorized Signatory"
    sig_desig = context.signatory.get("designation") or "Authorized Signatory"

    r_sname = p_left_name.add_run(f"{sig_name}\n")
    r_sname.font.name = FONT_FAMILY
    r_sname.font.bold = True
    r_sname.font.size = Pt(10)
    r_sname.font.color.rgb = COLOR_DARK

    r_sdesig = p_left_name.add_run(f"{sig_desig}\n{context.city_label} Office")
    r_sdesig.font.name = FONT_FAMILY
    r_sdesig.font.size = Pt(9)
    r_sdesig.font.color.rgb = COLOR_MUTED

    # RIGHT: Customer Acceptance
    p_right_hdr = c_right.paragraphs[0]
    p_right_hdr.paragraph_format.space_after = Pt(2)
    cust_company = context.customer.get("company_name", "Client")
    r_c_acc = p_right_hdr.add_run(f"Accepted & Confirmed by:\nM/s {cust_company}\n")
    r_c_acc.font.name = FONT_FAMILY
    r_c_acc.font.bold = True
    r_c_acc.font.size = Pt(10)
    r_c_acc.font.color.rgb = COLOR_DARK

    for _ in range(3):
        c_right.add_paragraph().paragraph_format.space_after = Pt(0)

    p_right_sign = c_right.add_paragraph()
    p_right_sign.paragraph_format.space_before = Pt(2)
    p_right_sign.paragraph_format.space_after = Pt(0)
    r_csign = p_right_sign.add_run("Authorized Signatory & Company Seal\nDate: ________________________")
    r_csign.font.name = FONT_FAMILY
    r_csign.font.size = Pt(9)
    r_csign.font.color.rgb = COLOR_MUTED
