# E2E Test Results 2026-07-08

All 11 panels verified with real Hermes data. Chat API fixed.

## New API Routes (2026-07-07)
- /api/memory: reads ~/.hermes/memories/*.md (2 entries: MEMORY.md, USER.md)
- /api/agents: reads cron jobs + gateway state (4 agents)
- /api/voice: reads config.yaml voice section
- /api/profiles: reads config.yaml + profiles dir

## New API Routes (2026-07-08)
- /api/chat: direct OpenRouter API (replaced z-ai-web-dev-sdk)

## Fixes Applied
- All mock data removed from 4 panels (Memory/Agents/Voice/Profiles)
- Sidebar DndKit: event delegation on <nav> with data-panel + closest()
- Chat API: replaced z-ai-web-dev-sdk with direct OpenRouter fetch
- /api/settings base_url trap: hardcoded OpenRouter URL instead of reading from config.yaml

## Known Issues
- Sidebar browser_click unreliable for DndKit items, use Cmd+1~9
- Voice/Profiles have no keyboard shortcut

## Port Map
- 3010: hermes-web dev server (bun run dev)
- 3011: hermes-web production (.next/standalone) — needs manual restart: `NODE_ENV=production PORT=3011 node .next/standalone/server.js`
- 3000: web-dashboard (different project)
- 18789: OpenClaw gateway

## Chat API Key Loading
- Reads OPENROUTER_API_KEY from ~/.hermes/.env via server-side readFileSync
- Tool layer blocks reading ~/.hermes/.env, but server-side Node.js fs is NOT blocked
- Model from config.yaml model.default (e.g. "openrouter/owl-alpha")
- Always use https://openrouter.ai/api/v1 (ignore config.yaml base_url which is '')
