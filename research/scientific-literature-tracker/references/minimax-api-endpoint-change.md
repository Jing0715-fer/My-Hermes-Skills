# MiniMax API Endpoint Change — Critical (2026-06)

## The Problem

All MiniMax API calls started returning **HTTP 404** silently (no error message, no response body) after a backend update.

## Root Cause

The endpoint changed from:
```
https://api.minimaxi.com/anthropic
```
to:
```
https://api.minimaxi.com/anthropic/v1
```

The `/v1` path suffix is now **mandatory**.

## Verified Working Patterns

### Direct HTTP (urllib) — CONFIRMED WORKING
```python
API_BASE = "https://api.minimaxi.com/anthropic/v1"  # MUST include /v1

payload = {"model": "MiniMax-M2.7-32K", "max_tokens": 1024,
           "messages": [{"role": "user", "content": prompt}]}
data = json.dumps(payload).encode('utf-8')
req = urllib.request.Request(
    f"{API_BASE}/messages",
    data=data,
    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    method="POST"
)
with urllib.request.urlopen(req, timeout=30) as resp:
    result = json.loads(resp.read())
    for block in result['content']:
        if block.get('type') == 'text':
            return block['text'].strip()
```

### Anthropic Python SDK
```python
from anthropic import Anthropic
client = Anthropic(
    api_key=api_key,
    base_url="https://api.minimaxi.com/anthropic/v1"  # MUST include /v1
)
# Use client.beta.messages.create() for translation (returns TextBlock not ThinkingBlock)
response = client.beta.messages.create(
    model="MiniMax-M2.7",
    max_tokens=4000,
    messages=[{"role": "user", "content": prompt}]
)
```

## Symptoms of the Bug

| Symptom | Cause |
|---------|-------|
| `HTTP Error 404: 404 Page not found` on all MiniMax calls | Missing `/v1` in endpoint |
| 43/49 translations failed (all returned empty/gibberish) | API returned 404, no translation done |
| `resp.content[0].text.strip()` returns garbage or API error page | 404 page returned as "response" |

## Session Data

- Date discovered: 2026-05-28
- Affected scripts: `/tmp/translate_49.py`, `/tmp/full_pipeline.py`, all MiniMax API calls
- Total papers affected: 43 of 49 (in weekly report generation)
- Recovery: re-ran with correct `/v1` endpoint, all 43 failed papers recovered