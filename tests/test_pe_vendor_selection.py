import copy, io
from docx import Document
from docx.oxml.ns import qn
from extraction.pe_docx_blocks import read_docx_blocks
from services.pe_vendor_blocks import classify_blocks
from services.pe_vendor_selection import add_blocks, remove_block
from documents.pe_selected_blocks import render_selected
from tests.test_pe_vendor_blocks import vendor_docx


def source():
    parsed=read_docx_blocks(vendor_docx())
    return {'blocks':classify_blocks(parsed['blocks']),'picked_blocks':[], 'assets':{}}


def test_selected_table_renders_when_template_has_no_table_grid_style():
    doc=Document()
    doc.styles['Table Grid'].delete()
    document=source()
    heading=next(b for b in document['blocks'] if b['text']=='3. PROCESS BASIS')
    add_blocks(document,heading['section_ids'])
    render_selected(doc,document)
    assert doc.tables
    for table in doc.tables:
        assert table._tbl.tblPr.xpath('./w:tblBorders/w:insideV')
    output=io.BytesIO()
    doc.save(output)
    assert Document(io.BytesIO(output.getvalue())).tables


def test_selected_scope_starts_fresh_page():
    doc=Document()
    doc.add_paragraph('Previous water characteristics and assumptions')
    render_selected(doc,{'picked_blocks':[
        {'id':'scope','kind':'heading','level':2,'text':'Scope Of Supply:'},
        {'id':'description','kind':'paragraph','text':'Equipment specifications follow.'},
    ]})
    heading=next(p for p in doc.paragraphs if p.text=='Scope Of Supply:')
    assert heading.paragraph_format.page_break_before
    assert heading.paragraph_format.keep_with_next


def test_picking_full_section_skips_locks_and_preserves_source():
    d=source();before=copy.deepcopy(d['blocks'])
    heading=next(b for b in d['blocks'] if b['text']=='3. PROCESS BASIS')
    assert add_blocks(d,heading['section_ids'])==5
    assert add_blocks(d,heading['section_ids'])==0
    assert d['use_selected_blocks'] and d['blocks']==before
    locked=next(b for b in d['blocks'] if b['detected_locked'])
    assert add_blocks(d,[locked['id']])==0
    remove_block(d,heading['id'])
    assert not any(b['id']==heading['id'] for b in d['picked_blocks'])


def test_selected_export_has_complete_text_and_merged_table():
    d=source();h=next(b for b in d['blocks'] if b['text']=='3. PROCESS BASIS')
    add_blocks(d,h['section_ids']);doc=Document();render_selected(doc,d)
    buf=io.BytesIO();doc.save(buf);result=Document(io.BytesIO(buf.getvalue()))
    assert len(result.tables)==1
    assert result.tables[0].cell(1,2).text=='At inlet\nNo dilution'
    assert result.tables[0].rows[0]._tr.tc_lst[0].tcPr.gridSpan.val==3
    assert any(p.text=='Note: Every word under this table must stay.' for p in result.paragraphs)
    assert any(p.text=='•\tOne complete bullet.' for p in result.paragraphs)
    p=next(p for p in result.paragraphs if p.text.startswith('All original'))
    assert p.runs[0].bold and p.runs[1].underline


def test_selected_middle_replaces_legacy_content_and_keeps_closing():
    import json
    from documents.builder import generate_docx_bytes
    from documents.context import DocumentContext
    from models.quotation import Quotation
    from models.revision import QuotationRevision
    from quotation_formats.plant_equipment import PlantEquipmentFormat
    from services.pe_cover import initialize_cover
    d=source();h=next(b for b in d['blocks'] if b['text']=='3. PROCESS BASIS');add_blocks(d,h['section_ids'])
    snapshot=PlantEquipmentFormat.default_snapshot();initialize_cover(snapshot)
    snapshot['pe_vendor_document']=d
    snapshot['technical']['process_description']='UNSELECTED LEGACY DESCRIPTION'
    q=Quotation(id=1,quotation_number='TEST',quotation_format='plant_equipment',city='mumbai',subject='Test Plant')
    rev=QuotationRevision(id=1,quotation_id=1,revision_number=0,snapshot_data=json.dumps(snapshot))
    ctx=DocumentContext.from_quotation_and_revision(q,rev,[])
    doc=Document(io.BytesIO(generate_docx_bytes(ctx)))
    text='\n'.join(p.text for p in doc.paragraphs)
    assert 'UNSELECTED LEGACY DESCRIPTION' not in text
    assert '3. PROCESS BASIS' in text and 'Price Schedule' in text
    assert 'Subject: Quotation for' in text


