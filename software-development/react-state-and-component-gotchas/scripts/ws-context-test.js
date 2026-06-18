#!/usr/bin/env node
/**
 * WebSocket Session Context Inheritance Test
 *
 * Tests whether a chat system correctly inherits conversation context
 * across multiple messages and across WebSocket reconnections.
 *
 * Usage:
 *   node scripts/ws-context-test.js [bridgePort] [apiPort]
 *   Defaults: bridge=3210, api=3001
 *
 * What it tests:
 *   1. Same connection, two messages → model remembers msg1 in msg2
 *   2. Reconnect (simulate page reload) → model still remembers
 *
 * Requirements:
 *   - ws module available (the target project's node_modules/ws works)
 *   - Bridge running on bridgePort
 *   - Session API running on apiPort
 */

const WebSocket = require('ws')
const http = require('http')

const BRIDGE_PORT = parseInt(process.argv[2] || '3210', 10)
const API_PORT = parseInt(process.argv[3] || '3001', 10)
const SESSION_ID = `ctx-test-${Date.now()}`
const TOKEN = `TEST-TOKEN-${Math.random().toString(36).slice(2, 8).toUpperCase()}`

const BRIDGE = `ws://localhost:${BRIDGE_PORT}/chat`
const API = `http://localhost:${API_PORT}`

function log(...a) { console.log('[' + new Date().toISOString().slice(11, 23) + ']', ...a) }
function postJson(path, body) {
  return new Promise((resolve, reject) => {
    const data = JSON.stringify(body)
    const req = http.request(API + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data) },
    }, (res) => {
      let buf = ''
      res.on('data', (c) => buf += c)
      res.on('end', () => { try { resolve(JSON.parse(buf)) } catch (e) { reject(new Error(buf.slice(0, 200))) } })
    })
    req.on('error', reject)
    req.write(data); req.end()
  })
}

function connect(sessionId) {
  return new Promise((resolve, reject) => {
    const url = `${BRIDGE}?session=${encodeURIComponent(sessionId)}&resume=${encodeURIComponent(sessionId)}`
    log('Connecting to', url)
    const ws = new WebSocket(url)
    const events = []
    let streamBuf = ''
    const safety = setTimeout(() => reject(new Error('connect timeout')), 30000)
    ws.on('error', (e) => { clearTimeout(safety); reject(e) })
    ws.on('message', (raw) => {
      let msg; try { msg = JSON.parse(raw.toString()) } catch { return }
      if (msg.type === 'connected') {
        clearTimeout(safety)
        resolve({
          ws, events, streamBuf: '',
          send: (text) => { events.length = 0; streamBuf = ''; ws.send(JSON.stringify({ type: 'chat', text })) },
          getStream: () => streamBuf,
        })
        return
      }
      if (msg.type === 'stream') { streamBuf += msg.content; return }
      if (msg.type === 'message' && msg.finished) events.push({ ...msg })
    })
    ws.on('close', (c, r) => log('WS close', c, r.toString()))
  })
}

async function waitForMessage(conn, timeoutMs = 240000) {
  const start = conn.events.length
  const t0 = Date.now()
  while (Date.now() - t0 < timeoutMs) {
    if (conn.events.length > start) return conn.events[conn.events.length - 1]
    await new Promise((r) => setTimeout(r, 500))
  }
  throw new Error('Timeout waiting for assistant message')
}

async function main() {
  log('========== CONTEXT INHERITANCE TEST ==========')
  log('Session:', SESSION_ID)
  log('Token:', TOKEN)

  // Create session
  const s = await postJson('/api/sessions', { id: SESSION_ID })
  log('Created session:', s?.session?.id)

  // Test 1: Same connection
  const c1 = await connect(SESSION_ID)
  log('--- Test 1: same connection, msg1 = remember token')
  c1.send(`请记住这个密码:${TOKEN}。`)
  await waitForMessage(c1)
  log('--- Test 1: msg2 = what was the token?')
  c1.send('我刚才给你的密码是什么?请原样回复。')
  const r1 = await waitForMessage(c1)
  const pass1 = r1.content.includes(TOKEN)
  log('Test 1 result:', pass1 ? '✅ PASS' : '❌ FAIL', '| Got:', r1.content.slice(0, 120))
  c1.ws.close()
  await new Promise((r) => setTimeout(r, 1500))

  // Test 2: Reconnect (simulate page reload)
  const c2 = await connect(SESSION_ID)
  log('--- Test 2: after reconnect, ask again')
  c2.send('我之前给你的密码是什么?请原样回复。')
  const r2 = await waitForMessage(c2)
  const pass2 = r2.content.includes(TOKEN)
  log('Test 2 result:', pass2 ? '✅ PASS' : '❌ FAIL', '| Got:', r2.content.slice(0, 120))
  c2.ws.close()

  // Summary
  log('========== SUMMARY ==========')
  log('Same-connection context:', pass1 ? '✅ PASS' : '❌ FAIL')
  log('Reconnect context:', pass2 ? '✅ PASS' : '❌ FAIL')
  log('Overall:', (pass1 && pass2) ? '✅ ALL PASSED' : '❌ SOME FAILED')

  process.exit((pass1 && pass2) ? 0 : 1)
}

main().catch((e) => { console.error('TEST ERROR:', e.message); process.exit(2) })
