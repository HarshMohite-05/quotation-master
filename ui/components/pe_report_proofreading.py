"""Final Plant AI suggestions with explicit per-correction acceptance."""
import streamlit as st
from services.pe_report_proofreading import review,apply,fingerprint,clarification_items
from ai.pe_proofreading import word_diff


def render(snapshot):
    with st.expander('Final professional quotation review',expanded=True):
        st.caption('Check quotation wording and units. The check also turns on the standard Scope of Supply layout in the preview and Word and PDF downloads.')
        for item in clarification_items(snapshot):st.warning(item['label']+': '+item['issue'])
        completed=st.session_state.get('pe_report_completed',{})
        if completed.get('fingerprint')==fingerprint(snapshot):
            st.success(f"Applied {completed['count']} language corrections.")
            for item in completed.get('summary',[]):st.write('• '+item)
            for item in completed.get('clarifications',[]):st.warning(item['label']+': '+item['issue'])
        if st.button('Check complete quotation',key='pe_report_check'):
            snapshot['final_professional_review']=True
            with st.spinner('Checking the completed quotation…'):st.session_state['pe_report_review']=review(snapshot)
        if snapshot.get('final_professional_review'):
            st.caption('The standard Scope of Supply layout is enabled. Review any suggested wording changes before applying them.')
        result=st.session_state.get('pe_report_review')
        if not result:return
        if not result['success']:st.info(result['message']);return
        if result['fingerprint']!=fingerprint(snapshot):st.info('The quotation has changed. Check it again to refresh the suggestions.');return
        for warning in result.get('warnings',[]):st.warning(warning)
        if result.get('summary'):
            st.write('Correction summary')
            for item in result['summary']:st.write('• '+item)
        if result.get('clarifications'):
            st.write('Requires clarification — excluded from the client document')
            for item in result['clarifications']:st.write(item['label']+': '+item['issue'])
        if not result['changes']:
            if result.get('warnings'):st.info('No applicable corrections were returned. Some passages could not be reviewed safely; your quotation is unchanged.')
            else:st.success('No applicable language corrections returned. Check any clarification items above.')
            return
        st.write(f"{len(result['changes'])} passages have suggested corrections. Review the red removals and green additions below.")
        chosen=[]
        for change in result['changes']:
            if st.checkbox(change['label'],value=True,key='pe_report_accept_'+result['fingerprint']+'_'+change['id']):chosen.append(change['id'])
            st.markdown(word_diff(change['text'],change['corrected']),unsafe_allow_html=True)
        accept,keep=st.columns(2)
        if accept.button('Accept selected corrections',disabled=not chosen,key='pe_report_apply'):
            from ui.components.pe_pick_workspace import _remember
            _remember(snapshot['pe_vendor_document'])
            apply(snapshot,result,chosen)
            st.session_state['pe_report_completed']={
                'fingerprint':fingerprint(snapshot),'count':len(chosen),
                'summary':result.get('summary',[]),'clarifications':result.get('clarifications',[])}
            st.session_state.pop('pe_report_review',None)
            st.session_state['pe_pick_edit_generation']=st.session_state.get('pe_pick_edit_generation',0)+1
            for key in list(st.session_state):
                if key.startswith(('pe_flow_agreement_terms_','pe_flow_commercial_terms_','pe_flow_price_')) or key in {'pe_manual_subject_input','pe_passage','pe_greeting'}:st.session_state.pop(key,None)
            st.session_state['pe_report_applied']=len(chosen);st.rerun()
        if keep.button('Keep current wording',key='pe_report_keep'):
            st.session_state.pop('pe_report_review',None);st.rerun()
