# TURBOPACK=1 Environment Variable Leakage

## Error Message

```
Multiple bundler flags set: TURBOPACK=1, --webpack.

Edit your command or your package.json script to configure only one bundler.
```

## Root Cause

The standalone server (`node .next/standalone/server.js`) inherits `TURBOPACK=1` from:
- The parent dashboard process (web-dashboard itself running with Turbopack)
- A launchd job that started the dashboard with TurbopACK=1

When the rebuild API or project-manager.sh then calls `npm run build`, the child process inherits `TURBOPACK=1` AND the build script passes `--webpack`, causing a conflict.

## Also Seen

```
[rebuild] npm run build failed: {
  code: 1,
  signal: null,
  killed: false,
  cmd: 'npm run build',
  msg: 'Command failed: npm run build\nMultiple bundler flags set: TURBOPACK=1, --webpack.\n'
}
```

## Fix Pattern

### In shell scripts (project-manager.sh)

```bash
# Before build, always strip TURBOPACK
unset TURBOPACK
TURBOPACK= npm run build 2>&1
```

### When launching standalone server

```bash
# Strip TURBOPACK from the environment
PORT=4000 NODE_ENV=production nohup env -u TURBOPACK node .next/standalone/server.js > log 2>&1 &
```

### In rebuild API (route.ts)

The `buildEnv()` function should already filter TURBOPACK:
```typescript
if (k === 'TURBOPACK') continue;
```

But also ensure the standalone server itself doesn't inherit it (use `env -u TURBOPACK` above).

## bun vs npm in rebuild API

The rebuild API (`rebuild-project/route.ts`) should use `npm run build` not `bun run build`. The `bun` binary may not be in PATH in all execution contexts (e.g., when running under `node .next/standalone/server.js`).

```typescript
// ❌ May fail if bun not in PATH
await execAsync('bun run build', { cwd: projectDir, env: buildEnv() });

// ✅ More reliable
await execAsync('npm run build', { cwd: projectDir, env: buildEnv() });
```

## Shell Redirection in execAsync

When using `execAsync` to start a background process with log redirection, wrap in `sh -c`:

```typescript
// ❌ May not work — execAsync doesn't run through shell by default
execAsync(`cd ${dir} && node server.js >> /tmp/log 2>&1 &`);

// ✅ Works — explicit shell
execAsync(`sh -c 'cd ${shellQuote(dir)} && node server.js >> ${shellQuote(logFile)} 2>&1 &'`);
```
