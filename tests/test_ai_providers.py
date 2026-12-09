from unittest.mock import patch, Mock
from ai.client import AIClient


def test_gemini_uses_google_endpoint_and_its_configured_model():
    client=AIClient(api_key='test-key',model='test-gemini-model',provider='gemini')
    response=Mock(status_code=200)
    response.json.return_value={'choices':[{'message':{'content':'{}'},'finish_reason':'stop'}]}
    with patch('ai.client.requests.post',return_value=response) as post:
        assert client.chat_completion([{'role':'user','content':'Check spelling'}],response_format={'type':'json_object'})==(True,'{}',None)
    assert post.call_args.args[0]=='https://generativelanguage.googleapis.com/v1beta/openai/chat/completions'
    assert post.call_args.kwargs['json']['model']=='test-gemini-model'
    assert post.call_args.kwargs['headers']['Authorization']=='Bearer test-key'


def test_groq_endpoint_is_preserved():
    assert AIClient(api_key='test',provider='groq').base_url=='https://api.groq.com/openai/v1'


def test_gemini_authentication_error_names_the_correct_secret():
    response=Mock(status_code=401)
    with patch('ai.client.requests.post',return_value=response):
        result=AIClient(api_key='invalid',provider='gemini').chat_completion([])
    assert not result[0] and 'GEMINI_API_KEY' in result[1]


def test_explicit_empty_key_does_not_use_another_provider_key():
    assert not AIClient(api_key='',provider='gemini').is_available


def test_openai_uses_openai_endpoint_and_completion_token_limit():
    client=AIClient(api_key='test-key',model='gpt-6-luna',provider='openai')
    response=Mock(status_code=200)
    response.json.return_value={'choices':[{'message':{'content':'{}'},'finish_reason':'stop'}]}
    with patch('ai.client.requests.post',return_value=response) as post:
        assert client.chat_completion([{'role':'user','content':'Check spelling'}],max_tokens=900,reasoning_effort='low')==(True,'{}',None)
    assert post.call_args.args[0]=='https://api.openai.com/v1/chat/completions'
    payload=post.call_args.kwargs['json']
    assert payload['model']=='gpt-6-luna' and payload['max_completion_tokens']==900
    assert 'max_tokens' not in payload and 'temperature' not in payload
    assert payload['reasoning_effort']=='low'


def test_openai_authentication_error_names_the_correct_secret():
    with patch('ai.client.requests.post',return_value=Mock(status_code=401)):
        result=AIClient(api_key='invalid',provider='openai').chat_completion([])
    assert not result[0] and 'OPENAI_API_KEY' in result[1]


def test_openai_defaults_to_low_reasoning_effort():
    response=Mock(status_code=200)
    response.json.return_value={'choices':[{'message':{'content':'{}'},'finish_reason':'stop'}]}
    with patch('ai.client.requests.post',return_value=response) as post:
        AIClient(api_key='k',model='gpt-6-luna',provider='openai').chat_completion([])
    assert post.call_args.kwargs['json']['reasoning_effort']=='low'
