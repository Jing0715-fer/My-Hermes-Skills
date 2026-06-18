---
name: web-dashboard-ops
description: >
  Operational runbook for the live web-dashboard at ~/Projects/web-dashboard/.
  Covers: per-project rebuild buttons, OpenClaw LAN access via same-origin proxy,
  server.js proxy patterns, port management, and common pitfalls.
  Load when: operating on the live web-dashboard, adding/changing projects,
  fixing Dashboard UI issues, or integrating new services (like OpenClaw) behind
  the dashboard proxy.
---

# Web Dashboard Ops

## Architecture (2026-06-05, updated 2026-06-09)

```
Port 3000 (public) ──→ proxy-server.js (auto-manages Dashboard)
                         ├── /openclaw/* → 127.0.0.1:18789 (OpenClaw)
                         └── /*          → 127.0.0.1:3001 (Next.js Dashboard)
                                                              ↑
                                          proxy-server.js spawns Dashboard
                                          on startup AND auto-restarts on exit
```

The proxy is a **separate** `proxy-server.js` file in the project root
(`~/Projects/web-dashboard/proxy-server.js`). This avoids the problem of
`bun run build` overwriting proxy logic in `.next/standalone/server.js`.

**Key change (2026-06-09)**: proxy-server.js now **spawns and supervises**
the Dashboard process. You do NOT run two separate commands anymore —
proxy + Dashboard is one process tree. The proxy:
1. On startup: `spawn('node', ['server.js'], { cwd: STANDALONE_DIR, detached: true })`
2. On Dashboard exit: auto-restarts after 2s (unless `shuttingDown` is set)
3. On SIGINT/SIGTERM: sets `shuttingDown=true`, kills Dashboard, exits

**Single launchd entry**: `~/Library/LaunchAgents/ai.lijing.web-dashboard.plist`
calls `start-dashboard.sh` which now runs `node .next/standalone/proxy-server.js`
(direct, not `bun .next/standalone/server.js`). launchd's `KeepAlive` keeps
the proxy alive; the proxy keeps Dashboard alive. One supervision tree.

**Start commands** (manual / dev only — production is launchd):
```bash
cd ~/Projects/web-dashboard
PUBLIC_PORT=3000 DASHBOARD_PORT=3001 OPENCLAW_PORT=18789 \
  HOSTNAME=0.0.0.0 \
  DATABASE_URL=file:~/Projects/web-dashboard/db/custom.db \
  node .next/standalone/proxy-server.js
```

**proxy-server.js** uses only Node.js built-in modules (`http`, `net`) —
no external dependencies. Handles both HTTP requests and WebSocket upgrade events.

**⚠️ Before starting manually**: Kill ALL stale processes:
```bash
pkill -f "node.*server.js" 2>/dev/null
pkill -f "proxy-server" 2>/dev/null
pkill -f "bun.*server.js" 2>/dev/null
sleep 1
```

**⚠️ Build overwrites server.js AND standalone contents**: After `bun run build`,
`.next/standalone/server.js` is regenerated. The separate `proxy-server.js`
in the project root is NOT affected, but `.next/standalone/proxy-server.js`
IS wiped. The start-dashboard.sh script (and `/api/rebuild` API) both
`cp proxy-server.js .next/standalone/proxy-server.js` before launching.

**⚠️ launchd plist must be updated**: If you change the launch command, edit
both `~/Library/LaunchAgents/ai.lijing.web-dashboard.plist` and the script
it points to (`/Users/lijing/.openclaw/workspace/scripts/start-dashboard.sh`).
A previous session's stale plist can silently keep respawning the OLD
command — verify with `launchctl list | grep dashboard`. If the service
keeps coming back after `launchctl unload`, the plist is still loaded;
re-check with `launchctl print-disabled gui/$(id -u) | grep dashboard`.

## Per-Project Rebuild Buttons

Each project card has a rebuild button (blue 🚀 icon) — **only shown on the
production environment row** (not at the card bottom).

