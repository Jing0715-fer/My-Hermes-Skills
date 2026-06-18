#!/usr/bin/env bash
# diagnose.sh — Run from project root. Prints a complete Next.js+Prisma
# diagnostic report: server status, env propagation, which DB Prisma is using,
# row counts in every candidate .db file, and Prisma client staleness.
#
# Usage:  ./diagnose.sh
# Optional:  PORT=3000 ./diagnose.sh  (default 3000)

set -u
PORT="${PORT:-3000}"
cd "$(dirname "$0")/.." || exit 1

echo "=== 1. Dev server on :$PORT ==="
lsof -i ":$PORT" 2>/dev/null | head -3 || echo "  Not running"
echo

echo "=== 2. .env files in project ==="
find . -maxdepth 2 -name ".env*" -not -path "./node_modules/*" 2>/dev/null
for f in .env .env.local prisma/.env; do
  [ -f "$f" ] && { echo "--- $f ---"; cat "$f"; echo; }
done
echo

echo "=== 3. .db files in project (size + row count) ==="
for db in $(find . -maxdepth 3 -name "*.db" -not -path "./node_modules/*" 2>/dev/null); do
  size=$(stat -f%z "$db" 2>/dev/null || stat -c%s "$db" 2>/dev/null)
  tables=$(sqlite3 "$db" ".tables" 2>/dev/null | wc -w | tr -d ' ')
  rows=$(sqlite3 "$db" "SELECT COUNT(*) FROM PdbStructure" 2>/dev/null || echo "N/A")
  printf "  %-50s  size=%-8s  tables=%-3s  PdbStructure rows=%s\n" \
    "$db" "$size" "$tables" "$rows"
done
echo

echo "=== 4. Prisma client staleness ==="
if [ -f node_modules/.prisma/client/index.js ]; then
  echo "  client exists, mtime:"
  stat -f "    %Sm  %N" node_modules/.prisma/client/index.js 2>/dev/null || \
  stat -c "    %y  %N" node_modules/.prisma/client/index.js 2>/dev/null
  if [ -f prisma/schema.prisma ]; then
    echo "  schema mtime:"
    stat -f "    %Sm  %N" prisma/schema.prisma 2>/dev/null || \
    stat -c "    %y  %N" prisma/schema.prisma 2>/dev/null
    echo "  → If client is OLDER than schema, run: npx prisma generate"
  fi
else
  echo "  ⚠  no generated client — run: npx prisma generate"
fi
echo

echo "=== 5. Live API probe ==="
for endpoint in / /api/entries?limit=1 /api/activity?limit=1 /api/snapshots; do
  http=$(curl -s -o /dev/null -w "%{http_code}" --max-time 5 "http://localhost:$PORT$endpoint" 2>/dev/null)
  body=$(curl -s --max-time 5 "http://localhost:$PORT$endpoint" 2>/dev/null | head -c 120)
  printf "  %-30s  HTTP %s  body: %s\n" "$endpoint" "$http" "$body"
done
echo

echo "=== 6. Schema.prisma datasource ==="
grep -A2 "datasource" prisma/schema.prisma 2>/dev/null | head -5
echo
echo "Done. If 5 shows HTTP 200 with empty/zero data and 3 shows data elsewhere,"
echo "the most likely cause is path resolution: file:./X.db is schema-relative,"
echo "not CWD-relative. Fix: use absolute path in .env (see SKILL.md §1)."
