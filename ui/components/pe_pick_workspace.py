"""Plant-only side-by-side source picking and live quotation editing."""
import base64,copy,hashlib,json
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
from services.pe_vendor_blocks import is_locked,block_title,set_unlocked
from services.pe_vendor_selection import add_blocks,remove_block,table_subset,edit_cell
from ui.components.pe_vendor_preview import _page_component,_show_block
from ui.components.pe_steps import WORKSPACE_FLOW,render_steps,step_number


_order_component=components.declare_component('pe_block_order',path=str(Path(__file__).with_name('pe_block_order')))

def _remember(document):
    history=document.setdefault('selection_undo',[])
    history.append(copy.deepcopy(document.get('picked_blocks',[])))
    del history[:-20]
    document['selection_redo']=[]


def _history(document, direction):
    source=document.setdefault('selection_'+direction,[])
    if not source:return
    other='redo' if direction=='undo' else 'undo'
    document.setdefault('selection_'+other,[]).append(copy.deepcopy(document.get('picked_blocks',[])))
    document['picked_blocks']=source.pop();document['use_selected_blocks']=True
    st.session_state['pe_pick_edit_generation']=st.session_state.get('pe_pick_edit_generation',0)+1


def _commit_pending_edits(document,generation):
    """Commit every visible input before buttons can rerun or transform blocks."""
    updates=[]
    for block in document.get('picked_blocks',[]):
        key=f"pe_pick_edit_{generation}_{block['id']}"
        if block['kind'] in {'paragraph','list','heading'}:
            value=st.session_state.get(key+'_text',block.get('text',''))
            if value!=block.get('text',''):updates.append((block,None,None,value))
        elif block['kind']=='table':
            for ri,row in enumerate(block['rows']):
                for cell in row['cells']:
                    if cell.get('vmerge')=='continue':continue
                    value=st.session_state.get(key+f"_{ri}_{cell['column']}",cell['text'])
                    if value!=cell['text']:updates.append((block,ri,cell['column'],value))
    if updates:_remember(document)
    for block,row,column,value in updates:
        if row is None:block.update(text=value,runs=[{'text':value,'bold':block['kind']=='heading'}])
        else:edit_cell(block,row,column,value)


