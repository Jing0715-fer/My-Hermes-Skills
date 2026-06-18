# Cron Lint Runbook (silent-protocol + healthy-state handling)

## TL;DR
- The cron `bb1b4176d72f` runs nightly at 03:00 Beijing time.
- When the wiki is **healthy** (🔴 0 | 🟡 0 | 🟢 all-green), the response should be **silent** — the skill user explicitly says "如果无问题，silent 即可（不打扰用户）".
- The cron profile SILENT delivery channel suppresses anything that is just `[SILENT]`. Do NOT combine `[SILENT]` with a report — pick exactly one.

## Execution order (proven 2026-06-06)

1. `ls wiki/<subdir>/*.md` (or `.html` for syntheses) for every subdir.
2. Read `index.md` to find the current `Last updated:` and `## Section (N)` headers.
3. Compare section header counts vs actual file counts (per subdir).
4. For `pubmed_reports/`: also compare the dates referenced in `index.md` (`grep -oE 'pubmed_structbio_[0-9]{8}'`) vs the actual filenames (`ls *.md`). Match the two sorted 8-digit-date sets.
5. Sanity checks:
   - `find wiki/ -name "*.json"` — must be empty.
   - `find wiki/ -type f -size 0 -not -name ".DS_Store"` — must be empty.
   - `grep -c "^## PubMed" index.md` — must be exactly 1.
6. Run the official lint script for the canonical report:
   ```bash
   python3 ~/.hermes/skills/research/llm-wiki-maintenance/scripts/lint_wiki.py
   ```
7. If everything is green: respond `[SILENT]` and stop. **Do not** append log.md, do not bump `Last updated`. The next cron run will create a new log entry naturally when there is a real change.
8. If issues are found: fix index.md (use `read_file` + `write_file` for table structure, never `patch` on markdown tables), append a `lint` log entry via `cat >> log.md` heredoc, and report findings in the response.

## Things NOT to do on a clean run

- ❌ Don't bump `Last updated` to today if you made no real change. It creates a misleading trail and triggers spurious git diffs.
- ❌ Don't append a "still healthy" log entry. The log is for real operations, not heartbeat.
- ❌ Don't deliver a verbose "all green" report. The user has explicitly opted out of those.

## Script-side guarantees

- `lint_wiki.py` is cron-safe: it's a `.py` file (not `python3 -c`), invoked via plain `terminal`.
- It uses `f.suffix == ".md"` for subdir counts, so it counts metadata files in `pdb_weekly_report/`. The expected `## PDB Weekly Reports (N)` header is `N == total .md files` (reports + index.md + log.md).
- It does **not** extract PubMed stats (stats drift detection is manual — see `pubmed_stats_verification.md`).

## Confirmed workflow date

Last verified 2026-06-08: manual checklist all green (🔴 0 | 🟡 0 | 🟢 10). Wiki stable, no new content since last ingest.
