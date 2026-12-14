import json
from unittest.mock import patch

from ai.client import default_ai_client
from services.pe_report_proofreading import apply, review
from services.table_check import check_serials, local_serials


def cell(column, text):
    return {'column': column, 'text': text, 'paragraphs': [{'text': text, 'runs': [{'text': text, 'bold': False}]}]}


def scope_table(serials):
    rows = [{'cells': [cell(0, 'Sr. No.'), cell(1, 'Equipment Technical Specifications'), cell(2, 'Quantity')]}]
    for index, serial in enumerate(serials):
        rows.append({'cells': [cell(0, serial), cell(1, f'Feed pump {index}\nMake: Kirloskar'), cell(2, '1 No.')]})
    return {'kind': 'table', 'rows': rows}


def snapshot(block):
    return {'subject': 'STP', 'pe_vendor_document': {'picked_blocks': [
        {'kind': 'heading', 'text': 'Scope of Supply'}, block]}}


def respond(table_answer):
    def answer(messages, **kwargs):
        sent = json.loads(messages[-1]['content'])
        if isinstance(sent, dict):
            return True, json.dumps(table_answer(sent)), None
        return True, json.dumps({'reviewed': [item['id'] for item in sent], 'changes': [], 'clarifications': []}), None
    return answer


def test_broken_plain_sequence_is_renumbered_locally():
    assert local_serials(scope_table(['1', '2', '2', '5'])) == {3: '3', 4: '4'}
    assert local_serials(scope_table(['1.', '2.', '3.'])) == {}
    assert local_serials(scope_table(['1', '1.1', '2'])) == {}


def test_ai_serials_must_be_valid_and_sequential():
    block = scope_table(['1', '3', '4'])
    assert check_serials(block, [{'row': 2, 'corrected': '2'}, {'row': 3, 'corrected': '3'}]) == ({2: '2', 3: '3'}, None)
    assert check_serials(block, [{'row': 2, 'corrected': '7'}])[1]
    assert check_serials(block, [{'row': 0, 'corrected': '1'}])[1]  # the header row
    assert check_serials(block, [{'row': 2, 'corrected': 'Feed pump'}])[1]


def test_review_sends_whole_table_and_proposes_serials_and_issues():
    block = scope_table(['1', '2', '2', ''])
    data = snapshot(block)
    seen = []

    def table_answer(sent):
        seen.append(sent)
        return {'serial_numbers': [{'row': 3, 'corrected': '3'}, {'row': 4, 'corrected': '4'}],
                'issues': [{'row': 2, 'issue': 'Feed pump 1 has no flow or head.', 'suggestion': 'Ask the vendor for flow and head.'}]}

    with patch.object(default_ai_client, 'api_key', 'test'), patch.object(
            default_ai_client, 'chat_completion', side_effect=respond(table_answer)):
        result = review(data)
    assert seen[0]['serial_column'] == 0 and seen[0]['caption'] == 'Scope of Supply'
    assert seen[0]['rows'][3] == ['2', 'Feed pump 2\nMake: Kirloskar', '1 No.']
    assert result['complete'] and result['tables_done'] == result['tables_total'] == 1
    assert result['table_issues'] == [{'label': 'Technical table 2, row 3', 'issue': 'Feed pump 1 has no flow or head.',
                                       'suggestion': 'Ask the vendor for flow and head.'}]
    serials = [change for change in result['changes'] if change['id'].startswith('sr:')]
    assert [(change['text'], change['corrected']) for change in serials] == [('2', '3'), ('', '4')]
    apply(data, result, [change['id'] for change in serials])
    assert [row['cells'][0]['text'] for row in block['rows'][1:]] == ['1', '2', '3', '4']
    assert block['rows'][3]['cells'][0]['paragraphs'][0]['runs'][0]['text'] == '3'


def test_ai_that_misses_a_broken_sequence_still_gets_it_fixed():
    data = snapshot(scope_table(['1', '2', '5']))
    with patch.object(default_ai_client, 'api_key', 'test'), patch.object(
            default_ai_client, 'chat_completion', side_effect=respond(lambda sent: {'serial_numbers': [], 'issues': []})):
        result = review(data)
    assert [change['corrected'] for change in result['changes'] if change['id'].startswith('sr:')] == ['3']


def test_unavailable_ai_still_renumbers_but_is_not_complete():
    data = snapshot(scope_table(['1', '3']))
    with patch.object(default_ai_client, 'api_key', 'test'), patch.object(
            default_ai_client, 'chat_completion', return_value=(False, 'AI authentication failed.', 'invalid_api_key')):
        result = review(data)
    assert not result['complete'] and result['tables_done'] == 0
    assert [change['corrected'] for change in result['changes'] if change['id'].startswith('sr:')] == ['2']
