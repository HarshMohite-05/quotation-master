import copy
import io
import json
from pathlib import Path
from zipfile import ZipFile
from unittest.mock import patch
import pytest
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from documents.pe_cover import generate_cover_bytes, TEMPLATE
from services.pe_cover import financial_year, initialize_cover, update_standard, standard_passage, cover_errors
from tests.test_revisions import setup_db


def sample():
    return dict(pe_cover_version=1,date='2026-09-16',pe_quote_no='173',subject='MBBR STP (130 m3/day)',
                pe_greeting='Dear Madam,',pe_passage_mode='Standard passage',pe_passage_edited=False,
                customer=dict(company_name='Kothari Group',address='Mumbai\nMaharashtra',site_location='Mulund Project',contact_person='Mr. Rahul Patil Sir'),
                introduction=standard_passage('MBBR STP (130 m3/day)','Mulund Project'),add_image=False)


@pytest.mark.parametrize('value,expected',[('2026-09-16','26_27'),('2027-02-15','26_27'),('2027-04-05','27_28')])
def test_financial_year(value,expected):assert financial_year(value)==expected


def test_cover_template_fidelity_and_slots():
    output=generate_cover_bytes(sample());d=Document(io.BytesIO(output));text='\n'.join(p.text for p in d.paragraphs)
    assert 'NWTS/26_27/173\tDate: 16/09/2026' in text
    assert 'Kothari Group,' in text and 'Mumbai\nMaharashtra' in text
    assert 'Subject: Quotation for MBBR STP (130 m³/day)' in text
    assert 'Dear Madam,' in text
    for forbidden in ['Input ', '{{','[','After this','From the vendor quotation']:
        assert forbidden not in text
    p=d.paragraphs[0]
    assert p.runs[0].font.size.pt==12
    assert list(p.paragraph_format.tab_stops)[0].alignment==WD_TAB_ALIGNMENT.RIGHT
    passage=next(p for p in d.paragraphs if p.text.startswith('We sincerely'))
    assert passage.alignment==WD_ALIGN_PARAGRAPH.LEFT
    assert 'MBBR STP (130 m³/day)' in passage.text
    assert [r.text for r in passage.runs if r.bold] == ['MBBR STP (130 m³/day)']
    assert d.paragraphs[0].paragraph_format.space_after.pt == 14
    assert all(p.paragraph_format.left_indent.pt == 0 for p in d.paragraphs)
    with ZipFile(TEMPLATE) as src, ZipFile(io.BytesIO(output)) as dst:
        for name in src.namelist():
            if name.startswith(('word/header','word/footer','word/media','word/styles','word/numbering')):
                assert src.read(name)==dst.read(name),name


def test_custom_passage_and_no_site():
    data=sample();data['customer']['site_location']='';data['introduction']='Our first paragraph.\n\nOur second paragraph.'
    d=Document(io.BytesIO(generate_cover_bytes(data)));text=[p.text for p in d.paragraphs]
    assert 'Our first paragraph.' in text and 'Our second paragraph.' in text
    assert not any(p.startswith('Site:') for p in text)
    assert ' at ' not in standard_passage('RO Plant','')


@pytest.mark.parametrize('city', ['mumbai', 'ahmedabad'])
def test_cover_uses_selected_office_letterhead(city):
    from documents.template_resolver import resolve_city_template
    assets = resolve_city_template(city)
    assert Path(assets['template_path']).parent.name == 'templates'
    assert Path(assets['template_path']).parent.parent.name == 'assets'
    assert Path(assets['seal_path']).name == city + '.png'
    data = sample()
    data['asset_versions'] = assets
    output = generate_cover_bytes(data)
    with ZipFile(assets['template_path']) as source, ZipFile(io.BytesIO(output)) as generated:
        furniture = [name for name in source.namelist()
                     if name.startswith(('word/header', 'word/footer', 'word/_rels/header', 'word/_rels/footer'))]
        assert furniture
        for name in furniture:
            assert source.read(name) == generated.read(name)
    assert 'Kothari Group,' in '\n'.join(p.text for p in Document(io.BytesIO(output)).paragraphs)

    # Exercise the full quotation path too, including the closing office seal.
    from documents.builder import generate_docx_bytes
    from documents.context import DocumentContext
    from models.quotation import Quotation
    from models.revision import QuotationRevision
    quotation = Quotation(id=1, quotation_number='NWTS/26_27/173',
                          quotation_format='plant_equipment', city=city)
    revision = QuotationRevision(id=1, quotation_id=1, revision_number=0,
                                 snapshot_data=json.dumps(data))
    context = DocumentContext.from_quotation_and_revision(quotation, revision, [])
    full_output = generate_docx_bytes(context)
    with ZipFile(io.BytesIO(full_output)) as generated:
        assert Path(assets['seal_path']).read_bytes() in [generated.read(name)
            for name in generated.namelist() if name.startswith('word/media/')]
        for name in furniture:
            with ZipFile(assets['template_path']) as source:
                assert source.read(name) == generated.read(name)


def test_photo_required_and_size(tmp_path):
    from PIL import Image
    data=sample();data['add_image']=True
    assert 'photo' in cover_errors(data)
    with pytest.raises(ValueError,match='Choose a photo'):generate_cover_bytes(data)
    path=tmp_path/'photo.png';Image.new('RGB',(100,1000),'blue').save(path)
    data['plant_image']={'path':str(path)}
    d=Document(io.BytesIO(generate_cover_bytes(data)))
    image=d.inline_shapes[-1]
    assert image.width.inches<=4.5 and image.height.inches<=3.2
    assert image.height/image.width==pytest.approx(10)
    data['add_image']=False
    assert len(Document(io.BytesIO(generate_cover_bytes(data))).inline_shapes)==0