**Placement rule**: The rebuild button must be inside the environment row's
action buttons group (`flex items-center gap-1 shrink-0`), right after the
restart button and before the start/stop button. It is conditionally rendered
with `{env.name === 'production' && (...)}`.

**Button spec**:
- Size: `h-5 w-5` (same as restart/stop buttons)
- Color: `text-blue-600 dark:text-blue-400`
- Icon: `Rocket` from lucide-react
- Loading: `Loader2` spinner when `rebuildingProjectId === project.id`
- Title: "Rebuild and restart production"

**API**: `POST /api/rebuild-project` with `{ projectId }`

**Behavior**:
1. Looks up project's production environment
2. Kills existing process on the port (`lsof -ti :PORT | xargs kill`)
3. If Next.js project (has `next.config.{js,mjs,ts}`): runs `bun run build`
4. Copies `.next/static` → `.next/standalone/.next/` if standalone exists
5. Starts server in background

**Global /api/rebuild route** also exists (Header's "Rebuild and restart"
button + Footer "Rebuild" button). Same pattern but for the Dashboard
itself. **Critical**: must kill port 3001 (Dashboard internal), not 3000
(proxy). See Pitfall #10 — killing the proxy that serves the rebuild
request makes curl return HTTP 000.

**Frontend state**: `rebuildingProjectId` tracks which project is rebuilding.
Button shows spinner during rebuild.

**Production-only**: Rebuild button is ONLY shown when the environment name
is `'production'`. Dev-only environments don't show it.

**Gotcha**: Do NOT place the rebuild button at the CardContent bottom as a
separate section — it belongs in the per-environment action button row.

## OpenClaw Same-Origin Proxy

### Why

OpenClaw 2026.5.28 requires secure browser context (HTTPS or localhost) for
WebSocket. Accessing via LAN IP over HTTP triggers:
```
code=1008 reason=control ui requires device identity (use HTTPS or localhost secure context)
```

`allowInsecureAuth: true` does NOT bypass this — it only relaxes token auth.
`dangerouslyDisableDeviceAuth: true` disables device identity checks but
**still cannot bypass the browser's secure context requirement**.

The only way to make it work from LAN without HTTPS is same-origin proxy:
browser connects to dashboard origin (localhost or LAN IP, same origin),
dashboard proxies to OpenClaw internally.

### OpenClaw Config

```json5
// ~/.openclaw/openclaw.json
{
  "gateway": {
    "auth": { "mode": "token", "token": "..." },
    "controlUi": {
      "allowInsecureAuth": true,
      "dangerouslyDisableDeviceAuth": true
    },
    "mode": "local"
  }
}
```

Both flags needed. After editing, restart gateway:
```bash
kill -9 $(ps aux | grep openclaw | grep -v grep | awk '{print $2}') 2>/dev/null
openclaw gateway --port 18789 --bind lan
```

Verify: `lsof -iTCP:18789 -sTCP:LISTEN -n -P` should show `*:18789` (not `127.0.0.1:18789`).

### Dashboard URL API

`GET /api/openclaw/dashboard-url` returns:
```json
{
  "url": "/openclaw/#token=<token>",
  "baseUrl": "/openclaw/",
  "hasToken": true
}
```

**Important**: Returns relative path `/openclaw/` (not absolute `http://...`).
This works because the Dashboard proxy serves OpenClaw at the same origin.
Using the request's `host` header to build an absolute URL is fragile —
stick with relative paths. The same-origin proxy approach means the browser
always sees the same origin (localhost or LAN IP), avoiding secure context issues.

### proxy-server.js Pattern

The proxy is a separate file `~/Projects/web-dashboard/proxy-server.js`.
Key pattern:

