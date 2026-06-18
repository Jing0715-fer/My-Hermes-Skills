# web-dashboard Standalone Deploy Notes (2026-06-15)

## Project
- Path: `/Users/lijing/Projects/web-dashboard`
- Port: 4000 (standalone production)
- Remotes: `v3` = `https://github.com/Jing0715-fer/web-dashboard-v3.git` (primary), `v2` = `https://github.com/Jing0715-fer/web-dashboard-v2.git`
- Push with: `git push v3 main` (NOT `git push origin` — origin is not configured)
- Runtime: `bun run build`, `node .next/standalone/server.js`
- Process manager: pm2 (process name: `web-dashboard`, id: 0)

## Build & Deploy Commands
```bash
cd /Users/lijing/Projects/web-dashboard
bun run build
cp -R .next/static .next/standalone/.next/static  # MANDATORY
cp .env .next/standalone/.env
pm2 restart 0 --update-env
```

## Key Pitfalls Discovered

### 0. PORT not set in `.env` → standalone defaults to 3000
If `.env` only has `DATABASE_URL` but no `PORT`, the standalone server defaults to port 3000. This conflicts with the Next.js dev server or other services. Always include `PORT=4000` in `.env`.

### 1. Static chunks not copied to standalone
`next build` with `output: 'standalone'` does NOT copy `.next/static/` into `.next/standalone/.next/static/`. Must manually `cp -R .next/static .next/standalone/.next/static` after every build.

### 2. Radix UI TooltipTrigger render prop
`TooltipTrigger render={<button>}` doesn't work with Radix UI — only `asChild` is supported. The `render` prop is a Base UI pattern. All 29 instances were converted to `asChild` pattern.

### 3. .env DATABASE_URL must match local machine
The `.env` had `DATABASE_URL=file:/home/z/my-project/db/custom.db` (Linux machine path). Must be `DATABASE_URL=file:/Users/lijing/Projects/web-dashboard/db/custom.db` for local Mac. Also copy to `.next/standalone/.env`.

### 4. pm2 restart --update-env
After changing `.env`, must use `pm2 restart 0 --update-env` to reload environment variables.

### 5. Push to v3 remote
`git push` without a remote name fails because `origin` is not configured. Use `git push v3 main`.

### 6. Health score red ring
When `health < 50`, the health score circle shows `animate-pulse ring-2 ring-red-400/50`. Changed to `health > 0 && health < 50` to avoid showing red ring when health=0 (all environments stopped is normal, not alarming).

### 7. Stale process after pm2 restart
After `pm2 restart 0`, the old process may still be listening on the port (one IPv4, one IPv6). Check with `lsof -i :4000 -sTCP:LISTEN` and kill any stale PIDs with `kill -TERM <PID>`.

## Verification
```bash
# Check standalone has static files
ls .next/standalone/.next/static/chunks/*.js | wc -l  # should be > 0

# Check page renders
curl -s http://localhost:4000/ | grep -c 'script src='  # should be > 0

# Check no render="[object Object]" in HTML
curl -s http://localhost:4000/ | grep -c 'render="\[object Object\]"'  # should be 0

# Check API returns data
curl -s http://localhost:4000/api/projects | python3 -m json.tool | head -5
```
