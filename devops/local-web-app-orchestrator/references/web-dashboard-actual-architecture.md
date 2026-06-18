# web-dashboard — Actual Architecture & Port Strategy (2026-06-10)

## Current Port Allocation Strategy

**Rule**: dev 用 300X，prod 用 400X，同一项目末尾数字一致。web-dashboard 自身固定 3000。

| 项目 | dev | prod | 路径 |
|------|-----|------|------|
| web-dashboard | 3000 | 3000 | `~/Projects/web-dashboard/` — 自身，不显示在列表中 |
| Hermes Web | 3001 | 4001 | `~/Projects/hermes-web/` |
| Script Manager | 3002 | 4002 | `~/Projects/script-manager/` |
| PDB Tracker Local | 3003 | 4003 | `~/Projects/pdb-tracker-local/` |
| Protein Design Studio | 3004 | 4004 | `~/Projects/protein-design-sdudio/` |
| PPTX Template Editor | 3005 | 4005 | `~/Projects/pptx-template-editor/` |
| Virtual Lab | 3006 | 4006 | `~/Projects/Virtual-lab/` |
| Open WebUI | 8080 | - | 不变，不纳入 dashboard 管理 |
| OpenClaw Gateway | - | 18789 | 不变，不纳入 dashboard 管理 |

**Hermes Web 不再特殊**：从 3010→3001，与其他项目统一。dev 脚本统一用 `next dev -p ${PORT:-3001}`。

## Critical Rules for All Managed Projects

### 1. dev 脚本必须支持 PORT 环境变量

```json
"dev": "next dev -p ${PORT:-300X} -H 0.0.0.0"
```

**禁止**在 dev 脚本中硬编码 `-p 3000`（会导致与 web-dashboard 自身冲突）。

Dashboard 的 `process-manager.ts` 会通过 `PORT: String(port)` 注入端口。如果 child 脚本不支持 PORT，启动后会在错误的端口上运行，Dashboard 显示状态正常但实际端口不一致。

### 2. prod (start) 脚本必须用 standalone 模式 + PORT

```json
"start": "NODE_ENV=production PORT=${PORT:-400X} bun .next/standalone/server.js"
```

**禁止** `start` 脚本用 `next dev`（script-manager 曾犯此错——start 脚本写成了 `next dev -p 3003 --turbopack`，导致 build + start 时实际启动的是 dev server 而非 production standalone）。

### 3. build 脚本必须同步到 standalone 目录

Next.js standalone 模式的 `.next/standalone/server.js` 需要以下文件：

```json
"build": "next build && mkdir -p .next/standalone && cp -r .next/static .next/standalone/.next/ && cp -r .next/server .next/standalone/.next/ && cp -r public .next/standalone/ && cp .next/BUILD_ID .next/standalone/.next/BUILD_ID && cp .next/*.json .next/standalone/.next/"
```

**nextjs-build-cache-trap**：增量 `bun run build` 可能不更新 `.next/static/` 中的客户端 bundle，导致 standalone 目录中 CSS/JS 404。若遇到此问题，必须 `rm -rf .next && bun run build` 完整重建。

验证方法：build 前后分别检查 `.next/static/` 和 `.next/standalone/.next/static/` 中的文件名是否一致。

### 4. standalone server.js 必须读取 process.env.PORT

所有 standalone server.js 模板：
```js
const currentPort = parseInt(process.env.PORT, 10) || 400X  // 默认 prod 端口
```

**禁止**默认 3000。process-manager 会注入 PORT，但 fallback 值应当是 prod 端口。

## Database Location

- **Prisma SQLite**: `~/Projects/web-dashboard/db/custom.db`
- **Also present**: `standalone/db/custom.db`（副本，需要同步）
- **Table names**: `Project`, `Environment`（大写开头）
- **Do NOT use** `web-dashboard.db`（空文件，没有表）

### Direct SQLite Fix Pattern

当 Dashboard API 不可用时，直接修改数据库：

```bash
# 先写 SQL 到文件，再执行（避免 heredoc 中 && 被 shell 解析为后台命令）
cat > /tmp/fix.sql <<'SQLEOF'
UPDATE Environment SET port = 3003 WHERE projectId = '...' AND name = 'dev';
SQLEOF
sqlite3 ~/Projects/web-dashboard/db/custom.db < /tmp/fix.sql
```

**Then copy to standalone**: `cp db/custom.db standalone/db/custom.db`

## process-manager.ts Key Behavior

- Passes `PORT: String(port)` env var to child processes
- Child's `cmd` should NOT hardcode `-p` port flag
- `RESERVED_PORTS` includes 3000（web-dashboard self）
- Logs to `/tmp/web-dashboard-logs/<projectId>:<envName>.log`
- `startProcess()` 有 2s 等待后检查端口，build 中的项目会显示 `[WAIT]` — 这是正常的
- `isCommandSafety()` 检查命令前缀白名单，支持 `VAR=value` 前缀（如 `NODE_OPTIONS=... bun run start`）

## web_apps.json vs Database

- `standalone/data/web_apps.json`：种子/模板文件，用于 "Add Project" 时的默认值
- `db/custom.db`（Prisma）：实际运行时的项目注册表
- 两者**不同步**。修改 web_apps.json 不影响已存在的项目。

## Rebuild 流程

Dashboard 的 rebuild-project route：
1. 杀掉 prod 端口上的旧进程
2. 执行 `bun run build`（在项目目录，timeout 300s）
3. 复制 `.next/static` → `.next/standalone/.next/`
4. 复制 `public` → `.next/standalone/`
5. 启动 standalone server（带 PORT 环境变量）

**script-manager 锁文件问题**：如果 `.next/lock` 存在，build 会失败（`Unable to acquire lock`）。Dashboard rebuild 前需手动删除锁文件。

## Common Pitfalls

### 端口不一致的三种表现
1. **Dashboard 显示运行，但实际端口不对**：child 脚本硬编码端口，Dashboard 注入的 PORT 被忽略
2. **Dashboard 显示运行，但页面无 CSS/JS**：standalone 目录未同步最新 build 产物（nextjs-build-cache-trap）
3. **Dashboard 显示运行，但页面白屏/报错**：child 代码 bug（如 `timeAgo is not defined`），与端口无关

### 排查 `Module not found ".next/standalone/server.js"`
项目没有 standalone 目录。原因：
- `build` 脚本没有 `cp -r .next/server .next/standalone/.next/`（早期模板只复制了 static）
- 需要完整 rebuild 生成 standalone

### 排查顺序
1. `lsof -iTCP:<port> -sTCP:LISTEN` — 确认端口确实在监听
2. `curl -s -o /dev/null -w "%{http_code}" http://localhost:<port>` — 确认 HTTP 正常
3. 浏览器 DevTools Network tab — 确认 CSS/JS 没有 404
4. 浏览器 Console — 确认没有 JS runtime error
5. Dashboard 日志 `/tmp/web-dashboard-logs/<project>:<env>.log`
