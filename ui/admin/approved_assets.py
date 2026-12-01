import json
import streamlit as st
from config.settings import CONFIG_DIR, agreement_terms, load_yaml
from database.repositories import assets
from services.permissions import require
from storage.uploads import save_signature_image


def render_approved_assets(actor):
    require(actor, 'admin.signatures')
    st.markdown('### Approved Signatories and Agreement')
    st.caption('Register only company-approved identities and fixed contractual text.')
    with st.form('approved_signatory'):
        name=st.text_input('Approved signatory name')
        designation=st.text_input('Designation')
        email=st.text_input('Signatory Email ID')
        image=st.file_uploader('Approved signature image',type=['png','jpg','jpeg'])
        submitted=st.form_submit_button('Register signatory')
    if submitted and name and designation and email:
        path=save_signature_image(name,image.name,image.getvalue()) if image else ''
        assets.create(asset_type='signature',name=name,file_path=path,metadata_dict={'designation':designation,'email':email})
        st.success('Approved signatory registered.')
    for existing in assets.list_by_type('signature'):
        metadata=existing.get_metadata()
        revised_email=st.text_input('Email for '+existing.name,value=metadata.get('email',''),key=f'signatory_email_{existing.id}')
        if st.button('Update signatory email',key=f'signatory_email_save_{existing.id}'):
            metadata['email']=revised_email.strip()
            assets.update_asset(existing.id,metadata_dict=metadata)
            st.success('Signatory email updated. Saved revisions retain their prior details.')
    require(actor, 'admin.terms')
    wording=st.text_area('Approved fixed agreement clauses (JSON list of title/text objects)',value=json.dumps(agreement_terms(),indent=2),height=300)
    if st.button('Save centrally approved agreement'):
        try:
            clauses=json.loads(wording)
            if not isinstance(clauses,list) or any(not isinstance(c,dict) or not isinstance(c.get('title'),str) or not isinstance(c.get('text'),str) for c in clauses): raise ValueError()
            import yaml
            (CONFIG_DIR/'agreement_terms.yaml').write_text(yaml.safe_dump({'agreement_terms':clauses},sort_keys=False))
            load_yaml.cache_clear()
            st.success('Saved. Existing revision snapshots retain their original wording.')
        except (ValueError, TypeError): st.error('Use a JSON list with title and text on each clause.')
