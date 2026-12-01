import json
from unittest.mock import patch
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
from documents.plant_equipment import plant_table, section_heading
from documents.client_ready import polish_document
from services.quotation_polish import normalise_text, preservation_error
from services.pe_report_proofreading import review, fields, clarification_items
from tests.test_pe_report_proofreading import sample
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
    assert [c.text for c in t.rows[0].cells]==['Sr. No.','Equipment Specification','Quantity']
    assert t.cell(1,1).paragraphs[0].runs[0].bold
    for p in t.cell(1,1).paragraphs[1:]:assert all(not r.bold for r in p.runs)
    assert 'Make: Kirloskar / Lubi' in t.cell(1,1).text
    assert 'Capacity: Minimum 100 L' in t.cell(1,1).text
    assert t.cell(1,2).text=='1W + 1S' and t.cell(2,2).text=='—'
    assert doc.paragraphs[0].runs[0].font.size==Pt(16)
    assert str(doc.paragraphs[0].runs[0].font.color.rgb)=='1A6CA8'
    assert doc.paragraphs[0].runs[0].underline
    assert all(r.font.name=='Times New Roman' and r.font.size==Pt(12) for row in t.rows for c in row.cells for p in c.paragraphs for r in p.runs)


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
    snapshot=sample();cid=next(e['id'] for e in fields(snapshot) if e['path']==['introduction'])
    response={'changes':[],'clarifications':[{'id':cid,'issue':'Confirm the brand name.'}],'summary':['Reviewed language.']}
    with patch.object(default_ai_client,'api_key','test'),patch.object(default_ai_client,'chat_completion',return_value=(True,json.dumps(response),None)):
        result=review(snapshot)
    assert result['clarifications'][0]['issue']=='Confirm the brand name.'
    assert snapshot['introduction']=='We present teh proposal.'


def test_missing_quantity_is_flagged_without_guessing():
    snapshot={'equipment':[{'item_name':'Pump','quantity':''}]}
    assert 'missing' in clarification_items(snapshot)[0]['issue']
    assert snapshot['equipment'][0]['quantity']==''
