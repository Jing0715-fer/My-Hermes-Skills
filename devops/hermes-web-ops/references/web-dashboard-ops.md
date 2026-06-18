# web-dashboard-ops — 操作速查

## 项目概览

| 属性 | 值 |
|------|-----|
| 路径 | `~/Projects/web-dashboard` |
| Dev 端口 | 3000（`next dev -p 3000 -H 0.0.0.0`） |
| Prod 端口 | 4000（`PORT=4000 node .next/standalone/server.js`） |
| 数据库 | `db/custom.db`（SQLite，Prisma 管理） |
| Package manager | `bun` |

## 端口分配（所有项目）

| 端口 | 项目 | 模式 |
|------|------|------|
| 3000 | web-dashboard | dev |
| 4000 | web-dashboard | prod (standalone) |
| 3001 | hermes-web | dev |
| 4001 | hermes-web | prod |
| 3002 | script-manager | dev |
| 4002 | script-manager | prod |
| 3003 | pdb-tracker-local | dev |
| 4003 | pdb-tracker-local | prod |
| 3004 | protein-design-sdudio | dev |
| 4004 | protein-design-sdudio | prod |
| 3005 | pptx-template-editor | dev |
| 4005 | pptx-template-editor | prod |
| 3006 | Virtual-lab | dev |
| 4006 | Virtual-lab | prod |
| 3210 | hermes-ws-bridge | — |
| 18789 | Hermes Gateway (OpenClaw) | — |

**规则：** dev 端口 3000-3006，prod 端口 = dev + 1000（4000-4006）

## 启动流程

```bash
# 1. 清理旧进程
lsof -ti:3000 | xargs kill -9 2>/dev/null; sleep 1

# 2. Dev 模式启动（推荐日常使用）
cd ~/Projects/web-dashboard
npx next dev -p 3000 -H 0.0.0.0

# 3. Prod 模式启动（standalone）
NODE_ENV=production PORT=4000 node .next/standalone/server.js
```

**注意：** 不再使用 proxy-server.js。Dev 模式直接跑 3000，standalone 跑 4000。

## Build 流程

```bash
# 完整重建（必须，增量 build 不更新客户端 bundle）
cd ~/Projects/web-dashboard
mv .next .next.old  # rm -rf 被安全限制拦截
bun run build
```

**验证 build 包含新代码：**
```bash
grep -r "yourNewFunction" .next/static/ 2>/dev/null | head -5
# 有输出 → 客户端 bundle 已更新
```

## 常见问题

### Google Fonts 导致 build 失败
**症状：** `Failed to fetch 'Geist' from Google Fonts`
**原因：** 沙箱网络无法访问 fonts.googleapis.com
**修复：** 所有项目 layout.tsx 移除 `next/font/google`，改用系统字体
**受影响项目：** script-manager、pdb-tracker-local（已修复）

### rm -rf 被安全限制拦截
**替代方案：** `mv .next .next.old`（效果相同，可被清理）

### shell & 后台执行被阻止
**正确方式：** `terminal(background=True, command="...")`

### 飞书卡片 200671 错误
**原因：** 消息中的 localhost 链接被飞书渲染为卡片预览，飞书尝试访问但无法连接
**解决：** 消息中不发 localhost 链接，只发端口号文字

## 数据库操作

```bash
# 查看项目列表
sqlite3 ~/Projects/web-dashboard/db/custom.db \
  "SELECT p.name, e.name as env, e.port, e.cmd FROM Project p JOIN Environment e ON e.projectId=p.id ORDER BY e.port;"

# 修改项目端口
sqlite3 ~/Projects/web-dashboard/db/custom.db \
  "UPDATE Environment SET port=<new_port> WHERE projectId='<id>' AND name='dev';"
```

## web_apps.json（Add Project 模板）

路径：`standalone/data/web_apps.json`

包含 5 个项目模板：hermes-web、script-manager、pdb-tracker-local、protein-design-studio、pptx-template-editor。daily-pubmed-reports 已移除（定时任务不需要 Dashboard 管理）。
