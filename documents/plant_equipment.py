"""Deterministic Plant & Equipment document renderer matching Nirmaan Reference Quotation 173 and 3.Quotation Format."""

from __future__ import annotations

import re
import io
from pathlib import Path
from typing import Any, Optional

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from documents.pagination import (
    set_cell_margins,
    set_repeat_table_header,
    set_table_row_cant_split,
)
from quotation_formats.plant_equipment_defaults import (
    DEFAULT_CLOSING_INFO,
    build_fixed_introduction,
    normalize_subject_and_plant_name,
)
from services.calculations import amount_in_words_inr, to_decimal, format_inr, calculate_line_item
from documents.pe_formatting import TABLE_HEADER_FILL, TABLE_BORDER_COLOR

HEADING_GAP_PT = 14  # one blank 12 pt line under a section heading

NIRMAAN_BLUE = RGBColor(0x1A, 0x6C, 0xA8)


def normalize_letterhead_crops(doc):
    """Bake existing picture crops in the generated copy for consistent PDF rendering."""
    from PIL import Image
    for section in doc.sections:
        for story in [section.header, section.footer]:
            for fill in story._element.xpath(".//pic:blipFill"):
                crop = fill.find(qn("a:srcRect"))
                blip = fill.find(qn("a:blip"))
                if crop is None or blip is None or not any(int(v) for v in crop.attrib.values()):
                    continue
                rid = blip.get(qn("r:embed"))
                if not rid or rid not in story.part.related_parts:
                    continue
                with Image.open(io.BytesIO(story.part.related_parts[rid].blob)) as image:
                    width, height = image.size
                    box = (round(width * int(crop.get("l", 0)) / 100000),
                           round(height * int(crop.get("t", 0)) / 100000),
                           round(width * (1 - int(crop.get("r", 0)) / 100000)),
                           round(height * (1 - int(crop.get("b", 0)) / 100000)))
                    if box[2] <= box[0] or box[3] <= box[1]:
                        continue
                    buffer = io.BytesIO()
                    cropped = image.crop(box).convert("RGBA")
                    background = Image.new("RGBA", cropped.size, "white")
                    Image.alpha_composite(background, cropped).convert("RGB").save(buffer, format="PNG")
                new_rid, _ = story.part.get_or_add_image(io.BytesIO(buffer.getvalue()))
                blip.set(qn("r:embed"), new_rid)
                fill.remove(crop)


def paragraph(
    doc: Document,
    text: str = "",
    bold: bool = False,
    heading: bool = False,
    underline: bool = False,
    space_before: int = 0,
    space_after: int = 3,
    alignment: int = WD_ALIGN_PARAGRAPH.LEFT,
    line_spacing: float = 1.0,
):
    """Creates a standardized body or heading paragraph in Times New Roman."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9 if heading else space_before)
    p.paragraph_format.space_after = Pt(4 if heading else space_after)
    p.paragraph_format.keep_together = True
    p.paragraph_format.keep_with_next = heading
    p.paragraph_format.widow_control = True
    p.paragraph_format.line_spacing = line_spacing
    p.paragraph_format.left_indent = Cm(0)
    p.alignment = alignment

    if text:
        r = p.add_run(str(text))
        r.bold = bold or heading
        r.underline = underline or heading
        r.font.name = "Times New Roman"
        # Headings are strictly 16 pt, body is strictly 12 pt
        r.font.size = Pt(16 if heading else 12)
        r.font.color.rgb = NIRMAAN_BLUE if heading else RGBColor(0, 0, 0)
    from documents.pe_formatting import format_note
    format_note(p)
    return p


def body(doc: Document, text: str, space_after: int = 3):
    """Splits multiline body text and renders each non-empty line as a standard paragraph."""
    for line in str(text or "").splitlines():
        if line.strip():
            paragraph(doc, line.strip(), space_after=space_after)


def section_heading(doc: Document, text: str):
    """Creates a section title: Times New Roman, 16 pt, bold, underlined, Nirmaan blue."""
    return paragraph(doc, text, heading=True)


def set_plant_table_header_shading(cell):
    """Apply the sample quotation's light grey header without theme overrides."""
    tcPr = cell._tc.get_or_add_tcPr()
    for child in list(tcPr):
        if child.tag.endswith("shd"):
            tcPr.remove(child)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), TABLE_HEADER_FILL)
    tcPr.append(shd)


def set_row_height(row, height_dxa: int = 437, h_rule: str = "atLeast"):
    """Sets row height: 0.77 cm = 437 dxa minimum, auto expanding if multiline."""
    trPr = row._tr.get_or_add_trPr()
    for child in list(trPr):
        if child.tag.endswith("trHeight"):
            trPr.remove(child)
    trHeight = OxmlElement("w:trHeight")
    trHeight.set(qn("w:val"), str(height_dxa))
    trHeight.set(qn("w:hRule"), h_rule)
    trPr.append(trHeight)


