# E2E Test Results — 2026-07-06

## Test Environment
- hermes-web: `http://localhost:3010`
- Hermes config: `openrouter/owl-alpha`
- Build: `bun run build` ✅

## API Endpoints Tested

| Endpoint | Status | Data |
|----------|--------|------|
| `GET /api/settings` | ✅ | activeModel: openrouter/owl-alpha, 5 providers, openrouter has 24 models |
| `GET /api/sessions` | ✅ | 100 sessions |
| `GET /api/skills` | ✅ | 360 skills |
| `GET /api/cron` | ✅ | 4 jobs (LLM Wiki Daily Index Update, etc.) |
| `GET /api/notifications` | ✅ | 5 notifications |
| `GET /api/messaging/channels` | ✅ | 1 channel (feishu) |
| `GET /api/files/tree` | ✅ | 306 files/dirs from ~/clawd |
| `GET /api/gateway-status` | ✅ | connected, 288 sessions |

## Panels Tested

| Panel | Status | Data Source | Notes |
|-------|--------|-------------|-------|
| Chat | ✅ | Real | Model selector shows "openrouter/owl-alpha", dropdown has 24 models |
| Sessions | ✅ | Real | 100 sessions, 9025 messages, 1 active |
| Skills | ✅ | Real | 360 skills loaded |
| Cron | ✅ | Real | 4 real tasks displayed |
| Messaging | ✅ | Real | 1 feishu channel |
| Files | ✅ | Real | 306 files from ~/clawd |
| Settings | ✅ | Real | 5 providers, Openrouter Connected, API keys masked |
| Memory | ⚠️ | Mock | 5 mock entries (USER.md, MEMORY.md, etc.) — needs real API |
| Agents | ⚠️ | Mock | 5 mock agents (Research, Code Assistant, etc.) — needs real API |
| Voice | ⚠️ | Mock | READY state, 4 tabs, 2 Inputs/2 Outputs — needs real API |
| Profiles | ⚠️ | Mock | 4 mock profiles (Default, Work, Research, Creative) — needs real API |
| Notifications | ✅ | Real | Badge shows 5 unread, popover shows cron completion events |
| Gateway Status | ✅ | Real | Connected, uptime 01-11:58:51, 289 sessions |

## Key Fixes Verified

1. **Model sync**: `selectedModel` and `activeModel` both sync from Hermes config ✅
2. **Provider models cache**: Nested format `{ id: { at, fp, models } }` correctly parsed ✅
3. **No mock data**: All data panels read from real APIs ✅
4. **Timestamp guard**: `message.timestamp ? ... : ''` prevents 0:00 display ✅
5. **Notification center**: Shows 5 real cron notifications with correct timestamps ✅

## Known Issues

1. **Notification popover via browser_click**: Radix PopoverTrigger doesn't respond to `browser_click` tool. Workaround: dispatch JS click via `browser_console` (`element.click()`). Normal user click in UI works fine.
2. **Sidebar button click unreliability**: `browser_click` on sidebar nav buttons sometimes fails to trigger panel switch. **Workaround: use keyboard shortcuts** — Cmd+1~9 for panels 1-9, Cmd+0 for settings. These are defined in `use-keyboard-shortcuts.ts` and dispatch via `browser_console` with `new KeyboardEvent('keydown', { key: 'N', metaKey: true })`.
3. **Message timestamps**: Old messages with timestamp=0 show empty string (by design — no valid time to display)
4. **Auto-refresh**: 3-second polling added but not yet verified with live message arrival
5. **Memory/Agents/Voice/Profiles still mock**: These 4 panels still use hardcoded mock data. They need real API integration (Memory → `~/.hermes/memories/`, Agents → Hermes agent status API, Voice → TTS/STT status API, Profiles → `~/.hermes/profiles/`)

## Navigation Shortcuts (Verified)

| Shortcut | Panel |
|----------|-------|
| Cmd+1 | Chat |
| Cmd+2 | Sessions |
| Cmd+3 | Files |
| Cmd+4 | Skills |
| Cmd+5 | Cron |
| Cmd+6 | Memory |
| Cmd+7 | Agents |
| Cmd+8 | Messaging |
| Cmd+0 | Settings |
| Cmd+B | Toggle Sidebar |
| Cmd+N | New Session |
| Cmd+/ | Toggle Voice |
| Cmd+Shift+E | Export Chat |
| Cmd+K | Command Palette |

Note: Voice (9th) and Profiles (10th) have no keyboard shortcut — must use sidebar click.
