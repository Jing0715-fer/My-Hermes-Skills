# Harness Engineering — Key Reference

**Harness Engineering** = Context Engineering + Mechanical Enforcement. The field of building reliable AI coding agents through structural constraints, not prompt engineering alone.

Andrej Karpathy (formally of OpenAI): *"The agents do not listen to my instructions."* —光靠prompt无法让agent听话，必须用机械 enforcement。

## Core Principle

```
Plan → Execute → Commit → Push
          ↓
   Git Hook Enforcement (catch what instructions can't)
```

**Harness vs Skill Collection — Key Distinction:**

| Type | Examples | What they do |
|------|----------|--------------|
| **Harness frameworks** | SWE-agent, microsoft/autogen, harness-engineering | Structural constraints, enforcement layers, stable long-running output |
| **Skill/Plugin collections** | claude-skills (14k stars), everything-claude-code | Domain templates, prompts, best practice docs |

Both star highly on GitHub but serve different purposes. The user explicitly clarified they wanted harness frameworks.

## High-Star Harness Projects

| Project | Stars | Focus |
|---------|-------|-------|
| microsoft/autogen | 57.9k | Multi-agent programming framework |
| SWE-agent (Princeton) | 19.2k | Code editing harness with enforcement |
| jrenaldi79/harness-engineering | 60 | Engineering practices + Claude Code plugin |

## harness-engineering Project (Key Reference)

**URL:** https://github.com/jrenaldi79/harness-engineering

**What it provides:**
- CLAUDE.md templates + path-scoped rules
- `/readiness` skill — scores codebase across 8 pillars, 5 maturity levels
- `/setup` skill — scaffolds enforcement (git hooks, linters, secret scanning)
- 20+ best practices from OpenAI, Anthropic, Augment Code, Andrej Karpathy, Boris Cherny

**Enforcement layers:**
- `.claude/rules/` — path-scoped rules (TDD, code quality, testing)
- Git hooks (pre-commit/pre-push) — blocks bad code before it lands
- Quality gates — lint, format, secret scanning, file size limits

**Integrated workflows:**
- BMAD — 9 agent personas, 34+ workflows, adversarial review
- Superpowers plugin — brainstorming, planning, TDD, subagent dispatch
- Claude Sidecar — parallel multi-LLM review

## Yao Shunyu (AI Researchers) — Two Distinct People

When researching "姚顺雨 / Yao Shunyu", found two different AI researchers:

| Person | Affiliation | GitHub | Focus |
|--------|-------------|--------|-------|
| **Shunyu Yao (ysymyth)** | Princeton NLP | github.com/ysymyth | Language agents, ReAct, Tree of Thoughts, SWE-agent |
| **Shunyu Yao (ShunyuYao)** | Shanghai Jiao Tong | github.com/ShunyuYao | Deep Learning, NeRF |

Do NOT conflate these two — they are different researchers.