def test_row_column_projection_preserves_merged_cells_and_full_text():
    from services.pe_vendor_selection import table_subset,edit_cell
    d=source();table=next(b for b in d['blocks'] if b['kind']=='table' and b['column_count']==3)
    selected=table_subset(table,[0,2],[0,2])
    assert selected['column_count']==2 and len(selected['rows'])==2
    assert selected['rows'][0]['cells'][0]['colspan']==2
    assert selected['rows'][1]['cells'][1]['text']=='Full note stays'
    edit_cell(selected,1,1,'Changed quantity 100 ppm')
    doc=Document();render_selected(doc,{'picked_blocks':[selected]})
    assert doc.tables[0].cell(1,1).text=='Changed quantity 100 ppm'
    assert table['rows'][2]['cells'][2]['text']=='Full note stays'


def test_projection_when_vertical_merge_origin_row_removed():
    from extraction.pe_docx_blocks import read_docx_blocks
    from services.pe_vendor_selection import table_subset
    doc=Document();t=doc.add_table(rows=3,cols=2);t.cell(0,0).merge(t.cell(2,0)).text='Merged content'
    for i in range(3):t.cell(i,1).text=str(i)
    b=io.BytesIO();doc.save(b);table=next(x for x in read_docx_blocks(b.getvalue())['blocks'] if x['kind']=='table')
    selected=table_subset(table,[1,2],[0,1]);result=Document();render_selected(result,{'picked_blocks':[selected]})
    assert result.tables[0].cell(0,0).text=='Merged content'
    assert selected['rows'][0]['cells'][0]['rowspan']==2


def test_cleanup_does_not_correct_numeric_ranges_and_preserves_source():
    from services.pe_picked_cleanup import cleanup,suspicious_ranges
    d=source();h=next(b for b in d['blocks'] if b['text']=='3. PROCESS BASIS');add_blocks(d,h['section_ids'])
    d['picked_blocks'].append({'id':'custom','kind':'paragraph','text':'AWS Pabbles 90 to 10 ppm 3 m3 Send Media','runs':[{'text':'AWS Pabbles 90 to 10 ppm 3 m3 Send Media'}]})
    before=copy.deepcopy(d['blocks']);changes=cleanup(d,'AWS','NWTS')
    assert d['picked_blocks'][-1]['text']=='NWTS Pebbles 90 to 10 ppm 3 m³ Sand Media'
    assert changes and suspicious_ranges(d)[0]['range']=='90 to 10'
    assert d['blocks']==before


def test_fast_preview_escapes_user_text_and_keeps_selected_table():
    from documents.pe_live_html import document_html
    doc=Document();doc.add_paragraph('<script>untrusted</script>');t=doc.add_table(rows=1,cols=2);t.cell(0,0).text='90 to 100 ppm';t.cell(0,1).text='Full note'
    buffer=io.BytesIO();doc.save(buffer);html=document_html(buffer.getvalue())
    assert '&lt;script&gt;untrusted&lt;/script&gt;' in html and '<script>untrusted</script>' not in html
    assert '90 to 100 ppm' in html and 'Full note' in html and '<table ' in html


