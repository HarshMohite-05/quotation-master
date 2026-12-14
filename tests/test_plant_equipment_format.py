"""Comprehensive validation tests for the revised Plant & Equipment Quotation specification."""

from __future__ import annotations

import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from documents.builder import generate_docx_bytes
from documents.context import DocumentContext
from documents.pdf_export import convert_docx_to_pdf_libreoffice
from documents.plant_equipment import format_plant_amount_cell, render, scale_first_page_image
from models.quotation import Quotation
from models.revision import QuotationRevision
from quotation_formats.plant_equipment_defaults import (
    DEFAULT_CLOSING_INFO,
    STANDARD_AGREEMENT_TERMS,
    STANDARD_COMMERCIAL_TERMS,
    build_fixed_introduction,
    normalize_subject_and_plant_name,
)
from services.validation import validate_quotation_for_generation


def test_normalize_subject_does_not_duplicate_prefix():
    # Plain plant name
    clean, line = normalize_subject_and_plant_name("250 KLD MBBR STP Plant")
    assert clean == "250 KLD MBBR STP Plant"
    assert line == "Subject: Quotation for 250 KLD MBBR STP Plant"

    # User includes "Quotation for"
    clean2, line2 = normalize_subject_and_plant_name("Quotation for 250 KLD MBBR STP Plant")
    assert clean2 == "250 KLD MBBR STP Plant"
    assert line2 == "Subject: Quotation for 250 KLD MBBR STP Plant"

    # User includes "Sub: Quotation for"
    clean3, line3 = normalize_subject_and_plant_name("Sub: Quotation for 250 KLD MBBR STP Plant")
    assert clean3 == "250 KLD MBBR STP Plant"
    assert line3 == "Subject: Quotation for 250 KLD MBBR STP Plant"

    # User includes "Subject: 130 KLD MBBR STP"
    clean4, line4 = normalize_subject_and_plant_name("Subject: 130 KLD MBBR STP")
    assert clean4 == "130 KLD MBBR STP"
    assert line4 == "Subject: Quotation for 130 KLD MBBR STP"


def test_fixed_introduction_text_matches_specification_exactly():
    intro = build_fixed_introduction("250 KLD MBBR STP Plant")
    expected = (
        "We sincerely thank you for the opportunity to partner with your esteemed organization. "
        "With reference to our recent technical discussions, we are pleased to present our detailed "
        "techno-commercial proposal for the design, engineering, manufacturing, and supply of the 250 KLD MBBR STP Plant. "
        "At Nirmaan, our core focus is engineering sustainable, high-performance water treatment infrastructure. "
        "This proposed system has been meticulously tailored to align with your specific inlet parameters and "
        "operational goals, ensuring optimal efficiency, long-term reliability, and compliance with the highest "
        "industry standards."
    )
    assert intro == expected


def test_amount_cell_formatting_numeric_and_words():
    num_str, words_str = format_plant_amount_cell(180000)
    assert num_str == "₹ 1,80,000/-"
    assert words_str == "(Rupees One Lakh Eighty Thousand Only)"

    num2, words2 = format_plant_amount_cell("1593000")
    assert num2 == "₹ 15,93,000/-"
    assert words2 == "(Rupees Fifteen Lakh Ninety Three Thousand Only)"


