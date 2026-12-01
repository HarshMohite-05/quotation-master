import copy
import io
import pytest
from docx import Document
from services.pe_content_organizer import tidy_blocks, convert_block
from services.pe_vendor_selection import section_groups, select_range
from tests.test_pe_vendor_selection import source
from documents.pe_selected_blocks import render_selected
from tests.test_revisions import setup_db


def test_headerless_table_keeps_rows_unshaded_and_autofits():
    from services.pe_block_editor import new_block
    from services.pe_vendor_selection import edit_cell
    from docx.oxml.ns import qn
    block=new_block('table',2,2)
    block['has_header']=False
    edit_cell(block,0,0,'1')
    edit_cell(block,0,1,'A long technical equipment specification with multiple details')
    doc=Document();render_selected(doc,{'picked_blocks':[block]})
    table=doc.tables[0]
    assert len(table.rows)==2
    assert table.autofit
    assert table.columns[1].width>table.columns[0].width
    assert not table._tbl.xpath('.//w:tblHeader')
    assert not table._tbl.xpath('.//w:shd')
    block['has_header']=True
    doc=Document();render_selected(doc,{'picked_blocks':[block]})
    assert doc.tables[0]._tbl.xpath('.//w:tblHeader')
    assert doc.tables[0].cell(0,0)._tc.xpath('./w:tcPr/w:shd')


def test_imported_headers_are_recognized_without_repeat_flag():
    from services.pe_table_headers import header_rows
    from services.pe_block_editor import new_block
    from services.pe_vendor_selection import edit_cell
    block=new_block('table',2,2);block.pop('has_header')
    for ri, values in enumerate([('Description','Quantity'),('Feed Pump','2')]):
        for ci,value in enumerate(values):edit_cell(block,ri,ci,value)
    assert header_rows(block)=={0}
    doc=Document();render_selected(doc,{'picked_blocks':[block]})
    assert len(doc.tables[0].rows)==2
    assert doc.tables[0].cell(0,0)._tc.xpath('./w:tcPr/w:shd')
    block['has_header']=False
    assert header_rows(block)==set()


def test_specification_conversion_adds_no_header_unless_requested():
    block={'id':'x','kind':'paragraph','text':'Flow: 10 m³/hr\nHead: 25 m'}
    result=convert_block(block,'Specification table')
    assert len(result['rows'])==2
    assert result['rows'][0]['cells'][0]['text']=='Flow'
    assert result['has_header'] is False
    assert len(convert_block(block,'Specification table',include_header=True)['rows'])==3


def test_small_table_and_points_keep_together_with_spacing():
    from services.pe_block_editor import new_block
    block=new_block('table',3,2)
    doc=Document();render_selected(doc,{'picked_blocks':[block,{'id':'l','kind':'list','text':'First\nSecond\nThird','editor_format':{'list':'Bullets'}}]})
    table=doc.tables[0]
    assert all(p.paragraph_format.keep_with_next for row in table.rows[:-1] for cell in row.cells for p in cell.paragraphs)
    assert not any(p.paragraph_format.keep_with_next for cell in table.rows[-1].cells for p in cell.paragraphs)
    assert doc.paragraphs[0].paragraph_format.line_spacing.pt==8
    assert [p.paragraph_format.keep_with_next for p in doc.paragraphs[1:]]==[True,True,False]
    assert all(p.paragraph_format.keep_together for p in doc.paragraphs[1:])


def test_large_table_can_continue_on_next_page():
    from services.pe_block_editor import new_block
    doc=Document();render_selected(doc,{'picked_blocks':[new_block('table',35,2)]})
    # Only the repeated header stays attached; body rows may cross pages.
    assert all(p.paragraph_format.keep_with_next for cell in doc.tables[0].rows[0].cells for p in cell.paragraphs)
    assert not any(p.paragraph_format.keep_with_next for row in doc.tables[0].rows[1:] for cell in row.cells for p in cell.paragraphs)


def test_scope_section_starts_cleanly_but_oversized_table_can_continue():
    from services.pe_block_editor import new_block
    doc=Document();doc.add_paragraph('Earlier content')
    render_selected(doc,{'picked_blocks':[{'id':'h','kind':'heading','text':'Scope of study'},new_block('table',35,2)]})
    heading=next(p for p in doc.paragraphs if p.text=='Scope of study')
    assert heading.paragraph_format.page_break_before
    assert heading.paragraph_format.keep_with_next


