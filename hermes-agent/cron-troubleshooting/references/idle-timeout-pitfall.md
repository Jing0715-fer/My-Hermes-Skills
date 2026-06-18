# Cron Idle Timeout — Detailed Reference

## Mechanism (from `agent/cron/scheduler.py`)

The cron scheduler monitors the agent's `seconds_since_activity` value and kills the job if no activity is detected for the configured window.

**What counts as activity** (calls `agent._touch_activity()`):
- Tool calls (every `handle_function_call` invocation)
- API calls to the model provider
- Stream deltas from streaming responses

**What does NOT count as activity**:
- LLM thinking (the gap between tool calls where it's planning the next move)
- Pure `time.sleep()` waits
- Background subprocess execution (the parent agent has no activity while a subprocess runs)
- File system polling loops that don't invoke tools

**Default idle window**: 600s (10 min). Read from `os.getenv("HERMES_CRON_TIMEOUT", "")` → defaults to 600.0. Set `0` to disable the check entirely (unlimited).

## Why this bites long LLM-driven jobs

A typical multi-step LLM cron job has this pattern:
1. Fetch data (API call — 5-30s, counts as activity)
2. Run classification (one API call per paper, ~5s each — counts as activity)
3. **LLM thinks about how to format the report** (idle timer running, no tool calls)
4. **Wait for translation script to finish** (idle timer running, no tool calls)
5. Generate files (terminal calls — counts as activity)
6. Write to DB (terminal call — counts as activity)
7. Build Feishu notification (idle timer running while LLM drafts text)
8. Send notification (terminal call — counts as activity)

If steps 3, 4, or 7 take >10 min combined, the job is killed mid-execution. The error in `last_delivery_error` will be a `TimeoutError` (not a model API error).

## Observed Cases

- **2026-06-02 04:20**: Multi-agent adversarial review + translation pipeline. Killed at 603s during Feishu notification drafting.
- **2026-06-02 09:56** (manual re-run): Killed during long Feishu message construction.

## Diagnostic Command

```bash
# Find the most recent run for a job
ls -t ~/.hermes/cron/output/<job_id>/ | head -1

# Check if it ended with TimeoutError
grep -l "TimeoutError" ~/.hermes/cron/output/<job_id>/<run>.md

# Check what was happening at time of kill (the "last_activity" field)
grep "last_activity=" ~/.hermes/logs/agent.log | tail -3
```

## Three Solutions (ranked by preference)

### 1. Heartbeat Checkpoint (Best for LLM jobs ≤ 1 hour)

Inject a checkpoint rule into the cron job's prompt. The LLM treats it as a required step and calls `terminal` to echo progress lines, which counts as activity.

Template:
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
```

Edit the job with:
```bash
# Backup first
hermes cron list | grep <job_id>  # confirm job exists
# Then use skill-managed edit pattern (read prompt from jobs.json, modify, write back)
# OR use the CLI: hermes cron edit <job_id> --prompt "$(cat new_prompt.txt)"
```

### 2. Split the Job (For genuinely long jobs)

- Job A: data fetch + filtering + DB write (5-10 min, fits in 600s)
- Job B: optional review/notification (separate cron, can be longer)

```bash
hermes cron create \
  --name "Job A: Fetch+Filter" \
  --schedule "0 4 * * *" \
  --prompt "..." \
  --skill scientific-literature-tracker

hermes cron create \
  --name "Job B: Review" \
  --schedule "0 5 * * *" \
  --prompt "..." \
  --skill deep-research-report
```

### 3. `HERMES_CRON_TIMEOUT=0` (Unlimited — risky)

```bash
# Add to gateway env
export HERMES_CRON_TIMEOUT=0
# Restart gateway
hermes gateway restart
```

⚠️ Only use when the job is well-tested and always completes. A stuck loop will burn tokens indefinitely.

## What Does NOT Fix It

- ❌ Raising `max_iterations` in agent config (that's API call count, not idle time)
- ❌ Setting `repeat: 1` (that's run count, not duration)
- ❌ Using `cron run` to "trigger faster" (the trigger is independent of the timeout)
- ❌ Splitting the prompt into smaller `hermes cron create` calls scheduled the same minute (they'll all hit the same gateway timeout)