def test_first_page_structure_alignment_and_spacing():
    context = SimpleNamespace(
        template_path=None,
        plant_data={
            "plant_name": "250 KLD MBBR STP Plant",
            "add_image": False,
            "add_commercial_terms": True,
            "add_agreement_terms": True,
        },
        technical={"process": "MBBR technical process details."},
        scope={},
        equipment=[{"item_name": "Screen", "description": "Bar screen", "quantity": "1 No."}],
        quotation_number="NWTS/26_27/173",
        quotation_date="16/09/2026",
        customer={
            "company_name": "Kothari Group",
            "address": "Mulund",
            "city": "Mumbai",
            "site_location": "Mulund Project",
            "contact_person": "Mr. Rahul Patil",
        },
        subject="250 KLD MBBR STP Plant",
        introduction="",
        plant_image=None,
        custom_sections=[],
        pricing_items=[{"description": "250 KLD MBBR STP Plant", "amount": "180000", "quantity": 1}],
        financials={},
        commercial_terms=STANDARD_COMMERCIAL_TERMS,
        agreement_terms=STANDARD_AGREEMENT_TERMS,
        company_name="Nirmaan WaterTech Solutions Pvt. Ltd.",
        seal_path=None,
        signatory={"name": "Rakesh Savariya", "email": "info@nirmaanwatertech.com"},
        office_email="info@nirmaanwatertech.com",
    )

    doc = render(context)

    # 1. Cover, technical, scope and agreement sections have explicit boundaries.
    page_breaks = doc.element.xpath('.//w:pPr/w:pageBreakBefore')
    assert len(page_breaks) == 4, f"Expected 4 section page breaks, found {len(page_breaks)}"

    # 2. Check reference paragraph has tab stop for Date
    p_ref = doc.paragraphs[0]
    assert "NWTS/26_27/173" in p_ref.text
    assert "Date: 16/09/2026" in p_ref.text
    assert "\t" in p_ref.text
    assert len(p_ref.paragraph_format.tab_stops) >= 1

    # 3. One blank line separates the site from the attention line.
    site_para = next(p for p in doc.paragraphs if p.text.startswith("Site:"))
    assert site_para.paragraph_format.space_after == Pt(12)

    # 4. Check Kind Attn'. line follows Site
    attn_para = next(p for p in doc.paragraphs if p.text.startswith("Kind Attn’.:"))
    assert "Mr. Rahul Patil" in attn_para.text
    assert attn_para.paragraph_format.left_indent == site_para.paragraph_format.left_indent

    # 5. Check Subject paragraph: 14 pt, bold, underline, Nirmaan blue, centered
    sub_para = next(p for p in doc.paragraphs if "Subject: Quotation for" in p.text)
    assert sub_para.alignment == 1  # WD_ALIGN_PARAGRAPH.CENTER
    run = sub_para.runs[0]
    assert run.font.size == Pt(14)
    assert run.bold is True
    assert run.underline is True
    assert run.font.color.rgb == RGBColor(0x1A, 0x6C, 0xA8)

    # 6. Check Salutation & Introduction
    paras = list(doc.paragraphs)
    dear_idx = next(i for i, p in enumerate(paras) if p.text == "Dear Sir,")
    dear_para = paras[dear_idx]
    assert dear_para.paragraph_format.space_after == Pt(12)

    intro_para = paras[dear_idx + 1]
    assert "We sincerely thank you for the opportunity" in intro_para.text
    assert "250 KLD MBBR STP Plant" in intro_para.text

    # 7. Check typography: all runs use Times New Roman
    for p in doc.paragraphs:
        for r in p.runs:
            assert r.font.name == "Times New Roman"

    # 8. Match the sample's fixed light-grey header without theme overrides.
    for t in doc.tables:
        # Only check header shading on tables with header row
        if t.rows and t.rows[0]._tr.xpath("./w:trPr/w:tblHeader"):
            header_cell = t.cell(0, 0)
            tcPr = header_cell._tc.get_or_add_tcPr()
            shd = tcPr.find(qn("w:shd"))
            assert shd is not None
            assert shd.get(qn("w:fill")) == "D9D9D9"
            assert shd.get(qn("w:themeFill")) is None
            assert shd.get(qn("w:themeFillShade")) is None

        # Check row height: single line rows minimum 0.77 cm = 437 dxa
        trPr = t.rows[0]._tr.get_or_add_trPr()
        trHeight = trPr.find(qn("w:trHeight"))
        assert trHeight is not None
        assert trHeight.get(qn("w:val")) == "437"
        assert trHeight.get(qn("w:hRule")) == "atLeast"

    price_intro = next(p for p in doc.paragraphs if p.text == "Please find the below pricing for your requirement:")
    assert price_intro.paragraph_format.keep_with_next
    commercial_greeting = next(p for p in reversed(doc.paragraphs[:next(i for i,p in enumerate(doc.paragraphs) if p.text==price_intro.text)]) if p.text=="Dear Sir,")
    assert commercial_greeting.paragraph_format.keep_with_next

    # 9. Check Pricing Table formatting
    pricing_table = next(t for t in doc.tables if "Specifications" == t.cell(0, 1).text)
    assert len(pricing_table.columns) == 3
    assert [cell.text for cell in pricing_table.rows[0].cells] == [
        "Sr. No.", "Specifications", "Price (Rs.)"
    ]
    assert pricing_table.columns[0].width < pricing_table.columns[2].width < pricing_table.columns[1].width
    for table in doc.tables:
        borders = table._tbl.tblPr.find(qn("w:tblBorders"))
        assert all(edge.get(qn("w:color")) == "000000" for edge in borders)
        assert all(edge.get(qn("w:sz")) == "4" for edge in borders)
    heading = next(p for p in doc.paragraphs if p.text == "Price Schedule")
    assert heading.paragraph_format.space_before == Pt(9)
    # One blank line under every section heading.
    assert heading.paragraph_format.space_after == Pt(14)
    for p in doc.paragraphs:
        if p.text.strip() and not p.text.startswith("Subject:") and any(r.font.size and r.font.size.pt >= 14 for r in p.runs):
            assert p.paragraph_format.space_after == Pt(14), p.text
    assert next(p for p in doc.paragraphs if p.text == 'Scope of Supply').paragraph_format.page_break_before
    assert next(p for p in doc.paragraphs if p.text == 'Agreement Terms').paragraph_format.page_break_before
    amt_cell = pricing_table.cell(1, 2)
    # Paragraph 0: bold centered amount
    assert "₹ 1,80,000/-" in amt_cell.paragraphs[0].text
    assert amt_cell.paragraphs[0].runs[0].bold is True
    # Paragraph 1: words centered beneath
    assert "(Rupees One Lakh Eighty Thousand Only)" in amt_cell.paragraphs[1].text
    assert amt_cell.paragraphs[1].runs[0].bold is False

    # 10. Check Commercial Terms table
    comm_table = next(t for t in doc.tables if t.cell(0, 0).text == "Terms" and t.cell(0, 1).text == "Details")
    assert comm_table is not None

    # 11. Check Agreement Terms are paragraphs, not a table
    agreement_paras = [p for p in doc.paragraphs if "Variation / Addition in Scope of Work" in p.text]
    assert len(agreement_paras) == 1
    assert agreement_paras[0].runs[0].bold is True

    # 12. Check Closing Block
    closing_for = next(p for p in doc.paragraphs if "For,\nNirmaan WaterTech Solutions Pvt. Ltd." in p.text)
    assert closing_for is not None
    closing_name = next(p for p in doc.paragraphs if p.text == "Rakesh Savariya")
    assert closing_name is not None
    closing_email = next(p for p in doc.paragraphs if p.text == "info@nirmaanwatertech.com")
    assert closing_email is not None