def test_requested_plant_typography_table_alignment_and_reference():
    from documents.pe_formatting import BLUE
    from services.pe_cover import reference
    from docx.shared import Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
    from documents.pe_cover import generate_cover_bytes
    from tests.test_pe_cover import sample
    data=sample();data['pe_quote_no']='5'
    assert reference(data)=='NWTS/26_27/005'
    cover=Document(io.BytesIO(generate_cover_bytes(data)))
    assert cover.paragraphs[0].text.startswith('NWTS/26_27/005\tDate:')
    subject=next(p for p in cover.paragraphs if p.text.startswith('Subject:'))
    assert subject.alignment==Align.CENTER
    assert all(r.font.size==Pt(14) and r.bold and r.underline and r.font.color.rgb==BLUE for r in subject.runs)
    d=source();heading=next(b for b in d['blocks'] if b['text']=='3. PROCESS BASIS')
    add_blocks(d,heading['section_ids'])
    next(block for block in d['picked_blocks'] if block['kind']=='table')['has_header']=True
    d['picked_blocks'].insert(0,{'id':'main','kind':'heading','level':2,'text':'Main section','runs':[{'text':'Main section','font':'Arial','size_pt':22}]})
    d['picked_blocks'].insert(1,{'id':'sub','kind':'heading','level':3,'text':'Subheading'})
    doc=Document();render_selected(doc,d)
    assert doc.paragraphs[0].runs[0].font.size==Pt(16)
    assert doc.paragraphs[1].runs[0].font.size==Pt(14)
    for p in doc.paragraphs:
        if not p.text.strip():continue
        assert p.alignment==Align.LEFT and p.paragraph_format.line_spacing==1
        assert all(r.font.name=='Times New Roman' for r in p.runs if r.text.strip())
    table=doc.tables[0]
    assert table.autofit
    assert table._tbl.tblPr.xpath('./w:tblBorders/w:insideV')
    assert all(p.alignment==Align.CENTER for c in table.rows[0].cells for p in c.paragraphs)
    assert all(r.bold and r.font.size==Pt(12) for c in table.rows[0].cells for p in c.paragraphs for r in p.runs)
    from documents.plant_equipment import render_reference_and_client_block
    from types import SimpleNamespace
    commercial=Document();render_reference_and_client_block(commercial,SimpleNamespace(plant_data=data,quotation_number='STALE',quotation_date='16/09/2026',customer=data['customer']))
    assert commercial.paragraphs[0].text.startswith('NWTS/26_27/005')


def test_column_alignment_padding_notes_and_unsplit_points():
    from documents.pe_formatting import format_table,format_paragraph
    from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
    from docx.shared import RGBColor
    doc=Document();table=doc.add_table(rows=4,cols=2)
    for row,values in zip(table.rows,[['Description','Quantity'],['Pump','1'],['Weather shed','Compulsory if outdoor'],['Valve','2']]):
        for cell,value in zip(row.cells,values):cell.text=value
    format_table(table,header_rows={0})
    for row in table.rows:
        assert row.cells[1].paragraphs[0].alignment==Align.CENTER
        assert row._tr.xpath('./w:trPr/w:cantSplit')
        margin=row.cells[0]._tc.xpath('./w:tcPr/w:tcMar/w:left')[0]
        assert int(margin.get(qn('w:w')))>=100
    assert table.cell(1,0).paragraphs[0].alignment==Align.LEFT
    p=doc.add_paragraph('* Note: All equipment must be protected from weather.')
    format_paragraph(p,'subheading')
    assert p.text=='* Note: All equipment must be protected from weather.'
    label=next(r for r in p.runs if r.text=='Note')
    assert label.bold and label.underline and label.font.color.rgb==RGBColor(0,0,0)
    assert all(not r.bold and not r.underline for r in p.runs if r.text!='Note')
    assert p.paragraph_format.keep_together


def test_custom_content_formatting_lists_and_reorder_export():
    from services.pe_block_editor import new_block,reorder
    from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
    paragraph=new_block('paragraph');paragraph.update(text='User added paragraph',runs=[{'text':'User added paragraph'}],editor_format={'bold':True,'italic':True,'underline':True,'alignment':'Centre'})
    bullets=new_block('list');bullets.update(text='First point\nSecond point')
    numbered=new_block('list');numbered.update(text='Step one\nStep two',editor_format={'list':'Numbered'})
    table=new_block('table',2,2)
    d={'picked_blocks':[paragraph,bullets,numbered,table]}
    reorder(d,[table['id'],paragraph['id'],numbered['id'],bullets['id']])
    assert d['picked_blocks'][0]['kind']=='table'
    doc=Document();render_selected(doc,d)
    p=next(p for p in doc.paragraphs if p.text=='User added paragraph')
    assert p.alignment==Align.CENTER
    assert p.runs[0].bold and p.runs[0].italic and p.runs[0].underline
    texts=[p.text for p in doc.paragraphs]
    assert '1.\tStep one' in texts and '2.\tStep two' in texts
    assert '•\tFirst point' in texts and '•\tSecond point' in texts
    assert len(doc.tables[0].rows)==2
    import pytest
    with pytest.raises(ValueError):reorder(d,[table['id']]*4)


