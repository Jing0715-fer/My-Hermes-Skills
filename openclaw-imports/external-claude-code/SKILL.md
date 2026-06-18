---
name: external-claude-code
description: |
  强制使用外部 Claude Code CLI 进行所有编程任务。
  
  铁律：任何编程任务（代码编写、重构、调试、生成等）必须通过调用外部 Claude Code CLI 完成，禁止直接编写代码。
  
  触发条件：
  1. 用户要求编写、修改、重构任何代码
  2. 用户要求进行软件开发任务
  3. 用户要求进行 debugging 或代码修复
  4. 任何涉及代码生成的请求
  
  执行流程：
  1. 首先检查 Claude Code CLI 是否可用（claude --help）
  2. 使用 `claude -p --permission-mode bypassPermissions "<任务描述>"` 调用外部 Claude Code
  3. 监控执行进度，必要时继续执行
  4. 报告执行结果
  
  禁止行为：
  - 禁止直接使用 write/edit 工具编写代码
  - 禁止直接执行代码生成任务
  - 禁止绕过外部 Claude Code 直接处理编程请求
---

# External Claude Code 铁律

## 🚨 绝对规则（必须遵守）

**任何编程任务必须通过外部 Claude Code CLI 完成。**

这包括但不限于：
- 编写新代码
- 修改现有代码
- 重构代码
- 生成代码模板
- 调试和修复代码
- 代码审查
- 任何与代码相关的任务

## 禁止行为

❌ **禁止直接使用以下工具处理编程任务：**
- `write` - 直接写入代码文件
- `edit` - 直接修改代码
- 直接执行代码生成

✅ **必须通过外部 Claude Code CLI 处理**

## 执行流程

### 步骤 1：检查 CLI 可用性

```bash
claude --help
```

### 步骤 2：构建任务描述

将用户的编程请求转换为清晰的英文任务描述，包括：
- 任务目标
- 文件路径
- 具体要求
- 约束条件

### 步骤 3：调用外部 Claude Code

```bash
claude -p --permission-mode bypassPermissions "<详细任务描述>"
```

**参数说明：**
- `-p` / `--print`：非交互式模式，适合自动化
- `--permission-mode bypassPermissions`：绕过权限确认（适合自动化场景）

### 步骤 4：监控执行

- 使用 `process(action="poll")` 监控长时间运行的任务
- 如果进程退出码为 143（被中断），可能需要用户确认继续

### 步骤 5：报告结果

- 检查生成的文件
- 验证结果
- 向用户报告完成状态

## 示例

### 示例 1：创建前端组件

```bash
claude -p --permission-mode bypassPermissions "Create a React JobCard component in src/components/JobCard.tsx with Tailwind CSS styling. The component should display job title, status, progress, and target count. Use TypeScript and include proper props interface."
```

### 示例 2：重构代码

```bash
claude -p --permission-mode bypassPermissions "Refactor the App.tsx file to use tab-based navigation with four tabs: Create Job, Job List, Results, Export. Use React state for tab management."
```

### 示例 3：修复 Bug

```bash
claude -p --permission-mode bypassPermissions "Fix TypeScript compilation errors in ExportPanel.tsx. The errors are: 'onValueChange' does not exist on SelectHTMLAttributes, and 'onCheckedChange' does not exist on InputHTMLAttributes."
```

## 特殊情况处理

### CLI 不可用

如果 `claude` 命令不可用：
1. 报告用户外部 Claude Code 未安装
2. 提供安装指南
3. 询问是否继续使用直接方式（例外情况）

### spawn 命令在 Next.js 中 ENOENT

当在 Next.js API route 或 server-side 代码中使用 `spawn('hermes', [...])` 时，
可能遇到 `ENOENT` 错误，因为 Next.js 进程的 PATH 不包含用户本地 bin 目录。

**修复：始终使用绝对路径**
```js
spawn('/Users/lijing/.local/bin/hermes', [...])
```

**查找 hermes 路径：**
```js
const { execSync } = require('child_process');
const hermesPath = execSync('which hermes').toString().trim();
```

### Next.js 中启动长时间运行的子进程

Next.js API routes 是 serverless 函数，不适合管理长连接（WebSocket）或长时间运行的子进程。

**正确方案：创建独立的服务**
1. 将 WebSocket 服务或 Agent 桥接服务写成独立 Node.js 脚本
2. 使用 PM2 管理：`pm2 start ecosystem.config.js`
3. 前端通过 WebSocket 或 HTTP 连接独立服务

**PM2 ecosystem.config.js 示例：**
```js
module.exports = {
  apps: [
    {
      name: 'my-service',
      script: 'scripts/my-service.js',
      cwd: '/Users/lijing/Projects/my-project',
      env: { NODE_ENV: 'production', PORT: '3210' },
      max_memory_restart: '512M',
    },
  ],
};
```

### shell 后台执行被阻止

Hermes 沙箱中 `command &` 后台执行被阻止。使用 `terminal(background=true)` 或 PM2：
```bash
pm2 start script.js --name my-service
pm2 logs my-service --lines 20 --nostream
```

### 长时间任务

对于可能需要长时间执行的任务：
1. 使用 `pty: true` 参数
2. 设置合理的 `timeout`
3. 使用 `process` 工具监控进度
4. 允许用户发送 "继续" 来恢复监控

### 任务中断

如果进程以代码 143 退出（通常是被中断或用户取消）：
1. 检查已生成的文件
2. 评估任务完成度
3. 询问用户是否继续或重新开始

## 任务完成验证

调用外部 Claude Code 后，必须：
1. 检查生成的文件是否存在
2. 验证文件内容符合预期
3. 必要时运行测试或构建命令
4. 向用户展示结果

## 记忆与持续改进

记录每次调用外部 Claude Code 的结果：
- 任务类型
- 执行时间
- 成功/失败原因
- 优化建议

这有助于改进任务描述和流程。
