# Cron Status Diagnosis — Answering "Did the Daily Report Run?" / "Did We Get New Papers?"

User questions like "结构生物学文献日报获取到新的结构文献了吗？" or "今天文献日报跑了吗？" require a **standardized diagnosis workflow** — don't improvise terminal commands. Follow this recipe.

## Standard Diagnosis Flow (run in this order)

### Step 1 — Identify the cron job
```python
cronjob(action='list')
# Look for job named: 结构生物学文献日报（多智能体对抗评审版）
# Job ID: 6b1e62201077 (current as of 2026-06)
```

Read from the list:
- `last_run_at` — when did it last run?
- `last_status` — `ok` / `error` / `silent`
- `state` — `scheduled` / `paused` / etc.
- `next_run_at` — when's the next run?

### Step 2 — Inspect the actual output file
```bash
ls -lt ~/.hermes/cron/output/{job_id}/ | head -10
```

**⚠️ CRITICAL PITFALL — output files are prompt snapshots, not execution logs:**

The `.md` files in `~/.hermes/cron/output/{job_id}/` contain:
- The full prompt (with skill content embedded)
- A `## Response` section that may contain ONLY a template bash block, NOT actual execution
- A `## Error` section if the run failed

**Do NOT grep for PMIDs in these files expecting to find today's papers.** The actual paper Markdown files live elsewhere:
```
/Users/lijing/Documents/my_note/LLM-Wiki/daily-reports/structural-biology/{YYYY-MM-DD}/
```

**What you CAN extract from the output file:**
- Whether the cron returned an Error (check `## Error` section)
- Whether the agent's `## Response` contains a "今日无新论文" or "0 papers" message
- Last-line check: does it end with `[SILENT]`? (Suppressed delivery — see cron-delivery-behavior.md)

### Step 3 — Check the actual report directory
```bash
ls -lt /Users/lijing/Documents/my_note/LLM-Wiki/daily-reports/structural-biology/ | head -10
# Find the most recent YYYY-MM-DD/ folder — that's the last successful report
```

If a date folder exists with `PMID-*.md` files inside, that date's papers were processed and saved.

### Step 4 — Synthesize a 1-paragraph answer

Report to user:
1. **Cron state**: last run timestamp + status (ok/error/silent)
2. **Most recent report date**: which YYYY-MM-DD/ folder has papers
3. **Gap analysis**: how many days between today and last report folder
4. **Likely cause of any gap**:
   - Weekend (Sat/Sun) — normal, journals don't publish
   - Multiple days missing with errors — likely MiniMax 429 rate limit (see below)
   - Status `ok` but no new folder — task ran but found no new structural biology papers

## Common Failure Modes (2026-06 observed)

### MiniMax `free-models-per-day` 429 Rate Limit
**Symptom**: `RuntimeError: HTTP 429: Rate limit exceeded: free-models-per-day-stealth.`
**Frequency**: Observed 3+ times in one week (2026-06-08 04:00, 2026-06-09 04:00, 2026-06-06 partial).
**Impact**: Cron job may complete data fetch but fails on the LLM semantic-filtering or translation step. Result: NO new papers saved that day even though `last_status: ok` was not returned (the task itself errored).

**Workaround** (encoded in skill prompt — see "Translation Override" section):
- Skill prompt explicitly forbids calling `api.minimaxi.com` for translation
- Use agent's own language ability for translation
- If translation still fails, output English-only abstracts

### Weekend Gap (Normal)
PubMed indexes few to no new papers on Sat/Sun because major journals don't publish. A 2-3 day gap from Fri → Mon is normal.

**Do NOT diagnose as a failure.** Tell the user "周末无新论文属正常现象" (weekend — no new papers is normal).

### Output File Shows Only Template Bash
**Symptom**: `## Response` section contains a `bash` code block with template commands but no actual execution output.
**Cause**: The cron agent's final response was the bash block itself, OR the prompt was snapshot with the response template embedded.
**Verification**: Check if a new daily-reports/{date}/ folder was created. If not, the cron did NOT successfully complete the pipeline.

## Example Synthesis (2026-06-10 conversation)

User: "结构生物学文献日报获取到新的结构文献了吗？"

Diagnosis output:
```
✅ Cron 6b1e62201077 已启用，每日 06:00 执行
- 今天 06-10 06:01 已成功运行（last_status: ok）
- 上次新建日报文件夹：2026-06-06/（2 篇 PMID: 42248902, 42248820）
- 6/7、6/8、6/9 无新文件夹：周末 + 多次 429 限速
- 根因：MiniMax free-models-per-day 配额反复触发
```

## Do NOT

- ❌ Grep the cron output file for PMIDs (it's a prompt snapshot, not data)
- ❌ Trust `last_status: ok` as proof of new papers — status reflects cron exit, not paper count
- ❌ Manually re-run the cron to "fix" a gap without checking why it failed first
- ❌ Diagnose weekend gaps as failures

## See Also

- `references/cron-delivery-behavior.md` — [SILENT] vs explicit-zero-paper messages
- `references/2026-06-06-session-pitfalls.md` — MiniMax 2056 quota error (similar but different from 429)
- `references/MiniMax-api-rate-limit.md` (if exists) — full rate-limit recovery playbook
