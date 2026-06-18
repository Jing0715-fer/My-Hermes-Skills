# OpenClaw Integration with Web Dashboard

## Problem

OpenClaw's Control UI requires authentication and has browser security constraints that make LAN access non-trivial.

## Key Facts

### Binding

```bash
# Correct flag for LAN access:
openclaw gateway --port 18789 --bind lan

# This makes openclaw listen on 0.0.0.0:18789 (all interfaces)
# Verify with: lsof -iTCP:18789 -sTCP:LISTEN -n -P
# Look for: *:18789 (LISTEN) — the * means all interfaces
```

### Config for LAN Access (UPDATED 2026-06-05 — CRITICAL)

**⚠️ Previous docs were wrong.** `allowInsecureAuth: true` does NOT bypass browser secure context or device identity checks.

From OpenClaw source code (`audit-C2AECTti.js`):
> `gateway.controlUi.allowInsecureAuth=true` does not bypass secure context or device identity checks; only `dangerouslyDisableDeviceAuth` disables Control UI device identity checks.

```json5
// ~/.openclaw/openclaw.json — CORRECT config for LAN access
{
  "gateway": {
    "auth": {
      "mode": "token",
      "token": "your-token-here"
    },
    "controlUi": {
      "allowInsecureAuth": true,
      "dangerouslyDisableDeviceAuth": true
    },
    "mode": "local"
  }
}
```

**Both flags are needed**:
- `allowInsecureAuth` — allows token-only auth over HTTP
- `dangerouslyDisableDeviceAuth` — disables device identity checks (the one that actually matters)

After editing `openclaw.json`, restart the gateway. Kill all old processes first:
```bash
kill $(ps aux | grep openclaw | grep -v grep | awk '{print $2}') 2>/dev/null
openclaw gateway --port 18789 --bind lan
```

### Getting the Dashboard URL with Token

```bash
openclaw dashboard --no-open
# Output: Dashboard URL: http://127.0.0.1:18789/
# Clipboard: http://127.0.0.1:18789/#token=<full-token>
```

The token is passed as a URL fragment (`#token=...`), which means it's read by client-side JS and never sent to the server in the HTTP request.

### Browser Security Constraint (IMPORTANT)

**Updated 2026-06-05**: Even with `allowInsecureAuth: true`, the OpenClaw Control UI **cannot be accessed from LAN IP over HTTP**. This is confirmed for OpenClaw 2026.5.28.

The browser requires a secure context (HTTPS or localhost) for:
- Web Crypto API (used for device identity)
- WebSocket connections with credentials

Accessing via LAN IP (e.g., `http://192.168.101.43:18789`) triggers:
```
code=1008 reason=control ui requires device identity (use HTTPS or localhost secure context)
```

`allowInsecureAuth: true` only relaxes token authentication — it does NOT bypass the browser's secure context requirement.

**Verified behavior (2026-06-05)**:
- `http://127.0.0.1:18789/#token=...` from same machine → ✅ Works (localhost is secure context)
- `http://192.168.101.43:18789/#token=...` from any machine → ❌ WebSocket blocked by browser

### Solutions for LAN Access

| Method | Works? | Notes |
|---|---|---|
| `http://127.0.0.1:18789/#token=...` from same machine | ✅ | Best for local use |
| `http://192.168.x.x:18789/#token=...` from LAN | ❌ | Browser blocks WebSocket |
| Tailscale Serve (HTTPS) | ✅ | Recommended for remote |
| Dashboard same-origin proxy (`/openclaw/*`) | ✅ | Browser connects to dashboard origin, dashboard proxies to OpenClaw — most seamless |
| Caddy HTTPS reverse proxy | ✅ | Self-signed cert, port 18790 → 18789 |

### Dashboard Same-Origin Proxy (RECOMMENDED for LAN)

The most seamless solution: proxy OpenClaw through the dashboard's own server, so the browser connects to the dashboard's origin (no secure context issue).

**Implementation**: Modify the Next.js standalone `server.js` to intercept `/openclaw/*` requests:

```javascript
// In .next/standalone/server.js, after startServer() resolves:
const http = require('http');
const srv = server.server || server.httpServer;

if (srv && typeof srv.on === 'function') {
  // HTTP proxy for /openclaw/*
  srv.prependListener('request', (req, res) => {
    if (req.url && req.url.startsWith('/openclaw')) {
      const path = req.url.slice('/openclaw'.length) || '/';
      const proxyReq = http.request({
        hostname: '127.0.0.1', port: 18789, path: path,
        method: req.method,
        headers: { ...req.headers, host: '127.0.0.1:18789' },
      }, (proxyRes) => {
        res.writeHead(proxyRes.statusCode, proxyRes.headers);
        proxyRes.pipe(res);
      });
      proxyReq.on('error', () => { if (!res.headersSent) { res.writeHead(502); res.end('unavailable'); } });
      req.pipe(proxyReq);
    }
  });

  // WebSocket upgrade proxy
  srv.prependListener('upgrade', (req, socket, head) => {
    if (req.url && req.url.startsWith('/openclaw')) {
      const path = req.url.slice('/openclaw'.length) || '/';
      const proxyReq = http.request({
        hostname: '127.0.0.1', port: 18789, path: path,
        method: req.method,
        headers: { ...req.headers, host: '127.0.0.1:18789' },
      });
      proxyReq.on('upgrade', (pRes, pSock, pHead) => {
        socket.write(`HTTP/1.1 ${pRes.statusCode} ${pRes.statusMessage}\r\n`);
        Object.entries(pRes.headers).forEach(([k, v]) => socket.write(`${k}: ${v}\r\n`));
        socket.write('\r\n');
        pSock.pipe(socket);
        socket.pipe(pSock);
      });
      proxyReq.on('error', () => socket.destroy());
      proxyReq.end();
    }
  });
}
```

