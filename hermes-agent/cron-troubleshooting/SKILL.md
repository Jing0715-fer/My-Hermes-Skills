---
name: cron-troubleshooting
description: Diagnose and fix Hermes cron job issues — non-firing jobs, failed delivery, missing output
---

# Cron Job Troubleshooting

## Symptom
A cron job appears not to run, but `cron status` shows it as active.

## Diagnostic Steps

1. **List jobs**: `hermes cron list` — check `last_run_at`, `last_status`, `last_delivery_error`
2. **Check logs**: `tail ~/.hermes/logs/agent.log | grep -iE 'cron|job'`
3. **Check output dir**: `ls -la ~/.hermes/cron/output/<job_id>/`

## Common Issues

### `deliver: "origin"` fails silently
- `"origin"` tries to resolve the current chat/platform at runtime
- In non-interactive cron context, this often fails with `"no delivery target resolved"`
- **Fix**: Use `deliver: "local"` for reliable storage, or specify explicit target

### `cron run` doesn't execute immediately
- `cron run <job_id>` schedules the job for **next scheduler tick** (~60s), not immediate
- It sets `next_run_at` to ~1 minute ahead; the tick must pass to fire it
- If tick already ran between your `cron run` and when you checked, you missed it
- **Fix**: Use `cron tick` to force an immediate tick, or just wait

### Job runs but fails with `HTTP 429: usage limit exceeded` (2026-06-03)

**Symptom**:
```
RuntimeError: HTTP 429: usage limit exceeded, 5-hour usage limit reached
for Token Plan Starter (4155000/4155000 used),
resets at 2026-06-03T05:00:00+08:00 (2056)
```

The job reaches the model API, starts work, and the API rejects every call because the **rolling-window token quota** is exhausted. Not a code bug, not a timeout, not an env-var issue — a billing/plan window.

**Why this is easy to misdiagnose**: the error message starts with `RuntimeError:` and looks like a code exception. The `(NNNN/limit used)` and `resets at HH:MM:SS` parts are easy to miss in tail output. Search for `429` or `usage limit` first.

**Diagnosis ladder:**
```bash
# 1. Confirm it's a quota issue, not a code bug
tail -100 ~/.hermes/cron/output/<job_id>/<most_recent_run>.md | grep -iE '429|usage limit|rate limit'
# 2. Find the reset time
grep -E 'resets at' ~/.hermes/cron/output/<job_id>/*.md | tail -3
# 3. Check which plan / window is exhausted
grep -E 'Token Plan|5-hour|per minute|per day' ~/.hermes/cron/output/<job_id>/*.md | tail -3
```

**Three fixes, choose based on which provider quota is exhausted:**

**Fix A — Wait for the reset window, then re-run (simplest):** If the reset is short (5-hour rolling, daily, etc.), wait until that timestamp and `cron run <job_id>` again. **Verify with the user that quota has actually reset before firing** — manually re-running a failed job against an exhausted quota will just hit 429 again and waste a job run + tokens.

