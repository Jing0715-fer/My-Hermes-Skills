# E2E Test Results 2026-07-07

All 11 panels now use real Hermes data. Build passes.

New API Routes:
- /api/memory: reads ~/.hermes/memories/*.md (2 entries)
- /api/agents: reads cron jobs + gateway state (4 agents)
- /api/voice: reads config.yaml voice section
- /api/profiles: reads config.yaml + profiles dir

Fixes: Memory/Agents/Voice/Profiles panels mock data removed, replaced with real API loading via useEffect+fetch pattern.
Sidebar DndKit fix: onClick moved from draggable div to Icon/label children.
Memory panel fully rewritten after subagent syntax errors.

Known issues: Sidebar browser_click still unreliable, use Cmd+1~9 shortcuts.
Voice/Profiles have no keyboard shortcut (panels 9-10).
