from __future__ import annotations

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

from documents.pagination import prevent_orphan_heading
from documents.sop_styles import (
    COLOR_DARK,
    COLOR_PRIMARY,
    FONT_FAMILY,
    apply_body_style,
    apply_heading_style,
)


def render_cover_section(doc, context) -> None:
    """Renders the top quotation reference block, customer address, and opening greeting."""
    # Metadata Table (Quotation No & Date side by side)
    tbl = doc.add_table(rows=1, cols=2)
    tbl.autofit = True
    tbl.columns[0].width = Inches(4.5)
    tbl.columns[1].width = Inches(2.5)

    c_left = tbl.cell(0, 0)
    p_left = c_left.paragraphs[0]
    p_left.paragraph_format.space_after = Pt(2)
    r_q_lbl = p_left.add_run("REF NO: ")
    r_q_lbl.font.name = FONT_FAMILY
    r_q_lbl.font.bold = True
    r_q_lbl.font.size = Pt(10)
    r_q_lbl.font.color.rgb = COLOR_PRIMARY

    r_q_val = p_left.add_run(f"{context.quotation_number} (Rev {context.revision_number})")
    r_q_val.font.name = FONT_FAMILY
    r_q_val.font.bold = True
    r_q_val.font.size = Pt(10)

    c_right = tbl.cell(0, 1)
    p_right = c_right.paragraphs[0]
    p_right.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_right.paragraph_format.space_after = Pt(2)
    r_d_lbl = p_right.add_run("DATE: ")
    r_d_lbl.font.name = FONT_FAMILY
    r_d_lbl.font.bold = True
    r_d_lbl.font.size = Pt(10)
    r_d_lbl.font.color.rgb = COLOR_PRIMARY

    r_d_val = p_right.add_run(context.quotation_date)
    r_d_val.font.name = FONT_FAMILY
    r_d_val.font.size = Pt(10)

    # Customer Address Block
    p_to = doc.add_paragraph()
    p_to.paragraph_format.space_before = Pt(8)
    p_to.paragraph_format.space_after = Pt(2)
    prevent_orphan_heading(p_to)
    r_to = p_to.add_run("TO,")
    r_to.font.name = FONT_FAMILY
    r_to.font.bold = True
    r_to.font.size = Pt(10)
    r_to.font.color.rgb = COLOR_PRIMARY

    cust = context.customer
    p_cust = doc.add_paragraph()
    p_cust.paragraph_format.space_after = Pt(8)
    p_cust.paragraph_format.line_spacing = 1.15

    r_cname = p_cust.add_run(f"M/s {cust.get('company_name', 'Valued Customer')}\n")
    r_cname.font.name = FONT_FAMILY
    r_cname.font.bold = True
    r_cname.font.size = Pt(10.5)

    addr_parts = []
    if cust.get("address"):
        addr_parts.append(cust.get("address"))
    if cust.get("city"):
        city_line = cust.get("city")
        if cust.get("state"):
            city_line += f", {cust.get('state')}"
        if cust.get("pincode"):
            city_line += f" - {cust.get('pincode')}"
        addr_parts.append(city_line)
    if cust.get("phone"):
        addr_parts.append(f"Phone: {cust.get('phone')}")
    if cust.get("email"):
        addr_parts.append(f"Email: {cust.get('email')}")
    if cust.get("gstin"):
        addr_parts.append(f"GSTIN: {cust.get('gstin')}")

    if addr_parts:
        r_addr = p_cust.add_run("\n".join(addr_parts))
        r_addr.font.name = FONT_FAMILY
        r_addr.font.size = Pt(9.5)
        r_addr.font.color.rgb = COLOR_DARK

    p_site = doc.add_paragraph(f"Site: {cust.get('site_location', '')}")
    p_attn = doc.add_paragraph(f"Kind Attn: {cust.get('contact_person', '')}")
    for para in (p_cust, p_site, p_attn):
        for run in para.runs: run.bold = True

    # Subject Line
    p_sub = doc.add_paragraph()
    p_sub.paragraph_format.space_before = Pt(8)
    p_sub.paragraph_format.space_after = Pt(8)
    prevent_orphan_heading(p_sub)
    r_sub_lbl = p_sub.add_run("SUB: ")
    r_sub_lbl.font.name = FONT_FAMILY
    r_sub_lbl.font.bold = True
    r_sub_lbl.font.size = Pt(11)
    r_sub_lbl.font.color.rgb = COLOR_PRIMARY

    r_sub_val = p_sub.add_run(context.subject)
    r_sub_val.font.name = FONT_FAMILY
    r_sub_val.font.bold = True
    r_sub_val.font.size = Pt(11)
    r_sub_val.font.underline = True

    # Salutation & Opening Paragraph
    p_sal = doc.add_paragraph()
    p_sal.paragraph_format.space_after = Pt(4)
    r_sal = p_sal.add_run("Dear Sir / Madam,")
    r_sal.font.name = FONT_FAMILY
    r_sal.font.bold = True
    r_sal.font.size = Pt(10)

    p_intro = doc.add_paragraph()
    p_intro.paragraph_format.space_after = Pt(8)
    apply_body_style(p_intro)
    p_intro.add_run(context.introduction or (
        f"Following our discussion regarding your requirement for {context.subject}, "
        "we are pleased to submit our proposal for your consideration."))