def apply_cell_borders(cell):
    """Applies visible single black borders to outside and internal cell edges."""
    tcPr = cell._tc.get_or_add_tcPr()
    for child in list(tcPr):
        if child.tag.endswith("tcBorders"):
            tcPr.remove(child)
    borders = OxmlElement("w:tcBorders")
    for edge in ["top", "left", "bottom", "right"]:
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:color"), TABLE_BORDER_COLOR)
        borders.append(el)
    tcPr.append(borders)


def apply_table_borders(t):
    """Applies visible single black borders to table properties (tblBorders)."""
    tblPr = t._tbl.tblPr
    for child in list(tblPr):
        if child.tag.endswith("tblBorders"):
            tblPr.remove(child)
    borders = OxmlElement("w:tblBorders")
    for edge in ["top", "left", "bottom", "right", "insideH", "insideV"]:
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:color"), TABLE_BORDER_COLOR)
        borders.append(el)
    tblPr.append(borders)


def plant_table(
    doc: Document,
    headers: list[str],
    rows: list[list[Any]],
    widths_cm: list[float],
    header_row: bool = True,
    center_amount_col: Optional[int] = None,
):
    """Assembles a standard Nirmaan table with consistent header shading, borders, and row heights."""
    header_row = header_row and any(str(title).strip() for title in headers)
    t = doc.add_table(rows=1 if header_row else 0, cols=len(widths_cm))
    t.autofit = False
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    apply_table_borders(t)

    s = doc.sections[0]
    available_width = s.page_width - s.left_margin - s.right_margin
    total_w = sum(widths_cm)

    for ci, (col, w) in enumerate(zip(t.columns, widths_cm)):
        col.width = int(available_width * w / total_w)

    if header_row:
        h_row = t.rows[0]
        set_repeat_table_header(h_row)
        set_table_row_cant_split(h_row)
        set_row_height(h_row, 437, "atLeast")
        for ci, (cell, title) in enumerate(zip(h_row.cells, headers)):
            cell.width = int(available_width * widths_cm[ci] / total_w)
            set_plant_table_header_shading(cell)
            apply_cell_borders(cell)
            set_cell_margins(cell, top=60, bottom=60, left=80, right=80)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1
            r = p.add_run(str(title))
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(12)

    for row_data in rows:
        r_el = t.add_row()
        set_table_row_cant_split(r_el)
        set_row_height(r_el, 437, "atLeast")

        for ci, (cell, val) in enumerate(zip(r_el.cells, row_data)):
            cell.width = int(available_width * widths_cm[ci] / total_w)
            apply_cell_borders(cell)
            set_cell_margins(cell, top=60, bottom=60, left=80, right=80)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1

            # Alignment logic
            if (ci == 0 and header_row) or (
                header_row and headers and headers[-1] == "Quantity" and ci == len(widths_cm) - 1
            ):
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif center_amount_col is not None and ci == center_amount_col:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT

            if val is not None:
                lines = [line for line in str(val).splitlines() if line.strip()] or ['']
                r = p.add_run(lines[0])
                r.font.name = "Times New Roman"
                r.font.size = Pt(12)
                for line in lines[1:]:
                    p2 = cell.add_paragraph()
                    p2.paragraph_format.space_before = Pt(0)
                    p2.paragraph_format.space_after = Pt(2)
                    p2.paragraph_format.line_spacing = 1
                    p2.alignment = p.alignment
                    r2 = p2.add_run(line)
                    r2.font.name = "Times New Roman"
                    r2.font.size = Pt(12)

    return t


