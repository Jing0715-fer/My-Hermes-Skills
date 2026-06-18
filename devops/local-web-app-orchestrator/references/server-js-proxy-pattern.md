# server.js Proxy Pattern — Lessons Learned (2026-06-05)

## Critical Finding: `startServer` Returns Undefined

`startServer()` from `next/dist/server/lib/start-server` resolves to `undefined`.
You CANNOT access the HTTP server via the return value.

```javascript
// ❌ WRONG — server is undefined
startServer({...}).then((server) => {
  const srv = server.server || server.httpServer; // TypeError!
});
```

## Working Pattern: Separate Proxy Server

Create a separate `http.createServer()` for the proxy, start Next.js on an internal port:

```javascript
const http = require('http');
const DASHBOARD_PORT = 3001;
const OPENCLAW_PORT = 18789;
const PUBLIC_PORT = 3000;

// Start Next.js on internal port (fire and forget)
startServer({
  dir, isDev: false, config: nextConfig,
  hostname: '127.0.0.1', port: DASHBOARD_PORT, allowRetry: false,
}).then(() => {
  console.log('Dashboard internal on :' + DASHBOARD_PORT);
}).catch((e) => { console.error(e); process.exit(1); });

// Proxy server on public port
const server = http.createServer((req, res) => {
  const isOC = req.url && req.url.startsWith('/openclaw');
  const targetPort = isOC ? OPENCLAW_PORT : DASHBOARD_PORT;
  const targetPath = isOC ? (req.url.slice('/openclaw'.length) || '/') : req.url;
  
  const proxyReq = http.request({
    hostname: '127.0.0.1', port: targetPort, path: targetPath,
    method: req.method,
    headers: { ...req.headers, host: '127.0.0.1:' + targetPort },
  }, (proxyRes) => {
    res.writeHead(proxyRes.statusCode, proxyRes.headers);
    proxyRes.pipe(res);
  });
  proxyReq.on('error', (err) => {
    if (!res.headersSent) { res.writeHead(502); res.end('Service unavailable'); }
  });
  req.pipe(proxyReq);
});

// WebSocket upgrade support
server.on('upgrade', (req, socket, head) => {
  const isOC = req.url && req.url.startsWith('/openclaw');
  const targetPort = isOC ? OPENCLAW_PORT : DASHBOARD_PORT;
  const targetPath = isOC ? (req.url.slice('/openclaw').length || '/') : req.url;
  
  const proxyReq = http.request({
    hostname: '127.0.0.1', port: targetPort, path: targetPath,
    method: req.method,
    headers: { ...req.headers, host: '127.0.0.1:' + targetPort },
  });
  proxyReq.on('upgrade', (pRes, pSock, pHead) => {
    socket.write(`HTTP/1.1 ${pRes.statusCode} ${pRes.statusMessage}\r\n`);
    Object.entries(pRes.headers).forEach(([k, v]) => socket.write(`${k}: ${v}\r\n`));
    socket.write('\r\n');
    pSock.pipe(socket);
    socket.pipe(pSock);
  });
  proxyReq.on('error', () => socket.destroy());
  proxyReq.end();
});

server.listen(PUBLIC_PORT, '0.0.0.0', () => {
  console.log(`Proxy on :${PUBLIC_PORT} — /openclaw/* → :${OPENCLAW_PORT}, /* → :${DASHBOARD_PORT}`);
});
```

## CommonJS Only

`.next/standalone/server.js` is CommonJS. Rules:
- Use `require()`, not `import`
- NO TypeScript annotations (`: any`, `: string`, etc.)
- Use `const x = require('y')` not `import x from 'y'`

## Port Conflicts

Before starting, always kill stale processes:
```bash
kill -9 $(lsof -ti :3000 :3001) 2>/dev/null
```

Stale `bun server.js` processes are the #1 cause of `EADDRINUSE`.
Check with: `lsof -i :3000 -P -n` and `lsof -i :3001 -P -n`.

## Verification

```bash
curl -s -o /dev/null -w "dashboard:%{http_code} " http://127.0.0.1:3000/
curl -s -o /dev/null -w "openclaw:%{http_code} " http://127.0.0.1:3000/openclaw/
echo ""
# Expected: dashboard:200 openclaw:200
```