def test_optional_terms_disabled_omitted():
    """When commercial terms or agreement terms are set to No, they are omitted from output."""
    context = SimpleNamespace(
        template_path=None,
        plant_data={
            "plant_name": "250 KLD MBBR STP Plant",
            "add_image": False,
            "add_commercial_terms": False,
            "add_agreement_terms": False,
        },
        technical={},
        scope={},
        equipment=[{"item_name": "Screen", "quantity": "1"}],
        quotation_number="NWTS/26_27/173",
        quotation_date="16/09/2026",
        customer={"company_name": "Test Client"},
        subject="250 KLD MBBR STP Plant",
        introduction="",
        plant_image=None,
        custom_sections=[],
        pricing_items=[{"description": "Plant", "amount": "100", "quantity": 1}],
        financials={},
        commercial_terms=STANDARD_COMMERCIAL_TERMS,
        agreement_terms=STANDARD_AGREEMENT_TERMS,
        company_name="Nirmaan",
        seal_path=None,
        signatory={"name": "Rakesh Savariya"},
        office_email="",
    )

    doc = render(context)
    all_text = "\n".join(p.text for p in doc.paragraphs)
    assert "Commercial Terms" not in all_text
    assert "Agreement Terms" not in all_text
    assert "Variation / Addition in Scope of Work" not in all_text


