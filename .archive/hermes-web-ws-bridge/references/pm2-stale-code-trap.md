# PM2 Stale Code Cache Trap

## Problem
After editing a PM2-managed script, `pm2 restart` continues running old code with stale line numbers in error logs.

## Root Cause
PM2 fork_mode caches the old process image. Even `delete` + `start` with the **same filename** often fails to clear the cache.

## Critical: `delete` + `start` with Same Filename ALSO Fails

From 2026-06-08 session: After editing `hermes-ws-bridge.js` to fix `ReferenceError: sessions is not defined`:

1. File had `const sessions = new Map()` at line 86 (verified via grep)
2. File mtime was 14:35:51, process started at 14:36 — file was newer
3. Yet PM2 error log showed `hermes-ws-bridge.js:266:25` — old line number
4. Same error even after `pm2 delete` + `pm2 start hermes-ws-bridge.js`
5. Only after using a **different filename** (`hermes-ws-bridge2.js`) did the cache clear
6. After flush + wait, no new errors appeared

**Conclusion**: `pm2 restart`, `pm2 delete` + `pm2 start` (same filename), and `pm2 reload` do NOT reliably re-read the script file from disk. Only using a **different filename** guarantees a fresh read.

## Proven Fix: Use New Filename

1. Copy script to new filename:
   ```bash
   cp scripts/hermes-ws-bridge.js scripts/hermes-ws-bridge2.js
   ```

2. Delete old PM2 entry:
   ```bash
   pm2 delete hermes-ws-bridge
   ```

3. Start with new filename:
   ```bash
   pm2 start scripts/hermes-ws-bridge2.js --name hermes-ws-bridge
   ```

4. Verify: check that error logs now show `hermes-ws-bridge2.js` in paths

5. Clean up: `rm scripts/hermes-ws-bridge2.js` (after confirming it works)

## Alternative: Nuclear Option

```bash
pm2 kill        # stops all PM2, clears daemon
pm2 start ...   # fresh start
```

## Affected Commands

| Command | Re-reads file? |
|---------|---------------|
| `pm2 restart` | NO |
| `pm2 reload` | NO |
| `pm2 delete` + `pm2 start` (same name) | NOT guaranteed |
| `pm2 delete` + `pm2 start` (new name) | YES |
| `pm2 kill` + fresh start | Usually YES |

## Log Flush Verification Test

To confirm whether PM2 is running new code:

1. `pm2 flush <name>` — clears log files
2. Wait for a connection/request to trigger logging
3. `pm2 logs <name> --lines 20 --nostream` — check for new output
   - If errors show new filename → new code is running
   - If errors show old line numbers → still running cached code
   - If no new errors at all → code change may have fixed the issue

## Debugging Checklist

When you suspect PM2 stale code:

1. `grep -n "pattern" script.js` — verify the file has the expected code
2. `stat -f "%Sm" script.js` — check file modification time
3. `ps aux | grep script` — check process start time vs file mtime
4. `pm2 logs name --lines 30 --nostream` — check error line numbers
5. If line numbers don't match → use new filename approach (see Proven Fix above)