def test_converting_existing_bullets_to_numbers_does_not_duplicate_markers():
    doc=Document()
    render_selected(doc,{'picked_blocks':[{'id':'list','kind':'list','text':'• First\n\n2. Second\n- Third','editor_format':{'list':'Numbered'}}]})
    assert [p.text for p in doc.paragraphs]==['1.\tFirst','2.\tSecond','3.\tThird']


def _cell(ci,text,bold=None,colspan=1):
    runs=[{'text':t,'bold':b} for t,b in (bold or [(text,False)])]
    return {'column':ci,'colspan':colspan,'rowspan':1,'text':text,'paragraphs':[{'text':text,'runs':runs}],'vmerge':None,'tables':[]}


def test_caption_table_styles_caption_and_column_titles_even_after_saved_no_header():
    from services.pe_table_headers import header_rows
    block={'kind':'table','column_count':3,'has_header':False,'rows':[
        {'cells':[_cell(0,'Characteristics of raw and treated water',colspan=3)]},
        {'cells':[_cell(0,''),_cell(1,'Raw Water\n(At inlet)'),_cell(2,'Treated Water\n(At outlet)')]},
        {'cells':[_cell(0,'pH'),_cell(1,'6.5 - 7.5'),_cell(2,'-----')]}]}
    assert header_rows(block)=={0,1}
    doc=Document();render_selected(doc,{'picked_blocks':[block]})
    table=doc.tables[0]
    assert len(table.rows)==3
    assert all(table.rows[i]._tr.xpath('./w:trPr/w:tblHeader') for i in (0,1))
    assert table.cell(2,2).text=='–'


def test_plain_grid_without_corner_gap_is_not_a_header():
    from services.pe_table_headers import header_rows
    block={'kind':'table','column_count':2,'rows':[
        {'cells':[_cell(0,'Nature of waste water'),_cell(1,'Sewage')]},
        {'cells':[_cell(0,'Flow'),_cell(1,'50 m3/day')]}]}
    assert header_rows(block)==set()


def test_item_titles_bold_consistently_and_quantities_plain():
    rows=[
        {'cells':[_cell(0,'Feed pump\nMake: Kirloskar',bold=[('Feed pump',True),('\nMake: Kirloskar',False)]),_cell(1,'1W + 1S',bold=[('1W + 1S',True)])]},
        {'cells':[_cell(0,'Air Diffusers\nMake- Vasu',bold=[('Air Diffusers\nMake- Vasu',True)]),_cell(1,'1 lot',bold=[('1 lot',True)])]},
        {'cells':[_cell(0,'Timer\nMake- Select',bold=[('Timer\nMake- Select',False)]),_cell(1,'1')]},
        {'cells':[_cell(0,'Bar Screen with frame',bold=[('Bar Screen with frame',True)]),_cell(1,'1')]}]
    doc=Document();render_selected(doc,{'picked_blocks':[{'kind':'table','column_count':2,'has_header':False,'rows':rows}]})
    table=doc.tables[0]
    def emphasis(ri):
        return [(r.text,bool(r.bold)) for p in table.cell(ri,0).paragraphs for r in p.runs if r.text.strip()]
    assert emphasis(0)==[('Feed pump',True),('\nMake: Kirloskar',False)]
    assert emphasis(1)==[('Air Diffusers',True),('\nMake- Vasu',False)]
    assert emphasis(2)==[('Timer',True),('\nMake- Select',False)]
    assert emphasis(3)==[('Bar Screen with frame',True)]
    assert not any(r.bold for ri in range(4) for p in table.cell(ri,1).paragraphs for r in p.runs if r.text.strip())


def test_short_lines_after_colon_lead_in_become_bullets():
    blocks=[{'id':'a','kind':'paragraph','text':'It is preferred for various reasons like:'},
            {'id':'b','kind':'paragraph','text':'Less area requirement.'},
            {'id':'c','kind':'paragraph','text':'No costly replacements'},
            {'id':'d','kind':'heading','level':2,'text':'Design Parameters'},
            {'id':'e','kind':'paragraph','text':'A single line after no lead-in.'}]
    doc=Document();render_selected(doc,{'picked_blocks':blocks})
    texts=[p.text for p in doc.paragraphs]
    assert '•\tLess area requirement.' in texts and '•\tNo costly replacements' in texts
    assert 'A single line after no lead-in.' in texts