```javascript
const http = require('http');
const net = require('net');

const PUBLIC_PORT = parseInt(process.env.PUBLIC_PORT, 10) || 3000;
const DASHBOARD_PORT = parseInt(process.env.DASHBOARD_PORT, 10) || 3001;
const OPENCLAW_PORT = parseInt(process.env.OPENCLAW_PORT, 10) || 18789;
const hostname = process.env.HOSTNAME || '0.0.0.0';

function proxyRequest(req, res, targetPort) {
  const options = {
    hostname: '127.0.0.1', port: targetPort, path: req.url,
    method: req.method,
    headers: { ...req.headers, host: `127.0.0.1:${targetPort}` },
  };
  const proxyReq = http.request(options, (proxyRes) => {
    res.writeHead(proxyRes.statusCode, proxyRes.headers);
    proxyRes.pipe(res);
  });
  proxyReq.on('error', (err) => {
    if (!res.headersSent) { res.writeHead(502); res.end('Bad Gateway'); }
  });
  req.pipe(proxyReq);
}

const server = http.createServer((req, res) => {
  const url = req.url || '/';
  if (url.startsWith('/openclaw')) {
    proxyRequest(req, res, OPENCLAW_PORT);
  } else {
    proxyRequest(req, res, DASHBOARD_PORT);
  }
});

// WebSocket upgrade handling - raw TCP tunnel
server.on('upgrade', (req, socket, head) => {
  const url = req.url || '/';
  const targetPort = url.startsWith('/openclaw') ? OPENCLAW_PORT : DASHBOARD_PORT;
  const targetSocket = net.connect(targetPort, '127.0.0.1', () => {
    const headers = Object.entries(req.headers)
      .map(([k, v]) => `${k}: ${v}`).join('\r\n');
    targetSocket.write(`${req.method} ${req.url} HTTP/${req.httpVersion}\r\n${headers}\r\n\r\n`);
    if (head && head.length > 0) targetSocket.write(head);
    socket.pipe(targetSocket);
    targetSocket.pipe(socket);
  });
  targetSocket.on('error', () => socket.destroy());
  socket.on('error', () => targetSocket.destroy());
});

server.listen(PUBLIC_PORT, hostname, () => {
  console.log(`Proxy on ${hostname}:${PUBLIC_PORT}`);
});
```

**Critical rules**:
- proxy-server.js uses only built-in modules — no `http-proxy` npm package needed
- WebSocket upgrade uses raw `net.connect()` TCP tunnel
- Dashboard runs on a fixed internal port (3001), not dynamic
- proxy-server.js is in the project root (`~/Projects/web-dashboard/proxy-server.js`),
  NOT in `.next/standalone/`

A known-good proxy-server.js template is at
[`templates/proxy-server.js`](templates/proxy-server.js).
Copy it to the project root after any major dependency change to verify behavior.

The supervised-child pattern (proxy auto-starts + auto-restarts the
backend) is documented in
[`references/proxy-supervised-child-pattern.md`](references/proxy-supervised-child-pattern.md).
Use that pattern for any "front-proxy + back-service" topology.

## Port Management

| Port | Service | Notes |
|------|---------|-------|
| 3000 | proxy-server.js | Public-facing, LAN-accessible |
| 3001 | Next.js Dashboard | Internal only |
| 18789 | OpenClaw Gateway | `0.0.0.0:18789` with `--bind lan` |

### Managed Projects Port Allocation (2026-06-09)

**Rule**: dev 用 300X，prod 用 400X，同一项目末尾数字一致。
OpenClaw (18789) 和 OpenWebUI (8080) 保持不变。

| 项目 | dev | prod |
|------|-----|------|
| Hermes Web | 3010 | 4010 |
| PDB Tracker Web | 3001 | 4001 |
| Protein Design Studio | 3002 | 4002 |
| Script Manager | 3003 | 4003 |
| PPTX Template Editor | 3004 | 4004 |
| Open WebUI | 8080 | - |
| OpenClaw Gateway | - | 18789 |

**⚠️ dev 和 prod 端口不能相同**，否则同时启动会冲突。

**⚠️ 命令中不要硬编码端口**（如 `-p 3006`），process-manager 会传 `PORT` 环境变量，
Next.js 的 `bun run dev` / `bun run start` 会自动读取。如果 cmd 里硬编码了端口，
实际端口会和数据库不一致。

