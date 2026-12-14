"""Final Plant AI suggestions with explicit per-correction acceptance."""
import streamlit as st
from services.pe_report_proofreading import review,apply,fingerprint,clarification_items
from ai.pe_proofreading import word_diff


def render(snapshot):
    with st.expander('Final professional quotation review',expanded=True):
        st.caption('Checks editable wording from the cover letter through the final agreement terms.')
        for item in clarification_items(snapshot):st.warning(item['label']+': '+item['issue'])
        completed=st.session_state.get('pe_report_completed',{})
        if completed.get('fingerprint')==fingerprint(snapshot):
            st.success(f"Applied {completed['count']} language corrections.")
            for item in completed.get('clarifications',[]):st.warning(item['label']+': '+item['issue'])
        previous = st.session_state.get('pe_report_review') or {}
        resume = previous.get('fingerprint') == fingerprint(snapshot) and 'reviewed' in previous and not previous.get('complete')
        if st.button('Continue AI check' if resume else 'Check complete quotation',key='pe_report_check'):
            snapshot['final_professional_review']=True
            with st.spinner('Checking the completed quotation…'):
                meter = st.progress(0)
                def progress(checked, total):
                    meter.progress(min(1.0, checked / total), text=f'AI checked {checked} of {total} passages and table items')
                st.session_state['pe_report_review'] = review(snapshot, previous if resume else None, progress)
                meter.empty()
            st.rerun()
        result=st.session_state.get('pe_report_review')
        if not result:return
        if not result['success']:st.info(result['message']);return
        if result['fingerprint']!=fingerprint(snapshot):st.info('The quotation has changed. Check it again to refresh the suggestions.');return
        if 'reviewed' not in result:
            st.info('Run the check again to see coverage for this quotation.')
            return
        coverage = f"AI checked {len(result['reviewed'])} of {result['total']} passages, from the cover letter to the last term."
        if result.get('scope_total'):
            coverage += f" Scope of Supply table: {result['scope_done']} of {result['scope_total']} items laid out in the house style."
        if result.get('tables_total'):
            coverage += f" Whole-table check (Sr. No., repeats, quantities, missing details): {result['tables_done']} of {result['tables_total']} tables."
        if result['complete']:
            st.success(coverage)
        else:
            st.warning(coverage + ' Continue the AI check to review the remaining passages.')
        for warning in result.get('warnings',[]):st.warning(warning)
        if result.get('spelling'):
            st.warning('Possible spelling mistakes still in the quotation. Correct them in the editor if they are wrong:')
            for item in result['spelling']:
                st.write(f"{item['label']}: “{item['word']}” — did you mean {' / '.join(item['suggestions'])}?")
        if result.get('table_issues'):
            st.warning('The AI table check found things to improve. Fix them in the editor where they are right:')
            for item in result['table_issues']:
                st.write(f"{item['label']}: {item['issue']}" + (f" — Suggestion: {item['suggestion']}" if item.get('suggestion') else ''))
        if result.get('clarifications'):
            st.write('Requires clarification — excluded from the client document')
            for item in result['clarifications']:st.write(item['label']+': '+item['issue'])
        if not result['changes']:
            st.info('No wording changes to apply from this check.')
            return
        st.write(f"{len(result['changes'])} fields have suggested corrections. Review the red removals and green additions, then apply the selected changes.")
        chosen=[]
        for change in result['changes']:
            if st.checkbox(change['label'],value=True,key='pe_report_accept_'+result['fingerprint']+'_'+change['id']):chosen.append(change['id'])
            st.markdown(word_diff(change['text'],change['corrected']),unsafe_allow_html=True)
        accept,keep=st.columns(2)
        if accept.button('Apply selected corrections',disabled=not chosen,key='pe_report_apply',type='primary'):
            from ui.components.pe_pick_workspace import _remember
            _remember(snapshot['pe_vendor_document'])
            apply(snapshot,result,chosen)
            st.session_state['pe_report_completed']={
                'fingerprint':fingerprint(snapshot),'count':len(chosen),
                'clarifications':result.get('clarifications',[])}
            st.session_state.pop('pe_report_review',None)
            st.session_state['pe_pick_edit_generation']=st.session_state.get('pe_pick_edit_generation',0)+1
            for key in list(st.session_state):
                if key.startswith(('pe_flow_agreement_terms_','pe_flow_commercial_terms_','pe_flow_price_')) or key in {'pe_manual_subject_input','pe_passage','pe_greeting'}:st.session_state.pop(key,None)
            st.session_state['pe_report_applied']=len(chosen);st.rerun()
        if keep.button('Keep current wording',key='pe_report_keep'):
            st.session_state.pop('pe_report_review',None);st.rerun()
