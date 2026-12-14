from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Any

import docx

from documents.branding import ensure_letterhead_margins
from documents.context import DocumentContext
from documents.sections import (
    render_agreement_terms_section,
    render_commercial_terms_section,
    render_cover_section,
    render_custom_content_section,
    render_pricing_section,
    render_scope_section,
    render_signoff_section,
    render_technical_section,
)


def build_docx_document(context: DocumentContext) -> docx.Document:
    """Assembles complete quotation document using the official city letterhead base template."""
    if context.quotation_format == 'commercial' and context.manual_commercial:
        from documents.manual_commercial import generate
        from datetime import date
        payload = dict(context.manual_commercial)
        payload['date'] = date.fromisoformat(payload['date'])
        return docx.Document(io.BytesIO(generate(payload, template_path=context.template_path, seal_path=context.seal_path)))
    if context.quotation_format == 'miscellaneous' and context.manual_miscellaneous:
        from documents.manual_miscellaneous import generate
        return docx.Document(io.BytesIO(generate(context.manual_miscellaneous, context.template_path, context.seal_path)))
    if context.quotation_format == "plant_equipment":
        from documents.plant_equipment import render
        return render(context)
    # 1. Load base template if present, or create clean document
    tpl_path = context.template_path
    if tpl_path and os.path.exists(tpl_path):
        doc = docx.Document(tpl_path)
    else:
        doc = docx.Document()

    # 2. Preserve & configure margins
    if not (tpl_path and os.path.exists(tpl_path)):
        ensure_letterhead_margins(doc)

    # 3. Clean placeholder body paragraphs from letterhead while preserving header/footer
    # Keep header/footer intact, remove any empty initial paragraph in body
    for p in list(doc.paragraphs):
        if not p.text.strip() and not p._element.xpath(".//w:drawing | .//w:pict") :
            p._element.getparent().remove(p._element)

    if context.quotation_format == "commercial":
        from documents.commercial import render_commercial
        render_commercial(doc, context)
        doc.core_properties.identifier = "nirmaan-commercial-v1"
        return doc

    # 4. Render Sections sequentially
    render_cover_section(doc, context)

    if context.quotation_format == "plant_equipment":
        render_technical_section(doc, context)
        render_scope_section(doc, context)
        render_pricing_section(doc, context)
    elif context.quotation_format == "miscellaneous":
        render_pricing_section(doc, context)
        render_custom_content_section(doc, context)
    elif context.quotation_format == "commercial":
        render_pricing_section(doc, context)
        render_custom_content_section(doc, context)

    render_commercial_terms_section(doc, context)
    if context.quotation_format != "commercial":
        render_agreement_terms_section(doc, context)
    render_signoff_section(doc, context)

    # Enforce shared SOP typography across generated body content.
    from docx.shared import Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    paragraphs = list(doc.paragraphs)
    from documents.tables import apply_table_grid
    for table in doc.tables:
        apply_table_grid(table)
        available = doc.sections[0].page_width - doc.sections[0].left_margin - doc.sections[0].right_margin
        widths = [column.width or available // len(table.columns) for column in table.columns]
        total = sum(widths)
        for column, width in zip(table.columns, widths): column.width = int(width * available / total)
        from documents.pagination import set_repeat_table_header
        if table.rows: set_repeat_table_header(table.rows[0])
        for row in table.rows:
            for cell in row.cells:
                paragraphs.extend(cell.paragraphs)
        for cell in table.rows[0].cells:
            for para in cell.paragraphs:
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for run in para.runs: run.bold = True
    for para in paragraphs:
        para.paragraph_format.line_spacing = 1
        for run in para.runs:
            run.font.name = "Times New Roman"
            run.font.size = Pt(16 if para.style.name == "Heading 1" else 14 if para.style.name == "Heading 2" else 12)
    for para in doc.paragraphs:
        if para.text.startswith("SUB:"):
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in para.runs:
                run.font.size = Pt(14); run.bold = True; run.underline = True
    # Same writing conventions as every quotation: "/" spacing, 10,000, 1 Lot, units, punctuation.
    from services.consistency import apply_to_document
    apply_to_document(doc)
    return doc


def generate_docx_bytes(context: DocumentContext) -> bytes:
    """Generates DOCX and returns as bytes."""
    doc = build_docx_document(context)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
