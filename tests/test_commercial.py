import copy
import io
import json
from decimal import Decimal
from datetime import date
import pytest
from docx import Document
from models.quotation import Quotation
from models.revision import QuotationRevision
from services.commercial import normalize_commercial, quoted_amount
from documents.context import DocumentContext
from documents.builder import generate_docx_bytes


def sample():
    return {'quotation_format':'commercial','plant_system_name':'110 KLD MBR STP','quoted_amount':'1250000.75',
        'date':'2026-04-08','quotation_number':'NWTS/26_27/005',
        'customer':{'company_name':'DEMONSTRATION CUSTOMER','address':'Demo Road','city':'Mumbai','pincode':'400001','site_location':'Demo project','contact_person':'Demo contact'},
        'signatory':{'name':'DEMONSTRATION SIGNATORY','email':'demo@example.test'},
        'terms':[{'id':'taxes','title':'Taxes','text':'18% GST Extra'},
        {'id':'payment','title':'Payment Terms','text':'100% advance.'},
        {'id':'delivery','title':'Delivery','text':'12–14 days from receipt of Purchase Order and advance.'},
        {'id':'custom_1','title':'Demo condition','text':'Demonstration only.'}]}


@pytest.mark.parametrize('value',['-1','bad','NaN','Infinity','-Infinity','','1,2,3','1e3'])
def test_amount_rejected(value):
    with pytest.raises(ValueError): quoted_amount(value)


def test_amount_decimal():
    assert quoted_amount('₹ 12,50,000.75')==Decimal('1250000.75')
    assert quoted_amount('0')==0


def test_validation_and_synchronization():
    s=sample();s['subject']='Wrong old subject'
    n=normalize_commercial(s,validate=True)
    assert n['subject']=='Quotation for 110 KLD MBR STP'
    assert n['pricing_items'][0]['item_name']=='110 KLD MBR STP'
    assert n['pricing_items'][0]['rate']=='1250000.75'
    assert n['pricing_items'][0]['tax_percent']=='0'
    s['terms'].append({'id':'extended','title':'Extended Warranty','text':''})
    with pytest.raises(ValueError,match='Extended Warranty'):normalize_commercial(s,validate=True)
    s=sample();s['terms'].append(s['terms'][1].copy())
    with pytest.raises(ValueError,match='only one'):normalize_commercial(s,validate=True)


def make_doc(city='mumbai', terms=None):
    snap=sample()
    if terms is not None:snap['terms']=terms
    q=Quotation(id=1,quotation_number='NWTS/26_27/005',quotation_format='commercial',city=city)
    rev=QuotationRevision(id=1,quotation_id=1,revision_number=0,snapshot_data=json.dumps(snap))
    ctx=DocumentContext.from_quotation_and_revision(q,rev,[])
    return Document(io.BytesIO(generate_docx_bytes(ctx))),ctx


@pytest.mark.parametrize('city',['mumbai','ahmedabad'])
def test_document_sequence_and_format(city):
    doc,ctx=make_doc(city)
    text=[p.text for p in doc.paragraphs]
    assert text.index('To,') < text.index('DEMONSTRATION CUSTOMER') < text.index('Site: Demo project') < text.index('Kind Attn: Demo contact') < text.index('Subject: Quotation for 110 KLD MBR STP') < text.index('Dear Sir,') < text.index('Commercial Terms') < text.index('For,')
    assert doc.tables[0].cell(0,0).text=='NWTS/26_27/005'
    assert doc.tables[0].cell(0,1).text=='Date: 08/04/2026'
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    assert doc.tables[0].cell(0,1).paragraphs[0].alignment==WD_ALIGN_PARAGRAPH.RIGHT
    assert doc.tables[0].cell(0,0).paragraphs[0].alignment==WD_ALIGN_PARAGRAPH.LEFT
    assert len(doc.tables)==3
    price,terms=doc.tables[1:]
    assert len(price.columns)==3 and len(price.rows)==2
    assert price.cell(1,1).text=='110 KLD MBR STP'
    assert price.cell(1,2).text=='₹ 12,50,000.75'
    assert len(terms.columns)==2
    assert terms.cell(2,1).text=='100% advance.'
    assert terms.cell(3,1).text.startswith('12–14 days')
    assert 'Extended Warranty' not in '\n'.join(c.text for t in doc.tables for row in t.rows for c in row.cells)
    assert not any(word in '\n'.join(text) for word in ['TECHNICAL','Dear Sir / Madam','Accepted & Confirmed','AGREEMENT','Input Client','Take it from subject'])
    assert ctx.financials['grand_total']==Decimal('1250000.75')
    assert ctx.financials['tax_amount']==0
    assert city in ctx.template_path.lower() and city in ctx.seal_path.lower()
    for table in doc.tables[1:]:
        assert table.rows[0]._tr.xpath('./w:trPr/w:tblHeader')
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for run in p.runs:
                        assert run.font.name=='Times New Roman' and run.font.size.pt==12


