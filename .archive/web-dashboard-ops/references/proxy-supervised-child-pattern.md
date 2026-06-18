# Proxy-Supervised Child Process Pattern

## When to use

A Node.js proxy sits in front of a long-running child (Next.js, Vite, etc.)
on a different port. The proxy must:
- Auto-start the child on its own startup
- Auto-restart the child if it crashes
- Not exit when the child exits
- Cleanly tear down the child on its own SIGINT/SIGTERM
- Avoid the classic "I killed the process serving this very request" bug

## The bug we hit (2026-06-09)

`/api/rebuild` route did `lsof -ti :3000` to free the public port, then
spawned a new Dashboard. Result:
1. Curl sent `POST /api/rebuild` → proxy received it
2. Next.js route ran `lsof -ti :3000` → found the proxy PID
3. Route killed the proxy
4. Curl's connection was severed mid-response → HTTP 000

The route should have killed port 3001 (Dashboard internal), leaving 3000
(proxy) alone. This is the "never kill the process serving the request"
rule.

## The pattern

```javascript
const http = require('http');
const net = require('net');
const { spawn } = require('child_process');
const path = require('path');

const PUBLIC_PORT = parseInt(process.env.PUBLIC_PORT, 10) || 3000;
const CHILD_PORT  = parseInt(process.env.CHILD_PORT, 10)  || 3001;
const CHILD_CWD   = process.env.CHILD_CWD || path.join(__dirname, '.next/standalone');

let child = null;
let shuttingDown = false;

function startChild() {
  child = spawn('node', ['server.js'], {
    cwd: CHILD_CWD,
    env: { ...process.env, PORT: String(CHILD_PORT), HOSTNAME: '0.0.0.0' },
    stdio: 'ignore',
    detached: true,  // own process group
  });
  child.unref();     // parent doesn't wait on child

  child.on('exit', (code, signal) => {
    child = null;
    if (shuttingDown) return;          // intentional shutdown, don't restart
    setTimeout(() => { if (!shuttingDown) startChild(); }, 2000);
  });
}

// http proxying logic here — uses CHILD_PORT, never PUBLIC_PORT

server.listen(PUBLIC_PORT, () => {
  startChild();
});

process.on('SIGINT',  () => { shuttingDown = true; child?.kill('SIGTERM'); process.exit(0); });
process.on('SIGTERM', () => { shuttingDown = true; child?.kill('SIGTERM'); process.exit(0); });
```

## Why detached + unref

- `detached: true` puts the child in its own process group. Killing the
  parent doesn't send SIGHUP to the child. Otherwise the child dies on
  parent exit and your "auto-restart on crash" is just "always restart
  on every parent restart".
- `child.unref()` tells Node.js the event loop doesn't need to keep the
  parent alive for this child. Without it, the parent's event loop
  waits on the child's stdio handles indefinitely.

## Why stdio: 'ignore'

If you set `stdio: 'inherit'`, the child's stdout streams to the parent's
stdout. If the parent is supervised by launchd/systemd, the child's
output is now in the parent's logs, which is fine, BUT — if the parent
exits, the inherited stdio handles can cause the child to receive
EPIPE/SIGPIPE and die. With `stdio: 'ignore'` the child is fully
detached from the parent's IO. The child should have its own log
redirect (e.g. `> /tmp/child.log 2>&1` in the launchd script).

## Why not just `node server.js &` in a shell script

It works but you lose the auto-restart on crash. A process group that
exits unexpectedly needs explicit supervision. launchd only supervises
ONE process (the one it spawned). If your launchd script does
`proxy & node server.js &`, launchd's KeepAlive keeps the script
process alive, but if either backgrounded child dies, nothing
re-spawns it.

The proxy + spawn pattern keeps everything in one process tree:
launchd watches the proxy, the proxy watches the child. Single
supervision chain, no zombies.

## Pitfalls

- **SIGKILL after SIGTERM**: Next.js's standalone server.js handles
  SIGTERM gracefully (closes HTTP server, flushes logs, exits). If
  your supervisor is impatient, the child may exit before logging its
  shutdown reason. Use SIGTERM first, then SIGKILL after ~3s if needed.

- **Port races during restart**: When the child dies, the OS holds the
  port in TIME_WAIT for ~60s. If the new child tries to bind immediately,
  it gets EADDRINUSE. Solution: use `SO_REUSEADDR` in the child, or
  wait a few seconds before restart. We use a 2s setTimeout which is
  usually enough on localhost.

- **Environment leaks**: When you spawn the child, by default it
  inherits the parent's env. If the parent has
  `__NEXT_PRIVATE_STANDALONE_CONFIG` or other Next.js internals
  pointing at the dashboard's own .next dir, the child will load the
  wrong config. Either strip these in `env:`, or use the explicit
  env merging we do in the real proxy-server.js.

- **launchd KeepAlive + child restart loop**: If the child crashes
  immediately on startup (e.g. bad build), the proxy will
  restart-loop the child every 2s. launchd sees the proxy is fine
  (it's still running) and doesn't intervene. Add a max-restart
  counter with exponential backoff if this becomes a real problem.

## Files in this skill

- `SKILL.md` — main ops runbook
- `templates/proxy-server.js` — known-good starting point
- This file — supervised-child pattern reference
