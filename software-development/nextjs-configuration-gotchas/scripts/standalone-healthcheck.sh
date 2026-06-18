#!/usr/bin/env bash
# Diagnose a Next.js `output: 'standalone'` build for the four common
# production-silent failure modes:
#   Trap A  missing .env in .next/standalone/
#   Trap A.1 relative DATABASE_URL in any of the three .env locations
#   Trap B  static assets / public/ not copied
#   Trap C  stale build vs. source tree
#   Trap D  standalone server bound to loopback only (LAN devices can't reach)
#
# Usage:  ./standalone-healthcheck.sh [path/to/project]
#         (defaults to current directory)
#
# Exit codes: 0 = all green, 1 = at least one issue found.

set -u
PROJECT_DIR="${1:-$PWD}"
cd "$PROJECT_DIR" || { echo "Cannot cd to $PROJECT_DIR" >&2; exit 1; }

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[0;33m'; NC='\033[0m'
ok()   { echo -e "${GREEN}✓${NC} $1"; }
warn() { echo -e "${YELLOW}!${NC} $1"; }
fail() { echo -e "${RED}✗${NC} $1"; FAIL=1; }
FAIL=0

echo "== Standalone build healthcheck: $PROJECT_DIR =="

# --- Trap A: .env in .next/standalone/ ---
echo
echo "[Trap A] Standalone .env"
if [[ ! -d .next/standalone ]]; then
  warn "no .next/standalone/ — no standalone build present"
else
  if [[ -f .next/standalone/.env ]]; then
    ok ".next/standalone/.env exists"
  else
    fail ".next/standalone/.env MISSING — production server will throw Environment variable not found"
    echo "    fix:  cp .env .next/standalone/.env"
  fi
  if [[ -f .env ]] && [[ -f .next/standalone/.env ]] && ! diff -q .env .next/standalone/.env >/dev/null 2>&1; then
    warn ".env and .next/standalone/.env differ — standalone may use stale config"
    echo "    fix:  cp .env .next/standalone/.env"
  fi
fi

# --- Trap A.1: Prisma DATABASE_URL validity across all three .env locations ---
# A .env that EXISTS but contains a RELATIVE Prisma path (file:./X.db) is silently
# broken — Prisma resolves `file:` URLs relative to schema.prisma's directory, so
# `file:./pdb_tracker.db` lands on prisma/pdb_tracker.db even when the real DB is
# in the project root. Must use absolute path, and the same path must exist in
# all three locations that get loaded at different times.
echo
echo "[Trap A.1] Prisma DATABASE_URL validity in every .env"
for envfile in .env .env.local prisma/.env .next/standalone/.env; do
  if [[ ! -f "$envfile" ]]; then continue; fi
  url=$(grep -E '^[[:space:]]*(export[[:space:]]+)?DATABASE_URL[[:space:]]*=' "$envfile" \
        | head -1 | sed -E 's/^[^=]*=//' | tr -d '"' | tr -d "'")
  if [[ -z "$url" ]]; then
    warn "$envfile: no DATABASE_URL set"
  elif [[ "$url" == file:* ]]; then
    # SQLite file: URL — must be absolute for schema-relative resolution to land
    # on the intended file regardless of which dir launched the process
    if [[ "$url" =~ ^file:/(/|Users|home|var|tmp|opt|etc) ]] || [[ "$url" =~ ^file:/[A-Za-z]: ]]; then
      ok "$envfile: DATABASE_URL is absolute"
    else
      fail "$envfile: DATABASE_URL is relative ($url) — schema-relative, not CWD-relative"
      echo "    fix:  use absolute path: file:/full/path/to/pdb_tracker.db"
      echo "    (apply in all three: root .env, prisma/.env, .next/standalone/.env)"
    fi
  elif [[ "$url" == postgres:* ]] || [[ "$url" == mysql:* ]] || [[ "$url" == mongodb:* ]]; then
    ok "$envfile: DATABASE_URL is a remote connection string"
  else
    warn "$envfile: DATABASE_URL has unknown scheme ($url) — verify manually"
  fi
done

# --- Trap B: static assets + public/ ---
echo
echo "[Trap B] Static assets"
if [[ -d .next/standalone/.next/static ]]; then
  ok ".next/standalone/.next/static/ present"
else
  fail ".next/standalone/.next/static/ MISSING — JS/CSS bundles will 404"
  echo "    fix:  add to package.json scripts.build: 'next build && cp -r .next/static .next/standalone/.next/'"
fi
if [[ -d public ]] && [[ -d .next/standalone/public ]]; then
  ok ".next/standalone/public/ present"
elif [[ -d public ]] && [[ ! -d .next/standalone/public ]]; then
  fail ".next/standalone/public/ MISSING — public/ assets will 404"
  echo "    fix:  add to package.json scripts.build: '... && cp -r public .next/standalone/'"
elif [[ ! -d public ]]; then
  ok "no public/ — nothing to copy"
fi

# --- Trap B (variant): incremental build stale standalone static assets ---
# Even when .next/standalone/.next/static/ EXISTS, it may be out of sync with
# .next/static/ after an incremental build. The server returns HTML that references
# hashed filenames (e.g. 30227ebc1ba7e786.css) that don't exist in the standalone copy.
# Symptom: HTTP 200 on page, but every CSS/JS resource 404 in browser network tab.
if [[ -d .next/static ]] && [[ -d .next/standalone/.next/static ]]; then
  DIFF_COUNT=$(diff <(cd .next/static && find . | sort) <(cd .next/standalone/.next/static && find . | sort) 2>/dev/null | wc -l)
  if (( DIFF_COUNT > 0 )); then
    fail ".next/static/ and .next/standalone/.next/static/ are OUT OF SYNC ($DIFF_COUNT diffs) — CSS/JS will 404"
    echo "    fix:  rm -rf .next && bun run build  (full rebuild required, incremental won't sync)"
    echo "    verify: diff <(cd .next/static && find . | sort) <(cd .next/standalone/.next/static && find . | sort)"
  else
    ok ".next/standalone/.next/static/ is in sync with .next/static/"
  fi
fi

# --- Trap C: staleness ---
echo
echo "[Trap C] Build staleness"
if [[ -f .next/standalone/server.js ]]; then
  BUILD_TS=$(stat -f '%m' .next/standalone/server.js 2>/dev/null || stat -c '%Y' .next/standalone/server.js)
  NEWEST_SRC=$(find src -type f \( -name '*.ts' -o -name '*.tsx' \) -printf '%T@\n' 2>/dev/null | sort -rn | head -1)
  NEWEST_SRC=${NEWEST_SRC%.*}  # strip fractional
  if [[ -n "$NEWEST_SRC" ]] && (( NEWEST_SRC > BUILD_TS )); then
    fail "source files newer than .next/standalone/server.js — build is stale"
    echo "    fix:  npm run build && restart server"
  else
    ok "build is at least as new as the source tree"
  fi
else
  warn "no .next/standalone/server.js — nothing to compare"
fi

# --- Trap D: server binding interface (loopback vs all interfaces) ---
# If a Next.js standalone server is running and bound to 127.0.0.1:<PORT>,
# the LAN can't reach it even though localhost works. We detect this by
# inspecting lsof on the PORT and flagging any LISTEN socket that's
# restricted to 127.0.0.1 instead of '*' (or a specific LAN IP).
# We try a few common Next.js ports; can be overridden via PORT env var.
echo
echo "[Trap D] Server binding interface"
PORT="${PORT:-3000}"
BINDING_OK=0
BINDING_BAD=""
if command -v lsof >/dev/null 2>&1; then
  # -iTCP:<port> -sTCP:LISTEN shows what is listening on that port
  LISTEN_LINE=$(lsof -nP -iTCP:"$PORT" -sTCP:LISTEN 2>/dev/null | tail -n +2 | head -1)
  if [[ -z "$LISTEN_LINE" ]]; then
    warn "no process listening on port $PORT — server is not running"
    echo "    (start it with: HOSTNAME=0.0.0.0 node .next/standalone/server.js)"
  else
    # Parse the last column (NAME) which is "host:port" e.g. "*:3000" or "127.0.0.1:3000"
    ADDR=$(echo "$LISTEN_LINE" | awk '{print $NF}')
    case "$ADDR" in
      "*:"*|"[::]:"*)
        ok "port $PORT bound to wildcard ($ADDR) — LAN devices can reach this"
        BINDING_OK=1
        ;;
      127.0.0.1:*|localhost:*)
        fail "port $PORT bound to loopback ($ADDR) only — LAN devices will be refused"
        echo "    fix:  restart with HOSTNAME=0.0.0.0  e.g."
        echo "           kill \$(lsof -t -iTCP:$PORT -sTCP:LISTEN)"
        echo "           HOSTNAME=0.0.0.0 NODE_ENV=production PORT=$PORT node .next/standalone/server.js &"
        BINDING_BAD="$ADDR"
        ;;
      *)
        # Specific IP (could be the LAN IP itself — that's also valid)
        ok "port $PORT bound to $ADDR (specific interface)"
        BINDING_OK=1
        ;;
    esac
  fi
