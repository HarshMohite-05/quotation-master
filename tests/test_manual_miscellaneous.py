from copy import deepcopy
from io import BytesIO
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
import pytest
from documents.manual_miscellaneous import generate, validate, AGREEMENT_DEFAULTS


def data():
    return dict(number='NWTS/26_27/005',date='2026-10-07',client='Example client',address='Example road',site='Site',attention='Contact',plant='Dosing Pump',introduction='Manually authored introduction.',blocks=[{'type':'Heading / Subtitle','text':'Scope of Work'},{'type':'Bullet Points','text':'Supply\nTesting'},{'type':'Table','headers':['Description','Quantity'],'cells':[['Pump','2']]}],pricing_enabled=True,rows=[{'description':'User description','amount':'100'}],terms_enabled=True,terms=[{'title':'Taxes','text':'18% GST Extra'}],agreement_enabled=True,agreements=[deepcopy(AGREEMENT_DEFAULTS[1])])


def test_structure_optional_sections_and_format():
    doc=Document(BytesIO(generate(data())))
    text=[p.text for p in doc.paragraphs]
    assert text.index('Dear Sir,')<text.index('Manually authored introduction.')<text.index('Scope of Work')<text.index('Please find the below pricing for your requirement:')<text.index('Commercial Terms')<text.index('Agreement Terms')<text.index('Commissioning')<text.index('For,')
    assert 'placeholder' not in '\n'.join(text)
    assert len(doc.tables)==4
    assert doc.tables[2].cell(1,2).text=='₹ 100/-\n(Rupees One Hundred Only)'
    assert doc.tables[1].cell(1,0).paragraphs[0].alignment==WD_ALIGN_PARAGRAPH.LEFT
    assert doc.tables[1].cell(1,1).paragraphs[0].alignment==WD_ALIGN_PARAGRAPH.CENTER
    assert AGREEMENT_DEFAULTS[1]['text'] in text
    for table in doc.tables[1:]:
        assert table.cell(0,0)._tc.get_or_add_tcPr().find(qn('w:tcBorders')) is not None
    payload=data();payload.update(pricing_enabled=False,terms_enabled=False,agreement_enabled=False,blocks=[])
    doc=Document(BytesIO(generate(payload)))
    assert len(doc.tables)==1
    assert not any(p.text in ['Commercial Terms','Agreement Terms','Please find the below pricing for your requirement:'] for p in doc.paragraphs)


@pytest.mark.parametrize('key',['number','client','address','site','attention','plant'])
def test_validation(key):
    payload=data();payload[key]=''
    with pytest.raises(ValueError): validate(payload)


def test_custom_table_invalid_and_image_sizing(tmp_path):
    payload=data();payload['blocks'][2]['cells']=[['','']]
    with pytest.raises(ValueError,match='Custom tables'):validate(payload)
    from PIL import Image
    image=tmp_path/'portrait.png';Image.new('RGB',(100,1000),'white').save(image)
    payload=data();payload.update(image_enabled=True,image={'path':str(image),'caption':'Example caption'})
    doc=Document(BytesIO(generate(payload)))
    picture=next(shape for shape in doc.inline_shapes if abs(shape.height/shape.width-10)<.01)
    assert picture.height.inches<=6.01
    assert 'Example caption' in [p.text for p in doc.paragraphs]


def test_repeated_client_info_and_pricing_page():
    payload = data()
    payload['rows'] = [{'description': 'Dosing Pump System', 'amount': '180000'}]
    doc = Document(BytesIO(generate(payload)))
    text = [p.text for p in doc.paragraphs]
    
    # Verify repeated block before pricing table
    pricing_intro_idx = text.index('Please find the below pricing for your requirement:')
    assert pricing_intro_idx > 0
    
    # Check that repeated client info appears right before pricing intro
    preceding_text = text[pricing_intro_idx - 10 : pricing_intro_idx]
    assert any('NWTS/26_27/005' in t and 'Date: 07/10/2026' in t for t in preceding_text)
    assert 'To,' in preceding_text
    assert 'Example client' in preceding_text
    assert 'Example road' in preceding_text
    assert 'Site: Site' in preceding_text
    assert 'Kind Attn’.: Contact' in preceding_text
    assert 'Dear Sir,' in preceding_text

    # Verify amount formatting and words in pricing table
    price_table = doc.tables[2]
    amt_cell_text = price_table.cell(1, 2).text
    assert '₹ 1,80,000/-' in amt_cell_text
    assert '(Rupees One Lakh Eighty Thousand Only)' in amt_cell_text


