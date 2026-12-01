from unittest.mock import patch
from pathlib import Path
from PIL import Image
from streamlit.testing.v1 import AppTest
from ui.components import library_image_selector as selector
import pytest


@pytest.mark.parametrize('format',['misc','plant'])
def test_library_image_can_be_attached_without_device_upload(tmp_path,format):
    image=tmp_path/'STP.png';Image.new('RGB',(20,20),'blue').save(image)
    code='''
import streamlit as st
from ui.editors.miscellaneous import _handle_image_upload
if 'data' not in st.session_state:st.session_state['data']={}
_handle_image_upload(st.session_state['data'],'misc_test')
''' if format=='misc' else '''
import streamlit as st
from ui.components.plant_review import render_image
if 'data' not in st.session_state:st.session_state['data']={'plant_image':None,'add_image':True}
render_image(st.session_state['data'])
'''
    key='misc_test' if format=='misc' else 'pe_image'
    with patch.object(selector,'gallery_images',return_value=[image]),patch.object(selector,'STORAGE_ROOT',tmp_path/'storage'):
        app=AppTest.from_string(code).run()
        app.radio(key=key+'_source').set_value('Plant image library').run()
        assert not app.exception
        app.button(key=key+'_library_use').click().run()
        assert not app.exception
    data=app.session_state['data']
    chosen=data if format=='misc' else data['plant_image']
    assert chosen['origin']=='Plant image library'
    assert Path(chosen['path']).read_bytes()==image.read_bytes()
