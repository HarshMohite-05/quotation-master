from __future__ import annotations

from docx.shared import Pt

from documents.pagination import prevent_orphan_heading
from documents.sop_styles import apply_heading_style
from documents.tables import build_pricing_table


def render_pricing_section(doc, context) -> None:
    """Renders commercial price breakdown table with calculated tax and grand totals."""
    if context.quotation_format == "plant_equipment":
        doc.add_page_break()
        doc.add_paragraph(f"{context.quotation_number}    Date: {context.quotation_date}")
        doc.add_paragraph("To,\n" + context.customer.get("company_name", "") + "\n" + context.customer.get("address", ""))
        doc.add_paragraph("Site: " + context.customer.get("site_location", ""))
        doc.add_paragraph("Kind Attn: " + context.customer.get("contact_person", ""))
    if context.quotation_format == "commercial":
        table = doc.add_table(rows=1, cols=3)
        for cell, text in zip(table.rows[0].cells, ["Sr. No.", "Description", "Amount"]): cell.text = text
        from services.calculations import format_inr
        for i, item in enumerate(context.financials.get("items", []), 1):
            for cell, text in zip(table.add_row().cells, [str(i), context.subject, format_inr(item["taxable_amount"])]): cell.text = text
        return
    p_h = doc.add_paragraph()
    prevent_orphan_heading(p_h)
    sec_num = "4" if context.quotation_format == "plant_equipment" else "1"
    p_h.add_run(f"{sec_num}. COMMERCIAL OFFER & PRICING SCHEDULE")
    apply_heading_style(p_h, level=1)

    build_pricing_table(doc, context.pricing_items, context.financials)