@pytest.mark.parametrize('title',['Design basis','Technical details','Custom section'])
def test_sections_flow_without_forcing_all_content_together(title):
    from services.pe_block_editor import new_block
    doc=Document()
    render_selected(doc,{'picked_blocks':[
        {'id':'h','kind':'heading','text':title},
        {'id':'p','kind':'paragraph','text':'Description paragraph'},
        {'id':'l','kind':'list','text':'First point\nSecond point'},
        new_block('table',3,2),
        {'id':'n','kind':'paragraph','text':'Note: Supporting information.'},
        {'id':'next','kind':'heading','text':'Next section'},
        {'id':'end','kind':'paragraph','text':'Next section text'}]})
    note=next(p for p in doc.paragraphs if p.text.startswith('Note:'))
    assert not note.paragraph_format.keep_with_next
    assert next(p for p in doc.paragraphs if p.text==title).paragraph_format.keep_with_next
    assert not next(p for p in doc.paragraphs if p.text=='Description paragraph').paragraph_format.keep_with_next
    assert not any(p.paragraph_format.keep_with_next for cell in doc.tables[0].rows[-1].cells for p in cell.paragraphs)


def test_compact_ten_row_table_and_separate_points_stay_together():
    from services.pe_block_editor import new_block
    doc=Document()
    render_selected(doc,{'picked_blocks':[new_block('table',10,2),
        {'id':'h','kind':'heading','text':'Operating requirements'},
        {'id':'a','kind':'list','text':'First point'},
        {'id':'b','kind':'list','text':'Second point'},
        {'id':'c','kind':'list','text':'Third point'}]})
    assert all(p.paragraph_format.keep_with_next for row in doc.tables[0].rows[:-1] for cell in row.cells for p in cell.paragraphs)
    paragraphs=[p for p in doc.paragraphs if p.text]
    assert [p.paragraph_format.keep_with_next for p in paragraphs]==[True,True,True,False]


def test_numbered_blocks_continue_and_wrapped_points_are_indented():
    doc=Document()
    render_selected(doc,{'picked_blocks':[
        {'id':'h','kind':'heading','text':'Requirements'},
        {'id':'a','kind':'list','text':'First\nSecond','editor_format':{'list':'Numbered'}},
        {'id':'b','kind':'list','text':'Third','editor_format':{'list':'Numbered'}}]})
    assert [p.text for p in doc.paragraphs]==['Requirements','1.\tFirst','2.\tSecond','3.\tThird']
    assert doc.paragraphs[0].paragraph_format.space_before.pt==10
    assert doc.paragraphs[0].paragraph_format.space_after.pt==6
    for p in doc.paragraphs[1:]:
        assert p.paragraph_format.left_indent>0
        assert p.paragraph_format.first_line_indent<0
        assert p.paragraph_format.widow_control


def test_mixed_sections_and_reverse_range_preserve_source_and_skip_locks():
    document=source()
    original=copy.deepcopy(document['blocks'])
    group=next(group for group in section_groups(document) if group['title']=='3. PROCESS BASIS')
    assert {'heading','paragraph','table','list'} <= {block['kind'] for block in document['blocks'] if block['id'] in group['block_ids']}
    select_range(document,group['block_ids'][-1],group['block_ids'][0])
    assert document['blocks']==original
    assert len(document['picked_blocks'])==5


def test_cleanup_and_conversions_preserve_values_and_render():
    block={'id':'spec','kind':'paragraph','text':'Flow:  10 m³/hr\nHead: 25 m\nMOC: SS304','runs':[]}
    document={'picked_blocks':[copy.deepcopy(block)]}
    tidy_blocks(document)
    table=convert_block(document['picked_blocks'][0],'Specification table',include_header=True)
    assert table['rows'][1]['cells'][1]['text']=='10 m³/hr'
    assert table['rows'][2]['cells'][1]['text']=='25 m'
    doc=Document();render_selected(doc,{'picked_blocks':[table]})
    buffer=io.BytesIO();doc.save(buffer)
    assert Document(io.BytesIO(buffer.getvalue())).tables[0].cell(3,1).text=='SS304'
    text=convert_block(table,'Table to text')['text']
    assert 'Flow | 10 m³/hr' in text
    assert block['text'].startswith('Flow:  10')


