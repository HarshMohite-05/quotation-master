"""Isolated UI checks for the Plant step order: vendor preview, then picking, editing and Page 1."""
import os,sys,tempfile,json,copy
from pathlib import Path
project=Path(__file__).resolve().parents[1]
root=Path(tempfile.mkdtemp(prefix='pe-vendor-ui-'));os.chdir(root);sys.path.insert(0,str(project))
(root/'templates').symlink_to(project/'templates',target_is_directory=True)
(root/'assets').symlink_to(project/'assets',target_is_directory=True)
os.environ['DATABASE_URL']='sqlite:///'+str(root/'test.db');os.environ['STORAGE_ROOT']=str(root/'storage')
from database.connection import init_schema
init_schema()
from database.repositories import users,quotations
uid=users.create(employee_id='PESOURCE',email='source@example.test',full_name='Source tester',role='admin')
from streamlit.testing.v1 import AppTest
result=json.loads((project/'output/pe_vendor_stage1/stp_result.json').read_text())
app=AppTest.from_file(str(project/'app.py'),default_timeout=60)
app.session_state['user_id']=uid;app.session_state['new_q_format']='plant_equipment';app.session_state['new_q_city']='mumbai'
app.session_state['extraction_result']=copy.deepcopy(result);app.session_state['page']='extraction_review'
app.run();assert not app.exception,app.exception
# Step 3: read-only vendor preview, no picking controls.
assert not [b for b in app.button if b.key and b.key.startswith(('pe_vendor_add_','pe_vendor_section_'))]
app.button(key='pe_vendor_back_upload').click().run();assert not app.exception,app.exception
app.button(key='pe_vendor_resume').click().run();assert not app.exception,app.exception
app.button(key='pe_vendor_continue').click().run();assert not app.exception,app.exception
qid=app.session_state['edit_quotation_id']
assert app.session_state['pe_draft']['pe_vendor_document']['source_sha256']==result['pe_vendor_document']['source_sha256']
# Step 4 opens directly after the preview.
assert app.session_state['pe_pick_workspace_qid']==qid and app.session_state['pe_pick_workspace_mode']=='pick'
assert not app.success or 'saved' not in app.success[0].value
blocks=app.session_state['pe_draft']['pe_vendor_document']['blocks']
price=next(b for b in blocks if b['kind']=='table' and any('price table' in reason.lower() for reason in b['lock_reasons']))
app.selectbox(key='pe_pick_inspect').set_value(price['id']).run();assert not app.exception,app.exception
app.checkbox(key='pe_vendor_unlock_'+price['id']).check().run();assert not app.exception,app.exception
assert app.session_state['pe_draft']['pe_vendor_document']['lock_overrides'][price['id']]
heading=next(b for b in blocks if b['kind']=='heading' and not b['detected_locked'] and b.get('section_ids'))
app.selectbox(key='pe_pick_inspect').set_value(heading['id']).run()
app.button(key='pe_vendor_section_'+heading['id']).click().run();assert not app.exception,app.exception
assert app.session_state['pe_draft']['pe_vendor_document']['picked_blocks']
# Back from Pick returns to the vendor preview of the same quotation and Next comes back.
app.button(key='pe_pick_back').click().run();assert not app.exception,app.exception
assert app.session_state['page']=='extraction_review'
app.button(key='pe_vendor_continue').click().run();assert not app.exception,app.exception
assert app.session_state['edit_quotation_id']==qid and app.session_state['pe_pick_workspace_mode']=='pick'
assert app.session_state['pe_draft']['pe_vendor_document']['picked_blocks']
assert quotations.count_quotations()==1
# Next: Edit, then Page 1.
app.button(key='pe_pick_mode').click().run();assert not app.exception,app.exception
assert app.session_state['pe_pick_workspace_mode']=='edit'
app.button(key='pe_pick_mode').click().run();assert not app.exception,app.exception
assert app.session_state['pe_pick_workspace_mode']=='cover'
app.text_input(key='pe_client_name').set_value('Unsaved client input').run();assert not app.exception,app.exception
app.button(key='pe_pick_back').click().run();assert not app.exception,app.exception
assert app.session_state['pe_pick_workspace_mode']=='edit'
app.button(key='pe_flow_nav_cover').click().run();assert not app.exception,app.exception
assert app.text_input(key='pe_client_name').value=='Unsaved client input'
app.text_input(key='pe_quote_no').set_value('701').run()
app.text_input(key='pe_manual_subject_input').set_value('MBBR STP 130 KLD').run()
app.button(key='pe_pick_save').click().run();assert not app.exception,app.exception
assert app.session_state['pe_pick_workspace_qid']==qid and app.session_state['pe_pick_workspace_mode']=='cover'
assert not app.error,[e.value for e in app.error]
from database.repositories import revisions
saved= revisions.get_latest_for_quotation(qid).get_snapshot()
assert saved['pe_vendor_document']['picked_blocks']
assert saved['customer']['company_name']=='Unsaved client input'
assert quotations.count_quotations()==1
app.button(key='pe_pick_mode').click().run();assert not app.exception,app.exception
assert app.session_state['pe_pick_workspace_mode']=='price'
price=next(n for n in app.number_input if n.label=='Unit selling price (₹)')
price.set_value(213000.0).run();assert not app.exception,app.exception
app.checkbox(key='pe_flow_include_commercial').uncheck().run()
app.button(key='pe_flow_nav_agreement').click().run();assert not app.exception,app.exception
app.checkbox(key='pe_flow_include_agreement').uncheck().run()
app.text_input(key='pe_flow_signatory').set_value('Test Signatory').run()
app.button(key='pe_flow_nav_download').click().run();assert not app.exception,app.exception
assert not [b for b in app.button if b.key=='pe_pick_mode']  # Download is the last step
confirm=next(c for c in app.checkbox if c.key.startswith('pe_flow_confirm_'))
confirm.check().run()
assert not app.button(key='pe_flow_export').disabled,[w.value for w in app.warning]
app.button(key='pe_flow_export').click().run();assert not app.exception,app.exception
assert not app.error,[e.value for e in app.error]
prepared=app.session_state['plant_vendor_ready_downloads']['results']
assert prepared['docx']['bytes'].startswith(b'PK') and prepared['pdf']['bytes'].startswith(b'%PDF')
assert prepared['docx']['filename']=='NWTS_26_27_701_Unsaved_client_input.docx'
assert app.session_state['pe_pick_workspace_mode']=='download'
assert quotations.count_quotations()==1
print('PASS: upload → vendor preview → pick → edit → Page 1 → price → agreement → download, with back navigation, unlock persistence and no duplicate quotations')