**⚠️ Critical**: `server.js` is CommonJS — no TypeScript syntax (`: any`, `: string`). Use plain JS only.

**⚠️ `startServer` return value**: The HTTP server is at `server.server || server.httpServer`, not `server` directly. Use `prependListener` (not `on`) to intercept before Next.js handlers.

**Frontend change**: Update `/api/openclaw/dashboard-url` to return same-origin URL:
```
http://<dashboard-host>:3000/openclaw/#token=<token>
```
instead of `http://127.0.0.1:18789/#token=<token>`.

### Reverse Proxy Approach (for true LAN access)

> See "Dashboard Same-Origin Proxy" above — this is the recommended approach.

### Workaround for LAN Access (2026-06-05)

Since the dashboard itself is LAN-accessible, there are two practical workarounds:

**Option 1: Dashboard iframe/embed (limited)**
The dashboard can link to OpenClaw but the WebSocket connection will still fail. Only useful for showing OpenClaw's HTTP content (not interactive Control UI).

**Option 2: Use `127.0.0.1` link from server-local browser**
If you're physically at the server machine, use `http://127.0.0.1:18789/#token=...` directly.

**Option 3: Upgrade OpenClaw to 2026.6.1+**
The latest version may have relaxed the secure context requirement. Install with:
```bash
npm install -g openclaw@latest
# or
bun install -g openclaw@latest
```
Then restart the gateway and re-test LAN access.

**Option 4: Caddy HTTPS reverse proxy (most robust)**
Configure Caddy to serve OpenClaw over HTTPS with a self-signed cert:
```caddyfile
# In Caddyfile or Caddy JSON config
:18790 {
    tls internal  # self-signed cert
    reverse_proxy localhost:18789 {
        header_up Host {host}
        header_up X-Forwarded-For {remote_host}
        header_up X-Forwarded-Proto {scheme}
    }
}
```
Access via `https://192.168.101.43:18790/#token=...`

> **⚠️ Drift notice (2026-06-05):** This limitation means the previous recommendation to use `http://127.0.0.1:18789/#token=...` only works when the browser is on the same machine as the gateway. For LAN access, HTTPS is required.

### Token-in-URL verification (confirmed 2026-06-05)

The token-in-URL-fragment approach works. Verified by:
1. Opening `http://127.0.0.1:18789/#token=<full-token>` in browser
2. OpenClaw Control UI loads directly (chat interface visible, no token prompt)
3. `curl -s` to the same URL returns HTTP 200

**Critical:** The token must be the FULL token. If `openclaw.json` was edited and the token got truncated (e.g., `12f881...8b9e`), the URL won't work. Always verify the full token is present.

**Dashboard integration:** The `openclawDashboardUrl` state should be fetched from `/api/openclaw/dashboard-url` on page load and passed to both `EnvironmentPanel` (detail view) and `ProjectCard` (card quick-links).

## Dashboard Integration Pattern

When the web-dashboard manages OpenClaw as a project, the "Open" link should use the token-authenticated URL:

```typescript
// In EnvironmentPanel component:
const isOpenClaw = env.cmd.includes('openclaw') || projectPath.includes('openclaw');
const dashboardUrl = (isOpenClaw && openclawDashboardUrl)
  ? openclawDashboardUrl  // e.g., "http://127.0.0.1:18789/#token=..."
  : `http://localhost:${env.port}`;
```

The `openclawDashboardUrl` is fetched from a new API endpoint `/api/openclaw/dashboard-url` that:
1. Reads the token from `~/.openclaw/openclaw.json`
2. Returns `http://127.0.0.1:18789/#token=<token>`

### API Endpoint

```
GET /api/openclaw/dashboard-url
Response: { url: "http://127.0.0.1:18789/#token=...", hasToken: true }
```

## Reverse Proxy Approach (for true LAN access)

To allow LAN devices to access OpenClaw Control UI, set up a reverse proxy in the dashboard's Next.js app:

```typescript
// app/api/proxy/openclaw/[...path]/route.ts
// Proxy WebSocket and HTTP requests to 127.0.0.1:18789
// This way LAN users connect to dashboard (which proxies to localhost)
```

This is necessary because the browser's secure context requirement cannot be bypassed for non-localhost HTTP origins.

## Common Pitfalls

1. **Using only `allowInsecureAuth`**: Must ALSO set `dangerouslyDisableDeviceAuth: true` to disable device identity checks
2. **Forgetting `--bind lan`**: Without it, OpenClaw only listens on 127.0.0.1
3. **Using `ss` on macOS**: Use `lsof` instead (`ss` is Linux-only)
4. **Token in URL query vs fragment**: OpenClaw uses `#token=...` (fragment), not `?token=...` (query)
5. **Config not reloading**: After editing `openclaw.json`, restart the gateway process
6. **Multiple openclaw processes**: Check `ps aux | grep openclaw` and kill stale processes before starting new one. Look for both `*:18789` (correct, `--bind lan`) and `127.0.0.1:18789` (stale, no `--bind lan`) — kill the stale one
7. **server.js is CommonJS**: No TypeScript syntax in `.next/standalone/server.js` — no `: type` annotations
8. **`startServer` return value**: The HTTP server is at `server.server || server.httpServer`, not `server` directly
9. **`prependListener` not `on`**: Use `prependListener` to intercept requests before Next.js handlers
