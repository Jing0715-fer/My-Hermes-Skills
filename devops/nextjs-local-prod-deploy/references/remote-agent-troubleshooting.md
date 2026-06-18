# Remote Agent — Quick Reference (2026-06-17)

## Agent 机器离线诊断

**症状**: Dashboard 显示远程项目 `0/2 running`，`"Connection refused to database server"`，`"Health check failed: 503"`

**诊断步骤**:
```bash
# 1. ping 检测
ping -c 1 -t 3 <agent-ip>

# 2. curl 健康检查
curl -s --connect-timeout 5 http://<agent-ip>:3100/api/agent/health

# 3. 检查 dashboard DB 中的 device 配置
sqlite3 db/custom.db "SELECT id, name, ip, port, status FROM Device WHERE id='<device-id>';"
```

**常见原因**:
- Agent 机器关机或休眠
- Agent 进程未启动
- 网络不通（防火墙、VPN、子网变更）
- Agent API key 变更

**修复**:
1. 确保 agent 机器开机且网络可达
2. 在 agent 机器上启动 agent:
   ```bash
   cd mini-services/agent
   npx tsx index.ts --port 3100 --apiKey <token>
   ```
3. 确保 dashboard DB 中 Device 表的 apiKey 与 agent 启动参数一致

## bun fetch DNS bug with IP addresses (CRITICAL)

**症状**: Dashboard 显示 agent `deviceStatus: "online"` 但所有远程操作超时。`curl` 和 `nc` 能正常连接 agent，但 Node.js/bun 的 `fetch('http://192.168.x.x:port')` 永远挂起。

**根因**: bun 的 `dns.resolve()` 对纯 IP 地址返回 `ENOTFOUND`，导致 `fetch` 在 DNS 解析阶段挂起直到超时。这不是网络问题，是 bun 的 bug。

**诊断**:
```bash
# nc 能通 → 网络没问题
nc -z -G 5 <agent-ip> 3100

# bun fetch 超时 → bun DNS bug
bun -e "fetch('http://<agent-ip>:3100/api/agent/health', {signal: AbortSignal.timeout(5000)}).then(r => console.log(r.status)).catch(e => console.log('Error:', e.message))"

# 用原始 HTTP 测试 → 正常
echo -e "GET /api/agent/health HTTP/1.1\r\nHost: <agent-ip>:3100\r\nConnection: close\r\n\r\n" | nc -w 10 <agent-ip> 3100
```

**修复**: 将 `remote-agent.ts` 中的 `fetch()` 改为 Node.js `http.request()`:
```typescript
// ❌ bun fetch 对 IP 地址有 DNS bug
const res = await fetch(`http://${config.ip}:${config.port}/api/agent${path}`, {...});

// ✅ 用 Node.js http 模块
const req = http.request({ hostname: config.ip, port: config.port, path: `/api/agent${path}`, ... }, callback);
```

**已修复文件**: `src/lib/remote-agent.ts`（proxyToAgent 和 checkAgentHealth 已改为 http 模块）

## Windows Agent — Node.js PATH 缺失

**症状**: 远程 Windows 上启动项目失败，日志显示 `'node' 不是内部或外部命令`、`'npx' 不是内部或外部命令`、`'npx.cmd' 不是内部或外部命令`。

**根因**: Windows 上 Node.js 安装目录不在系统 PATH 中（常见于服务/计划任务启动的 agent）。`shell: true` 继承的 PATH 不包含 Node.js bin 目录。

**诊断**:
```bash
# 在 agent 日志中查找
grep -i "不是内部或外部命令\|not recognized\|not found" <log-file>
```

**修复（agent 端）**: 在 agent 的 `startProcess` 中，spawn 前自动将 Node.js 安装目录添加到 PATH:
```typescript
if (IS_WINDOWS) {
  const nodeDir = dirname(process.execPath);
  const commonPaths = [nodeDir, 'C:\\Program Files\\nodejs', ...];
  for (const p of commonPaths) {
    if (existsSync(join(p, 'npx.cmd')) || existsSync(join(p, 'npm.cmd'))) {
      env.PATH = `${p}${PATH_SEP}${env.PATH}`;
      break;
    }
  }
}
```

**修复（web-dashboard 端，临时）**: 在环境配置中用绝对路径:
```
C:\Program Files\nodejs\node.exe node_modules/next/dist/bin/next start -p 4001 -H 0.0.0.0
```

**已修复文件**: `mini-services/agent/index.ts` 和 `mini-services/agent-windows/agent.js`（需重新部署到 Windows）

## 远程项目升级后失效

**症状**: 远程项目（如 Virtual Lab）升级后，dashboard 上显示但无法启动/rebuild

**原因**: Agent 机器上的项目代码已升级，但 agent 的 DB 中项目配置（path、cmd、port）可能与实际不符

**修复**:
1. 确保 agent 可达
2. 在 dashboard 上触发项目同步（刷新页面或调用 `GET /api/projects`）
3. Agent 会自动扫描项目目录并更新配置

## 关键不变量

- 远程项目的 `Project.id` **必须等于** agent 端的 `Project.id`
- 远程项目的 `Project.deviceId` **必须等于** `Device.id`
- 远程项目的 `Environment.id` **必须等于** agent 端的 `Environment.id`
- Agent apiKey 必须与 dashboard DB 中 Device.apiKey 一致

## 参考

完整设置说明: `/Users/lijing/Projects/web-dashboard/DASHBOARD-REMOTE-SETUP.md`