def test_ambiguous_specifications_require_manual_edit():
    with pytest.raises(ValueError,match='one Parameter'):
        convert_block({'id':'x','kind':'paragraph','text':'flow 10 head 25'},'Specification table')


def test_joining_paragraph_lines_keeps_bullets_separate():
    document={'picked_blocks':[{'id':'p','kind':'paragraph','text':'First  line\nsecond line'},
                               {'id':'l','kind':'list','text':'• First\n• Second'}]}
    tidy_blocks(document,True)
    assert document['picked_blocks'][0]['text']=='First line second line'
    assert document['picked_blocks'][1]['text']=='• First\n• Second'


def test_bulk_picker_selects_and_clears_mixed_sections():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_string('''
import streamlit as st
from tests.test_pe_vendor_selection import source
from ui.components.pe_pick_workspace import _bulk_pick
if 'document' not in st.session_state: st.session_state['document']=source()
_bulk_pick(st.session_state['document'])
''').run()
    assert not app.exception
    app.button(key='pe_bulk_suggest').click().run()
    assert not app.exception
    assert len(app.session_state['document']['picked_blocks'])==5
    document=app.session_state['document']
    item=next(block for block in document['picked_blocks'] if block['kind']=='paragraph')
    item_checkbox=next(widget for widget in app.checkbox if widget.key.startswith('pe_bulk_item_'+item['id']+'_'))
    item_checkbox.uncheck().run()
    assert not app.exception
    assert len(app.session_state['document']['picked_blocks'])==4
    assert not any(block['id']==item['id'] for block in app.session_state['document']['picked_blocks'])
    app.button(key='pe_bulk_edit_'+item['id']).click().run()
    assert not app.exception
    assert app.session_state['pe_pick_inline_edit']==item['id']
    assert 'pe_pick_workspace_mode' not in app.session_state
    app.text_area(key='pe_inline_text_'+item['id']).set_value('Edited inline 25 m')
    next(button for button in app.button if button.label=='Save changes').click().run()
    assert not app.exception
    assert next(block for block in app.session_state['document']['picked_blocks'] if block['id']==item['id'])['text']=='Edited inline 25 m'
    assert len(app.session_state['document']['picked_blocks'])==5
    app.button(key='pe_bulk_clear').click().run()
    assert not app.exception
    assert not app.session_state['document']['picked_blocks']


def test_editor_conversion_uses_current_text_and_supports_undo():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_string('''
import streamlit as st
from ui.components.pe_pick_workspace import _edit, _history
if 'document' not in st.session_state:
    st.session_state['document']={'blocks':[], 'picked_blocks':[{'id':'spec','kind':'paragraph','text':'Flow: 10 m³/hr','runs':[]}]}
if st.button('Undo conversion',key='test_undo'): _history(st.session_state['document'],'undo')
_edit(st.session_state['document'])
''').run()
    assert not app.exception
    app.text_area(key='pe_pick_edit_0_spec_text').set_value('Flow: 20 m³/hr\nHead: 25 m')
    app.button(key='pe_pick_edit_0_spec_convert').click().run()
    assert not app.exception
    block=app.session_state['document']['picked_blocks'][0]
    assert block['kind']=='table'
    assert block['rows'][0]['cells'][1]['text']=='20 m³/hr'
    app.button(key='test_undo').click().run()
    assert not app.exception
    assert app.session_state['document']['picked_blocks'][0]['kind']=='paragraph'


def test_reselect_preserves_edits_and_source_position():
    from services.pe_vendor_selection import add_blocks,remove_block
    document=source()
    group=next(group for group in section_groups(document) if group['title']=='3. PROCESS BASIS')
    add_blocks(document,group['block_ids'])
    original_order=[block['id'] for block in document['picked_blocks']]
    item=document['picked_blocks'][1]
    item['text']='Edited specification 25 m'
    item['runs']=[{'text':item['text']}]
    remove_block(document,item['id'])
    add_blocks(document,[item['id']])
    assert [block['id'] for block in document['picked_blocks']]==original_order
    assert document['picked_blocks'][1]['text']=='Edited specification 25 m'


