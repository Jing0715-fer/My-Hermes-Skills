# Open Design — Installation Reference

> GitHub: https://github.com/nexu-io/open-design
> "Claude Design 的开源替代方案"

## What it is

开源 AI 前端开发平台，131+ Skills、129 套 Design Systems，支持 16 种 AI 编码代理（Claude Code、Codex、OpenCode 等）。

**组件架构：**
- `daemon` — 后端服务（port 54770），负责 AI 代理调度
- `web` — Next.js 前端（port 54771），项目入口 UI
- `desktop` — Electron 桌面端（可选，daemon/web 独立运行）

**技术栈：**
- Node ~24（严格要求，不接受 v22）
- pnpm 10.33.2
- Next.js 16.2.6 + React 18.3.1
- TypeScript 5.9.3

## 安装流程

```bash
# 1. 克隆（浅克隆，避免网络超时）
git clone --depth=1 https://github.com/nexu-io/open-design.git

# 2. 切换 Node 24（如使用 nvm）
source ~/.nvm/nvm.sh && nvm install 24 && nvm use 24

# 3. 激活 pnpm 10.33.2
corepack prepare pnpm@10.33.2 --activate

# 4. 安装依赖
cd open-design && pnpm install

# 如果 electron postinstall 超时（网络问题），依赖通常已装好，继续即可

# 5. 启动（需要 Node 24）
node node_modules/.bin/tools-dev start

# 6. 验证
curl http://127.0.0.1:54771  # 应返回 Next.js HTML
```

## 常见问题

### TypeScript 编译错误（desktop）

`packages/contracts/src/analytics/events.ts:2333 — Cannot find name 'URL'`

Node 24 对全局 `URL` 类型解析不同。**不影响 daemon/web**，核心功能正常。

### electron postinstall 超时

```bash
# 网络超时后重试通常能成功，或设置镜像
export ELECTRON_MIRROR=https://npmmirror.com/mirrors/electron/
pnpm install
```

### pnpm install 后 node_modules/.bin 为空

monorepo hoist 问题，手动创建符号链接：
```bash
mkdir -p node_modules/.bin
ln -sf ../typescript/bin/tsc node_modules/.bin/tsc
ln -sf ../@open-design/tools-dev/bin/tools-dev.mjs node_modules/.bin/tools-dev
```

### tsc 不在 PATH

```bash
ln -sf ../typescript/bin/tsc node_modules/.bin/tsc
```

## 启动/停止命令

```bash
# 启动
node node_modules/.bin/tools-dev start

# 停止
node node_modules/.bin/tools-dev stop

# 查看状态
node node_modules/.bin/tools-dev status

# 查看日志
node node_modules/.bin/tools-dev logs
```

## 项目结构

```
open-design/
├── apps/
│   ├── daemon/     # AI 代理调度后端
│   ├── web/        # Next.js 前端
│   └── desktop/    # Electron 桌面端（可选）
├── packages/
│   ├── contracts/       # 共享类型定义
│   ├── sidecar-proto/   # gRPC 协议
│   ├── sidecar/         # 代理 sidecar
│   ├── platform/       # 平台抽象
│   ├── host/           # Host 运行环境
│   └── ...             # 其他内部包
├── skills/              # 131+ AI 编码 Skills
└── design-systems/      # 129 套 Design Systems
```