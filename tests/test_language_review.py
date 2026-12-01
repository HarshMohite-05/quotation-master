import ai.language_review as review


def test_preserves_values_and_restores_their_exact_format(monkeypatch):
    class Client:
        is_available = True
        def chat_completion(self, messages, **kwargs):
            source = messages[1]['content'].split('"""')[1]
            return True, source.replace('we supplies', 'We supply') + '\nSummary of Changes: Corrected grammar.', None
    monkeypatch.setattr(review, 'default_ai_client', Client())
    original = 'we supplies 1,80,000/- pump with 18% GST, 130 KLD and Schneider model AB-120.'
    result = review.improve_quotation_language(original)
    assert result['success']
    assert result['suggested'] == original.replace('we supplies', 'We supply')
    assert '[[NWTS_' not in result['suggested']


def test_retries_once_when_model_changes_protected_markers(monkeypatch):
    class Client:
        is_available = True
        calls = 0
        def chat_completion(self, messages, **kwargs):
            self.calls += 1
            source = messages[1]['content'].split('"""')[1]
            return True, ('Capacity 140 KLD' if self.calls == 1 else source), None
    client = Client()
    monkeypatch.setattr(review, 'default_ai_client', client)
    result = review.improve_quotation_language('Capacity 130 KLD')
    assert result['success'] and result['suggested'] == 'Capacity 130 KLD'
    assert client.calls == 2


def test_rejects_added_values_even_if_markers_are_preserved(monkeypatch):
    class Client:
        is_available = True
        def chat_completion(self, messages, **kwargs):
            return True, messages[1]['content'].split('"""')[1] + ' Warranty 12 months.', None
    monkeypatch.setattr(review, 'default_ai_client', Client())
    assert not review.improve_quotation_language('Supply 130 KLD plant')['success']