**Fix B — Reschedule the cron to a quota-safe window:** If the daily schedule (e.g. `0 4 * * *`) keeps landing inside a 5-hour exhaustion window (e.g. 4 AM is 5 hours after a previous day's heavy run), shift the schedule. Use `hermes cron edit <job_id> --schedule "..."`. Verify the new window is clear by waiting one cycle or by inspecting the provider's quota endpoint.

**Fix C — Reduce per-run token consumption:** If the job is genuinely too large for the plan, the real fix is to split the job (see Fix B in the idle-timeout section above) or reduce prompt size / number of API calls. This is a structural change, not a one-line edit.

**Don't** try to "retry harder" with `--no-agent` or `cron tick` — the API will keep returning 429 until the quota resets regardless of how the job is invoked. The only thing that consumes fewer tokens is to do less work, not retry more.

**Related log strings that look like 429 but aren't:**
- `RateLimitError` from some providers — different mechanism, usually per-minute, resets faster
- `429` returned by an *upstream* API the job calls (e.g. PubMed efetch, NCBI) — fix by adding retry/backoff in the job, not by waiting
- `insufficient_quota` (OpenAI-style) — same root cause (billing) but different error string

### Job starts but no output file
- If the job crashes mid-execution, the output may not be written
- Check the log for the job's `Running job` entry and look for completion markers
- Also check: did the subagent actually finish, or was the process killed?

### Job killed mid-run with `TimeoutError: idle for Xs (limit 600s)` (2026-06-02)

**Symptom**:
```
TimeoutError: Cron job 'X' idle for 603s (limit 600s)
```
The job ran for >10 minutes but the scheduler killed it. The error in `last_delivery_error` is a `TimeoutError`, not a model error.

**Root cause**: The cron scheduler tracks `seconds_since_activity` (updated by tool calls, API calls, stream deltas) and kills the job if no activity is detected for the configured idle window. Default is **600s (10 min)**. The job is "active" while it makes tool calls and waits for API responses, but if the LLM enters a long thinking phase, runs a long background script, or waits for a subagent, the idle timer keeps counting.

**Configuration** — `HERMES_CRON_TIMEOUT` env var (read by `agent/cron/scheduler.py`):
```bash
# Default 600s. Set in gateway env to override. 0 = unlimited.
export HERMES_CRON_TIMEOUT=3600  # 1 hour idle limit
```

⚠️ **Critical**: `HERMES_CRON_TIMEOUT` is **gateway-global**, not per-job:
- `hermes cron edit` has no `--timeout` flag
- Changing it requires editing gateway env and restarting the gateway (`hermes gateway restart` or kill+start the daemon)
- Affects ALL cron jobs in the gateway, not just the long-running ones

**Diagnosis**:
```bash
# Confirm idle-kill by checking the job's output markdown — it ends mid-sentence
tail -50 ~/.hermes/cron/output/<job_id>/<most_recent_run>.md

# Look for the diagnostic in agent.log
grep "idle for" ~/.hermes/logs/agent.log | tail -5
# Format: "Job 'X' idle for 603s (inactivity limit 600s) | last_activity=Y | iteration=N/M | tool=Z"
```

**Two fixes, choose based on job structure**:

**Fix A — Heartbeat checkpoint in prompt (RECOMMENDED for LLM-driven jobs)**:
Inject this rule at the top of the cron job's prompt:
```markdown
## ⏰ Heartbeat Checkpoint 规则（防止 idle 超时）

**本任务通过 cron 调度，最大允许 600s 无活动。** 每完成一个 ## 步骤，
**必须**调用 terminal 工具 echo 一行 progress：
\`\`\`bash
echo "✅ [CHECKPOINT $(date +%H:%M:%S)] 第N步完成: <简短说明>"
\`\`\`

**等待后台任务时**，每 3-4 分钟 echo 一次：
\`\`\`bash
echo "⏳ [WAITING $(date +%H:%M:%S)] 后台翻译中... X/N"
\`\`\`

**为什么**: cron 监控 `seconds_since_activity`。Tool 调用、API 调用、
流式输出都会重置计时器。纯思考或纯等待不重置。
```

The LLM will treat the echo as a required step and the terminal tool call counts as activity. This is enough to defeat the idle timer for jobs that take 30-60 minutes if there are natural step boundaries.

**Fix B — Split the job (for jobs that genuinely take >1 hour)**:
- Job A: short data-gathering steps (5-10 min, fits in default 600s)
- Job B: long-running analysis/review (separate cron, can use the heartbeat pattern)
- Use `hermes cron create` for Job B with a more focused prompt

**Fix C — `HERMES_CRON_TIMEOUT=0` (unlimited)**:
- DANGEROUS — a stuck job will run forever consuming tokens
- Only use for well-tested jobs that always complete
- Set in gateway env, not in `hermes cron edit`

**Don't** try to fix this by raising `max_iterations` — that's the loop count, not the idle window.

## Useful Commands
```bash
# Check scheduler status
hermes cron status

# Force run due jobs immediately
hermes cron tick

# Trigger a specific job (runs on next tick ~60s later)
hermes cron run <job_id>

# Watch output in real-time
tail -f ~/.hermes/logs/agent.log | grep cron
```

## Reference Files
- `references/idle-timeout-pitfall.md` — Deep dive on the 600s idle timer, the HERMES_CRON_TIMEOUT env var, the three solution patterns (heartbeat / split / unlimited), and what does NOT fix it. Includes a copy-paste prompt template.
