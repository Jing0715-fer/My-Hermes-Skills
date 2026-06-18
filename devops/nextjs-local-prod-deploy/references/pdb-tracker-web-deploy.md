# pdb-tracker-web deploy — concrete commands

## Project layout (CORRECTED 2026-06-02)

⚠️ **Earlier versions of this file pointed to a non-existent `data/pdb-tracker-web/` subdirectory.** The real project root is the `data/` directory itself — there is no nested `pdb-tracker-web/` folder. All commands below use the correct path.

- Local path: `/Users/lijing/Documents/my_note/LLM-Wiki/data/`  ← **the project root is `data/`, not a `pdb-tracker-web/` subfolder**
- Standalone server entry: `/Users/lijing/Documents/my_note/LLM-Wiki/data/.next/standalone/server.js`
- Working directory for `next build` and the prod server: `/Users/lijing/Documents/my_note/LLM-Wiki/data/` (the same directory — `package.json` lives here with the standalone config)
- Log file: `/tmp/pdb-frontend.log` (was previously `/tmp/pdb-prod.log`)
- Default port: 3000

## How to verify the path before deploying

If you find yourself typing `data/pdb-tracker-web/` or any nested subdir under `data/`, you're using the wrong path. Quick sanity check:

```bash
ls /Users/lijing/Documents/my_note/LLM-Wiki/data/package.json    # should exist
ls /Users/lijing/Documents/my_note/LLM-Wiki/data/pdb-tracker-web 2>&1 | head -1  # should say "No such file"
```

Three `pdb_tracker.db` files exist in this tree and **only one is the live prod database**:

| Path | Role |
|---|---|
| `pdb_tracker.db` (at project root, ~7MB) | **Live prod database** — Prisma reads this via `DATABASE_URL` in `.env` |
| `data/pdb_tracker.db` (~270KB) | Stale backup from earlier schema; ignore |
| `prisma/pdb_tracker.db` (~90KB) | Prisma dev/test database; ignore |
| `pdb_tracker_eval.db`, `prisma/dev.db` | Empty 0-byte placeholders; ignore |

Do not "fix" the multi-db situation by deleting the stale ones — the live one is at the project root, and accidentally pointing `.env` at `data/pdb_tracker.db` will silently serve an old snapshot.

## Full deploy script (copy/paste, run in order)

```bash
# 1. tsc
cd /Users/lijing/Documents/my_note/LLM-Wiki/data && \
  npx tsc --noEmit --skipLibCheck

# 2. build (use npx not npm; build takes ~180s)
cd /Users/lijing/Documents/my_note/LLM-Wiki/data && \
  rm -rf .next && npx next build

# 2b. *** MANDATORY *** Copy static/ into standalone (Next.js 16 standalone
#     does NOT do this automatically — without it the browser shows a
#     black/white wireframe because every CSS/JS asset 404s)
cp -R .next/static .next/standalone/.next/static

# 3. kill old server
lsof -nP -iTCP:3000 -sTCP:LISTEN -t | xargs -r kill 2>/dev/null
sleep 1
lsof -nP -iTCP:3000 -sTCP:LISTEN  # should be empty

# 4. start new server (background)
cd /Users/lijing/Documents/my_note/LLM-Wiki/data && \
  NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0 \
  node .next/standalone/server.js > /tmp/pdb-frontend.log 2>&1

# 5. verify
lsof -nP -iTCP:3000 -sTCP:LISTEN
curl -sI http://127.0.0.1:3000/ | head -1                    # expect 200
curl -sI http://127.0.0.1:3000/api/snapshots | head -1        # expect 200

# 5b. *** Verify CSS loads (catches the wireframe bug) ***
CSS=$(curl -s http://127.0.0.1:3000/ | grep -oE 'href="[^"]*\.css[^"]*"' | head -1 | sed 's/href="//;s/"$//')
curl -sI "http://127.0.0.1:3000${CSS}" | head -1
# expect: HTTP/1.1 200 OK (404 means the cp -R was missed)

# 6. commit + push
cd /Users/lijing/Documents/my_note/LLM-Wiki/data
git add -A
git commit -m "<type>(<scope>): <summary>"
git push origin main  # remote: pdb-tracker-web-v3 (HTTPS+keychain)
```

## "Black/white template" bug — diagnosis recipe

If the user reports the UI looks like a starter template, run the
5b check above. A 404 on the CSS URL is the smoking gun. Fix is
`cp -R .next/static .next/standalone/.next/static` + restart.

This bit me on pdb-tracker-web (Next.js 16.2.6) after a clean rebuild.
Treat step 2b as part of every deploy — never skip it.

## GitHub push gotcha

The remote is `https://github.com/<owner>/pdb-tracker-web-v3.git` and
uses HTTPS with keychain auth — do NOT switch to SSH. The keychain
entry is already set up; if `git push` prompts for credentials, that's
a sign the keychain is broken (rare). Don't fall back to embedded
tokens; that hardens into a security risk.

## LLM-Wiki root vs pdb-tracker-web

Two separate repos to be aware of:
- `LLM-Wiki` (Obsidian vault) — the parent of `data/`. Local HEAD is
  unrelated to the deploy loop; only the `data/` subdirectory is the
  Next.js app.
- `pdb-tracker-web-v3` (GitHub) — the actual code repo pushed to.

When running `git status` / `git commit` / `git push` from
`/Users/lijing/Documents/my_note/LLM-Wiki/data/`, you are operating
on the app repo, not the vault. The vault's `MEMORY.md` lives at
`/Users/lijing/.hermes/hermes-agent/MEMORY.md` and is completely
separate.

