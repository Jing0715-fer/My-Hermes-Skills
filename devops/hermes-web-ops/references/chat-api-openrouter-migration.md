# Chat API: Migration from z-ai-web-dev-sdk to Direct OpenRouter Fetch

## Symptoms of the Problem

When the chat UI always returns:
> "I'm Hermes, your AI assistant. I encountered an issue connecting to the language model service..."
> "To get started, please configure your API key..."

This means the chat API is catching an error from `z-ai-web-dev-sdk` and returning a fallback response.

## Root Cause

`z-ai-web-dev-sdk` (`ZAI.create()` + `zai.chat.completions.create()`) is an internal development SDK that works in some environments but **fails in production** (the package exists but runtime throws). When the SDK throws, the catch block returns a static fallback message instead of calling any LLM.

## How to Verify

```bash
# Test the chat API directly
curl -s -X POST http://localhost:3010/api/chat \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"hi"}]}' | head -5
```

If the response is JSON with an error message about "connecting to the language model" instead of an SSE stream, you've confirmed the SDK failure.

## The Fix: Direct OpenRouter Fetch

Replace the entire `/api/chat/route.ts` with direct `fetch()` to OpenRouter's REST API:

### Key Implementation Details

1. **Read API key from `~/.hermes/.env`** — Server-side Node.js `readFileSync` works fine (not blocked by tool permissions)

2. **Read model from `~/.hermes/config.yaml`** — Extract `model.default` value

3. **Use real SSE streaming** (`stream: true`) — Not simulated streaming

4. **Frontend must handle SSE** — `chat-panel.tsx` must parse `data:` lines and accumulate content

## Common Pitfalls

1. **Don't use non-streaming + simulated streaming** — Causes all timestamps to show the same value
2. **Don't read `.env` from client-side** — API keys must stay server-side
3. **Don't use z-ai-web-dev-sdk** — Production-incompatible, always fails silently
4. **Don't forget the `[DONE]` sentinel** — OpenRouter sends `data: [DONE]` at end of stream
5. **Content-Type must be `text/event-stream`** — For proper SSE parsing

## Verification

After deploying the fix:
```bash
curl -s -X POST http://localhost:3010/api/chat \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"Say hello in 5 words"}]}'
```

Expected: A stream of `data: {"content":"..."}` lines ending with `data: [DONE]`.