## Card Path Truncation

Project paths in cards must be truncated to avoid pushing action buttons off-card.

**Two locations** (grid view and list view):
```tsx
// Grid view (inside CardHeader icon+name block):
<div className="flex items-center gap-2.5 min-w-0">  {/* min-w-0 is critical */}
  ...
  <div className="min-w-0 flex-1">
    <h3 className="font-semibold text-sm truncate">{project.name}</h3>
    <p className="text-[11px] text-muted-foreground truncate flex-1 font-mono" title={project.path}>
      {project.path}
    </p>
  </div>
</div>

// List view (inside the flex row):
<div className="flex-1 min-w-0">
  ...
  <p className="text-[11px] text-muted-foreground truncate font-mono" title={project.path}>
    {project.path}
  </p>
</div>
```

**Key rules**:
- Path `<p>` always has `truncate` + `title={project.path}` (hover shows full path)
- Parent container must have `min-w-0` (not just `flex-1`) to allow shrinking
- The icon+name+path group (`flex items-center gap-2.5`) also needs `min-w-0`
- Without `min-w-0` on the ancestor, `truncate` silently fails and the path
  pushes the right-side action buttons off the card edge

## Common Pitfalls

1. **Multiple stale processes**: Before starting, kill ALL old processes:
   `pkill -f "node.*server.js"`, `pkill -f "proxy-server"`, `pkill -f "bun.*server.js"`.
   Multiple overlapping Dashboard/proxy processes are the #1 cause of failures.

2. **Build overwrites server.js**: `bun run build` regenerates `.next/standalone/server.js`.
   The separate `proxy-server.js` in project root is NOT affected. Always use the
   separate proxy-server.js approach.

3. **Rebuild button placement**: Must be inside the per-environment action button
   row (`flex items-center gap-1 shrink-0`), NOT at CardContent bottom as a
   separate section.

4. **OpenClaw secure context**: Even with `dangerouslyDisableDeviceAuth: true`,
   browser still requires secure context for WebSocket from non-localhost HTTP.
   The only LAN workaround without HTTPS is same-origin proxy.

5. **Multiple OpenClaw processes**: After restarting OpenClaw, check `lsof -i :18789`
   and kill any process still bound to `127.0.0.1:18789` (old, without `--bind lan`).
   Only `*:18789` is correct.

6. **Build takes 30-90s**: The rebuild API returns immediately. Frontend shows
   spinner and polls. Don't treat the first "port not ready" as failure.

7. **envVars not inherited**: Dashboard does NOT auto-load child's `.env` file.
   All env vars must be in the environment's `envVars` field. Stop + restart env
   after changing envVars.

8. **project.path semantics**: The `Project.path` field is the **cwd** that the
   process-manager uses when spawning the environment's `cmd`. It is NOT
   necessarily a "code root" — some users point it at a data/working dir that
   also happens to contain a `package.json` (e.g. PDB Tracker at
   `/Users/lijing/Documents/my_note/LLM-Wiki/data/` is the source dir with
   its own `package.json`, `next.config.ts`, and the SQLite DB). Before
   diagnosing a "start failed" error, confirm that:
   - `ls <project.path>/package.json` exists
   - The env's `cmd` resolves `bun run <script>` against this dir
   - Any absolute paths inside the cmd (e.g. `DATABASE_URL=file:...`) point
     to real files
   `bun run <script>` will fail with "script not found" if cwd lacks
   `package.json` — easy to mis-diagnose as a process-manager bug.

9. **Visual verification pattern**: After UI changes (rebuild button placement,
   path truncation, OpenClaw link rendering), use `browser_navigate` to
   `http://127.0.0.1:3000/` and then `browser_snapshot(full=true)` to read
   the accessibility tree — it shows button labels, text content, and
   element refs in one shot. Faster than opening a screenshot for
   non-pixel-level checks. `browser_navigate` returns a compact snapshot
   already; use `browser_snapshot` again with `full=true` for the full tree.