def render_reference_and_client_block(doc: Document, ctx: Any):
    """Renders the fixed client and reference block with consistent left margins and 2 blank lines after Site."""
    s = doc.sections[0]
    available_width = s.page_width - s.left_margin - s.right_margin

    # Reference on left edge, Date right-aligned on same usable line via tab stop
    p_ref = doc.add_paragraph()
    p_ref.paragraph_format.space_before = Pt(0)
    p_ref.paragraph_format.space_after = Pt(12)
    p_ref.paragraph_format.line_spacing = 1
    p_ref.paragraph_format.left_indent = Cm(0)
    p_ref.paragraph_format.first_line_indent = Pt(0)
    p_ref.paragraph_format.right_indent = Pt(0)
    p_ref.paragraph_format.tab_stops.add_tab_stop(available_width, WD_TAB_ALIGNMENT.RIGHT)

    from services.pe_cover import reference
    r_ref = p_ref.add_run(reference(ctx.plant_data) if (ctx.plant_data or {}).get("pe_cover_version") else ctx.quotation_number)
    r_ref.font.name = "Times New Roman"
    r_ref.font.size = Pt(12)
    r_ref.bold = True

    r_tab = p_ref.add_run("\t")
    r_tab.font.name = "Times New Roman"

    clean_date = str(ctx.quotation_date or "").strip()
    if clean_date.lower().startswith("date:"):
        clean_date = clean_date[5:].strip()
    from documents.context import format_indian_date
    clean_date = format_indian_date(clean_date)
    r_date = p_ref.add_run(f"Date: {clean_date}")
    r_date.font.name = "Times New Roman"
    r_date.font.size = Pt(12)
    r_date.bold = True

    # "To,"
    p_to = doc.add_paragraph()
    p_to.paragraph_format.space_before = Pt(0)
    p_to.paragraph_format.space_after = Pt(2)
    p_to.paragraph_format.line_spacing = 1
    p_to.paragraph_format.left_indent = Cm(0)
    p_to.paragraph_format.first_line_indent = Pt(0)
    p_to.paragraph_format.right_indent = Pt(0)
    r_to = p_to.add_run("To,")
    r_to.font.name = "Times New Roman"
    r_to.font.size = Pt(12)
    r_to.bold = True

    # Client Name
    client_name = (ctx.customer.get("company_name") or "").strip()
    if client_name:
        for c_line in client_name.splitlines():
            c_line = c_line.strip()
            if not c_line:
                continue
            p_name = doc.add_paragraph()
            p_name.paragraph_format.space_before = Pt(0)
            p_name.paragraph_format.space_after = Pt(2)
            p_name.paragraph_format.line_spacing = 1
            p_name.paragraph_format.left_indent = Cm(0)
            p_name.paragraph_format.first_line_indent = Pt(0)
            p_name.paragraph_format.right_indent = Pt(0)
            r_name = p_name.add_run(c_line)
            r_name.font.name = "Times New Roman"
            r_name.font.size = Pt(12)
            r_name.bold = True

    # Client Address
    addr = (ctx.customer.get("address") or "").strip()
    city = (ctx.customer.get("city") or "").strip()
    addr_line = addr if not city or city.lower() in addr.lower() else ", ".join(part for part in [addr, city] if part)
    if addr_line:
        for a_line in addr_line.splitlines():
            a_line = a_line.strip()
            if not a_line:
                continue
            p_addr = doc.add_paragraph()
            p_addr.paragraph_format.space_before = Pt(0)
            p_addr.paragraph_format.space_after = Pt(2)
            p_addr.paragraph_format.line_spacing = 1
            p_addr.paragraph_format.left_indent = Cm(0)
            p_addr.paragraph_format.first_line_indent = Pt(0)
            p_addr.paragraph_format.right_indent = Pt(0)
            r_addr = p_addr.add_run(a_line)
            r_addr.font.name = "Times New Roman"
            r_addr.font.size = Pt(12)
            r_addr.bold = True

    # Site line - Visual equivalent of two blank lines (24 pt) before Kind Attn'.
    site = (ctx.customer.get("site_location") or ctx.customer.get("site") or "").strip()
    clean_site = re.sub(r"^site\s*[:–-]\s*", "", site, flags=re.IGNORECASE).strip()
    site_text = f"Site: {clean_site}" if clean_site else ("Site:" if not site else f"Site: {site}")
    if not ctx.customer.get("omit_site"):
        p_site = doc.add_paragraph()
        p_site.paragraph_format.space_before = Pt(0)
        p_site.paragraph_format.space_after = Pt(12)  # One blank line before attention
        p_site.paragraph_format.line_spacing = 1
        p_site.paragraph_format.left_indent = Cm(0)
        p_site.paragraph_format.first_line_indent = Pt(0)
        p_site.paragraph_format.right_indent = Pt(0)
        r_site = p_site.add_run(site_text)
        r_site.font.name = "Times New Roman"
        r_site.font.size = Pt(12)
        r_site.bold = True

    # Kind Attn'. Line
    attn = (ctx.customer.get("contact_person") or ctx.customer.get("attention") or "").strip()
    clean_attn = re.sub(r"^(?:kind\s+attn[’']?\s*[:.]*)\s*", "", attn, flags=re.IGNORECASE).strip()
    attn_text = f"Kind Attn’.: {clean_attn}" if clean_attn else "Kind Attn’.:"
    p_attn = doc.add_paragraph()
    p_attn.paragraph_format.space_before = Pt(0)
    p_attn.paragraph_format.space_after = Pt(12)
    p_attn.paragraph_format.line_spacing = 1
    p_attn.paragraph_format.left_indent = Cm(0)
    p_attn.paragraph_format.first_line_indent = Pt(0)
    p_attn.paragraph_format.right_indent = Pt(0)
    r_attn = p_attn.add_run(attn_text)
    r_attn.font.name = "Times New Roman"
    r_attn.font.size = Pt(12)
    r_attn.bold = True