## URL the user accesses

- Local: `http://127.0.0.1:3000/`
- LAN: `http://192.168.101.43:3000/` (or whatever the Mac's current
  IP is — check with `ipconfig getifaddr en0`)

The user is on Mac. Tell them to use **Cmd+Shift+R** to bypass cache.

## Known-current state (2026-06-02)

- Production server: PID 1058 (bun), npm wrapper PID 1001
- PID file: `/tmp/pdb_frontend.pid`
- Working tree: clean
- Standalone: built, static/ copied, CSS 200 verified
- Stale dev servers (PIDs 735/722 on port 3002) — left running, harmless
- LLM-Wiki root sync: NOT YET done (parent repo at `da040a7`)

## pdb-tracker-web-v3 (NEW project, 2026-07)

A separate Next.js 16 + standalone + Tailwind 4 project at `/Users/lijing/Projects/pdb-tracker-web-v3/`, distinct from the v1 path above. Used as the dev/testbed for UI upgrades (front-end overhaul, backend kept stable). Managed by the web-dashboard orchestrator.

### Ports and processes

| Mode | Port | Command |
|------|------|---------|
| Production (standalone) | **4003** | `PORT=4003 NODE_ENV=production node -r dotenv/config .next/standalone/server.js` |
| Dev (webpack) | **3003** | `next dev --webpack -p 3003 -H 0.0.0.0` |

A supervisor/watchdog script auto-respawns both — `kill <pid>` produces a new PID within seconds. Confirm with `lsof -i :4003` / `lsof -i :3003` after a kill.

### Full deploy loop for pdb-tracker-web-v3

```bash
# 1. tsc
cd /Users/lijing/Projects/pdb-tracker-web-v3 && npx tsc --noEmit --skipLibCheck

# 2. Full rebuild (incremental can miss client bundle changes)
rm -rf .next && npx next build

# 2b. *** MANDATORY *** Copy static/ into standalone
cp -R .next/static .next/standalone/.next/static

# 3. Kill old production server
lsof -nP -iTCP:4003 -sTCP:LISTEN -t | xargs -r kill -9 2>/dev/null
sleep 2

# 4. Start (dotenv is REQUIRED — see SKILL.md standalone + Prisma pitfall)
cd /Users/lijing/Projects/pdb-tracker-web-v3 && \
  PORT=4003 NODE_ENV=production \
  node -r dotenv/config .next/standalone/server.js

# 5. Verify
curl -sI http://127.0.0.1:4003/ | head -1                          # expect 200
curl -sI "http://127.0.0.1:4003/api/entries?week=2026-W24" | head -1   # expect 200
```

### Dev mode for pdb-tracker-web-v3

```bash
cd /Users/lijing/Projects/pdb-tracker-web-v3 && \
  PORT=3003 HOSTNAME=0.0.0.0 \
  next dev --webpack -p 3003 -H 0.0.0.0
```

Use `--webpack` to avoid Turbopack hangs (see `css-import-deadlock.md` reference). **3003 is the dev port — never 3000** (which belongs to web-dashboard).

### Verifying CSS loaded (content-hash trap)

**Pitfall:** Do NOT try to verify CSS with a guessed URL like `/_next/static/css/app/layout.css`. Next.js 16 emits **content-hashed** CSS filenames (e.g. `3109845e21e98dd4.css`, `8771d1c3b41c6ebd.css`). The un-hashed URL returns 404 **even when CSS is being served correctly** — this is a red herring, not a bug. A 404 on the un-hashed URL wastes time chasing ghosts.

**Correct verification — extract the real URL from the HTML:**

```bash
CSS=$(curl -s http://127.0.0.1:4003/ | grep -oE 'href="[^"]*\.css[^"]*"' | head -1 | sed 's/href="//;s/"$//')
curl -sI "http://127.0.0.1:4003${CSS}" | head -1
# expect: HTTP/1.1 200 OK with size > 0
```

If the actual hashed URL returns 200 with a non-trivial body (50KB+ for a Tailwind 4 app), CSS is loading. If it returns 404, the `cp -R .next/static` was missed.

### pdb-tracker-web-v3 vs v1 — don't conflate

| | v1 (this file's original target) | v3 |
|---|---|---|
| Path | `/Users/lijing/Documents/my_note/LLM-Wiki/data/` | `/Users/lijing/Projects/pdb-tracker-web-v3/` |
| Prod port | 3000 | 4003 |
| Dev port | (none standard) | 3003 |
| Runtime | bun | node |
| Repo | (separate) | pdb-tracker-web-v3 |

When the user says "PDB Tracker" they may mean either. If `lsof -i :3000` shows web-dashboard, they're probably on v3. Confirm with the user if unclear, or `git -C <project> log --oneline -3` to see which one is active.

## Lessons from this session (2026-06-02)

- The path in the previous version of this file (`data/pdb-tracker-web/`)
  was wrong. There is no such subfolder. Use `data/` directly.
- The `.env` and `prisma/.env` both set `DATABASE_URL`, which triggers
  a Prisma warning. The runtime uses the root `.env` (absolute path to
  the live `pdb_tracker.db`). Don't try to "fix" by deleting
  `prisma/.env` without first verifying Prisma still finds the db.
- The project shipped `bun.lock` (uses bun) but the standard
  `npm run start` still works via the wrapper — bun is not required.
- `npm run build` is fine in foreground; `npx next build` is the
  recommended direct form per the parent skill (avoids npm wrapper
  overhead).