def _edit(document):
    generation=st.session_state.get('pe_pick_edit_generation',0)
    _commit_pending_edits(document,generation)
    from services.pe_picked_cleanup import cleanup,suspicious_ranges
    from services.pe_block_editor import new_block,reorder
    with st.expander('Make selected content presentable', expanded=True):
        st.caption('Headings, bullets and tables use your quotation styling. Clean spacing here, then expand any block to edit its heading, text, table cells or position.')
        join_lines = st.checkbox('Join broken lines within paragraphs', key='pe_organize_join')
        st.caption('Enable only when the source split continuous sentences across lines. Lists and table rows stay separate.')
        if st.button('Clean spacing in all selected content', key='pe_organize_tidy'):
            from services.pe_content_organizer import tidy_blocks
            _remember(document)
            tidy_blocks(document, join_lines)
            st.session_state['pe_pick_edit_generation']=generation+1
            st.rerun()
    with st.expander('Add new content',expanded=False):
        kind=st.selectbox('Content type',['Paragraph','Bullet list','Numbered list','Section heading','Subheading','Table'],key='pe_new_kind')
        items=document.get('picked_blocks',[])
        position=st.selectbox('Insert at',list(range(len(items)+1)),index=len(items),format_func=lambda n:'At the end' if n==len(items) else f'Before {n+1}. {block_title(items[n])}',key='pe_new_position')
        nr=nc=3
        if kind=='Table':
            dims=st.columns(2)
            nr=dims[0].number_input('Rows (including header)',min_value=1,max_value=50,value=3,key='pe_new_rows')
            nc=dims[1].number_input('Columns',min_value=1,max_value=12,value=3,key='pe_new_columns')
        if st.button('Add content',key='pe_add_content'):
            _remember(document)
            mapped={'Paragraph':'paragraph','Bullet list':'list','Numbered list':'list','Section heading':'heading','Subheading':'heading','Table':'table'}
            block=new_block(mapped[kind],int(nr),int(nc))
            if kind=='Numbered list':block['editor_format']={'list':'Numbered'}
            if kind=='Subheading':block['level']=3
            document.setdefault('picked_blocks',[]).insert(position,block);document['use_selected_blocks']=True
            st.session_state['pe_pick_edit_generation']=generation+1;st.rerun()
    if len(document.get('picked_blocks',[]))>1:
        with st.expander('Drag to rearrange the sequence',expanded=False):
            st.caption('Drag a row above or below another row. Undo restores the previous sequence.')
            event=_order_component(blocks=[{'id':b['id'],'title':f"{i+1}. {block_title(b)}"} for i,b in enumerate(document['picked_blocks'])],key='pe_block_drag',default=None)
            if isinstance(event,dict) and event.get('nonce')!=st.session_state.get('pe_block_drag_event'):
                st.session_state['pe_block_drag_event']=event['nonce']
                if event.get('ids')!=[b['id'] for b in document['picked_blocks']]:
                    try:
                        proposed=copy.deepcopy(document)
                        reorder(proposed,event.get('ids',[]))
                        _remember(document);document['picked_blocks']=proposed['picked_blocks'];document['use_selected_blocks']=True;st.rerun()
                    except ValueError as exc:st.warning(str(exc))
    with st.expander('Clean up picked content',expanded=False):
        vendor=st.text_input('Vendor name / abbreviation to replace',key='pe_pick_vendor_name')
        replacement=st.text_input('Replace with',value='NWTS',key='pe_pick_replacement')
        st.caption('Fix m3 → m³, Pabbles → Pebbles and Send Media/Filter → Sand Media/Filter. Numeric values are preserved.')
        if st.button('Apply cleanup',key='pe_pick_cleanup'):
            _remember(document);cleanup(document,vendor,replacement)
            st.session_state['pe_pick_edit_generation']=generation+1;st.rerun()
        for change in document.get('cleanup_changes',[]):
            st.write(change['before']+' → '+change['after'])
    for suspect in suspicious_ranges(document):
        st.warning('Check the range '+suspect['range']+' against the source before editing it.')
    focus=st.session_state.get('pe_pick_edit_focus')
    if focus and focus not in {block['id'] for block in document.get('picked_blocks',[])}:
        st.session_state.pop('pe_pick_edit_focus',None);focus=None
    if focus:
        st.info('Editing the item selected from the section picker.')
        if st.button('Show all selected content',key='pe_edit_show_all'):
            st.session_state.pop('pe_pick_edit_focus',None);st.rerun()
    for index,block in enumerate(document.get('picked_blocks',[])):
        if focus and block['id']!=focus:continue
        key=f"pe_pick_edit_{generation}_{block['id']}"
        with st.expander(f'{index+1}. {block_title(block)}',expanded=True):
            cols=st.columns(3)
            if cols[0].button('Remove',key=key+'_remove'):
                _remember(document);remove_block(document,block['id']);st.rerun()
            if cols[1].button('↑',disabled=index==0,key=key+'_up'):
                _remember(document);items=document['picked_blocks'];items[index-1],items[index]=items[index],items[index-1];st.rerun()
            if cols[2].button('↓',disabled=index==len(document['picked_blocks'])-1,key=key+'_down'):
                _remember(document);items=document['picked_blocks'];items[index+1],items[index]=items[index],items[index+1];st.rerun()
            original=next((b for b in document['blocks'] if b['id']==block['id']),None)
            if original and st.button('Restore original block',key=key+'_restore'):
                _remember(document);document['picked_blocks'][index]=copy.deepcopy(original)
                st.session_state['pe_pick_edit_generation']=generation+1;st.rerun()
            if block['kind'] in {'paragraph','list','table'}:
                target = 'Table to text' if block['kind']=='table' else 'Specification table'
                if block['kind']!='table':
                    st.caption('To create a specification table, enter one Parameter: Specification pair per line. Values are copied exactly.')
                include_header=st.checkbox('Add Parameter / Specification header row',value=False,key=key+'_conversion_header') if block['kind']!='table' else False
                if st.button('Convert to '+target.lower(),key=key+'_convert'):
                    from services.pe_content_organizer import convert_block
                    try:
                        pending=copy.deepcopy(block)
                        if block['kind']!='table':
                            pending['text']=st.session_state.get(key+'_text',block['text'])
                        else:
                            for ri,row in enumerate(pending['rows']):
                                for cell in row['cells']:
                                    if cell.get('vmerge')!='continue':
                                        value=st.session_state.get(key+f"_{ri}_{cell['column']}",cell['text'])
                                        edit_cell(pending,ri,cell['column'],value)
                        converted=convert_block(pending,target,include_header=include_header)
                        _remember(document);document['picked_blocks'][index]=converted
                        st.session_state['pe_pick_edit_generation']=generation+1;st.rerun()
                    except ValueError as exc:st.warning(str(exc))
            if block['kind']=='table':
                from services.pe_table_headers import header_rows as detect_headers
                initial_header=bool(detect_headers(block))
                has_header=st.checkbox('First row is a header',value=initial_header,key=key+'_header')
                if has_header!=initial_header:
                    _remember(document);block['has_header']=has_header;st.rerun()
                rows=st.multiselect('Keep rows',list(range(len(block['rows']))),default=list(range(len(block['rows']))),format_func=lambda n:f'Row {n+1}',key=key+'_rows')
                columns=st.multiselect('Keep columns',list(range(block['column_count'])),default=list(range(block['column_count'])),format_func=lambda n:f'Column {n+1}',key=key+'_columns')
                if st.button('Apply row / column selection',disabled=not rows or not columns,key=key+'_subset'):
                    _remember(document);document['picked_blocks'][index]=table_subset(block,rows,columns)
                    st.session_state['pe_pick_edit_generation']=generation+1;st.rerun()
                for ri,row in enumerate(block['rows']):
                    st.caption(f'Row {ri+1}')
                    cells=[c for c in row['cells'] if c.get('vmerge')!='continue']
                    if not cells:continue
                    slots=st.columns(len(cells))
                    for slot,cell in zip(slots,cells):
                        value=slot.text_area(f"R{ri+1} · C{cell['column']+1}",value=cell['text'],key=key+f"_{ri}_{cell['column']}",height=90)
                        if value!=cell['text']:
                            _remember(document);edit_cell(block,ri,cell['column'],value);st.rerun()
            elif block['kind'] in {'heading','paragraph','list'}:
                styles=block.get('editor_format',{})
                tools=st.columns(3)
                bold=tools[0].checkbox('Bold',value=styles.get('bold',block['kind']=='heading'),key=key+'_bold')
                italic=tools[1].checkbox('Italic',value=styles.get('italic',False),key=key+'_italic')
                underline=tools[2].checkbox('Underline',value=styles.get('underline',block['kind']=='heading'),key=key+'_underline')
                type_options=['Paragraph','Section heading','Subheading','Bullets','Numbered']
                initial=styles.get('list') or (('Subheading' if block.get('level',2)>2 else 'Section heading') if block['kind']=='heading' else 'Bullets' if block['kind']=='list' else 'Paragraph')
                presentation=st.selectbox('Display as',type_options,index=type_options.index(initial) if initial in type_options else 0,key=key+'_display')
                alignment=st.selectbox('Alignment',['Left','Centre','Right'],index=['Left','Centre','Right'].index(styles.get('alignment','Left')),key=key+'_alignment')
                updated={'bold':bold,'italic':italic,'underline':underline,'alignment':alignment,'list':presentation if presentation in {'Bullets','Numbered'} else None}
                defaults={'bold':block['kind']=='heading','italic':False,'underline':block['kind']=='heading','alignment':'Left','list':initial if initial in {'Bullets','Numbered'} else None}
                if updated!=styles or presentation!=initial:
                    if styles or updated!=defaults or presentation!=initial:_remember(document)
                    block['editor_format']=updated
                if presentation in {'Section heading','Subheading'}:
                    block['kind']='heading';block['level']=2 if presentation=='Section heading' else 3
                else:block['kind']='list' if presentation in {'Bullets','Numbered'} else 'paragraph'
                st.caption('For lists, put each point on a separate line. Formatting applies to this block.')
                value=st.text_area('Text',value=block['text'],key=key+'_text',height=140)
                if value!=block['text']:
                    _remember(document);block['text']=value;block['runs']=[{'text':value,'bold':block['kind']=='heading'}];st.rerun()
            else:st.caption('Selected image is retained in the quotation.')