def first_page_remaining_space(doc):
    """Conservative text-height budget at required font sizes; reject overflow instead of clipping."""
    from PIL import ImageFont
    section = doc.sections[0]
    width_pt = (section.page_width - section.left_margin - section.right_margin) / Pt(1)
    # Reserve space for the existing letterhead and line-box/rendering differences.
    available_pt = (section.page_height - section.top_margin - section.bottom_margin) / Pt(1) - 62
    used = 0
    for p in doc.paragraphs:
        size = max((r.font.size.pt for r in p.runs if r.font.size), default=12)
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Times New Roman.ttf", round(size * 4))
            measure = lambda text: font.getlength(text) / 4
        except OSError:
            measure = lambda text: len(text) * size * 0.55
        lines = 0
        for explicit_line in p.text.split("\n"):
            line_width = 0
            lines += 1
            for word in explicit_line.split():
                word_width = measure(word + " ")
                if line_width and line_width + word_width > width_pt:
                    lines += 1
                    line_width = 0
                if word_width > width_pt:
                    lines += int(word_width // width_pt)
                line_width += word_width
        pf = p.paragraph_format
        used += lines * size * 1.25 + (pf.space_before.pt if pf.space_before else 0) + (pf.space_after.pt if pf.space_after else 0)
    remaining = available_pt - used - 22
    if remaining < 0:
        raise ValueError("Opening page cannot fit at the required font sizes. Shorten the customer address, site, attention or Plant / Equipment Name, then refresh the preview.")
    return remaining * 2.54 / 72


def scale_first_page_image(image_path: str, max_w_cm: float = 14.5, max_h_cm: float = 9.5) -> tuple[float, float]:
    """Calculates aspect-ratio preserving dimensions to safely fit the first-page remaining space."""
    try:
        from PIL import Image

        with Image.open(image_path) as im:
            w_px, h_px = im.size
            if w_px <= 0 or h_px <= 0:
                return min(max_w_cm, 12.0), min(max_h_cm, 8.0)
            aspect = w_px / h_px
            if (max_w_cm / aspect) <= max_h_cm:
                w_cm = max_w_cm
                h_cm = max_w_cm / aspect
            else:
                h_cm = max_h_cm
                w_cm = max_h_cm * aspect
            return min(w_cm, max_w_cm), min(h_cm, max_h_cm)
    except Exception:
        return min(max_w_cm, 12.0), min(max_h_cm, 8.0)


def format_plant_amount_cell(amount_val: Any) -> tuple[str, str]:
    """Formats numeric amount into bold INR string and words beneath it.

    Example: 180000 -> ('₹ 1,80,000/-', '(Rupees One Lakh Eighty Thousand Only)')
    """
    d = to_decimal(amount_val)
    formatted = format_inr(d, include_symbol=False)
    if d == d.to_integral_value():
        formatted = formatted.removesuffix(".00")
    num_str = f"₹ {formatted}/-"
    words_str = f"({amount_in_words_inr(d)})"
    return num_str, words_str


def render(context: Any) -> Document:
    """Renders complete Plant & Equipment quotation document adhering to Nirmaan SOP."""
    data = context.plant_data or {}
    new_cover = bool(data.get("pe_cover_version"))
    if new_cover:
        from documents.pe_cover import cover_document
        doc = cover_document(data, template_path=context.template_path)
        s = doc.sections[0]
        tech = context.technical or {}
        scope = context.scope or {}
        from services.plant_content import imported_vendor_row, customer_label
        def included(key):
            return data.get("section_selection", {}).get(key, {}).get("included", True)
    else:
        doc = (
            Document(context.template_path)
            if context.template_path and Path(context.template_path).exists()
            else Document()
        )

        normalize_letterhead_crops(doc)
        # City master header/footer are authoritative; replace the body only.
        for child in list(doc.element.body):
            if child.tag != qn("w:sectPr"):
                doc.element.body.remove(child)

        s = doc.sections[0]
        s.page_width = Cm(21.00086)
        s.page_height = Cm(29.70036)
        s.top_margin = Cm(1.95439)
        s.bottom_margin = Cm(2.2225)
        s.left_margin = Cm(2.54)
        s.right_margin = Cm(2.54)

        normal = doc.styles["Normal"]
        normal.font.name = "Times New Roman"
        normal.font.size = Pt(12)

        data = context.plant_data or {}
        tech = context.technical or {}
        scope = context.scope or {}
        from services.plant_content import imported_vendor_row, customer_label
        def included(key):
            return data.get("section_selection", {}).get(key, {}).get("included", True)

        # =========================================================================
        # A. FIXED FIRST PAGE
        # =========================================================================
        opening_start = len(doc.paragraphs)
        render_reference_and_client_block(doc, context)
        for p in doc.paragraphs[opening_start:]:
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.right_indent = Pt(0)
            for run in p.runs:
                if run.text != "\t":
                    run.text = run.text.strip(" \t")
                run.font.name = "Times New Roman"
                run.font.size = Pt(12)
                run.font.color.rgb = RGBColor(0, 0, 0)

        # Subject / Plant Name
        raw_subject = data.get("plant_name") or data.get("subject") or context.subject
        clean_plant, full_subject = normalize_subject_and_plant_name(raw_subject)

        p_sub = doc.add_paragraph()
        p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_sub.paragraph_format.space_before = Pt(0)
        p_sub.paragraph_format.space_after = Pt(12)
        p_sub.paragraph_format.keep_together = True
        p_sub.paragraph_format.keep_with_next = True
        r_sub = p_sub.add_run(full_subject)
        r_sub.font.name = "Times New Roman"
        r_sub.font.size = Pt(14)
        r_sub.font.color.rgb = NIRMAAN_BLUE
        r_sub.bold = True
        r_sub.underline = True

        # Salutation: Dear Sir, followed by one body line equivalent (12 pt)
        paragraph(doc, "Dear Sir,", space_before=0, space_after=12)

        # Fixed Introduction
        intro_text = build_fixed_introduction(clean_plant)
        p_intro = paragraph(doc, intro_text, space_before=0, space_after=36)
        p_intro.paragraph_format.line_spacing = 1
        for p in (p_sub, doc.paragraphs[-2], p_intro):
            p.paragraph_format.left_indent = Pt(0)
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.right_indent = Pt(0)
        remaining_cm = first_page_remaining_space(doc)

        # Optional first page image
        has_image = bool(data.get("add_image")) or (
            data.get("add_image") is None and bool(context.plant_image and context.plant_image.get("path"))
        )
        img_info = context.plant_image or data.get("plant_image") or {}
        img_path = img_info.get("path") if isinstance(img_info, dict) else None

        if has_image and img_path and Path(img_path).is_file():
            if remaining_cm < 0.5:
                raise ValueError("Opening page has no room for an image. Shorten the opening details or select Add Image: No.")
            w_cm, h_cm = scale_first_page_image(
                img_path,
                max_w_cm=min(14.5, (s.page_width - s.left_margin - s.right_margin) / Cm(1)),
                max_h_cm=max(1.0, remaining_cm - 0.5),
            )
            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.space_before = Pt(0)
            p_img.paragraph_format.space_after = Pt(4)
            p_img.paragraph_format.keep_with_next = False
            p_img.paragraph_format.keep_together = True
            p_img.paragraph_format.line_spacing = 1
            p_img.paragraph_format.left_indent = Cm(0)
            p_img.paragraph_format.first_line_indent = Pt(0)
            p_img.paragraph_format.right_indent = Pt(0)
            p_img.add_run().add_picture(img_path, width=Cm(w_cm), height=Cm(h_cm))

    # Put the boundary on the following content, avoiding a spillover blank page.
    middle_start = len(doc.paragraphs)
    vendor_middle_start = len(doc.element.body)-1

    # =========================================================================
    # B. REVIEWED VENDOR-DERIVED TECHNICAL MIDDLE
    # =========================================================================
    if included("design"):
        design = tech.get("design_rows") or [
            [k.replace("_", " ").title(), v]
            for k, v in tech.get("design_parameters", {}).items()
            if v
        ]
        if not design:
            design = [[label, value] for label, value in [
                ("Plant / System", tech.get("plant_name", "")), ("Design Capacity", tech.get("capacity", ""))
            ] if value]
        if design:
            section_heading(doc, "Design Description")
            plant_table(doc, [], design, [7.96, 7.96], header_row=False)

    if included("process") and tech.get("process"):
        section_heading(doc, "Technical Information")
        body(doc, tech["process"])

    from services.plant_review import water_matrix

    water = water_matrix(tech)
    if included("water") and water and len(water) > 1:
        section_heading(doc, "Characteristics of the Raw and Treated Water")
        col_count = len(water[0])
        if col_count > 1:
            w_first = 4.4097
            w_other = (15.92 - w_first) / (col_count - 1)
            widths = [w_first] + [w_other] * (col_count - 1)
        else:
            widths = [15.92]
        plant_table(doc, [customer_label(label) for label in water[0]], water[1:], widths, header_row=True)
        if tech.get("water_notes"):
            body(doc, tech["water_notes"])

    if included("assumptions") and tech.get("assumptions"):
        section_heading(doc, "Assumptions")
        body(doc, tech["assumptions"])

    if included("equipment") and (context.equipment or any(scope.get(k) for k in ("scope_of_supply", "inclusions", "supplier_notes"))):
        section_heading(doc, "Scope of Supply")
        if context.equipment:
            eq_headers = ["Sr. No.", "Equipment Technical Specifications", "Quantity"]
            eq_widths = [1.2, 12.22, 2.5]
            eq_rows = []
            for i, r in enumerate(context.equipment, 1):
                qty_str = str(r.get("quantity", ""))
                unit_str = str(r.get("unit", "")).strip()
                if unit_str and unit_str.casefold() not in qty_str.casefold():
                    qty_str = f"{qty_str} {unit_str}".strip()
                eq_rows.append([i, "", qty_str])

            eq_table = plant_table(doc, eq_headers, eq_rows, eq_widths, header_row=True)

            for i, item in enumerate(context.equipment, 1):
                cell = eq_table.cell(i, 1)
                p_first = cell.paragraphs[0]
                p_first.clear()
                p_first.paragraph_format.space_before = Pt(0)
                p_first.paragraph_format.space_after = Pt(2)
                p_first.paragraph_format.line_spacing = 1

                # Equipment Name in bold
                name_run = p_first.add_run(item.get("item_name", ""))
                name_run.bold = True
                name_run.font.name = "Times New Roman"
                name_run.font.size = Pt(12)

                desc = item.get("description", "")
                parts = [desc] if desc else []
                for key, label in [
                    ("make", "Make"),
                    ("model", "Model / Size"),
                    ("moc", "MOC"),
                    ("flow", "Flow"),
                    ("head", "Head"),
                    ("remarks", "Accessories / notes"),
                ]:
                    val = item.get(key)
                    if val and str(val) not in (desc or ""):
                        parts.append(f"{label}: {val}")

                organized = re.sub(
                    r"(?i)(?<!\n)(?=\b(?:Make|Model|MOC|Flow|Head|Size|Capacity|Accessories)\s*[:–-])",
                    "\n",
                    "\n".join(parts),
                )
                for line in organized.splitlines():
                    if line.strip():
                        p_line = cell.add_paragraph()
                        p_line.paragraph_format.space_before = Pt(0)
                        p_line.paragraph_format.space_after = Pt(2)
                        p_line.paragraph_format.line_spacing = 1
                        r_line = p_line.add_run(line.strip())
                        r_line.font.name = "Times New Roman"
                        r_line.font.size = Pt(12)

        body(doc, scope.get("scope_of_supply", ""))
        body(doc, scope.get("inclusions", ""))
        body(doc, scope.get("supplier_notes", ""))

    if included("client") and (data.get("client_rows") or scope.get("customer_scope")):
        section_heading(doc, "Client Scope")
        if data.get("client_rows"):
            c_rows = []
            for i, r in enumerate(data["client_rows"], 1):
                desc_text = r.get("item_name", "")
                if r.get("description"):
                    desc_text += "\n" + r["description"]
                c_rows.append([i, desc_text, r.get("quantity", "")])
            plant_table(
                doc,
                ["Sr. No.", "Civil Work Overview", "Quantity"],
                c_rows,
                [1.2, 12.22, 2.5],
                header_row=True,
            )
        body(doc, scope.get("customer_scope", ""))

    if included("exclusions") and scope.get("exclusions"):
        section_heading(doc, "List of Exclusions from Supplier’s Scope")
        body(doc, scope["exclusions"])

    # Custom blocks authored by user
    for block in context.custom_sections or []:
        if block.get("kind") == "Image":
            if block.get("path") and Path(block["path"]).is_file():
                p = paragraph(doc)
                p.paragraph_format.keep_with_next = bool(block.get("caption"))
                p.add_run().add_picture(block["path"], width=Cm(12))
                if block.get("caption"):
                    paragraph(doc, block["caption"])
        else:
            if block.get("title"):
                section_heading(doc, block["title"])
            if block.get("kind") == "Bullets":
                for line in block.get("content", "").splitlines():
                    p = paragraph(doc, "•\t" + line)
                    p.paragraph_format.left_indent = Cm(0.6)
                    p.paragraph_format.first_line_indent = Cm(-0.6)
                    p.paragraph_format.tab_stops.add_tab_stop(Cm(0.6))
            else:
                body(doc, block.get("content", ""))

    vendor_document = data.get('pe_vendor_document', {})
    if vendor_document.get('use_selected_blocks'):
        # Replace only the middle technical content; opening and closing renderers stay intact.
        for node in list(doc.element.body)[vendor_middle_start:-1]:
            doc.element.body.remove(node)
        if vendor_document.get('picked_blocks'):
            first = doc.add_paragraph()
            first.paragraph_format.page_break_before = True
            from documents.pe_selected_blocks import render_selected
            render_selected(doc, vendor_document)
    elif len(doc.paragraphs) > middle_start:
        doc.paragraphs[middle_start].paragraph_format.page_break_before = True

    # =========================================================================
    # C. FIXED FINAL COMMERCIAL SECTION
    # =========================================================================
    commercial_start = len(doc.paragraphs)
    technical_nodes=list(doc.element.body)[vendor_middle_start:-1]
    render_reference_and_client_block(doc, context)
    doc.paragraphs[commercial_start].paragraph_format.page_break_before = True

    greeting = paragraph(doc, "Dear Sir,", space_before=0, space_after=6)
    greeting.paragraph_format.keep_with_next = True
    intro = paragraph(doc, "Please find the below pricing for your requirement:", space_before=0, space_after=6)
    intro.paragraph_format.keep_with_next = True

    section_heading(doc, "Price Schedule")

    # Pricing Table: Sr. No. | Description | Amount
    pr_headers = ["Sr. No.", "Specifications", "Price (Rs.)"]
    # Sample widths: compact serial number, wide specification, price and words.
    pr_widths = [1031, 4924, 3502]
    pr_rows = []
    amount_cells_data = []

    for i, item in enumerate(context.pricing_items or [], 1):
        desc = item.get("description") or item.get("item_name") or ""
        if item.get("item_name") and item.get("description") and item["item_name"] not in item["description"]:
            desc = f"{item['item_name']}\n{item['description']}"

        # Selling price only; vendor costs strictly excluded
        rate = item.get("rate") if item.get("rate") is not None else item.get("amount", 0)
        total_amt = calculate_line_item(
            item.get("quantity", 1), rate, item.get("discount_percent", 0)
        )["taxable_amount"]
        num_str, words_str = format_plant_amount_cell(total_amt)

        pr_rows.append([i, desc, ""])
        amount_cells_data.append((num_str, words_str))

    pr_table = plant_table(doc, pr_headers, pr_rows, pr_widths, header_row=True, center_amount_col=2)

    for i, (num_str, words_str) in enumerate(amount_cells_data, 1):
        c = pr_table.cell(i, 2)
        p1 = c.paragraphs[0]
        p1.clear()
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p1.paragraph_format.space_before = Pt(0)
        p1.paragraph_format.space_after = Pt(2)
        p1.paragraph_format.line_spacing = 1
        r_num = p1.add_run(num_str)
        r_num.bold = True
        r_num.font.name = "Times New Roman"
        r_num.font.size = Pt(12)

        p2 = c.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_before = Pt(0)
        p2.paragraph_format.space_after = Pt(2)
        p2.paragraph_format.line_spacing = 1
        r_words = p2.add_run(words_str)
        r_words.bold = False
        r_words.font.name = "Times New Roman"
        r_words.font.size = Pt(12)

    financials = context.financials or {}
    if any(to_decimal(financials.get(key, 0)) for key in ("tax_amount", "overall_discount", "additional_charges")):
        summary = [["Subtotal", format_inr(financials.get("subtotal", 0))]]
        for key, label in [("overall_discount", "Overall discount"), ("tax_amount", "GST"), ("additional_charges", "Additional charges"), ("round_off", "Round off")]:
            if to_decimal(financials.get(key, 0)):
                summary.append([label, format_inr(financials[key])])
        summary.append(["Grand total", format_inr(financials.get("grand_total", 0))])
        plant_table(doc, ["", ""], summary, [10.92, 5.0], header_row=False, center_amount_col=1)

    # Commercial Terms (if enabled)
    show_comm_terms = data.get("add_commercial_terms", True)
    comm_terms = [
        t
        for t in (context.commercial_terms or [])
        if t.get("selected", True) and not imported_vendor_row(t) and not re.search(r"Aquawholly|Vendor (?:agreement|condition).*review", str(t.get("text", "")), re.I) and (t.get("title") or t.get("text"))
    ]
    comm_terms = [t for t in comm_terms if t.get("text", "").strip() and not re.search(r"included.*(?:/|\bor\b).*extra|extra.*(?:/|\bor\b).*included", t.get("text", ""), re.I | re.S)]
    if show_comm_terms and comm_terms:
        section_heading(doc, "Commercial Terms")
        t_rows = [[t.get("title", ""), t.get("text", "")] for t in comm_terms]
        t_table = plant_table(doc, ["Terms", "Details"], t_rows, [5.2917, 10.6292], header_row=True)
        # Term names are bold and left aligned
        for r_idx in range(1, len(t_table.rows)):
            for p in t_table.cell(r_idx, 0).paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                for r in p.runs:
                    r.bold = True

    if scope.get("installation_commissioning"):
        body(doc, scope["installation_commissioning"])

    if data.get("project_notes"):
        section_heading(doc, "Note")
        body(doc, data["project_notes"])

    if data.get("optional_offer_text"):
        section_heading(doc, "Optional Offers")
        body(doc, data["optional_offer_text"])

    # Agreement Terms (if enabled)
    show_agr_terms = data.get("add_agreement_terms", True)
    agr_terms = [
        t
        for t in (context.agreement_terms or [])
        if t.get("selected", True) and not imported_vendor_row(t) and not re.search(r"Aquawholly|Vendor (?:agreement|condition).*review", str(t.get("text", "")), re.I) and (t.get("title") or t.get("text"))
    ]
    if show_agr_terms and agr_terms:
        section_heading(doc, "Agreement Terms")
        for term in agr_terms:
            # Individual clause heading: 12 pt, bold, black
            p_clause = doc.add_paragraph()
            p_clause.paragraph_format.space_before = Pt(7)
            p_clause.paragraph_format.space_after = Pt(3)
            p_clause.paragraph_format.keep_together = True
            p_clause.paragraph_format.keep_with_next = True
            p_clause.paragraph_format.line_spacing = 1
            p_clause.paragraph_format.left_indent = Cm(0)
            clause_title = term.get("title", "")
            r_c_title = p_clause.add_run(clause_title)
            r_c_title.bold = True
            r_c_title.font.name = "Times New Roman"
            r_c_title.font.size = Pt(14)
            r_c_title.font.color.rgb = NIRMAAN_BLUE
            r_c_title.underline = True

            # Clause text: 12 pt, regular, black, left aligned, single line spacing
            clause_lines = [line.strip() for line in str(term.get("text", "")).splitlines() if line.strip()]
            for index, line in enumerate(clause_lines):
                p = paragraph(doc, line, space_after=6)
                p.paragraph_format.keep_with_next = index < len(clause_lines) - 1

    # Nirmaan Closing Block
    comp_name = context.company_name or DEFAULT_CLOSING_INFO["company"]
    p_close = doc.add_paragraph()
    p_close.paragraph_format.space_before = Pt(14)
    p_close.paragraph_format.space_after = Pt(6)
    p_close.paragraph_format.keep_together = True
    p_close.paragraph_format.keep_with_next = True
    p_close.paragraph_format.left_indent = Cm(0)
    r_for = p_close.add_run(f"For,\n{comp_name}")
    r_for.bold = True
    r_for.font.name = "Times New Roman"
    r_for.font.size = Pt(12)

    if context.seal_path and Path(context.seal_path).exists():
        p_seal = doc.add_paragraph()
        p_seal.paragraph_format.keep_with_next = True
        p_seal.paragraph_format.space_before = Pt(2)
        p_seal.paragraph_format.space_after = Pt(4)
        p_seal.paragraph_format.left_indent = Cm(0)
        p_seal.add_run().add_picture(context.seal_path, width=Cm(3))

    sig_file = context.signatory.get("file_path")
    if sig_file and Path(sig_file).exists():
        p_sig = doc.add_paragraph()
        p_sig.paragraph_format.keep_with_next = True
        p_sig.paragraph_format.space_before = Pt(2)
        p_sig.paragraph_format.space_after = Pt(4)
        p_sig.paragraph_format.left_indent = Cm(0)
        p_sig.add_run().add_picture(sig_file, width=Cm(3))

    signatory_name = context.signatory.get("name", "")
    p_name = doc.add_paragraph()
    p_name.paragraph_format.space_before = Pt(4)
    p_name.paragraph_format.space_after = Pt(2)
    p_name.paragraph_format.keep_together = True
    p_name.paragraph_format.keep_with_next = True
    p_name.paragraph_format.left_indent = Cm(0)
    r_name = p_name.add_run(signatory_name)
    r_name.bold = True
    r_name.font.name = "Times New Roman"
    r_name.font.size = Pt(12)

    signatory_email = context.signatory.get("email", context.office_email or DEFAULT_CLOSING_INFO["email"])
    p_email = doc.add_paragraph()
    p_email.paragraph_format.space_before = Pt(0)
    p_email.paragraph_format.space_after = Pt(12)
    p_email.paragraph_format.left_indent = Cm(0)
    r_email = p_email.add_run(signatory_email)
    r_email.font.name = "Times New Roman"
    r_email.font.size = Pt(12)

    from services.text_formatting import format_engineering_units, format_quantity_units, format_short_forms
    # Unit typography changes only display runs, never persisted source data.
    # Ensure strict adherence to Times New Roman across every run
    for p in doc.paragraphs:
        for r in p.runs:
            r.font.name = "Times New Roman"
            normalized = format_short_forms(format_quantity_units(format_engineering_units(r.text)))
            if normalized != r.text:
                r.text = normalized
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        r.font.name = "Times New Roman"
                        normalized = format_short_forms(format_quantity_units(format_engineering_units(r.text)))
                        if normalized != r.text:
                            r.text = normalized

    from documents.pe_formatting import format_table
    vendor_tables=getattr(doc,'_pe_vendor_tables',[])
    for table in doc.tables:format_table(table,autofit=table.autofit,keep_body_bold=any(table._tbl is t for t in vendor_tables))
    from documents.pe_formatting import keep_content_sections_together
    keep_content_sections_together(doc,list(doc.element.body)[:-1])
    from docx.text.paragraph import Paragraph
    for table in doc.tables:
        following=table._tbl.getnext()
        if following is not None and following.tag==qn('w:p'):
            after=Paragraph(following,doc._body)
            if after.text.strip():
                current=after.paragraph_format.space_before
                after.paragraph_format.space_before=Pt(max(8,current.pt if current else 0))
    if data.get('final_professional_review') or vendor_document.get('use_selected_blocks'):
        from documents.client_ready import polish_document
        polish_document(doc, scope_only=not data.get('final_professional_review'))
    # Leave one blank line (a 12 pt Times line) under every section heading.
    for p in doc.paragraphs:
        text = p.text.strip()
        if not text or text.startswith('Subject:'):
            continue
        style_name = p.style.name if p.style is not None else ''
        if style_name.startswith('Heading') or any(r.font.size and r.font.size.pt >= 14 for r in p.runs):
            p.paragraph_format.space_after = Pt(HEADING_GAP_PT)
    # One way of writing throughout: "/" spacing, 10,000, 1 Lot, units, punctuation.
    from services.consistency import apply_to_document
    apply_to_document(doc)
    doc.core_properties.identifier = "nirmaan-plant-reference-173-v2"
    return doc
