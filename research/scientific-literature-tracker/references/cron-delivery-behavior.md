# Cron Delivery & [SILENT] Behavior

## How Hermes Cron Delivery Works

When a cron job's agent completes, Hermes checks the **last line** of the output:

| Last line content | Behavior |
|---|---|
| Contains `[SILENT]` (exact string) | Suppresses ALL delivery — no Feishu message, no notification |
| Any other output (including empty lines, whitespace) | Delivers to `deliver` target (e.g., `origin` = Feishu) |

The check is string-based and case-sensitive. `[SILENT]` anywhere in the output suppresses; partial matches like `silent` do NOT.

## When to Use [SILENT]

- Background/catchup jobs that should only notify on actual findings
- Jobs where "nothing found" is not a noteworthy event
- Jobs with separate downstream reporting (e.g., translation script fires after cron completes)

## When NOT to Use [SILENT]

**When the user needs confirmation the cron ran.** The `[SILENT]` string was originally placed in the `scientific-literature-tracker` skill for "no new papers today" cases — but this was wrong. The user's request (2026-05-30): "无新发表论文也飞书通知我一下，确认任务正常执行了" — confirmed they want a delivery even on zero-paper days.

**Correct output for zero-paper days:**
```
✅ 今日无新发表的结构生物学论文，任务已正常执行
```

This is a real Chinese sentence, not a magic string, so it bypasses the `[SILENT]` check and delivers to Feishu.

## Cron Output File Location

Cron session outputs are saved to:
```
~/.hermes/cron/output/{job_id}/cron_{job_id}_{YYYYMMDD_HHMMSS}.md
```

For job `6b1e62201077`:
```
~/.hermes/cron/output/6b1e62201077/
├── 2026-05-29_04-01-59.md
├── 2026-05-30_04-01-59.md  ← [SILENT] suppressed delivery
└── ...
```

## [SILENT] Suppression Chain

```
Agent outputs "[SILENT]" → Hermes sees it in last line → deliver skipped → Feishu: no notification
```

The `deliver: "origin"` setting on the cron job is correct (feishu). The suppression happens at the Hermes scheduler level before delivery is attempted.

## Testing Delivery

To test whether a cron job will deliver without running the full schedule:
```bash
hermes cron run 6b1e62201077
```
Or via the cronjob tool: `cronjob(action='run', job_id='6b1e62201077')`