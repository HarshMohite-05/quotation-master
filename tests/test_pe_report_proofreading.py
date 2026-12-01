import copy,json
from unittest.mock import patch
import pytest
from services.pe_report_proofreading import review,apply,fields
from ai.client import default_ai_client


def sample():
    return {'subject':'RO Plant','introduction':'We present teh proposal.','pe_vendor_document':{'picked_blocks':[{'id':'p','kind':'paragraph','text':'Supply teh pump.','runs':[{'text':'Supply teh pump.','bold':True}]}]},'agreement_terms':[{'title':'Force Measures','text':'Delivery are delayed.','selected':True}]}


def test_proposals_do_not_mutate_report_and_only_selected_are_accepted():
    snapshot=sample();before=copy.deepcopy(snapshot)
    entries=fields(snapshot)
    proposal=[{'id':e['id'],'corrected':e['text'].replace('teh','the')} for e in entries if 'teh' in e['text']]
    with patch.object(default_ai_client,'api_key','test'),patch.object(default_ai_client,'chat_completion',return_value=(True,json.dumps({'changes':proposal}),None)):
        result=review(snapshot)
    assert result['success'] and snapshot==before
    selected=next(c['id'] for c in result['changes'] if c['path']==['introduction'])
    apply(snapshot,result,[selected])
    assert snapshot['introduction']=='We present the proposal.'
    assert snapshot['pe_passage_edited']
    assert snapshot['pe_vendor_document']==before['pe_vendor_document']
    with pytest.raises(ValueError,match='changed'):apply(snapshot,result,[selected])


def test_numeric_changes_are_rejected_and_content_unchanged():
    snapshot=sample();snapshot['introduction']='Supply 10 pumps.';before=copy.deepcopy(snapshot)
    cid=next(e['id'] for e in fields(snapshot) if e['path']==['introduction'])
    with patch.object(default_ai_client,'api_key','test'),patch.object(default_ai_client,'chat_completion',return_value=(True,json.dumps({'changes':[{'id':cid,'corrected':'Supply 100 pumps.'}]}),None)):
        result=review(snapshot)
        assert result['success'] and not result['changes']
        assert any('changed numbers' in warning for warning in result['warnings'])
    assert snapshot==before


def test_one_unsafe_suggestion_does_not_discard_safe_corrections():
    snapshot=sample();snapshot['subject']='RO Plant 10 m3/hr'
    entries=fields(snapshot)
    ids={tuple(e['path']):e['id'] for e in entries}
    changes=[{'id':int(ids[('introduction',)]),'corrected':'We present the proposal.'},{'id':ids[('subject',)],'corrected':'RO Plant 100 m3/hr'}]
    with patch.object(default_ai_client,'api_key','test'),patch.object(default_ai_client,'chat_completion',return_value=(True,json.dumps({'changes':changes}),None)):
        result=review(snapshot)
    assert result['success'] and len(result['changes'])==1 and result['warnings']
    assert result['changes'][0]['path']==['introduction']
    apply(snapshot,result,[result['changes'][0]['id']])
    assert snapshot['subject']=='RO Plant 10 m3/hr'


def test_provider_error_is_visible_instead_of_generic_validation_failure():
    snapshot=sample()
    with patch.object(default_ai_client,'api_key','test'),patch.object(default_ai_client,'chat_completion',return_value=(False,'AI authentication failed.', 'invalid_api_key')):
        result=review(snapshot)
    assert not result['success'] and 'AI authentication failed.' in result['message']


def test_provider_json_400_retries_without_forced_json_mode():
    snapshot=sample()
    cid=next(e['id'] for e in fields(snapshot) if e['path']==['introduction'])
    rejected=(False,'AI suggestions are currently unavailable (Status 400).',json.dumps({'error':{'code':'json_validate_failed','message':'Failed to generate JSON.'}}))
    accepted=(True,json.dumps({'changes':[{'id':cid,'corrected':'We present the proposal.'}]}),None)
    with patch.object(default_ai_client,'api_key','test'),patch.object(default_ai_client,'chat_completion',side_effect=[rejected,accepted]) as call:
        result=review(snapshot)
    assert result['success'] and len(result['changes'])==1
    assert call.call_count==2 and 'response_format' not in call.call_args.kwargs
    assert snapshot['introduction']=='We present teh proposal.'
