# Standalone Next.js + Prisma: Client Sync Pitfall

## Problem

When deploying a Next.js app with `output: 'standalone'` and Prisma, the standalone server may use a **stale or wrong Prisma client** that doesn't match the current `schema.prisma`. This manifests as:

- `The column 'main.Project.deviceId' does not exist in the current database` — standalone has a schema with `deviceId`, but the DB doesn't
- `Environment variable not found: DATABASE_URL` — standalone didn't get `.env`
- APIs return 500 with cryptic Prisma errors

## Root Cause

`next build` generates the Prisma client at build time and places it in `node_modules/.prisma/client/`. The standalone output (`.next/standalone/`) gets a **copy** of this client. But:

1. If the standalone dir was from a previous build (e.g., from a different git branch or remote deploy), it may have an **older Prisma client** with a different schema
2. `cp -r node_modules/.prisma .next/standalone/node_modules/.prisma` after build is the safest way to ensure sync
3. The `.env` file must also be copied to `.next/standalone/.env` — standalone server doesn't auto-load it

## Diagnosis

```bash
# Check if standalone Prisma client has extra fields not in current schema
grep "deviceId" .next/standalone/node_modules/.prisma/client/schema.prisma
# If this returns results but your current schema.prisma doesn't have deviceId → stale client
```

## Fix

After every `next build`:

```bash
# Copy fresh Prisma client to standalone
rm -rf .next/standalone/node_modules/.prisma/client
cp -r node_modules/.prisma/client .next/standalone/node_modules/.prisma/client

# Copy .env to standalone
cp .env .next/standalone/.env

# Copy static assets
cp -R .next/static .next/standalone/.next/static
```

## Real-World Case (2026-06-14)

Web Dashboard project: remote GitHub had a different Prisma schema (with `deviceId`, `Device` model) than local (without). After `git pull`, the standalone dir still had the remote's Prisma client. Seed API failed with `column 'main.Project.deviceId' does not exist`. Fix: `cp -r node_modules/.prisma/client .next/standalone/node_modules/.prisma/client`.
