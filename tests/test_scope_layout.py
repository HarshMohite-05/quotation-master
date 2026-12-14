import pytest
import json
from unittest.mock import patch

from ai.client import default_ai_client
from services.pe_report_proofreading import apply, review
from services.scope_layout import layout_error, scope_cell_paths


@pytest.fixture(autouse=True)
def no_rate_limit_waits(monkeypatch):
    """Rate-limit retries wait in production; tests should not."""
    monkeypatch.setattr('ai.pe_report_client.time.sleep', lambda seconds: None)


VENDOR = ('Feed pump\nCI / CI, Non clog submersible; Make: Kirloskar / Lubi, Flow-2.5m3/hr@10 mtr head '
          '& 15 mm sludge handling capacity with NRV, Astral Piping')
HOUSE = ('Feed pump\nMake: Kirloskar / Lubi\nType: CI / CI, Non clog submersible\n'
         'Flow: 2.5 m3/h @ 10 mtr head\nCapacity: 15 mm sludge handling capacity\nIncludes: NRV, Astral Piping')


def scope_snapshot(text=VENDOR):
    def cell(column, value):
        return {'column': column, 'text': value,
                'paragraphs': [{'text': line, 'runs': [{'text': line, 'bold': index == 0}]}
                               for index, line in enumerate(value.split('\n'))]}
    table = {'kind': 'table', 'rows': [
        {'cells': [cell(0, 'Sr. No.'), cell(1, 'Equipment Specification'), cell(2, 'Quantity')]},
        {'cells': [cell(0, '2'), cell(1, text), cell(2, '1W + 1S')]},
    ]}
    return {'subject': 'MBBR STP', 'pe_vendor_document': {'picked_blocks': [table]}}


def test_house_style_layout_keeps_every_vendor_word():
    assert layout_error(VENDOR, HOUSE) is None
    assert layout_error('Blower Piping\nMSEP From Blower discharge – Zoloto / Equi.',
                        'Blower Piping\nMake: Zoloto / Equi.\nMOC: MSEP\nFrom Blower discharge') is None


def test_layout_that_drops_adds_or_renames_is_rejected():
    assert 'dropped' in layout_error(VENDOR, HOUSE.replace('\nIncludes: NRV, Astral Piping', ''))
    assert 'added' in layout_error(VENDOR, HOUSE.replace('Lubi', 'Lubi / Equivalent'))
    assert layout_error(VENDOR, HOUSE.replace('2.5', '3.5')) == 'added 3.5'
    assert layout_error(VENDOR, HOUSE.replace('Feed pump', 'Pump')) == 'changed the item name'
    assert layout_error(VENDOR, HOUSE.replace('Type:', 'Warranty:')) == 'used an unexpected label'


def test_only_specification_cells_of_scope_tables_are_laid_out():
    paths = scope_cell_paths(scope_snapshot())
    assert paths == {('pe_vendor_document', 'picked_blocks', 0, 'rows', 1, 'cells', 1, 'text')}
    other = scope_snapshot()
    other['pe_vendor_document']['picked_blocks'][0]['rows'][0]['cells'][1]['text'] = 'Parameter'
    assert not scope_cell_paths(other)


def test_review_lays_out_scope_cells_after_proofreading_and_apply_rebuilds_paragraphs():
    snapshot = scope_snapshot()

    def respond(messages, **kwargs):
        items = json.loads(messages[-1]['content'])
        if isinstance(items, dict):  # the whole-table check
            return True, json.dumps({'serial_numbers': [], 'issues': []}), None
        if 'house style' in messages[0]['content']:
            return True, json.dumps({'cells': [{'id': item['id'], 'text': HOUSE} for item in items]}), None
        return True, json.dumps({'reviewed': [item['id'] for item in items], 'changes': [], 'clarifications': []}), None

    with patch.object(default_ai_client, 'api_key', 'test'), \
            patch.object(default_ai_client, 'chat_completion', side_effect=respond):
        result = review(snapshot)
    assert result['complete'] and result['scope_done'] == result['scope_total'] == 1
    apply(snapshot, result, [change['id'] for change in result['changes']])
    cell = snapshot['pe_vendor_document']['picked_blocks'][0]['rows'][1]['cells'][1]
    assert cell['text'] == HOUSE
    assert [p['text'] for p in cell['paragraphs']] == HOUSE.split('\n')
    assert cell['paragraphs'][0]['runs'][0]['bold'] and not cell['paragraphs'][1]['runs'][0]['bold']


def test_unsafe_layout_keeps_the_proofread_cell():
    snapshot = scope_snapshot()

    def respond(messages, **kwargs):
        items = json.loads(messages[-1]['content'])
        if isinstance(items, dict):  # the whole-table check
            return True, json.dumps({'serial_numbers': [], 'issues': []}), None
        if 'house style' in messages[0]['content']:
            return True, json.dumps({'cells': [{'id': item['id'], 'text': 'Feed pump\nMake: Kirloskar'} for item in items]}), None
        return True, json.dumps({'reviewed': [item['id'] for item in items], 'changes': [], 'clarifications': []}), None

    with patch.object(default_ai_client, 'api_key', 'test'), \
            patch.object(default_ai_client, 'chat_completion', side_effect=respond):
        result = review(snapshot)
    # Only the table check's Sr. No. fix (the sample starts at 2) remains.
    assert result['complete'] and [c['corrected'] for c in result['changes']] == ['1']
    assert any('table layout was not used' in warning for warning in result['warnings'])


def test_rate_limit_is_retried_and_empty_quota_is_reported():
    from ai.pe_report_client import complete
    limited = (False, 'AI suggestions are currently unavailable (Status 429).',
               json.dumps({'error': {'code': 'rate_limit_exceeded'}}))
    with patch.object(default_ai_client, 'chat_completion', side_effect=[limited, (True, '{}', None)]) as api:
        assert complete([{'role': 'user', 'content': 'x'}]) == (True, '{}', None)
    assert api.call_count == 2
    no_credit = (False, 'AI suggestions are currently unavailable (Status 429).',
                 json.dumps({'error': {'code': 'insufficient_quota', 'type': 'insufficient_quota'}}))
    with patch.object(default_ai_client, 'chat_completion', return_value=no_credit) as api:
        ok, content, _ = complete([{'role': 'user', 'content': 'x'}])
    assert not ok and 'no credit left' in content and api.call_count == 1