def test_long_terms_can_flow_across_pages():
    terms=[{'id':'custom_long','title':'Demo long term','text':'Long demonstration wording. '*300}]
    doc,_=make_doc(terms=terms)
    assert len(doc.tables[2].cell(1,1).text)>5000
    assert not doc.tables[2].rows[1]._tr.xpath('./w:trPr/w:cantSplit')
    last=doc.paragraphs[-5:]
    assert all(p.paragraph_format.keep_with_next for p in last[:-1])


def test_date_numbering_save_and_duplicate(tmp_path,monkeypatch):
    import importlib
    monkeypatch.setenv('DATABASE_URL',f'sqlite:///{tmp_path}/commercial.db')
    import config.settings as settings;importlib.reload(settings)
    import database.connection as db;importlib.reload(db);db.init_schema()
    from database.repositories import users
    actor=users.get_by_id(users.create(employee_id='C1',email='demo@example.test',full_name='Demo',role='admin'))
    import services.quotations as service
    snap=sample();snap.pop('quotation_number')
    q,rev=service.create_new_quotation(actor,quotation_format='commercial',city='mumbai',serial=5,initial_snapshot=snap)
    assert q.quotation_number=='NWTS/26_27/005'
    snap['date']='2026-03-31';snap['quotation_serial']=5
    assert service.save_quotation_draft(actor,q.id,rev.id,snapshot_data=snap,items=[],expected_version=q.version)
    reopened=service.get_quotation_bundle(q.id,actor=actor)
    assert reopened['quotation'].quotation_number=='NWTS/25_26/005'
    assert reopened['snapshot']['quoted_amount']=='1250000.75'
    assert reopened['items'][0].rate=='1250000.75'
    old=service.get_quotation_bundle(q.id,0,actor=actor)
    ctx=DocumentContext.from_quotation_and_revision(old['quotation'],old['revision'],old['items'])
    assert ctx.quotation_number=='NWTS/26_27/005'
    duplicate,dup=service.duplicate_quotation(actor,q.id,new_city='ahmedabad')
    assert duplicate.quotation_number.startswith('NWTS/25_26/')
    assert dup.get_snapshot()['asset_versions']['city_key']=='ahmedabad'
    duplicate_snap=dup.get_snapshot();duplicate_snap['quotation_serial']=5
    with pytest.raises(ValueError,match='already reserved'):
        service.save_quotation_draft(actor,duplicate.id,dup.id,snapshot_data=duplicate_snap,items=[],expected_version=duplicate.version)
    assert service.get_quotation_bundle(duplicate.id,actor=actor)['quotation'].version==duplicate.version


def test_streamlit_commercial_workflow(tmp_path):
    import subprocess,sys
    from pathlib import Path
    result=subprocess.run([sys.executable,str(Path(__file__).with_name('commercial_ui_smoke.py'))],cwd=tmp_path,capture_output=True,text=True,timeout=45)
    assert result.returncode==0,result.stdout+result.stderr


def test_export_reuses_saved_docx_and_pins_old_reference(tmp_path,monkeypatch):
    import importlib
    monkeypatch.setenv('DATABASE_URL',f'sqlite:///{tmp_path}/export.db')
    import config.settings as settings;importlib.reload(settings)
    import database.connection as db;importlib.reload(db);db.init_schema()
    from database.repositories import users
    from services.quotations import create_new_quotation,save_quotation_draft
    from documents.docx_export import export_quotation_docx
    from storage.local import default_storage
    monkeypatch.setattr(default_storage,'root',tmp_path/'private')
    actor=users.get_by_id(users.create(employee_id='EX1',email='export@example.test',full_name='Demo',role='admin'))
    s=sample();s.pop('quotation_number')
    q,rev=create_new_quotation(actor,quotation_format='commercial',city='mumbai',serial=5,initial_snapshot=s)
    first=export_quotation_docx(actor,q.id,0)
    second=export_quotation_docx(actor,q.id,0)
    assert first['document_id']==second['document_id']
    assert first['bytes']==second['bytes']
    s['date']='2026-03-31';s['quotation_serial']=5
    assert save_quotation_draft(actor,q.id,rev.id,snapshot_data=s,items=[],expected_version=q.version)
    historical=export_quotation_docx(actor,q.id,0)
    current=export_quotation_docx(actor,q.id,1)
    assert historical['context'].quotation_number=='NWTS/26_27/005'
    assert current['context'].quotation_number=='NWTS/25_26/005'
    assert current['revision_id']!=historical['revision_id']
    assert historical['bytes']==first['bytes']


def test_customer_address_does_not_duplicate_city_and_pincode():
    from services.commercial import customer_address
    assert customer_address({'address':'Demo Road, Mumbai - 400001','city':'Mumbai','pincode':'400001'})=='Demo Road, Mumbai - 400001'
