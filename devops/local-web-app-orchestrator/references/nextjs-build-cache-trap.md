# Next.js Build Cache Trap — Diagnosis & Fix

## Symptoms
- Page loads but CSS/JS are missing (404 on `/_next/static/...` files)
- Page shows unstyled HTML or white screen
- DevTools Network tab shows 404 for hashed CSS/JS filenames

## Root Cause
Next.js standalone 模式的 `.next/standalone/server.js` 从 `.next/standalone/.next/static/` 提供静态文件。
如果这个目录没有同步最新的 build 产物，服务器会用旧的/空的文件响应。

## Trap: Incremental Build Doesn't Update Standalone
增量 `bun run build` 有时不更新 `.next/static/` 中的客户端 bundle（尤其是 standalone 模式）。
即使 `.next/static/` 更新了，`.next/standalone/.next/static/` 也不会自动同步。

## Diagnosis
```bash
# 检查 standalone 目录是否有 CSS/JS 文件
ls .next/standalone/.next/static/chunks/*.css 2>/dev/null | wc -l
ls .next/standalone/.next/static/chunks/*.js 2>/dev/null | wc -l

# 对比源目录
ls .next/static/chunks/*.css 2>/dev/null | wc -l

# 如果 standalone 目录为空或文件数更少 → cache trap
```

## Fix
完整重建：
```bash
rm -rf .next
bun run build
```

build 脚本应自动复制到 standalone 目录（见 `local-web-app-orchestrator` 技能）。

## Verification
```bash
# 确认文件已同步
ls .next/standalone/.next/static/chunks/ | head -20

# 确认 HTTP 200
curl -s -o /dev/null -w "%{http_code}" http://localhost:<port>/_next/static/chunks/$(ls .next/static/chunks/*.js 2>/dev/null | head -1 | xargs basename)
```

## Prevention
- 修改前端代码后，总是 `rm -rf .next && bun run build`（不要增量 build）
- build 脚本必须包含完整的 standalone 同步步骤
- 验证 standalone 目录后再启动 server