def test_editor_commits_multiple_cells_before_header_change():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_string('''
import streamlit as st
from services.pe_block_editor import new_block
from ui.components.pe_pick_workspace import _edit
if 'document' not in st.session_state:
    block=new_block('table',2,2);block['id']='table'
    st.session_state['document']={'blocks':[], 'picked_blocks':[block]}
_edit(st.session_state['document'])
''').run()
    assert not app.exception
    app.text_area(key='pe_pick_edit_0_table_1_0').set_value('Flow')
    app.text_area(key='pe_pick_edit_0_table_1_1').set_value('25 m³/hr')
    app.checkbox(key='pe_pick_edit_0_table_header').uncheck().run()
    assert not app.exception
    block=app.session_state['document']['picked_blocks'][0]
    assert [cell['text'] for cell in block['rows'][1]['cells']]==['Flow','25 m³/hr']
    assert block['has_header'] is False


def test_inline_table_add_remove_preserves_entered_values():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_string('''
import streamlit as st
from services.pe_block_editor import new_block
from ui.components.pe_pick_workspace import _inline_edit
if 'document' not in st.session_state:
    block=new_block('table',2,2);block['id']='t'
    st.session_state['document']={'blocks':[], 'picked_blocks':[block]}
_inline_edit(st.session_state['document'],'t')
''').run()
    app.text_area(key='pe_inline_0_t_0_0').set_value('Equipment')
    next(b for b in app.button if b.label=='Add row').click().run()
    assert not app.exception
    block=app.session_state['document']['picked_blocks'][0]
    assert len(block['rows'])==3 and block['rows'][0]['cells'][0]['text']=='Equipment'
    next(b for b in app.button if b.label=='Add column').click().run()
    assert not app.exception
    assert app.session_state['document']['picked_blocks'][0]['column_count']==3
    next(b for b in app.button if b.label=='Remove row').click().run()
    assert not app.exception
    next(b for b in app.button if b.label=='Remove column').click().run()
    assert not app.exception
    block=app.session_state['document']['picked_blocks'][0]
    assert len(block['rows'])==2 and block['column_count']==2


def test_inline_paragraph_to_bullets_exports_each_point():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_string('''
import streamlit as st
from ui.components.pe_pick_workspace import _inline_edit
if 'document' not in st.session_state:
    st.session_state['document']={'picked_blocks':[{'id':'p','kind':'paragraph','text':'First point\\nSecond point'}]}
_inline_edit(st.session_state['document'],'p')
''').run()
    app.selectbox(key='pe_inline_display_p').select('Bullets')
    next(b for b in app.button if b.label=='Save changes').click().run()
    assert not app.exception
    document=app.session_state['document']
    assert document['picked_blocks'][0]['kind']=='list'
    doc=Document();render_selected(doc,document)
    assert [p.text for p in doc.paragraphs]==['•\tFirst point','•\tSecond point']


def test_inline_save_persists_and_reopens_latest_revision(setup_db):
    from streamlit.testing.v1 import AppTest
    from services.quotations import get_quotation_bundle
    sq,actor=setup_db
    q,rev=sq.create_new_quotation(actor,quotation_format='plant_equipment',city='mumbai',initial_snapshot={})
    app=AppTest.from_string('''
import streamlit as st
from database.repositories import users
from services.quotations import get_quotation_bundle
from ui.components.pe_pick_workspace import _inline_edit, _persist_workspace
actor=users.get_by_id(st.session_state['actor_id'])
bundle=get_quotation_bundle(st.session_state['qid'],actor=actor)
if 'pe_draft' not in st.session_state:
    st.session_state['pe_draft']=bundle['snapshot']
    st.session_state['pe_draft']['pe_vendor_document']={'blocks':[], 'use_selected_blocks':True,'picked_blocks':[{'id':'p','kind':'paragraph','text':'Original specification'}]}
snapshot=st.session_state['pe_draft']
_inline_edit(snapshot['pe_vendor_document'],'p',on_save=lambda:_persist_workspace(actor,bundle,snapshot))
''')
    app.session_state['actor_id']=actor.id;app.session_state['qid']=q.id
    app.session_state['edit_revision_number']=0
    app.run();assert not app.exception
    app.text_area(key='pe_inline_text_p').set_value('Persisted specification 25 m')
    app.selectbox(key='pe_inline_display_p').select('Bullets')
    next(b for b in app.button if b.label=='Save changes').click().run()
    assert not app.exception
    fresh=get_quotation_bundle(q.id,actor=actor)
    saved=fresh['snapshot']['pe_vendor_document']['picked_blocks'][0]
    assert saved['text']=='Persisted specification 25 m' and saved['kind']=='list'
    assert 'edit_revision_number' not in app.session_state
    assert fresh['revision'].id!=rev.id