def test_libreoffice_pdf_generation_and_export():
    """Generates complete DOCX, converts to PDF via LibreOffice, and verifies output."""
    snap = {
        "plant_name": "130 KLD MBBR STP",
        "subject": "130 KLD MBBR STP",
        "date": "2026-09-16",
        "customer": {"company_name": "Kothari Group", "city": "Mumbai"},
        "technical": {"process": "Moving Bed Biofilm Reactor process description."},
        "equipment": [{"item_name": "Feed pump", "quantity": "1W + 1S"}],
        "pricing_items": [{"description": "130 KLD MBBR STP System", "amount": "1435000", "quantity": 1}],
        "add_commercial_terms": True,
        "add_agreement_terms": True,
    }
    q = Quotation(id=1, quotation_number="NWTS/26_27/173", quotation_format="plant_equipment", city="mumbai")
    rev = QuotationRevision(id=1, quotation_id=1, revision_number=0, snapshot_data=json.dumps(snap))
    ctx = DocumentContext.from_quotation_and_revision(q, rev, [], snapshot_override=snap)

    docx_data = generate_docx_bytes(ctx)
    assert docx_data

    # Convert to PDF
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        p_docx = Path(td) / "test_out.docx"
        p_docx.write_bytes(docx_data)
        pdf_path = convert_docx_to_pdf_libreoffice(str(p_docx), td)
        assert pdf_path is not None
        assert Path(pdf_path).is_file()
        assert Path(pdf_path).stat().st_size > 1000


@pytest.mark.parametrize("value, expected", [("180000.75", "₹ 1,80,000.75/-"), ("-1250.50", "₹ -1,250.50/-")])
def test_amount_cell_preserves_paise_and_sign(value, expected):
    numeric, words = format_plant_amount_cell(value)
    assert numeric == expected
    assert "Paise" in words


