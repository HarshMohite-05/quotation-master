"""Plant-only JSON review requests with a fallback for provider JSON-mode rejection."""
import json
from ai.client import default_ai_client


def complete(messages):
    args={'temperature':0,'max_tokens':2000,'response_format':{'type':'json_object'}}
    ok,content,reason=default_ai_client.chat_completion(messages,**args)
    if ok:return ok,content,reason
    error={}
    try:
        payload=json.loads(reason or '{}')
        error=payload.get('error',{}) if isinstance(payload,dict) else {}
    except (ValueError,TypeError):pass
    code=error.get('code','') if isinstance(error,dict) else ''
    message=error.get('message','') if isinstance(error,dict) else ''
    if code in {'json_validate_failed','json_schema_failed'} or ('Status 400' in content and 'json' in message.lower()):
        # Keep the JSON instruction, but let our own parser/guards validate the result.
        ok,content,reason=default_ai_client.chat_completion(messages,temperature=0,max_tokens=2000)
        if ok:return ok,content,reason
    if not ok and 'Status 429' in content:
        content='AI rate limit reached (429). Wait a few minutes and check again. The quotation is unchanged.'
    if not ok and 'Status 400' in content:
        if code:content=f'AI provider rejected the review request ({code}). Please try again.'
        else:content='AI provider rejected the review request (400). Please try again; the quotation is unchanged.'
    return ok,content,reason
