# MiniMax API Reference (Updated 2026-05-21)

## Correct API Configuration

**CRITICAL (2026-05-21)**: MiniMax-M2.7 returns `ThinkingBlock` via `client.messages.create()` but `TextBlock` via `client.beta.messages.create()`. **Always use beta endpoint for translation.**

**API key loading**: In cron/agent context, environment variables from `~/.hermes/.env` are NOT automatically loaded into `os.environ`. Read the file directly:

```python
import anthropic, os

env_vars = {}
with open('/Users/lijing/.hermes/.env') as f:
    for line in f:
        line = line.strip()
        if '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            env_vars[k] = v

client = anthropic.Anthropic(
    api_key=env_vars.get('MINIMAX_API_KEY'),  # NOT os.environ.get()
    base_url="https://api.minimaxi.com/anthropic"  # REQUIRED
)

# ✅ Use beta.messages.create() — standard endpoint returns ThinkingBlock, not TextBlock
response = client.beta.messages.create(
    model="MiniMax-M2.7",
    max_tokens=4000,
    system="You are a professional scientific translator. Translate English abstracts to Chinese accurately. Output ONLY Chinese translation.",
    messages=[{"role": "user", "content": [{"type": "text", "text": abstract_english}]}]
)

cn_text = None
for block in response.content:
    if block.type == "text":
        cn_text = block.text.strip()
        break
```

## Common Errors

| Error | Cause | Solution |
|-------|-------|----------|
| `ThinkingBlock has no attribute 'text'` | Using `client.messages.create()` instead of `client.beta.messages.create()` | Switch to `client.beta.messages.create()` |
| `403 Forbidden` | Missing `base_url` | Add `base_url="https://api.minimaxi.com/anthropic"` |
| `"Could not resolve authentication method"` | API key not loaded (env var empty in cron context) | Read from `~/.hermes/.env` directly |
| `PermissionDeniedError` | API key valid but blocked internally | Check if internal API calls are permitted |
| `insufficient balance` | Account balance issue | Verify `base_url` is correct; chat works = balance is fine |

## Translation Completeness Check

```python
def is_translation_complete(en_text, cn_text, threshold=0.25):
    """Check if Chinese translation is complete"""
    if not en_text or not cn_text:
        return False
    return len(cn_text) >= len(en_text) * threshold

# Complete: cn_len >= 25% of en_len
# Incomplete: cn_len < 25% of en_len → retry
```

## Retry Strategy

1. Batch translations (≤10 per batch to avoid timeout — MiniMax-M2.7 is slow)
2. If single abstract too long (>3000 chars), split at sentence boundary before midpoint
3. Max 2 retries per incomplete translation
4. If all retries fail: save with English-only + note
5. **Save progress after each batch** — timeout kills mid-batch; without save, all progress is lost

## Performance Notes (2026-05-21)

- Translation of 76 abstracts at 0.5s delay takes ~6-8 minutes total
- `execute_code` has 300s timeout — break into chunks of ~10-15 papers
- MiniMax-M2.7 is slower than standard GPT models; budget extra time

## Fallback

If MiniMax API unavailable: use current conversation to translate (works reliably but requires manual copy-paste).
