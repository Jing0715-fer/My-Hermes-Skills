---
name: cron-scheduler-limitations
description: Cron scheduler environment constraint - no croniter package, duration-based schedules only
---
# Cron Scheduler Limitations

## Environment Constraint

The cron server (scheduler) does **NOT** have the `croniter` Python package installed.

## Impact

- **Cannot use** standard cron expressions: `0 9 * * *`, `*/15 * * * *`, etc.
- **Can only use** duration-based expressions: `every 24h`, `every 30m`, `every 1440m`

## Workaround

When creating cron jobs, use duration format instead of cron format:

```python
# BAD - will fail
schedule="0 9 * * *"

# GOOD - works
schedule="every 24h"      # 24 hours
schedule="every 1440m"   # 1440 minutes = 24 hours
schedule="every 12h"      # 12 hours
schedule="every 30m"      # 30 minutes
```

## Behavior

- Jobs with cron expressions fall back to default or fail silently
- Duration-based schedules work correctly
- `every 1440m` is equivalent to `every 24h`

## Important Note

If the user needs strict time-based scheduling (e.g., exactly 9:00 AM daily), suggest using system crontab instead:
```bash
0 9 * * * /path/to/script.sh
```

## Delivery Configuration (`deliver` field)

Cron job output delivery is controlled by the `deliver` field. Getting this wrong is a common source of confusion — the user expects notifications but gets silence.

| Value | Behavior | Use when |
|---|---|---|
| `"local"` | Saves output to `~/.hermes/cron/output/<job-id>/` only. **No notification sent.** | Background tasks the user doesn't need immediate alerts for (e.g., index updates, cleanup) |
| `"origin"` | Delivers output to the **origin session** (the chat where the cron was created). In embedded contexts (Feishu, Discord), this goes to that platform's home channel. | Tasks where the user wants a summary in their chat |
| `"feishu"` | Delivers output directly to Feishu. | Tasks where the user explicitly wants Feishu notifications |

**Common mistake**: Setting `deliver: "local"` for tasks the user expects notifications from. The task runs successfully (`last_status: "ok"`) but the user never hears about it.

**How to diagnose**: If the user says "I didn't get a notification" but `last_status` is `"ok"`, check `deliver`:
- `"local"` → expected behavior (no notification). Change to `"origin"` or `"feishu"` if they want alerts.
- `"origin"` → output went to the origin session. In Feishu-embedded contexts, this should appear in the chat. If it didn't, the origin session may not be connected to Feishu.

**How to fix**: Update the job with the correct deliver setting:
```python
# In a Hermes session:
cronjob(action='update', job_id='<id>', deliver='origin')
```

**Note on `"origin"` in Feishu contexts**: When Hermes is connected to Feishu, `deliver: "origin"` should deliver to the Feishu chat. However, this depends on the session routing being correctly configured. If the user reports not receiving `"origin"` deliveries in Feishu, try `deliver: "feishu"` explicitly.
