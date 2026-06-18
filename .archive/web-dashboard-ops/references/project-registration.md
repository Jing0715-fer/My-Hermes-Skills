# web-dashboard — Project Registration & Port Management

## Port Allocation Strategy (2026-06-09)

**Rule**: dev 用 300X，prod 用 400X，同一项目末尾数字一致。

| 项目 | dev | prod | 备注 |
|------|-----|------|------|
| Hermes Web | 3010 | 4010 | standalone 模式，PM2 管理 |
| PDB Tracker Web | 3001 | 4001 | |
| Protein Design Studio | 3002 | 4002 | |
| Script Manager | 3003 | 4003 | |
| PPTX Template Editor | 3004 | 4004 | |
| Open WebUI | 8080 | - | 不变 |
| OpenClaw Gateway | - | 18789 | 不变 |
| web-dashboard | 3000 | - | 保留，不显示在列表中 |

**例外**：Hermes Web 用 3010/4010（不是 300X/400X），因为 standalone 模式的 server.js 需要固定端口，且 3001-3005 已分配给其他项目。

## Adding a New Project to web-dashboard

### Overview
Projects are registered directly in the SQLite database at `~/Projects/web-dashboard/db/custom.db`. The web-dashboard UI reads from this database to display project cards with start/stop controls.

### Database Schema (Key Tables)

```
Project (id PK, name, path UNIQUE, description, icon, createdAt, updatedAt)
Environment (id PK, projectId FK, name, cmd, port, envVars, createdAt, updatedAt)
  UNIQUE(projectId, name)
```

**注意**：表名大写（`Project`, `Environment`），db 文件在 `db/custom.db`（不是 `web-dashboard.db`）。

### Step-by-Step: Register a New Project

#### 1. Choose a unique project ID prefix
Use `cmpy_` + slug. Check for duplicates:
```bash
sqlite3 ~/Projects/web-dashboard/db/custom.db "SELECT id, name FROM Project WHERE id LIKE 'cmpy_%';"
```

#### 2. Pick a free port
```bash
sqlite3 ~/Projects/web-dashboard/db/custom.db "SELECT DISTINCT port FROM Environment WHERE port > 0 ORDER BY port;"
lsof -iTCP:<port> -sTCP:LISTEN -n -P
```

#### 3. ⚠️ 命令中不要硬编码端口
web-dashboard 的 `process-manager.ts` 启动时会传 `PORT` 环境变量。Next.js 的 `bun run dev` / `bun run start` 会自动读取 `PORT`。

**不要**在命令中写 `-p 3002` 这样的硬编码端口：
```bash
# ❌ 错误：硬编码端口
"cmd": "bunx next dev -p 3006"

# ✅ 正确：用环境变量 PORT（process-manager 自动传入）
"cmd": "bunx next dev"
```

如果项目用 `next dev -p <port>` 或 `next start -p <port>` 硬编码了端口，process-manager 传的 `PORT` 环境变量会被忽略，导致实际端口和数据库不一致。

#### 4. Insert into database
```bash
sqlite3 ~/Projects/web-dashboard/db/custom.db << 'SQL'
INSERT INTO Project (id, name, path, description, icon, createdAt, updatedAt)
VALUES ('cmpy_<slug>', '<Name>', '/path/to/project', '<Desc>', 'atom', datetime('now'), datetime('now'));

INSERT INTO Environment (id, projectId, name, cmd, port, envVars, createdAt, updatedAt)
VALUES ('env_<slug>_dev', 'cmpy_<slug>', 'dev', 'bun run dev', <port>, '{}', datetime('now'), datetime('now'));
SQL
```

#### 5. Verify
```bash
sqlite3 ~/Projects/web-dashboard/db/custom.db "SELECT p.name, e.name, e.port, e.cmd FROM Project p JOIN Environment e ON e.projectId = p.id WHERE p.id='cmpy_<slug>';"
```

#### 6. Restart web-dashboard to pick up changes
```bash
pm2 restart web-dashboard
```

### Starting/Stopping Projects

- Start: Click ▶ Play button → `POST /api/projects/<id>/environments/<envId>/start`
- Stop: Click ■ Square button → `POST /api/projects/<id>/environments/<envId>/stop`
- The process-manager spawns with `detached: true` in the project directory

### Common Pitfalls

1. **Port 3000 reserved**: web-dashboard proxy always occupies it. `startProcess()` refuses.
2. **Project doesn't appear after DB insert**: Restart web-dashboard process.
3. **"Port already in use"**: Kill stale process: `lsof -ti :<port> | xargs kill -9`
4. **Project exits immediately**: Verify package.json script name matches `cmd` field, and project path has `package.json`.
5. **envVars not applied**: Stop and restart environment after changing envVars.
6. **HTTPS push SSH error**: `ssh-add ~/.ssh/id_ed25519` or temporarily switch to HTTPS remote.
7. **Self-guard exclusion**: Paths in `SELF_PROJECT_PATHS` (like web-dashboard itself) are excluded from the UI list.
8. **🚨 dev 和 prod 端口不能相同**：如果 dev 和 prod 用同一个端口，同时启动会冲突。必须分配不同端口（dev 300X，prod 400X）。
9. **🚨 命令中硬编码端口导致不一致**：如果 `cmd` 里写了 `-p 3006`，process-manager 传的 `PORT` 环境变量会被忽略。实际端口是硬编码的值，不是数据库里的值。
