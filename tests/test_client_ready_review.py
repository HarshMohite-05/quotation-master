from io import BytesIO
from unittest.mock import patch
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from docx.oxml.ns import qn
from documents.plant_equipment import plant_table, section_heading
from documents.client_ready import polish_document
from documents.pe_live_html import document_html
from services.quotation_polish import normalise_text, preservation_error
from services.pe_report_proofreading import review, clarification_items
from tests.test_pe_report_proofreading import ai_response, sample
from ai.client import default_ai_client


def test_alternative_slashes_units_quantities_and_identifiers():
    source='Kirloskar/Lubi SS/CI UPVC/PVC 100 L 65mm 2.5 m3/h 1w+1s 1 lot mg/L kg/h NWTS/26_27/143 https://example.com/a/b /tmp/a/b.docx'
    value=normalise_text(source)
    assert 'Kirloskar / Lubi SS / CI UPVC / PVC' in value
    assert '65 mm 2.5 m³/h 1W + 1S 1 Lot mg/L kg/h' in value
    assert 'NWTS/26_27/143 https://example.com/a/b /tmp/a/b.docx' in value
    assert normalise_text(value)==value
    assert preservation_error(source,value) is None


def test_qualifications_and_brands_cannot_be_removed_or_guessed():
    assert preservation_error('Minimum 100 L, compulsory shed.','100 L, shed.')
    assert preservation_error('Make: Cettalgold / Equivalent','Make: Other / Equivalent')
    assert preservation_error('Flow: 2.5 m3/h','Flow: 2.5 m³/h') is None
    assert preservation_error('Flow: 2.5 m³/h','Flow: 2.5 L/h')


def test_final_layout_keeps_values_and_uses_regular_specification_labels():
    doc=Document();section_heading(doc,'Scope of Supply')
    t=plant_table(doc,['Sr. No.','Equipment Technical Specifications','Quantity'],
                  [[1,'Feed pump\nMake: Kirloskar/Lubi\nFlow: 2.5 m3/h\nCapacity: Minimum 100 L','1W+1S'],
                   [2,'Piping\nMaterial: UPVC/PVC','']], [1.2,12.22,2.5])
    polish_document(doc)
    assert [c.text for c in t.rows[0].cells]==['Sr. No.','Equipment Technical Specifications','Quantity']
    assert not t.autofit
    assert [round(c.width / sum(col.width for col in t.columns) * 100) for c in t.columns] == [7, 79, 14]
    assert t.rows[0]._tr.xpath('./w:trPr/w:tblHeader')
    assert t.cell(0,1)._tc.xpath('./w:tcPr/w:shd/@w:fill') == ['D9D9D9']
    assert t._tbl.xpath('./w:tblPr/w:tblBorders/w:insideH/@w:color') == ['999999']
    assert all(row.height is None for row in t.rows)
    assert t.cell(1,0).paragraphs[0].alignment == WD_ALIGN_PARAGRAPH.CENTER
    assert t.cell(1,1).paragraphs[0].alignment == WD_ALIGN_PARAGRAPH.LEFT
    assert t.cell(1,1).paragraphs[0].runs[0].bold
    for p in t.cell(1,1).paragraphs[1:]:assert all(not r.bold for r in p.runs)
    assert 'Make: Kirloskar / Lubi' in t.cell(1,1).text
    assert 'Capacity: Minimum 100 L' in t.cell(1,1).text
    assert t.cell(1,2).text=='1W + 1S' and t.cell(2,2).text=='—'
    assert doc.paragraphs[0].runs[0].font.size==Pt(16)
    assert str(doc.paragraphs[0].runs[0].font.color.rgb)=='1A6CA8'
    assert doc.paragraphs[0].runs[0].underline
    assert all(r.font.name=='Times New Roman' and r.font.size==Pt(12) for row in t.rows for c in row.cells for p in c.paragraphs for r in p.runs)
    output = BytesIO()
    doc.save(output)
    preview = document_html(output.getvalue())
    assert 'table-layout:fixed' in preview
    assert 'background:#D9D9D9;border-color:#999999' in preview
    assert 'margin-bottom:0.75pt' in preview