def test_canonical_ordering_commercial_and_agreement_terms():
    payload = data()
    # Provide terms in reverse order to ensure sorting
    payload['terms'] = [
        {'title': 'Standard Warranty', 'text': '12 months'},
        {'title': 'Taxes', 'text': '18% GST Extra'},
        {'title': 'Packaging and Forwarding', 'text': 'Inclusive'},
        {'title': 'Custom SLA', 'text': '24 hour response time'},
    ]
    payload['agreements'] = [
        {'title': 'General', 'text': 'General clause text'},
        {'title': 'Commissioning', 'text': 'Commissioning clause text'},
        {'title': 'Variation / Addition in Scope of Work', 'text': 'Scope variation clause text'},
        {'title': 'Special Safety Clause', 'text': 'Client safety rules apply'},
    ]
    doc = Document(BytesIO(generate(payload)))

    # Commercial terms table
    comm_table = doc.tables[3]
    comm_titles = [comm_table.cell(i, 0).text for i in range(1, len(comm_table.rows))]
    assert comm_titles == ['Taxes', 'Packaging and Forwarding', 'Standard Warranty', 'Custom SLA']

    # Agreement terms sequence in paragraphs
    text = [p.text for p in doc.paragraphs]
    idx_var = text.index('Variation / Addition in Scope of Work')
    idx_com = text.index('Commissioning')
    idx_gen = text.index('General')
    idx_cust = text.index('Special Safety Clause')
    assert idx_var < idx_com < idx_gen < idx_cust


def test_single_page_break_and_heading_sizes():
    """Opening and Zone C have page breaks; headings are 14pt; body is 12pt."""
    from docx.oxml.ns import qn as _qn
    from docx.shared import Pt
    doc = Document(BytesIO(generate(data())))

    # Count page breaks in the body
    page_breaks = 0
    for p in doc.paragraphs:
        for run in p.runs:
            for br in run._r.findall(_qn('w:br')):
                if br.get(_qn('w:type')) == 'page':
                    page_breaks += 1
    assert page_breaks == 2, f'Expected opening and pricing page breaks, found {page_breaks}'

    # 'Commercial Terms' heading must be 14pt (not 16pt)
    ct_para = next(p for p in doc.paragraphs if p.text == 'Commercial Terms')
    assert all(run.font.size == Pt(14) for run in ct_para.runs if run.text)

    # 'Agreement Terms' heading must be 14pt
    at_para = next(p for p in doc.paragraphs if p.text == 'Agreement Terms')
    assert all(run.font.size == Pt(14) for run in at_para.runs if run.text)

    # Verify header shading on pricing table
    price_table = doc.tables[2]
    hdr_cell = price_table.cell(0, 0)
    shd = hdr_cell._tc.get_or_add_tcPr().find(_qn('w:shd'))
    assert shd is not None, 'Header cell must have shading'
    fill = shd.get(_qn('w:fill'), '')
    assert fill.upper() in ('BFBFBF', 'BFC0C0'), f'Expected header fill BFBFBF, got {fill}'