else
  warn "lsof not available — skipping Trap D check (install lsof to enable)"
fi

# --- Bonus: prisma client sync ---
echo
echo "[Bonus] Prisma client freshness"
if [[ -d node_modules/.prisma/client ]] && [[ -f prisma/schema.prisma ]]; then
  SCHEMA_TS=$(stat -f '%m' prisma/schema.prisma 2>/dev/null || stat -c '%Y' prisma/schema.prisma)
  CLIENT_TS=$(stat -f '%m' node_modules/.prisma/client/index.js 2>/dev/null || stat -c '%Y' node_modules/.prisma/client/index.js)
  if (( SCHEMA_TS > CLIENT_TS )); then
    warn "schema.prisma newer than generated client — fields may be missing at runtime"
    echo "    fix:  npx prisma generate"
  else
    ok "generated client is current"
  fi
fi

# --- Bonus: HOSTNAME env var presence in running process ---
# If the user explicitly set HOSTNAME=127.0.0.1 in the environment that
# launched the server, the listener is loopback-only. Detect this by
# inspecting the running process's environment if ps supports it (Linux
# /proc, macOS ps -Eww).
if [[ -n "$BINDING_BAD" ]] && command -v ps >/dev/null 2>&1; then
  # Try to find the next-server pid on this port and read its env
  PID=$(lsof -t -iTCP:"$PORT" -sTCP:LISTEN 2>/dev/null | head -1)
  if [[ -n "$PID" ]] && [[ -r "/proc/$PID/environ" ]]; then
    # Linux path
    if grep -q "HOSTNAME=127.0.0.1" "/proc/$PID/environ" 2>/dev/null; then
      warn "process $PID has HOSTNAME=127.0.0.1 in its environment — confirms Trap D cause"
    fi
  elif [[ -n "$PID" ]]; then
    # macOS path: ps -Eww shows the full env after the command
    PROC_ENV=$(ps -Eww -p "$PID" 2>/dev/null | tail -n +2)
    if echo "$PROC_ENV" | grep -q "HOSTNAME=127.0.0.1"; then
      warn "process $PID has HOSTNAME=127.0.0.1 in its environment — confirms Trap D cause"
    fi
  fi
fi

echo
if (( FAIL == 0 )); then
  echo -e "${GREEN}All checks passed.${NC}"
  exit 0
else
  echo -e "${RED}Issues found.${NC} See RED ✗ markers above for fixes."
  exit 1
fi
