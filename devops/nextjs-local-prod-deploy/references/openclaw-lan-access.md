# OpenClaw Gateway — LAN Access Configuration

## Problem
OpenClaw gateway defaults to loopback-only (`127.0.0.1`). LAN devices cannot access the Web UI.

## Solution

### 1. Start with `--bind lan`
```bash
openclaw gateway --port 18789 --bind lan
```
This makes the gateway listen on `0.0.0.0:18789` (all interfaces).

### 2. Allow insecure auth (HTTP without HTTPS)
Add to `~/.openclaw/openclaw.json`:
```json
{
  "gateway": {
    "auth": { "mode": "token", "token": "<your-token>" },
    "controlUi": { "allowInsecureAuth": true },
    "mode": "local"
  }
}
```

### 3. Get the dashboard URL with token
```bash
openclaw dashboard --no-open
# Copies URL like http://127.0.0.1:18789/#token=<token> to clipboard
```

### 4. Browser access
- **Localhost (works):** `http://127.0.0.1:18789/#token=<token>` — full WebSocket connectivity
- **LAN IP (limited):** `http://<lan-ip>:18789` — TCP reachable, but browser may block WebSocket due to HTTP same-origin policy. The `allowInsecureAuth` flag helps but doesn't fully bypass browser security.

## Verification
```bash
# Check gateway is listening on all interfaces
lsof -iTCP:18789 -sTCP:LISTEN -n -P
# Should show: *:18789 (LISTEN) — not just 127.0.0.1:18789

# Test LAN reachability
nc -z <lan-ip> 18789 && echo "reachable" || echo "blocked"
```

## Troubleshooting
- **"需要安全浏览器上下文"** — expected for LAN IP access over HTTP. Use localhost URL with token instead.
- **Gateway not listening on `*:18789`** — old process may still be running. Kill all `openclaw` processes and restart with `--bind lan`.
- **Token not working** — verify `openclaw.json` has `controlUi.allowInsecureAuth: true` AND the gateway process was restarted after the config change.
