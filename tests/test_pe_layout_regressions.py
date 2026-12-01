import io

from docx import Document
from docx.shared import Inches
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from documents.client_ready import polish_document
from documents.pe_formatting import format_note, format_table
from documents.pe_live_html import document_html
from documents.plant_equipment import plant_table


def html(doc):
    buffer = io.BytesIO()
    doc.save(buffer)
    return document_html(buffer.getvalue())


def test_preview_preserves_empty_run_spacing_date_and_image_dimensions():
    doc = Document()
    doc.add_paragraph('NWTS/26_27/001\tDate: 13/10/2026')
    doc.add_paragraph().add_run('')
    doc.add_paragraph().add_run().add_picture('assets/seals/mumbai.png', width=Inches(2))
    result = html(doc)
    assert 'float:right' in result
    assert '&nbsp;</p>' in result
    assert 'width:144pt' in result
    assert 'max-height:160px' not in result


def test_preview_uses_grid_columns_for_combined_horizontal_vertical_merges():
    doc = Document()
    table = doc.add_table(rows=3, cols=3)
    table.cell(0, 0).merge(table.cell(0, 1)).text = 'Merged header'
    table.cell(0, 2).merge(table.cell(2, 2)).text = 'Three rows'
    result = html(doc)
    assert 'rowspan="3"' in result
    assert result.count('Three rows') == 1


def test_preview_preserves_nested_table_order():
    doc = Document()
    cell = doc.add_table(rows=1, cols=1).cell(0, 0)
    cell.text = 'Before nested'
    cell.add_table(rows=1, cols=1).cell(0, 0).text = 'Inside nested'
    cell.add_paragraph('After nested')
    result = html(doc)
    assert result.index('Before nested') < result.index('Inside nested') < result.index('After nested')


def test_final_review_preserves_nested_specifications_and_compact_spacing():
    doc = Document()
    table = plant_table(doc, ['Sr. No.', 'Equipment Technical Specifications', 'Quantity'],
                        [[1, 'Pump', '1']], [1, 10, 2])
    cell = table.cell(1, 1)
    cell.add_table(rows=1, cols=1).cell(0, 0).text = 'Nested specification'
    polish_document(doc)
    assert cell.tables[0].cell(0, 0).text == 'Nested specification'
    assert all(p.paragraph_format.space_after.pt == 0 for p in cell.paragraphs)


def test_note_formatting_does_not_delete_embedded_image_or_field():
    doc = Document()
    p = doc.add_paragraph('Note: Plant photo')
    p.add_run().add_picture('assets/seals/mumbai.png', width=Inches(1))
    format_note(p)
    assert p._p.xpath('.//w:drawing')
    cell = doc.add_table(rows=1, cols=1).cell(0, 0)
    field = OxmlElement('w:fldChar')
    field.set(qn('w:fldCharType'), 'begin')
    cell.paragraphs[0].add_run()._r.append(field)
    format_table(doc.tables[0])
    polish_document(doc)
    assert cell._tc.xpath('.//w:fldChar')
