import copy
import json
from unittest.mock import patch

import pytest

from ai.client import default_ai_client
from services.pe_report_proofreading import apply, review


@pytest.fixture(autouse=True)
def no_rate_limit_waits(monkeypatch):
    """Rate-limit retries wait in production; tests should not."""
    monkeypatch.setattr('ai.pe_report_client.time.sleep', lambda seconds: None)



def sample():
    return {
        'subject': 'RO Plant',
        'introduction': 'We present teh proposal.',
        'pe_vendor_document': {'picked_blocks': [
            {'id': 'p', 'kind': 'paragraph', 'text': 'Supply the pump.',
             'runs': [{'text': 'Supply the pump.', 'bold': True}]},
        ]},
        'agreement_terms': [{'title': 'Delivery', 'text': 'Delivery are delayed.', 'selected': True}],
    }


def passages(messages):
    return json.loads(messages[-1]['content'])


def ai_response(messages, replacements=None, issues=None):
    batch = passages(messages)
    if isinstance(batch, dict):  # a whole-table check
        return True, json.dumps({'serial_numbers': [], 'issues': []}), None
    replacements = replacements or {}
    issues = issues or {}
    return True, json.dumps({
        'reviewed': [item['id'] for item in batch],
        'changes': [{'id': item['id'], 'corrected': replacements[item['text']]}
                    for item in batch if item['text'] in replacements],
        'clarifications': [{'id': item['id'], 'issue': issues[item['text']]}
                           for item in batch if item['text'] in issues],
    }), None


def test_proposals_do_not_mutate_report_and_only_selected_are_accepted():
    snapshot = sample()
    before = copy.deepcopy(snapshot)
    with patch.object(default_ai_client, 'api_key', 'test'), patch.object(
        default_ai_client, 'chat_completion',
        side_effect=lambda messages, **kwargs: ai_response(messages, {'Delivery are delayed.': 'Delivery is delayed.'}),
    ):
        result = review(snapshot)
    assert result['complete'] and snapshot == before and len(result['changes']) == 2
    selected = next(c['id'] for c in result['changes'] if c['path'] == ['introduction'])
    apply(snapshot, result, [selected])
    assert snapshot['introduction'] == 'We present the proposal.'
    assert snapshot['pe_passage_edited']
    assert snapshot['agreement_terms'] == before['agreement_terms']
    with pytest.raises(ValueError, match='changed'):
        apply(snapshot, result, [selected])


def test_unsafe_line_does_not_discard_spelling_in_the_same_cell():
    snapshot = sample()
    cell = {
        'column': 0, 'text': 'Feed pupm\nMake: Actual\nSupply 10 pumps.',
        'paragraphs': [{'text': text, 'runs': [{'text': text}]} for text in
                       ('Feed pupm', 'Make: Actual', 'Supply 10 pumps.')],
    }
    snapshot['pe_vendor_document']['picked_blocks'] = [{'kind': 'table', 'rows': [{'cells': [cell]}]}]
    with patch.object(default_ai_client, 'api_key', 'test'), patch.object(
        default_ai_client, 'chat_completion', side_effect=lambda messages, **kwargs: ai_response(
            messages, {'Supply 10 pumps.': 'Supply 100 pumps.', 'Make: Actual': 'Make: Other'}),
    ):
        result = review(snapshot)
    assert result['complete']
    assert any('changed numbers' in warning for warning in result['warnings'])
    assert any('changed a brand' in warning for warning in result['warnings'])
    apply(snapshot, result, [change['id'] for change in result['changes']])
    assert cell['text'] == 'Feed pump\nMake: Actual\nSupply 10 pumps.'
    assert cell['paragraphs'][0]['runs'][0]['text'] == 'Feed pump'


def test_provider_error_keeps_local_spelling_corrections_and_reports_coverage():
    snapshot = sample()
    with patch.object(default_ai_client, 'api_key', 'test'), patch.object(
        default_ai_client, 'chat_completion', return_value=(False, 'AI authentication failed.', 'invalid_api_key'),
    ):
        result = review(snapshot)
    assert not result['complete'] and not result['reviewed']
    assert 'AI authentication failed.' in result['warnings']
    assert result['changes'][0]['corrected'] == 'We present the proposal.'


def test_provider_json_400_retries_without_forced_json_mode():
    snapshot = sample()
    rejected = (False, 'AI unavailable (Status 400).', json.dumps({'error': {'code': 'json_validate_failed'}}))
    def respond(messages, **kwargs):
        return rejected if 'response_format' in kwargs else ai_response(messages)
    with patch.object(default_ai_client, 'api_key', 'test'), patch.object(
        default_ai_client, 'chat_completion', side_effect=respond,
    ) as call:
        result = review(snapshot)
    assert result['complete']
    assert call.call_count == 2 and 'response_format' not in call.call_args.kwargs


def test_rate_limited_review_resumes_from_cover_through_nested_tables_and_final_terms():
    snapshot = sample()
    nested = {'rows': [{'cells': [{'column': 0, 'text': 'filtre element'}]}]}
    root = {'kind': 'table', 'rows': [{'cells': [{'column': 0, 'text': 'Equipment', 'tables': [nested]}]}]}
    snapshot['pe_vendor_document']['picked_blocks'] = [
        {'kind': 'paragraph', 'text': f'Technical paragraph {index}'} for index in range(35)
    ] + [root]
    snapshot['pricing_items'] = [{'description': 'Price for supply'}]
    snapshot['commercial_terms'] = [{'title': 'Payment', 'text': 'Payment due upon delivery'}]
    snapshot['scope'] = {'installation_commissioning': 'Install at the plant'}
    replacements = {'filtre element': 'filter element', 'Delivery are delayed.': 'Delivery is delayed.'}
    received = []

    def respond(messages, **kwargs):
        batch = passages(messages)
        if isinstance(batch, list):
            received.extend(item['text'] for item in batch)
        return ai_response(messages, replacements)

    limited = (False, 'AI temporarily unavailable (Status 429).', '')
    with patch.object(default_ai_client, 'api_key', 'test'), patch.object(default_ai_client, 'chat_completion') as api:
        def first_pass(messages, **kwargs):
            return respond(messages) if api.call_count == 1 else limited
        api.side_effect = first_pass
        partial = review(snapshot)
        assert len(partial['reviewed']) == 10 and not partial['complete']
        api.side_effect = respond
        complete = review(snapshot, previous=partial)
    assert complete['complete']
    assert received.count('RO Plant') == 1
    assert received[-1] == 'Delivery are delayed.'
    assert 'Price for supply' in received and 'Install at the plant' in received
    apply(snapshot, complete, [change['id'] for change in complete['changes']])
    assert nested['rows'][0]['cells'][0]['text'] == 'filter element'
    assert nested['text'] == 'filter element'
    assert snapshot['agreement_terms'][0]['text'] == 'Delivery is delayed.'


def test_truncated_response_retries_with_smaller_batches():
    sent = []
    def respond(messages, **kwargs):
        batch = passages(messages)
        if isinstance(batch, dict):
            return ai_response(messages)
        sent.append(len(batch))
        if len(batch) > 2:
            return False, 'Truncated', 'response_truncated'
        return ai_response(messages)
    with patch.object(default_ai_client, 'api_key', 'test'), patch.object(
        default_ai_client, 'chat_completion', side_effect=respond,
    ):
        result = review(sample())
    assert result['complete'] and sent[0] > 2
