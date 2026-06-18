# Proxy URL Pattern — Avoid Chrome PWA/App Mode

## Problem

When dashboard opens project URLs via `http://localhost:{port}`, Chrome may treat certain ports (especially 3000/Next.js dev server) as a Progressive Web App and open them in an app window (no address bar, no tabs) instead of a normal browser tab.

## Root Cause

Chrome registers sites with web app manifests or service workers as PWAs. When the user clicks a direct `http://localhost:3000` link, Chrome opens it in app mode. This doesn't happen with proxied URLs because they go through the dashboard's own domain.

## Solution

Always use the proxy path `/api/proxy/{port}/` instead of direct localhost URLs:

```ts
// getOpenUrl — always proxy
const getOpenUrl = (port: number) => `/api/proxy/${port}/`
```

This ensures:
1. All project URLs open in normal browser tabs
2. Consistent behavior across all ports (3000, 4000, 4003, etc.)
3. Works even when the project URL would trigger Chrome's PWA detection

## Prerequisites

Ensure the proxy API route exists at `src/app/api/proxy/[port]/[...path]/route.ts`.

## Verification

```js
// In browser console — all project links should use proxy paths
Array.from(document.querySelectorAll('a[href*="proxy"]')).map(a => a.href)
// Expected: ["http://localhost:4000/api/proxy/4003/", "http://localhost:4000/api/proxy/3000/", ...]
```