10. **🚨 /api/rebuild HTTP 000 = "killed the proxy that was serving this request"**:
    The original rebuild route did `lsof -ti :3000` and killed everything on
    port 3000 — including the proxy that was serving the rebuild request
    itself. Curl then returned HTTP 000 (no response) because the connection
    was severed mid-flight. **Fix**: rebuild must kill port 3001 (Dashboard
    internal port) and leave port 3000 (proxy) alone. The proxy auto-restarts
    the Dashboard via its `dashboardProcess.on('exit')` handler.

    Same applies to any future `/api/*` route that touches process management:
    **never kill the process serving the API request itself**. Use the
    internal port (3001), not the public port (3000).

11. **🚨 launchd KeepAlive respawn loop**: A previous "unload" call may
    appear successful but the plist can still be loaded. Symptom: you kill a
    process, a new one appears 1-2 seconds later. Check with
    `launchctl list | grep <service-name>` after unload. The exit code column
    shows the last exit code; -9 means SIGKILL from a previous attempt.
    If unload is stuck, `launchctl bootout gui/$(id -u) <plist>` is more
    aggressive. The `ai.lijing.web-dashboard` plist must be edited to point
    at the new `start-dashboard.sh` (which runs `proxy-server.js`, not
    `bun .next/standalone/server.js`).

12. **🚨 Don't conflate "task done" with "current ask"**: When the user
    raises a new bug, fix the bug — do not relitigate that prior tasks
    are "also complete". A user who asks "the rebuild button is broken"
    wants the bug fixed, not a recap of every other thing that was shipped
    in the same session. State the fix is in progress, not a tour of
    adjacent work.

13. **🚨 dev/prod 端口相同导致冲突**: 如果 dev 和 prod 用同一个端口（如都是 3002），
    同时启动会报 "Port already in use"。必须分配不同端口（dev 300X，prod 400X）。

14. **🚨 命令中硬编码端口导致不一致**: 如果 `cmd` 里写了 `-p 3006`，
    process-manager 传的 `PORT` 环境变量会被忽略。实际端口是硬编码的值，
    不是数据库里的值。命令应该用 `bun run dev` / `bun run start`，不写 `-p`。

## Verification Checklist

```bash
# 1. Kill all old
pkill -f "node.*server.js" 2>/dev/null
pkill -f "proxy-server" 2>/dev/null
pkill -f "bun.*server.js" 2>/dev/null
sleep 1

# 2. Verify ports are free
lsof -i :3000 -i :3001 2>/dev/null | grep LISTEN  # should be empty

# 3. (Optional) launchd is the production supervisor:
launchctl list | grep -i dashboard
# If listed and stale, bootout + load with new plist
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/ai.lijing.web-dashboard.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/ai.lijing.web-dashboard.plist
sleep 4

# 4. (Manual) start the proxy — it auto-spawns Dashboard
cd ~/Projects/web-dashboard
PUBLIC_PORT=3000 DASHBOARD_PORT=3001 OPENCLAW_PORT=18789 \
  HOSTNAME=0.0.0.0 \
  DATABASE_URL=file:~/Projects/web-dashboard/db/custom.db \
  node .next/standalone/proxy-server.js &
sleep 4

# 5. Verify both ports are listening
lsof -i :3000 -i :3001 2>/dev/null | grep LISTEN
# Expected: 3000 → node (proxy), 3001 → node (Dashboard)

# 6. HTTP test
curl -s -o /dev/null -w "dashboard:%{http_code} " http://127.0.0.1:3000/
curl -s -o /dev/null -w "openclaw:%{http_code} " http://127.0.0.1:3000/openclaw/
echo ""
# Expected: dashboard:200 openclaw:200

# 7. (After API change) verify /api/rebuild returns, not HTTP 000
curl -s -X POST http://127.0.0.1:3000/api/rebuild -w "\nHTTP: %{http_code}\n" --max-time 90
# Expected: HTTP 200, JSON body {"success": true, "message": "..."}
# If HTTP 000: rebuild is killing the proxy that serves the request — see Pitfall #10
```
