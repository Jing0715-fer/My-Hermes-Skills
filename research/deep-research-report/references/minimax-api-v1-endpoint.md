# MiniMax API Endpoint — /v1 Required (2026-06+)

**Critical**: The MiniMax API endpoint changed. All calls must use `/v1` suffix:

```
https://api.minimaxi.com/anthropic/v1   ✅ CORRECT
https://api.minimaxi.com/anthropic       ❌ RETURNS HTTP 404
```

Without `/v1`, every API call silently returns 404 — no error, no data, nothing.

## Working urllib pattern

```python
API_BASE = "https://api.minimaxi.com/anthropic/v1"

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

## Working Anthropic SDK pattern

```python
from anthropic import Anthropic
client = Anthropic(
    api_key=api_key,
    base_url="https://api.minimaxi.com/anthropic/v1"  # /v1 required
)
# Use client.beta.messages.create() — returns TextBlock not ThinkingBlock
response = client.beta.messages.create(
    model="MiniMax-M2.7",
    max_tokens=4000,
    messages=[{"role": "user", "content": prompt}]
)
cn = next((b.text for b in response.content if b.type == "text"), None)
```

## Discovered: 2026-05-28

43/49 translation failures traced to missing `/v1` suffix.