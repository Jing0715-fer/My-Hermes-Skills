# Streaming & Timestamp Patterns in hermes-web

## Problem: Fake Streaming

The original `/api/chat/route.ts` used **fake streaming** — it called the LLM non-streamingly, got the complete response, then split it into words and sent them via `setInterval`:

```typescript
// ❌ ANTI-PATTERN: Fake streaming
const completion = await client.chat.completions.create({ messages, thinking: { type: 'disabled' } })
const responseContent = completion.choices?.[0]?.message?.content || ''
const words = responseContent.split(' ')
let i = 0
const interval = setInterval(() => {
  if (i < words.length) {
    controller.enqueue(encoder.encode(`data: ${JSON.stringify({ content: words[i] })}\n\n`))
    i++
  } else {
    controller.enqueue(encoder.encode('data: [DONE]\n\n'))
    controller.close()
    clearInterval(interval)
  }
}, 20)
```

**Symptom**: User waits for the entire LLM response to generate before seeing any output. Feels like the chat is "stuck" and then suddenly dumps all text at once.

## Fix: Real SSE Streaming

```typescript
// ✅ CORRECT: Real streaming
const stream = await client.chat.completions.create({
  messages,
  thinking: { type: 'disabled' },
  stream: true,  // ← key difference
})

const encoder = new TextEncoder()
const readableStream = new ReadableStream({
  async start(controller) {
    try {
      for await (const chunk of stream) {
        const content = chunk.choices?.[0]?.delta?.content
        if (content) {
          controller.enqueue(encoder.encode(`data: ${JSON.stringify({ content })}\n\n`))
        }
      }
      controller.enqueue(encoder.encode('data: [DONE]\n\n'))
      controller.close()
    } catch (err) {
      controller.enqueue(encoder.encode(`data: ${JSON.stringify({ content: '\n\n[Error: stream interrupted]' })}\n\n`))
      controller.enqueue(encoder.encode('data: [DONE]\n\n'))
      controller.close()
    }
  },
})
```

## Problem: All Timestamps Identical

The assistant message was created with `timestamp: Date.now()` **before** streaming started. During streaming, only `content` was updated. On completion, only `isStreaming: false` was set.

```typescript
// ❌ ANTI-PATTERN: Timestamp set at creation time
const assistantMessage = {
  id: `msg-${Date.now() + 1}`,
  role: 'assistant',
  content: '',
  timestamp: Date.now(),  // ← fixed at creation, never updated
  isStreaming: true,
}

// ... streaming updates only content ...
updateMessage(activeSessionId, assistantMessageId, { content: accumulated })

// ... completion only sets isStreaming ...
updateMessage(activeSessionId, assistantMessageId, { isStreaming: false })
```

**Symptom**: All assistant messages show the same timestamp (the time the first message was created).

## Fix: Update Timestamp on Stream Completion

```typescript
// ✅ CORRECT: Update timestamp when streaming completes
updateMessage(activeSessionId, assistantMessageId, {
  isStreaming: false,
  timestamp: Date.now(),  // ← use completion time, not creation time
})
```

## Debugging Checklist for "All timestamps the same"

1. Find where the message object is created — is `timestamp` set there?
2. Find all `updateMessage` calls during streaming — do any update `timestamp`?
3. Find the stream completion handler — does it update `timestamp`?
4. Check the API response format — is `timestamp` in seconds or milliseconds?
5. Check the rendering code — is `new Date(timestamp).toLocaleTimeString()` correct?

## Related: Hydration Mismatch with Timestamps

`new Date().toLocaleTimeString()` produces different output on SSR vs client. Solutions:
- Use `useMounted()` hook to gate client-only rendering
- Add `suppressHydrationWarning` to the timestamp `<span>`
- Don't render timestamps at all during SSR
