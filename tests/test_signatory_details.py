from io import BytesIO

import pytest
from docx import Document


@pytest.mark.parametrize('format_name', ['commercial', 'miscellaneous'])
def test_manual_formats_preserve_edited_signatory(format_name):
    if format_name == 'commercial':
        from tests.test_manual_commercial import data
        from documents.manual_commercial import generate
    else:
        from tests.test_manual_miscellaneous import data
        from documents.manual_miscellaneous import generate
    payload = data()
    payload.update(signatory_name='Custom Signer', signatory_email='custom@example.com')
    paragraphs = [p.text for p in Document(BytesIO(generate(payload))).paragraphs]
    assert 'Custom Signer' in paragraphs
    assert 'custom@example.com' in paragraphs
    assert 'Rakesh Savariya' not in paragraphs


def test_signatory_fields_work_without_registered_signatures():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_string('''
import streamlit as st
from ui.components.signatory_picker import render_signatory_picker
st.session_state['result'] = render_signatory_picker({}, key_prefix='test')
''').run()
    assert not app.exception
    assert app.text_input(key='test_name').value == ''
    app.text_input(key='test_name').set_value('Custom Signer')
    app.text_input(key='test_email').set_value('custom@example.com').run()
    assert app.session_state['result']['name'] == 'Custom Signer'
    assert app.session_state['result']['email'] == 'custom@example.com'