def test_price_schedule_uses_rate_once_and_displays_tax_summary():
    from services.calculations import calculate_quotation_totals
    items = [{"description": "Pump", "item_type": "pricing", "rate": "250.75", "amount": "451.35", "quantity": "2", "discount_percent": "10", "tax_percent": "18"}]
    ctx = SimpleNamespace(
        template_path=None, plant_data={"plant_name": "Test Plant"}, technical={}, scope={}, equipment=[],
        quotation_number="NWTS/26_27/999", quotation_date="09/10/2026", customer={"company_name": "Test"},
        subject="Test Plant", plant_image=None, custom_sections=[], pricing_items=items,
        financials=calculate_quotation_totals(items), commercial_terms=[], agreement_terms=[],
        company_name="Test Company", seal_path=None, signatory={"name": "Test Signatory"}, office_email="test@example.test",
    )
    doc = render(ctx)
    texts = [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
    assert any("₹ 451.35/-" in text for text in texts)
    assert "GST" in texts
    assert "₹ 81.24" in texts
    assert "Grand total" in texts
    assert "₹ 532.59" in texts


def test_first_page_budget_rejects_overflow_without_font_reduction():
    from documents.plant_equipment import first_page_remaining_space, paragraph
    doc = Document()
    paragraph(doc, "Long customer address " * 700)
    with pytest.raises(ValueError, match="Opening page cannot fit"):
        first_page_remaining_space(doc)


def test_first_page_image_has_no_caption_and_retains_aspect_ratio(tmp_path):
    from PIL import Image
    path = tmp_path / "tall.png"
    Image.new("RGB", (300, 900), "blue").save(path)
    ctx = SimpleNamespace(template_path=None, plant_data={"add_image": True}, technical={}, scope={},
        equipment=[], quotation_number="NWTS/29_30/999", quotation_date="01/04/2029",
        customer={"company_name": "Synthetic", "site": "Site"}, subject="Quotation for 130 m3/day STP",
        introduction="", plant_image={"path": str(path), "caption": "DO NOT PRINT CAPTION"},
        custom_sections=[], pricing_items=[], financials={}, commercial_terms=[], agreement_terms=[],
        company_name="Nirmaan", seal_path=None, signatory={}, office_email="")
    doc = render(ctx)
    assert "DO NOT PRINT CAPTION" not in "\n".join(p.text for p in doc.paragraphs)
    image = doc.inline_shapes[0]
    assert image.width / image.height == pytest.approx(1 / 3, rel=0.001)
    assert "NWTS/29_30/999" in doc.paragraphs[0].text
    assert "Subject: Quotation for 130 m³/day STP" in [p.text for p in doc.paragraphs]
    ctx.plant_data["add_image"] = False
    assert len(render(ctx).inline_shapes) == 0


def test_first_page_detailed_acceptance_criteria():
    """Validates all strict requirements for the first-page Plant & Equipment quotation."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    ctx = SimpleNamespace(
        template_path=None,
        plant_data={"plant_name": "130 m3/day STP", "add_image": False},
        technical={"design_rows": [["Plant Type", "STP"]]},
        scope={},
        equipment=[],
        quotation_number="NWTS/26_27/005",
        quotation_date="2026-10-09",
        customer={
            "company_name": "Acme Industries Ltd.",
            "address": "Plot 12, Industrial Area\nPhase II, Turbhe",
            "city": "Navi Mumbai",
            "site_location": "Turbhe Facility",
            "contact_person": "Mr. Sharma",
        },
        subject="130 m3/day STP",
        introduction="",
        plant_image=None,
        custom_sections=[],
        pricing_items=[{"description": "STP Plant", "amount": "500000", "quantity": 1}],
        financials={},
        commercial_terms=STANDARD_COMMERCIAL_TERMS,
        agreement_terms=STANDARD_AGREEMENT_TERMS,
        company_name="Nirmaan WaterTech Solutions Pvt. Ltd.",
        seal_path=None,
        signatory={"name": "Rakesh Savariya"},
        office_email="info@nirmaanwatertech.com",
    )
    doc = render(ctx)

    # 1. Reference and date on same line with right-aligned tab stop
    p_ref = doc.paragraphs[0]
    assert "NWTS/26_27/005" in p_ref.text
    assert "Date: 09/10/2026" in p_ref.text
    assert "\t" in p_ref.text
    assert p_ref.paragraph_format.left_indent == 0
    assert p_ref.paragraph_format.tab_stops[0].alignment == 2  # RIGHT

    # 2. Consistent left margin for opening elements
    p_to = next(p for p in doc.paragraphs if p.text == "To,")
    assert p_to.paragraph_format.left_indent == 0
    assert p_to.runs[0].bold is True
    assert p_to.runs[0].font.size == Pt(12)

    p_cust = next(p for p in doc.paragraphs if "Acme Industries" in p.text)
    assert p_cust.paragraph_format.left_indent == 0
    assert p_cust.runs[0].bold is True

    # 3. Multiline address split cleanly, each with left_indent == 0 and bold
    addr_paras = [p for p in doc.paragraphs if "Turbhe" in p.text or "Plot 12" in p.text]
    assert len(addr_paras) >= 2
    for ap in addr_paras:
        assert ap.paragraph_format.left_indent == 0
        assert ap.runs[0].bold is True
        assert ap.runs[0].font.size == Pt(12)

    # 4. One blank line separates the site from the attention line.
    p_site = next(p for p in doc.paragraphs if p.text.startswith("Site:"))
    assert "Turbhe Facility" in p_site.text
    assert p_site.paragraph_format.space_after == Pt(12)
    assert p_site.paragraph_format.left_indent == 0
    assert p_site.runs[0].bold is True

    # 5. Kind Attn'. line
    p_attn = next(p for p in doc.paragraphs if p.text.startswith("Kind Attn’.:"))
    assert "Mr. Sharma" in p_attn.text
    assert p_attn.paragraph_format.left_indent == 0
    assert p_attn.runs[0].bold is True

    # 6. Subject line: 14 pt, bold, underlined, Nirmaan blue, center aligned
    p_sub = next(p for p in doc.paragraphs if p.text.startswith("Subject: Quotation for"))
    assert "130 m³/day STP" in p_sub.text  # Engineering unit converted
    assert p_sub.alignment == WD_ALIGN_PARAGRAPH.CENTER
    assert p_sub.runs[0].font.size == Pt(14)
    assert p_sub.runs[0].bold is True
    assert p_sub.runs[0].underline is True
    assert p_sub.runs[0].font.color.rgb == RGBColor(0x1A, 0x6C, 0xA8)

    # 7. Dear Sir,: 12 pt, left aligned, regular, black, no leading tabs
    p_dear = next(p for p in doc.paragraphs if p.text == "Dear Sir,")
    assert p_dear.text == "Dear Sir,"
    assert not p_dear.text.startswith("\t")
    assert p_dear.paragraph_format.left_indent == 0
    assert p_dear.paragraph_format.space_after == Pt(12)
    assert p_dear.runs[0].bold is False
    assert p_dear.runs[0].font.size == Pt(12)
    assert p_dear.runs[0].font.color.rgb == RGBColor(0, 0, 0)

    # 8. Fixed introduction
    paras = list(doc.paragraphs)
    intro_idx = next(i for i, p in enumerate(paras) if "We sincerely thank you for the opportunity" in p.text)
    p_intro = paras[intro_idx]
    assert "130 m³/day STP" in p_intro.text
    assert p_intro.paragraph_format.left_indent == 0
    assert p_intro.runs[0].font.size == Pt(12)
    assert p_intro.runs[0].bold is False

    # 9. All editable first-page runs use Times New Roman
    first_page_paras = paras[: intro_idx + 1]
    for p in first_page_paras:
        for r in p.runs:
            assert r.font.name == "Times New Roman"

    # 10. Page boundary: following content starts on page 2 via page_break_before
    middle_idx = intro_idx + 1
    assert paras[middle_idx].paragraph_format.page_break_before is True



def test_price_preamble_continues_and_headerless_tables_do_not_gain_headers():
    from documents.plant_equipment import plant_table
    from documents.pe_formatting import format_table
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    doc=Document()
    table=plant_table(doc,[],[['Subtotal','100'],['Total','100']],[10,5],header_row=True)
    format_table(table)
    assert len(table.rows)==2
    assert not table.rows[0]._tr.xpath('./w:trPr/w:tblHeader')
    assert not table.cell(0,0)._tc.xpath('./w:tcPr/w:shd')
    assert not table.cell(0,0).paragraphs[0].runs[0].bold
    assert table.cell(0,0).paragraphs[0].alignment==WD_ALIGN_PARAGRAPH.LEFT
    assert table.cell(0,1).paragraphs[0].alignment==WD_ALIGN_PARAGRAPH.CENTER
    for row in table.rows:
        height=row._tr.xpath('./w:trPr/w:trHeight')[0]
        assert height.get(qn('w:val'))=='437'


def test_table_removes_blank_lines_without_losing_content():
    from documents.plant_equipment import plant_table
    from documents.pe_formatting import format_table
    doc = Document()
    table = plant_table(doc, ['Specifications'], [['\nPump\n\nMake: Example\n']], [10])
    cell = table.cell(1, 0)
    cell.add_paragraph('   ')
    cell.add_paragraph('Flow: 2.5 m3/h')
    cell.add_paragraph('')
    format_table(table)
    assert [p.text for p in cell.paragraphs] == ['Pump', 'Make: Example', 'Flow: 2.5 m3/h']
    empty = doc.add_table(rows=1, cols=1)
    empty.cell(0, 0).add_paragraph('')
    format_table(empty)
    assert len(empty.cell(0, 0).paragraphs) == 1


def test_table_blank_cleanup_preserves_images_and_nested_table_end_paragraph():
    from documents.pe_formatting import format_table
    doc = Document()
    table = doc.add_table(rows=1, cols=1)
    cell = table.cell(0, 0)
    cell.add_paragraph().add_run().add_picture('assets/seals/mumbai.png', width=Pt(24))
    cell.add_table(rows=1, cols=1).cell(0, 0).text = 'Nested specification'
    format_table(table)
    assert cell._tc.xpath('.//w:drawing')
    assert cell._tc[-1].tag == qn('w:p')
    assert cell.tables[0].cell(0, 0).text == 'Nested specification'


def test_long_scope_table_keeps_header_with_first_equipment_row():
    from documents.plant_equipment import plant_table, section_heading
    from documents.pe_formatting import format_table
    doc = Document()
    heading = section_heading(doc, 'Scope of Supply')
    table = plant_table(doc, ['Sr. No.', 'Equipment Technical Specifications', 'Quantity'],
                        [[i, f'Pump {i}\nMake: Example\nFlow: 2.5 m3/h', '1']
                         for i in range(1, 61)], [1.2, 12.22, 2.5])
    format_table(table)
    assert heading.paragraph_format.keep_with_next
    assert all(p.paragraph_format.keep_with_next
               for cell in table.rows[0].cells for p in cell.paragraphs)
    # The full multi-page table must remain free to break between equipment rows.
    assert all(not cell.paragraphs[-1].paragraph_format.keep_with_next
               for cell in table.rows[1].cells)
    assert all(row._tr.xpath('./w:trPr/w:cantSplit') for row in table.rows)
    assert table.rows[0]._tr.xpath('./w:trPr/w:tblHeader')
    assert all(not cell.paragraphs[-1].paragraph_format.keep_with_next
               for cell in table.rows[-1].cells)