def render_workspace(actor,bundle,snapshot,allow_save=True):
    document=snapshot['pe_vendor_document']
    if document.get('lock_detection_version') != 2:
        from services.pe_vendor_blocks import classify_blocks
        classify_blocks(document['blocks'])
        document['lock_detection_version']=2
    mode=st.session_state.get('pe_pick_workspace_mode','pick')
    def persist_inline():
        if not allow_save:raise PermissionError('This revision cannot be edited.')
        _persist_workspace(actor,bundle,snapshot)
    labels=dict(WORKSPACE_FLOW);order=[name for name,_ in WORKSPACE_FLOW]
    if mode not in labels:mode='pick';st.session_state['pe_pick_workspace_mode']=mode
    titles={'pick':'Pick from the vendor quotation','edit':'Edit anything you picked','cover':'Page 1 inputs',
            'price':'Price + commercial terms','agreement':'Agreement terms + signature','download':'Download'}
    render_steps(step_number(labels[mode])-1)
    st.markdown(f'### {step_number(labels[mode])} · {titles[mode]}')
    st.caption('Your quotation updates alongside every change. The vendor source stays unchanged.')
    nav=st.columns(len(order))
    for index,name in enumerate(order):
        if nav[index].button(f'{step_number(labels[name])}. {labels[name]}',key='pe_flow_nav_'+name,disabled=mode==name,width='stretch'):
            st.session_state['pe_pick_workspace_mode']=name;st.rerun()
    position=order.index(mode)
    previous=order[position-1] if position else None
    following=order[position+1] if position<len(order)-1 else None
    controls=st.columns([1.3,1.3,0.8,0.8,1.3])
    if controls[0].button('← Back: '+(labels[previous] if previous else 'Vendor preview'),key='pe_pick_back',width='stretch'):
        if previous:st.session_state['pe_pick_workspace_mode']=previous
        else:
            # Reopen the read-only vendor preview for this same quotation; its Next returns here.
            st.session_state['extraction_result']={'pe_vendor_document':document}
            st.session_state['pe_vendor_return_quotation_id']=bundle['quotation'].id
            st.session_state['page']='extraction_review'
        st.rerun()
    if following and controls[1].button('Next: '+labels[following]+' →',type='primary',key='pe_pick_mode',width='stretch'):
        st.session_state['pe_pick_workspace_mode']=following;st.rerun()
    if controls[2].button('Undo',disabled=not document.get('selection_undo'),key='pe_pick_undo'):
        _history(document,'undo');st.rerun()
    if controls[3].button('Redo',disabled=not document.get('selection_redo'),key='pe_pick_redo'):
        _history(document,'redo');st.rerun()
    if controls[4].button('Save quotation draft',key='pe_pick_save',disabled=not allow_save):
        from services.pe_quotations import save_quotation_draft
        q=bundle['quotation'];rev=bundle['revision']
        try:
            saved=save_quotation_draft(actor,quotation_id=q.id,revision_id=rev.id,snapshot_data=snapshot,
                items=list(snapshot.get('equipment',[]))+list(snapshot.get('pricing_items',[])),expected_version=q.version)
            if saved:
                st.session_state.pop('edit_revision_number',None)
                # The shared editor clears pe_* keys when a new revision loads.
                st.session_state['plant_vendor_workspace_resume']={'qid':q.id,'mode':mode}
                st.session_state['pe_draft_identity']=None
                st.rerun()
            else:st.error('The quotation changed in another session. Reopen its latest revision before saving.')
        except (ValueError,PermissionError) as exc:st.error(str(exc))
    if st.session_state.pop('pe_pick_saved',False):st.success('Draft and selected content saved.')
    if document.get('cleanup_changes'):
        with st.expander('Cleanup change log',expanded=False):
            for change in document['cleanup_changes']:st.write(change['before']+' → '+change['after'])
    left,right=st.columns([1.45,1],gap='medium')
    with left:
        if mode=='cover':
            from ui.components.pe_cover import render_cover
            render_cover(snapshot)
            from ui.components.signatory_picker import render_signatory_picker
            snapshot['signatory']=render_signatory_picker(snapshot.get('signatory',{}),key_prefix='pe_cover_signatory',optional=True)
        elif mode=='price':
            from ui.components.pe_flow_terms import pricing
            pricing(snapshot)
        elif mode=='agreement':
            from ui.components.pe_flow_terms import agreements
            agreements(snapshot)
        elif mode=='download':
            from ui.components.pe_report_proofreading import render as render_report_proofreading
            if count:=st.session_state.pop('pe_report_applied',0):st.success(f'Applied {count} accepted corrections. Review the updated quotation before downloading.')
            render_report_proofreading(snapshot)
            from services.pe_selected_validation import selection_fingerprint,validate_selected,output_fingerprint
            fingerprint=selection_fingerprint(document)
            confirmed=st.checkbox('I checked the selected text, tables, quantities and numeric ranges against the vendor quotation.',value=document.get('reviewed_fingerprint')==fingerprint,key='pe_flow_confirm_'+fingerprint)
            if confirmed:document['reviewed_fingerprint']=fingerprint
            else:document.pop('reviewed_fingerprint',None)
            final_bundle={**bundle,'snapshot':snapshot,'items':list(snapshot.get('equipment',[]))+list(snapshot.get('pricing_items',[]))}
            errors=validate_selected(final_bundle)
            for error in errors:st.warning(error)
            if st.button('Save & prepare DOCX / PDF',disabled=bool(errors) or not allow_save,key='pe_flow_export'):
                from services.pe_quotations import save_quotation_draft
                q=bundle['quotation'];rev=bundle['revision']
                try:
                    saved=save_quotation_draft(actor,quotation_id=q.id,revision_id=rev.id,snapshot_data=snapshot,items=final_bundle['items'],expected_version=q.version)
                    if not saved:raise ValueError('Another session saved this quotation. Reopen its latest revision.')
                    from documents.pe_selected_export import export_selected
                    results={'docx':export_selected(actor,q.id,kind='docx')}
                    try:results['pdf']=export_selected(actor,q.id,kind='pdf')
                    except ValueError as exc:results['pdf_error']=str(exc)
                    st.session_state['plant_vendor_ready_downloads']={'qid':q.id,'results':results}
                    st.session_state['plant_vendor_workspace_resume']={'qid':q.id,'mode':'download'}
                    st.session_state['pe_draft_identity']=None;st.rerun()
                except (ValueError,PermissionError) as exc:st.error(str(exc))
            prepared=st.session_state.get('plant_vendor_ready_downloads',{})
            ready_docx=prepared.get('results',{}).get('docx',{})
            if prepared.get('qid')==bundle['quotation'].id and ready_docx.get('revision_id')==bundle['revision'].id and ready_docx.get('inputs_fingerprint')==output_fingerprint(snapshot):
                for kind,result in prepared['results'].items():
                    if kind=='pdf_error':st.warning(result);continue
                    st.download_button('Download '+kind.upper(),result['bytes'],file_name=result['filename'],key='pe_flow_download_'+kind,on_click='ignore')
        elif mode=='edit':
            if not document.get('picked_blocks'):st.info('Pick content from the vendor quotation first.')
            with st.container(height=680,key='pe_edit_scroll_panel',autoscroll=False):
                _edit(document)
        else:
            _bulk_pick(document,on_save=persist_inline)
            pages=[]
            for source in document.get('pages',[]):
                path=Path(source['path'])
                if not path.is_file():continue
                regions=[{'id':b['id'],'bbox':r['bbox'],'locked':is_locked(b),'title':block_title(b)} for b in document['blocks'] for r in b.get('regions',[]) if r['page']==source['page']]
                pages.append({'page':source['page'],'width':source['width'],'height':source['height'],'image':'data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode(),'regions':regions})
            if pages:
                event=_page_component(pages=pages,mode='pick',selected=st.session_state.get('pe_pick_active'),key='pe_pick_source_'+document['source_sha256'],default=None)
                if isinstance(event,dict) and event.get('nonce')!=st.session_state.get('pe_pick_event'):
                    st.session_state['pe_pick_event']=event['nonce'];st.session_state['pe_pick_active']=event.get('block_id')
                    if event.get('action')=='add' and event['block_id'] not in {b['id'] for b in document.get('picked_blocks',[])}:
                        _remember(document);add_blocks(document,[event['block_id']])
                    st.rerun()
            else:st.warning('Original page images are unavailable. The full source block list below is still available.')
            st.caption(f"{len(document.get('picked_blocks',[]))} blocks picked · scroll inside the vendor quotation to see all pages")
            with st.expander('Source inspector · section picking · unlock detection',expanded=not pages):
                blocks=[b for b in document['blocks'] if b['kind']!='spacer'];ids=[b['id'] for b in blocks];lookup={b['id']:b for b in blocks}
                active=st.session_state.get('pe_pick_active')
                if active in ids and active!=st.session_state.get('pe_pick_last_active'):
                    st.session_state['pe_pick_inspect']=active;st.session_state['pe_pick_last_active']=active
                if ids:
                    selected=st.selectbox('Source block',ids,format_func=lambda bid:block_title(lookup[bid]),key='pe_pick_inspect')
                    _show_block(lookup[selected],document)
    with right:
        _live_preview(bundle,snapshot,mode)


def _bulk_pick(document,on_save=None):
    def finish():
        if on_save:
            try:on_save()
            except (ValueError,PermissionError) as exc:
                st.error('Changes remain in this editor but were not saved: '+str(exc))
                st.stop()
        st.rerun()
    import re
    from services.pe_vendor_selection import section_groups,select_range
    groups=section_groups(document)
    lookup={block['id']:block for block in document['blocks']}
    picked={block['id'] for block in document.get('picked_blocks',[])}
    with st.expander('Select whole sections or a range',expanded=True):
        st.caption('A section includes its paragraphs, bullet points, tables and notes in source order. Locked vendor content is skipped.')
        eligible=[group for group in groups if any(not is_locked(lookup[bid]) for bid in group['block_ids'])]
        suggestions=[group for group in eligible if re.search(r'process|technical|design|scope|equipment|specification|water characteristics',group['title'],re.I)]
        controls=st.columns(2)
        if controls[0].button('Select suggested technical sections',key='pe_bulk_suggest',disabled=not suggestions):
            _remember(document)
            add_blocks(document,[bid for group in suggestions for bid in group['block_ids']])
            finish()
        if controls[1].button('Clear selection',key='pe_bulk_clear',disabled=not picked):
            _remember(document)
            for bid in list(picked):remove_block(document,bid)
            finish()
        selection_key=hashlib.sha256(','.join(sorted(picked)).encode()).hexdigest()[:12]
        for group in eligible:
            ids=[bid for bid in group['block_ids'] if not is_locked(lookup[bid])]
            count=len(picked.intersection(ids))
            checked=st.checkbox(group['title'][:140]+f' ({count}/{len(ids)} selected)',value=count==len(ids),key='pe_bulk_group_'+group['id']+'_'+selection_key)
            if checked != (count==len(ids)):
                _remember(document)
                if checked:add_blocks(document,ids)
                else:
                    for bid in ids:remove_block(document,bid)
                finish()
            with st.expander('Contents: '+group['title'][:80],expanded=False):
                st.caption('Select individual items below. Changes apply immediately; a partial section shows its selected count.')
                for bid in ids:
                    select,edit=st.columns([5,1])
                    selected=select.checkbox(lookup[bid]['kind'].title()+': '+block_title(lookup[bid]),value=bid in picked,key='pe_bulk_item_'+bid+'_'+selection_key)
                    if selected != (bid in picked):
                        _remember(document)
                        if selected:add_blocks(document,[bid])
                        else:remove_block(document,bid)
                        finish()
                    if edit.button('Edit',key='pe_bulk_edit_'+bid):
                        if bid not in picked:
                            _remember(document);add_blocks(document,[bid])
                        st.session_state['pe_pick_inline_edit']=bid
                        finish()
                    if st.session_state.get('pe_pick_inline_edit')==bid and bid in picked:
                        _inline_edit(document,bid,on_save=on_save)
                if st.button('Remove this section',key='pe_bulk_remove_'+group['id'],disabled=not count):
                    _remember(document)
                    for bid in ids:remove_block(document,bid)
                    finish()
        source=[block for block in document['blocks'] if block['kind']!='spacer']
        ids=[block['id'] for block in source]
        if ids:
            label=lambda bid:f'{ids.index(bid)+1}. {block_title(lookup[bid])}'
            start=st.selectbox('Range starts at',ids,format_func=label,key='pe_bulk_range_start')
            end=st.selectbox('Range ends at',ids,format_func=label,key='pe_bulk_range_end')
            if st.button('Include this range',key='pe_bulk_range_add'):
                _remember(document);select_range(document,start,end);finish()


def _persist_workspace(actor,bundle,snapshot):
    from services.pe_quotations import save_quotation_draft
    from services.quotations import get_quotation_bundle
    q=bundle['quotation'];rev=bundle['revision']
    saved=save_quotation_draft(actor,q.id,rev.id,snapshot_data=snapshot,
        items=list(snapshot.get('equipment',[]))+list(snapshot.get('pricing_items',[])),expected_version=q.version)
    if not saved:raise ValueError('Another session saved this quotation. Reopen its latest revision before saving.')
    fresh=get_quotation_bundle(q.id,actor=actor)
    identity=(q.id,fresh['revision'].id)
    st.session_state.pop('edit_revision_number',None)
    st.session_state['editor_identity']=identity
    st.session_state['pe_draft_identity']=identity
    st.session_state['pe_draft']=snapshot
    st.session_state['pe_pick_saved']=True
    return fresh


def _inline_edit(document,bid,on_save=None):
    block=next(item for item in document['picked_blocks'] if item['id']==bid)
    st.caption('Edit here. Save updates the quotation without leaving this section.')
    with st.form('pe_inline_form_'+bid):
        values=[]
        action=None
        if block['kind']=='table':
            from services.pe_table_headers import header_rows
            detected_header=bool(header_rows(block))
            has_header=st.checkbox('First row is a header',value=detected_header)
            for ri,row in enumerate(block['rows']):
                cells=[cell for cell in row['cells'] if cell.get('vmerge')!='continue']
                if not cells:continue
                slots=st.columns(len(cells))
                for slot,cell in zip(slots,cells):
                    revision=st.session_state.get('pe_inline_table_revision',0)
                    value=slot.text_area(f"Row {ri+1}, column {cell['column']+1}",value=cell['text'],key=f'pe_inline_{revision}_{bid}_{ri}_{cell["column"]}')
                    values.append((ri,cell['column'],value))
            additions=st.columns(2)
            if additions[0].form_submit_button('Add row'):action='Add row'
            if additions[1].form_submit_button('Add column'):action='Add column'
            removals=st.columns(2)
            row_index=removals[0].selectbox('Row to remove',range(len(block['rows'])),format_func=lambda n:f'Row {n+1}')
            column_index=removals[1].selectbox('Column to remove',range(block['column_count']),format_func=lambda n:f'Column {n+1}')
            if removals[0].form_submit_button('Remove row',disabled=len(block['rows'])<=1):action='Remove row'
            if removals[1].form_submit_button('Remove column',disabled=block['column_count']<=1):action='Remove column'
        elif block['kind'] in {'paragraph','list','heading'}:
            options=['Paragraph','Bullets','Numbered list','Section heading','Subheading']
            initial=('Subheading' if block.get('level',2)>2 else 'Section heading') if block['kind']=='heading' else ('Numbered list' if block.get('editor_format',{}).get('list')=='Numbered' else 'Bullets') if block['kind']=='list' else 'Paragraph'
            presentation=st.selectbox('Display as',options,index=options.index(initial),key='pe_inline_display_'+bid)
            st.caption('For bullets or numbering, enter one point per line.')
            value=st.text_area('Text',value=block['text'],height=160,key='pe_inline_text_'+bid)
        else:
            st.caption('Images are retained as selected.')
        save,cancel=st.columns(2)
        saved=save.form_submit_button('Save changes')
        cancelled=cancel.form_submit_button('Close editor')
    if saved or action:
        _remember(document)
        if block['kind']=='table':
            # Store only a deliberate change; saving cell edits must not freeze the detected default.
            if has_header!=detected_header:block['has_header']=has_header
            for row,column,value in values:edit_cell(block,row,column,value)
            if action:
                from services.pe_block_editor import change_table
                try:
                    changed=change_table(block,action,row_index if action=='Remove row' else column_index)
                    position=document['picked_blocks'].index(block)
                    document['picked_blocks'][position]=changed
                    st.session_state['pe_inline_table_revision']=st.session_state.get('pe_inline_table_revision',0)+1
                    if on_save:on_save()
                    st.rerun()
                except (ValueError,PermissionError) as exc:
                    st.warning(str(exc));return
        elif block['kind'] in {'paragraph','list','heading'}:
            block['kind']='heading' if presentation in {'Section heading','Subheading'} else 'list' if presentation in {'Bullets','Numbered list'} else 'paragraph'
            block['level']=3 if presentation=='Subheading' else 2
            block['editor_format']={**block.get('editor_format',{}),'list':'Numbered' if presentation=='Numbered list' else 'Bullets' if presentation=='Bullets' else None,'bold':block['kind']=='heading','underline':block['kind']=='heading'}
            block.update(text=value,runs=[{'text':value,'bold':block['kind']=='heading'}])
        if on_save:
            try:on_save()
            except (ValueError,PermissionError) as exc:
                st.error('Changes remain in this editor but were not saved: '+str(exc));return
        st.session_state.pop('pe_pick_inline_edit',None);st.rerun()
    if cancelled:
        st.session_state.pop('pe_pick_inline_edit',None);st.rerun()


def _live_preview(bundle,snapshot,mode='pick'):
    document=snapshot['pe_vendor_document']
    st.markdown('#### Live preview: your quotation')
    from documents.context import DocumentContext
    from documents.builder import generate_docx_bytes
    from documents.pe_live_html import document_html
    ctx=DocumentContext.from_quotation_and_revision(bundle['quotation'],bundle['revision'],
        list(snapshot.get('equipment',[]))+list(snapshot.get('pricing_items',[])),customer_record=bundle.get('customer'),snapshot_override=snapshot)
    view=copy.deepcopy(snapshot);view['pe_vendor_document']['use_selected_blocks']=True
    ctx.plant_data=view
    try:
        raw=generate_docx_bytes(ctx)
        st.session_state.setdefault('pe_pick_exact',True)
        exact=st.checkbox('Show exact PDF pages',key='pe_pick_exact')
        if exact:
            from ui.screens.plant_preview import preview_pdf
            from documents.pe_vendor_preview import pdf_page_images
            with st.spinner('Updating exact page layout…'):pdf=preview_pdf(raw)
            if pdf:
                with st.container(height=680):
                    for page in pdf_page_images(pdf):st.image(page['bytes'],width='stretch',caption=f"Page {page['page']}")
            else:st.warning('Exact page conversion is unavailable.');components.html(document_html(raw),height=680,scrolling=True)
        else:
            html=document_html(raw)
            if mode in {'price','agreement'}:
                target='Price Schedule' if mode=='price' else 'Agreement Terms'
                html += '<script>window.addEventListener("load",()=>{const p=Array.from(document.querySelectorAll("p")).find(p=>p.textContent.trim()=='+json.dumps(target)+');if(p)p.scrollIntoView()});</script>'
            elif mode in {'pick','edit'} and document.get('picked_blocks'):
                html += '<script>window.addEventListener("load",()=>{const p=document.querySelectorAll(".paper")[1];if(p)p.scrollIntoView()});</script>'
            components.html(html,height=680,scrolling=True)
            st.caption('Instant layout preview. Use exact PDF pages to check final pagination before download.')
        if not document.get('picked_blocks'):st.info('Picked vendor content will appear between your opening and pricing pages.')
        st.download_button('Download current DOCX',raw,file_name='Plant_Equipment_Draft.docx',key='pe_pick_docx',on_click='ignore')
    except Exception as exc:st.error('Could not update quotation preview: '+str(exc))
