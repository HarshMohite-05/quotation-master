"""Optional library attachment beside existing device upload controls."""
import hashlib,io
from pathlib import Path
import streamlit as st
from config.settings import STORAGE_ROOT
from ui.admin.image_library import gallery_images


def attach_library_image(path):
    path=Path(path);content=path.read_bytes();extension=path.suffix.lower()
    if extension=='.webp':
        from PIL import Image
        with Image.open(io.BytesIO(content)) as image:
            buffer=io.BytesIO();image.save(buffer,format='PNG');content=buffer.getvalue();extension='.png'
    checksum=hashlib.sha256(content).hexdigest()
    target=STORAGE_ROOT/'asset_versions'/f'{checksum}{extension}'
    target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():target.write_bytes(content)
    return {'id':'library_'+checksum,'name':path.stem,'path':str(target),'checksum':checksum,'origin':'Plant image library'}


def render_library_image_selector(current,key):
    images=gallery_images()
    if not images:st.info('No plant library images are available. Upload from your device instead.');return
    options=[str(p) for p in images]
    selected=st.selectbox('Choose plant image',options,format_func=lambda p:Path(p).stem,key=key+'_library_choice')
    st.image(selected,width=300)
    if st.button('Use this image',key=key+'_library_use'):
        current.update(attach_library_image(selected));st.rerun()
