#!/usr/bin/env bash
# fix-sqlite-datetime.sh — Bulk-normalize SQLite DateTime columns to ISO 8601 UTC.
#
# Use when: Prisma API routes return 500 with "Invalid value for argument 'createdAt'.
# Expected DateTime." or "Type 'DateTime' not supported" (Prisma P2023/P2009),
# and a SELECT shows the affected rows use the legacy "YYYY-MM-DD HH:MM:SS" format
# (no 'T' separator, no timezone).
#
# Usage:
#   ./fix-sqlite-datetime.sh <db-file> [model1] [model2] ...
#
# Examples:
#   ./fix-sqlite-datetime.sh ./prisma/dev.db
#   ./fix-sqlite-datetime.sh ./prisma/dev.db Evaluation WeeklySnapshot
#
# The script will:
#   1. List the tables that have any rows with non-ISO createdAt/updatedAt
#   2. Print a dry-run SELECT for each candidate model
#   3. Ask for confirmation before running UPDATE
#   4. Apply REPLACE(REPLACE(col, ' ', 'T'), '') || 'Z' to convert to ISO 8601 UTC
#
# SAFETY: Always do a dry run first (the script's default behavior). Back up the DB
# file before running UPDATE in production.
#
# To add new models, append to the MODELS array below.

set -euo pipefail

DB="${1:-}"
shift || true
MODELS=("$@")

if [ -z "$DB" ] || [ ! -f "$DB" ]; then
  echo "Usage: $0 <db-file> [model1 model2 ...]" >&2
  exit 1
fi

if [ ${#MODELS[@]} -eq 0 ]; then
  # Default to the common Prisma DateTime column names
  MODELS=(Evaluation WeeklySnapshot PubMedArticle PdbStructure Activity)
fi

echo "=== Database: $DB ==="
echo "=== Models to inspect: ${MODELS[*]} ==="
echo

# 1. Find tables that actually exist
EXISTING_MODELS=()
for m in "${MODELS[@]}"; do
  if sqlite3 "$DB" "SELECT name FROM sqlite_master WHERE type='table' AND name='$m'" | grep -q "^$m$"; then
    EXISTING_MODELS+=("$m")
  else
    echo "  SKIP: $m (table not found)"
  fi
done

if [ ${#EXISTING_MODELS[@]} -eq 0 ]; then
  echo "No matching tables found. Exiting."
  exit 0
fi

echo
echo "=== Dry run: rows with non-ISO DateTime values ==="
for m in "${EXISTING_MODELS[@]}"; do
  for col in createdAt updatedAt; do
    if sqlite3 "$DB" "PRAGMA table_info('$m')" | cut -d'|' -f2 | grep -qx "$col"; then
      COUNT=$(sqlite3 "$DB" "SELECT COUNT(*) FROM $m WHERE $col NOT LIKE '%T%' AND $col IS NOT NULL")
      if [ "$COUNT" -gt 0 ]; then
        echo "  $m.$col: $COUNT non-ISO row(s)"
      fi
    fi
  done
done

echo
echo "=== Sample of bad rows (first 3 per model) ==="
for m in "${EXISTING_MODELS[@]}"; do
  for col in createdAt updatedAt; do
    if sqlite3 "$DB" "PRAGMA table_info('$m')" | cut -d'|' -f2 | grep -qx "$col"; then
      echo "--- $m.$col ---"
      sqlite3 "$DB" "SELECT id, $col FROM $m WHERE $col NOT LIKE '%T%' AND $col IS NOT NULL LIMIT 3" || true
    fi
  done
done

echo
read -p "Apply UPDATE to convert to ISO 8601 UTC? (yes/no): " CONFIRM
if [ "$CONFIRM" != "yes" ]; then
  echo "Aborted."
  exit 0
fi

# 2. Apply the fix
echo
echo "=== Applying fix ==="
for m in "${EXISTING_MODELS[@]}"; do
  for col in createdAt updatedAt; do
    if sqlite3 "$DB" "PRAGMA table_info('$m')" | cut -d'|' -f2 | grep -qx "$col"; then
      BEFORE=$(sqlite3 "$DB" "SELECT COUNT(*) FROM $m WHERE $col NOT LIKE '%T%' AND $col IS NOT NULL")
      if [ "$BEFORE" -gt 0 ]; then
        sqlite3 "$DB" "UPDATE $m SET $col = REPLACE($col, ' ', 'T') || 'Z' WHERE $col NOT LIKE '%T%'"
        echo "  $m.$col: updated $BEFORE row(s)"
      fi
    fi
  done
done

echo
echo "=== Verification (should be 0 violations) ==="
for m in "${EXISTING_MODELS[@]}"; do
  for col in createdAt updatedAt; do
    if sqlite3 "$DB" "PRAGMA table_info('$m')" | cut -d'|' -f2 | grep -qx "$col"; then
      REMAINING=$(sqlite3 "$DB" "SELECT COUNT(*) FROM $m WHERE $col NOT LIKE '%T%' AND $col IS NOT NULL")
      echo "  $m.$col: $REMAINING remaining"
    fi
  done
done

echo
echo "Done. Restart your Next.js server to re-establish Prisma client connections."
