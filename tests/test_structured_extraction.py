from ai import structured_extraction as module


class Client:
    is_available = True
    model = 'openai/gpt-oss-20b'

    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def chat_completion(self, messages, **options):
        self.calls.append(options)
        return next(self.responses)


def test_truncated_response_retries(monkeypatch):
    client = Client([(False, 'Response limit', 'response_truncated'),
                     (True, '{"equipment_list":[{"quantity":2}]}', None)])
    monkeypatch.setattr(module, 'default_ai_client', client)
    data, message = module.extract_with_ai_diagnostics('Pump quantity 2')
    assert data['equipment_list'][0]['quantity'] == 2
    assert len(client.calls) == 2
    assert client.calls[0]['max_tokens'] == 6000
    assert client.calls[0]['reasoning_effort'] == 'low'


def test_auth_failure_is_explained_without_retry(monkeypatch):
    client = Client([(False, 'AI authentication failed.', 'invalid_api_key')])
    monkeypatch.setattr(module, 'default_ai_client', client)
    data, message = module.extract_with_ai_diagnostics('Pump quantity 2')
    assert data is None
    assert 'authentication failed' in message
    assert len(client.calls) == 1


def test_invented_numbers_still_rejected(monkeypatch):
    client = Client([(True, '{"equipment_list":[{"quantity":99}]}', None)] * 2)
    monkeypatch.setattr(module, 'default_ai_client', client)
    data, message = module.extract_with_ai_diagnostics('Pump quantity 2')
    assert data is None
    assert 'numeric values absent' in message


def test_malformed_response_retries(monkeypatch):
    client = Client([(True, '{}', None), (True, '{"equipment_list":[]}', None)])
    monkeypatch.setattr(module, 'default_ai_client', client)
    assert module.extract_with_ai_assistance('Pump') == {'equipment_list': []}
