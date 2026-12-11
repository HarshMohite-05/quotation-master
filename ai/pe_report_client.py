"""Plant-only JSON review requests with a fallback for provider JSON-mode rejection."""
import json
import time
from ai.client import default_ai_client


def _error(reason):
    try:
        payload=json.loads(reason or '{}')
        error=payload.get('error',{}) if isinstance(payload,dict) else {}
    except (ValueError,TypeError):error={}
    if not isinstance(error,dict):error={}
    return str(error.get('code') or error.get('type') or ''),str(error.get('message') or '')


def complete(messages, retry_waits=(10, 30)):
    args={'temperature':0,'max_tokens':8192,'response_format':{'type':'json_object'}}
    ok,content,reason=default_ai_client.chat_completion(messages,**args)
    # A short rate limit clears by itself: wait and retry before giving up.
    for wait in retry_waits:
        if ok or 'Status 429' not in content or _error(reason)[0]=='insufficient_quota':break
        time.sleep(wait)
        ok,content,reason=default_ai_client.chat_completion(messages,**args)
    if ok:return ok,content,reason
    code,message=_error(reason)
    if code in {'json_validate_failed','json_schema_failed'} or ('Status 400' in content and 'json' in message.lower()):
        # Keep the JSON instruction, but let our own parser/guards validate the result.
        ok,content,reason=default_ai_client.chat_completion(messages,temperature=0,max_tokens=8192)
        if ok:return ok,content,reason
    if not ok and 'Status 429' in content:
        if code=='insufficient_quota':
            content=('The OpenAI API key has no credit left (429 insufficient_quota). Add credit to the '
                     'OpenAI account, or put the new key in the app\'s Secrets, then continue the review.')
        else:
            content='AI rate limit reached (429). Wait a few minutes, then continue the review.'
    if not ok and 'Status 400' in content:
        if code:content=f'AI provider rejected the review request ({code}). Please try again.'
        else:content='AI provider rejected the review request (400). Please try again; the quotation is unchanged.'
    return ok,content,reason
