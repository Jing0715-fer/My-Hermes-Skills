#!/usr/bin/env bash
# LLM Wiki 一致性 lint 脚本
# 用法: bash lint_wiki.sh [WIKI_ROOT]
#   WIKI_ROOT 默认 /Users/lijing/Documents/my_note/LLM-Wiki

set -euo pipefail

WIKI_ROOT="${1:-/Users/lijing/Documents/my_note/LLM-Wiki}"
INDEX="$WIKI_ROOT/index.md"
LOG="$WIKI_ROOT/log.md"

if [[ ! -d "$WIKI_ROOT" ]]; then
  echo "ERROR: WIKI_ROOT not found: $WIKI_ROOT" >&2
  exit 1
fi

echo "=== LLM Wiki Lint ==="
echo "WIKI_ROOT=$WIKI_ROOT"
echo "INDEX=$INDEX"
echo "LOG=$LOG"
echo

# Section 实际文件数
count_files() {
  case "$1" in
    "pdb_weekly_report")
      ls "$WIKI_ROOT/wiki/$1"/*.md 2>/dev/null | grep -v -E '/(index|log)\.md$' | wc -l | tr -d ' '
      ;;
    "evaluations")
      ls "$WIKI_ROOT/wiki/$1"/*.md 2>/dev/null | wc -l | tr -d ' '
      ;;
    "summaries")
      find "$WIKI_ROOT/wiki/$1/" -maxdepth 1 -type f -name '*.md' 2>/dev/null | wc -l | tr -d ' '
      ;;
    "syntheses_md")
      ls "$WIKI_ROOT/wiki/syntheses"/*.md 2>/dev/null | wc -l | tr -d ' '
      ;;
    "syntheses_html")
      ls "$WIKI_ROOT/wiki/syntheses"/*.html 2>/dev/null | wc -l | tr -d ' '
      ;;
    "pubmed_reports")
      ls "$WIKI_ROOT/wiki/$1"/*.md 2>/dev/null | wc -l | tr -d ' '
      ;;
    "concepts")
      find "$WIKI_ROOT/wiki/$1/" -maxdepth 1 -type f -name '*.md' 2>/dev/null | wc -l | tr -d ' '
      ;;
    *)
      echo "unknown section: $1" >&2
      echo 0
      ;;
  esac
}

# Section header 中的数字
count_header() {
  grep -E "^## $2" "$INDEX" | sed -E 's/.*\(([0-9]+)\).*/\1/' | head -1
}

# Section bullet 数
count_bullets() {
  sed -n "/^## $2/,/^## /p" "$INDEX" | grep -cE '^\- \[\['
}

# 验证
verify_section() {
  local label="$1"
  local section_dir="$2"
  local section_name="$3"
  local files header bullets
  files=$(count_files "$section_dir")
  header=$(count_header "$section_dir" "$section_name")
  bullets=$(count_bullets "$section_name")
  printf "%-25s files=%-3s header=%-3s bullets=%-3s " "$label" "$files" "$header" "$bullets"
  if [[ "$files" == "$header" && "$header" == "$bullets" ]]; then
    echo "✅"
    return 0
  else
    echo "❌ MISMATCH"
    return 1
  fi
}

errors=0
verify_section "PDB Weekly Reports" "pdb_weekly_report" "PDB Weekly Reports" || errors=$((errors+1))
verify_section "PDB Evaluations"   "evaluations"       "PDB Evaluations"   || errors=$((errors+1))
verify_section "Summary Pages"     "summaries"         "Summary Pages"     || errors=$((errors+1))
verify_section "PubMed Reports"    "pubmed_reports"    "PubMed Daily Reports" || errors=$((errors+1))
verify_section "Syntheses (.md)"   "syntheses_md"      "Syntheses"         || errors=$((errors+1))
verify_section "HTML Slides"       "syntheses_html"    "HTML"              || errors=$((errors+1))
verify_section "Concepts"          "concepts"          "Concepts"          || errors=$((errors+1))

# Frontmatter 完整性
echo
echo "=== Frontmatter 完整性 ==="
total=0
missing=0
for f in $(find "$WIKI_ROOT/wiki" -type f -name "*.md" \
            ! -path "*/figures/*" \
            ! -name "index.md" \
            ! -name "log.md"); do
  total=$((total+1))
  first=$(head -1 "$f")
  if [[ "$first" != "---" ]]; then
    missing=$((missing+1))
    echo "  ❌ no frontmatter: ${f#$WIKI_ROOT/}"
  fi
done
echo "  $total files checked, $missing missing frontmatter"

echo
if [[ $errors -eq 0 && $missing -eq 0 ]]; then
  echo "=== ✅ All checks passed ==="
  exit 0
else
  echo "=== ❌ $errors section mismatch(es), $missing frontmatter issue(s) ==="
  exit 1
fi
