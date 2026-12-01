"""Regression checks for picked-content editing and immediate range feedback."""
from streamlit.testing.v1 import AppTest


def test_live_preview_keeps_pdf_preference_after_rerun():
    from types import SimpleNamespace
    from unittest.mock import patch

    code = '''
from ui.components.pe_pick_workspace import _live_preview
_live_preview({'quotation': None, 'revision': None},
              {'pe_vendor_document': {'picked_blocks': []}})
'''
    with patch('documents.context.DocumentContext.from_quotation_and_revision', return_value=SimpleNamespace()), \
         patch('documents.builder.generate_docx_bytes', return_value=b'preview'), \
         patch('documents.pe_live_html.document_html', return_value='<p>Preview</p>'), \
         patch('ui.screens.plant_preview.preview_pdf', return_value=None) as pdf:
        app = AppTest.from_string(code).run()
        assert not app.exception
        assert app.checkbox(key='pe_pick_exact').value
        assert pdf.call_count == 1
        app.checkbox(key='pe_pick_exact').uncheck().run()
        app.run()
        assert not app.exception
        assert not app.checkbox(key='pe_pick_exact').value
        assert pdf.call_count == 1


def test_range_correction_refreshes_warning_and_formatting_undo():
    app=AppTest.from_string('''
import streamlit as st
from ui.components.pe_pick_workspace import _edit,_history
from services.pe_block_editor import new_block
if 'document' not in st.session_state:
    table=new_block('table',2,2)
    table['id']='table'
    table['rows'][1]['cells'][1]['text']='90 to 10 ppm'
    table['text']='90 to 10 ppm'
    st.session_state['document']={'blocks':[],'picked_blocks':[
        {'id':'text','kind':'paragraph','text':'Text','runs':[{'text':'Text'}]},table]}
document=st.session_state['document']
if st.button('Undo',key='test_undo'):
    _history(document,'undo');st.rerun()
_edit(document)
''').run()
    assert not app.exception
    assert any('90 to 10' in warning.value for warning in app.warning)
    app.text_area(key='pe_pick_edit_0_table_1_1').set_value('90 to 100 ppm').run()
    assert not app.exception and not app.warning
    app.checkbox(key='pe_pick_edit_0_text_bold').check().run()
    assert app.session_state['document']['picked_blocks'][0]['editor_format']['bold']
    app.button(key='test_undo').click().run()
    assert not app.exception
    assert not app.session_state['document']['picked_blocks'][0]['editor_format']['bold']