def test_scope_layout_keeps_merged_caption_and_vendor_values():
    doc = Document()
    table = doc.add_table(rows=3, cols=3)
    table.cell(0, 0).merge(table.cell(0, 2)).text = 'Scope of Supply'
    for cell, title in zip(table.rows[1].cells, ['S. No.', 'Equipment Specification', 'Qty.']):
        cell.text = title
    for cell, value in zip(table.rows[2].cells, ['7', 'Filter\nMake: Acme\nFlow: 10 m3/h\nHandling capacity: 15 mm', '2W + 1S']):
        cell.text = value
    polish_document(doc)
    assert table.cell(0, 0).text == 'Scope of Supply'
    assert table.cell(0, 0).width == sum(column.width for column in table.columns)
    assert table.cell(2, 0).text == '7'
    assert table.cell(2, 1).text == 'Filter\nMake: Acme\nFlow: 10 m³/h\nHandling capacity: 15 mm'
    assert table.cell(2, 2).text == '2W + 1S'


def test_scope_only_recognises_vendor_headers_and_lays_out_inline_specifications():
    doc = Document()
    scope_heading = doc.add_paragraph('3.1 Scope of Supply:')
    scope = doc.add_table(rows=2, cols=3)
    pricing = doc.add_table(rows=1, cols=3)
    for cell, title in zip(scope.rows[0].cells, ['Sl. No.', 'Description', 'Qty. (Nos.)']):
        cell.text = title
    scope.cell(1, 0).text = '1'
    scope.cell(1, 1).text = 'Feed pump Type: Submersible Make: Acme Flow: 10 m3/h\nMotor Make: Acme\nHandling capacity: 15 mm'
    scope.cell(1, 2).text = '1W + 1S'
    for cell, title in zip(pricing.rows[0].cells, ['Sr. No.', 'Description', 'Price (Rs.)']):
        cell.text = title
    polish_document(doc, scope_only=True)
    assert scope_heading.runs[0].bold and scope_heading.runs[0].underline
    assert [cell.text for cell in scope.rows[0].cells] == ['Sr. No.', 'Equipment Technical Specifications', 'Quantity']
    assert [p.text for p in scope.cell(1, 1).paragraphs] == [
        'Feed pump', 'Type: Submersible', 'Make: Acme', 'Flow: 10 m³/h',
        'Motor Make: Acme', 'Handling capacity: 15 mm',
    ]
    assert [p.runs[0].bold for p in scope.cell(1, 1).paragraphs] == [True, False, False, False, False, False]
    assert scope.cell(1, 2).text == '1W + 1S'
    assert [cell.text for cell in pricing.rows[0].cells] == ['Sr. No.', 'Description', 'Price (Rs.)']


def test_final_review_preserves_subject_subheading_and_cover_spacing():
    from documents.pe_cover import cover_document
    from documents.pe_formatting import format_paragraph, BLUE
    from tests.test_pe_cover import sample as cover_sample
    doc=cover_document(cover_sample())
    subheading=doc.add_paragraph('Design details')
    format_paragraph(subheading, 'subheading')
    before=[(p.paragraph_format.space_before, p.paragraph_format.space_after,
             p.paragraph_format.line_spacing) for p in doc.paragraphs]
    polish_document(doc)
    assert before==[(p.paragraph_format.space_before, p.paragraph_format.space_after,
                     p.paragraph_format.line_spacing) for p in doc.paragraphs]
    subject=next(p for p in doc.paragraphs if p.text.startswith('Subject:'))
    for p in (subject, subheading):
        assert all(r.font.color.rgb==BLUE and r.underline and r.bold
                   and r.font.name=='Times New Roman' for r in p.runs)


def test_uncertainties_are_returned_separately_without_inserting_into_document():
    snapshot=sample()
    with patch.object(default_ai_client, 'api_key', 'test'), patch.object(
        default_ai_client, 'chat_completion', side_effect=lambda messages, **kwargs: ai_response(
            messages, issues={'We present the proposal.': 'Confirm the brand name.'}),
    ):
        result=review(snapshot)
    assert result['clarifications'][0]['issue']=='Confirm the brand name.'
    assert snapshot['introduction']=='We present teh proposal.'


def test_missing_quantity_is_flagged_without_guessing():
    snapshot={'equipment':[{'item_name':'Pump','quantity':''}]}
    assert 'missing' in clarification_items(snapshot)[0]['issue']
    assert snapshot['equipment'][0]['quantity']==''