def test_landscape_cover_image_uses_page_width(tmp_path):
    from PIL import Image
    path = tmp_path / 'plant.png'
    Image.new('RGB', (1800, 900), 'blue').save(path)
    data = sample()
    data.update(add_image=True, plant_image={'path': str(path)}, city='mumbai')
    doc = Document(io.BytesIO(generate_cover_bytes(data)))
    section = doc.sections[0]
    image = doc.inline_shapes[-1]
    usable_width = section.page_width - section.left_margin - section.right_margin
    assert image.width == pytest.approx(usable_width, abs=2)
    assert image.width / image.height == pytest.approx(2)
    last_passage = next(p for p in doc.paragraphs if p.text.startswith('At Nirmaan'))
    assert last_passage.paragraph_format.space_after.pt == 0
    passage_index = next(
        i for i, p in enumerate(doc.paragraphs) if p.text.startswith('At Nirmaan')
    )
    gaps = doc.paragraphs[passage_index + 1:passage_index + 4]
    assert len(gaps) == 3
    assert all(p.text == '' and not p._p.xpath('.//w:drawing') for p in gaps)
    assert doc.paragraphs[passage_index + 4]._p.xpath('.//w:drawing')


def test_draft_save_manual_number_and_plant_storage(setup_db):
    from services.pe_quotations import save_quotation_draft
    from database.connection import transaction
    from database.pe_tables import pe_quotations
    from sqlalchemy import select
    sq,user=setup_db;q,rev=sq.create_new_quotation(user,quotation_format='plant_equipment',city='mumbai',initial_snapshot={})
    assert save_quotation_draft(user,q.id,rev.id,snapshot_data=sample(),items=[],expected_version=q.version)
    from database.repositories.quotations import get_by_id
    assert get_by_id(q.id).quotation_number=='NWTS/26_27/173'
    with transaction() as conn:
        saved=json.loads(conn.scalar(select(pe_quotations.c.inputs_json).where(pe_quotations.c.quotation_id==q.id)))
    assert saved['pe_greeting']=='Dear Madam,' and saved['introduction']==sample()['introduction']
    assert not save_quotation_draft(user,q.id,rev.id,snapshot_data=sample(),items=[],expected_version=q.version)
    other,other_rev=sq.create_new_quotation(user,quotation_format='plant_equipment',city='mumbai',initial_snapshot={})
    with pytest.raises(ValueError,match='already assigned'):
        save_quotation_draft(user,other.id,other_rev.id,snapshot_data=sample(),items=[],expected_version=other.version)
    assert get_by_id(other.id).version==other.version


def test_proofreading_validates_and_diff_escapes():
    from ai.pe_proofreading import proofread,word_diff
    from ai.client import default_ai_client
    with patch.object(default_ai_client,'api_key','test'),patch.object(default_ai_client,'chat_completion',return_value=(True,json.dumps({'corrected':'Following our recent discussion.','count':2}),None)):
        result=proofread('following our recent discusion.')
        assert result['success'] and result['original']=='following our recent discusion.'
    assert '&lt;script&gt;' in word_diff('<script>','Safe')
    assert '<del' in word_diff('discusion','discussion') and '<ins' in word_diff('discusion','discussion')
    with patch.object(default_ai_client,'api_key','test'),patch.object(default_ai_client,'chat_completion',return_value=(True,json.dumps({'corrected':'Flow 200 m³/day','count':1}),None)):
        assert not proofread('Flow 130 m3/day')['success']


def test_cover_ui_standard_reset_and_accept():
    from streamlit.testing.v1 import AppTest
    from ai.pe_proofreading import proofread
    app=AppTest.from_string('''
import streamlit as st
from ui.components.pe_cover import render_cover
if "pe_draft" not in st.session_state:
    st.session_state["pe_draft"]={"subject":"RO Plant","customer":{"company_name":"Example","site_location":"Site"},"date":"2026-09-16"}
s=st.session_state["pe_draft"]
if st.session_state.pop("pe_cover_reset_pending",False):
    st.session_state.pop("pe_passage",None)
    st.session_state["pe_passage_mode"]="Standard passage"
if accepted:=st.session_state.pop("pe_cover_accept_pending",None):st.session_state["pe_passage"]=accepted
render_cover(s)
''').run()
    assert not app.exception
    app.text_input(key='pe_manual_subject_input').set_value('Changed RO Plant').run()
    assert 'Changed RO Plant' in app.text_area(key='pe_passage').value
    app.text_area(key='pe_passage').set_value('following our recent discusion.').run()
    app.text_input(key='pe_site').set_value('Other Site').run()
    assert app.text_area(key='pe_passage').value=='following our recent discusion.'
    result={'success':True,'original':'following our recent discusion.','corrected':'Following our recent discussion.','count':2}
    with patch('ui.components.pe_cover.proofread',return_value=result):app.button(key='pe_check_grammar').click().run()
    assert app.text_area(key='pe_passage').value==result['original']
    app.button(key='pe_accept_grammar').click().run()
    assert not app.exception
    assert app.text_area(key='pe_passage').value==result['corrected']
    app.button(key='pe_reset_passage').click().run()
    assert not app.exception
    assert app.text_area(key='pe_passage').value == standard_passage('Changed RO Plant', 'Other Site')
    app.radio(key='pe_passage_mode').set_value('Write my own').run()
    assert not app.exception
    assert app.text_area(key='pe_passage').value==''