def test_streamlit_miscellaneous_workflow(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    result = subprocess.run(
        [sys.executable, str(Path(__file__).with_name('miscellaneous_ui_smoke.py'))],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=45,
    )
    assert result.returncode == 0, result.stdout + result.stderr



def test_all_content_tables_have_consistent_style():
    from docx.enum.table import WD_ROW_HEIGHT_RULE, WD_CELL_VERTICAL_ALIGNMENT
    from docx.shared import Pt, Cm
    doc = Document(BytesIO(generate(data())))
    for table in doc.tables[1:]:
        for ri, row in enumerate(table.rows):
            assert abs(row.height - Cm(.77)) < 1000
            for cell in row.cells:
                assert cell.vertical_alignment == WD_CELL_VERTICAL_ALIGNMENT.CENTER
                props = cell._tc.get_or_add_tcPr()
                assert props.find(qn('w:tcMar')) is not None
                for border in props.find(qn('w:tcBorders')):
                    assert border.get(qn('w:color')) == '000000'
                if ri == 0:
                    shade = props.find(qn('w:shd'))
                    assert shade.get(qn('w:themeFill')) == 'background1'
                    assert shade.get(qn('w:themeFillShade')) == 'BF'
                for para in cell.paragraphs:
                    for run in para.runs:
                        assert run.font.size == Pt(12)
                        assert run.font.name == 'Times New Roman'
    assert doc.tables[2].rows[1].height_rule == WD_ROW_HEIGHT_RULE.AT_LEAST


def test_custom_terms_keep_entered_order():
    from documents.manual_miscellaneous import sort_commercial_terms, sort_agreement_terms
    terms = [{'title': 'Z custom', 'text': 'First'}, {'title': 'A custom', 'text': 'Second'}]
    assert sort_commercial_terms(terms) == terms
    assert sort_agreement_terms(terms) == terms


def test_opening_spacing_and_wrapped_list_indents():
    from docx.shared import Pt, Cm
    payload = data()
    payload['blocks'][1]['text'] = 'A long bullet point which can wrap onto another line\nTesting'
    doc = Document(BytesIO(generate(payload)))
    opening = []
    for p in doc.paragraphs:
        if p.text == 'Dear Sir,':
            break
        opening.append(p)
    assert all(p.text.strip() or p._p.xpath('.//w:drawing | .//w:pict') for p in opening)
    subject = next(p for p in opening if p.text.startswith('Subject:'))
    assert subject.paragraph_format.space_before == Pt(14)
    bullets = [p for p in doc.paragraphs if p.text.startswith('•\t')]
    assert all(abs(p.paragraph_format.left_indent - Cm(.6)) < 1000 for p in bullets)
    assert all(abs(p.paragraph_format.first_line_indent - Cm(-.6)) < 1000 for p in bullets)
    assert all(abs(p.paragraph_format.tab_stops[0].position - Cm(.6)) < 1000 for p in bullets)
    assert bullets[-1].paragraph_format.space_after == Pt(8)
    assert next(p for p in doc.paragraphs if p.text == 'For,').paragraph_format.space_before == Pt(16)


def test_points_and_clauses_move_as_complete_units():
    payload = data()
    payload['blocks'].append({'type': 'Paragraph', 'text': 'A complete paragraph point.'})
    payload['blocks'].append({'type': 'Numbered List', 'text': 'First complete numbered point\nSecond complete numbered point'})
    doc = Document(BytesIO(generate(payload)))
    for p in doc.paragraphs:
        if p.text.startswith(('•\t', '1.\t', '2.\t')) or p.text in {'A complete paragraph point.', payload['agreements'][0]['text']}:
            assert p.paragraph_format.keep_together is True
    heading = next(p for p in doc.paragraphs if p.text == 'Commissioning')
    assert heading.paragraph_format.keep_with_next is True


@pytest.mark.parametrize('with_image', [False, True])
def test_opening_page_reserved_before_custom_content(tmp_path, with_image):
    from PIL import Image
    payload = data()
    if with_image:
        path = tmp_path / 'intro.png'
        Image.new('RGB', (300, 100), 'white').save(path)
        payload.update(image_enabled=True, image={'path': str(path), 'caption': 'Introduction image'})
    doc = Document(BytesIO(generate(payload)))
    pages = [[]]
    for p in doc.paragraphs:
        if p._p.xpath('.//w:br[@w:type="page"]'):
            pages.append([])
        else:
            pages[-1].append(p.text)
    assert 'Dear Sir,' in pages[0]
    assert payload['introduction'] in pages[0]
    assert 'Scope of Work' not in pages[0]
    assert 'Scope of Work' in pages[1]
    assert 'Please find the below pricing for your requirement:' in pages[2]
    if with_image:
        assert 'Introduction image' in pages[0]


def test_no_extra_empty_middle_page_without_custom_blocks():
    payload = data()
    payload['blocks'] = []
    doc = Document(BytesIO(generate(payload)))
    assert len(doc._element.body.xpath('.//w:br[@w:type="page"]')) == 1


def test_cubic_metres_per_day_notation_in_document_and_preview():
    from ui.editors.miscellaneous import _render_html_preview
    payload = data()
    payload['introduction'] = 'Capacity: 25 m3/day.'
    payload['blocks'][2]['cells'][0][0] = 'Pump for 25 m3/day'
    original = deepcopy(payload)
    doc = Document(BytesIO(generate(payload)))
    assert 'Capacity: 25 m³/day.' in [p.text for p in doc.paragraphs]
    assert doc.tables[1].cell(1, 0).text == 'Pump for 25 m³/day'
    assert '25 m³/day' in _render_html_preview(payload, '', '', '')
    assert payload == original
