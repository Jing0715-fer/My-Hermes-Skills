# MiniMax 429 Rate Limit — `free-models-per-day` Quota

## Symptom

```
RuntimeError: HTTP 429: Rate limit exceeded: free-models-per-day-stealth.
# or
RuntimeError: HTTP 429: Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day
```

## Distinguishing from 2056 Quota Exhaustion

The `scientific-literature-tracker` skill already documents **error 2056** (`429 usage limit exceeded (2056)`) in `references/2026-06-06-session-pitfalls.md` — that's **plan-level quota depletion** that won't recover by waiting.

`free-models-per-day` 429 is a **daily free-tier allowance** that **resets at UTC midnight**. Different beast, different fix.

| Error | Type | Recovery | Frequency observed |
|---|---|---|---|
| `2056 usage limit exceeded` | Plan quota depleted | Permanent until plan upgrade | Rare (2026-05) |
| `free-models-per-day-stealth` | Daily free tier rate cap | Reset at UTC midnight | **3+ times/week (2026-06-08, 06-09, 06-10)** |

## How It Breaks the Cron Job

The cron pipeline (job `6b1e62201077`) does:
1. PubMed fetch (network only — no LLM) → usually fine
2. **LLM semantic filtering** (MiniMax call) → **first 429 hit**
3. Translation batch (more MiniMax calls) → cascades
4. Report generation

When step 2 hits 429, the agent either:
- Errors out entirely → `last_status: error` in cron list, no daily-reports/{date}/ folder created
- Or completes the bash template but never saves papers → `last_status: ok` BUT no new folder (deceptive)

## Detection in Cron Output

Look for this exact phrase in `~/.hermes/cron/output/{job_id}/{date}_*.md`:

```bash
grep -A 2 "## Error" ~/.hermes/cron/output/6b1e62201077/{date}_*.md
```

If you see `free-models-per-day` or `free-models-per-day-stealth` → this rate limit fired.

## Recovery / Workarounds

### For cron prompts (already encoded in skill)
The skill's `Translation Override` section already says:
- **NEVER call `api.minimaxi.com` for translation**
- Use the agent's own language ability to translate
- If translation fails entirely, output English-only abstracts

**However**: The semantic-filtering step in Step 1 (LLM decides "is this structural biology?") also needs MiniMax and is NOT covered by the override. If `free-models-per-day` 429 fires there, the job dies before translation.

### For manual recovery when user asks "did we get new papers?"
If diagnosis shows `free-models-per-day` 429 caused a multi-day gap:
1. Inform user of the gap and root cause
2. **Offer to run a manual one-shot** with the override + an alternative classifier (e.g., local keyword filter or subagent with different model)
3. Do NOT silently re-run the cron — it'll hit the same limit immediately if still within the same UTC day

### Long-term fix (not yet implemented)
- Switch LLM classification to a non-MiniMax model (e.g., Claude Haiku via anthropic key, or a local model)
- Or: add a `try/except` wrapper in the cron prompt that falls back to keyword-only classification when MiniMax returns 429

## Observed Pattern (2026-06-08 through 2026-06-10)

| Date | UTC 04:00 run | UTC noon retry | UTC 06:00 (CST 14:00) |
|---|---|---|---|
| 2026-06-08 | ❌ 429 (free-models-per-day) | ✅ "no new papers" (likely keyword fallback) | n/a |
| 2026-06-09 | ❌ 429 (stealth) | ✅ "no new papers" (Jun-8 only, 2 papers classified non-structural) | n/a |
| 2026-06-10 | n/a | n/a | ✅ success (status ok) |

**Pattern**: The first run of the UTC day hits the 429. Subsequent runs of the same day succeed because the failure taught the agent to take a more conservative path (or the daily counter partially reset).

## Related

- `references/2026-06-06-session-pitfalls.md` — error 2056 plan-level quota (different)
- `references/cron-status-diagnosis.md` — full diagnosis workflow
- SKILL.md "Translation Override" section — current skill-level workaround
