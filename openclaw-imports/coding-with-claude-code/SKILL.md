---
name: coding-with-claude-code
description: |
  编程任务的执行器。优先通过 Claude Code CLI 完成所有编程任务。

  触发条件：
  1. 用户要求编写、修改、重构任何代码
  2. 用户要求进行软件开发任务
  3. 用户要求进行 debugging 或代码修复
  4. 任何涉及代码生成的请求

  执行策略（优先级从高到低）：
  1. sessions_spawn(subagent) - 最可靠，绕过 exec 超时限制
  2. 直接 exec claude -p — 仅在 subagent 不可用时尝试

  禁止行为：
  - 禁止直接使用 write/edit 工具编写代码（简单单行修复除外）
  - 禁止直接执行代码生成任务
---

# Claude Code 编程任务执行器

## 核心策略

**优先 sessions_spawn，失败时降级到直接 exec。**

### 第一选择：sessions_spawn（推荐）

```python
sessions_spawn(
    task="""Use Claude Code CLI to complete the following task:

[具体任务描述]

Requirements:
- [具体要求]
- [约束条件]

Report what you did and the results.""",
    runtime="subagent",
    timeoutSeconds=600,
    mode="run"
)
```

### 降级策略：直接 exec

如果 sessions_spawn 失败（比如 subagent 系统不可用），降级到 exec：

```bash
claude -p "你的编程任务" --permission-mode bypassPermissions
```

注意：exec 有 ~20-30s 的硬性超时限制，复杂任务可能超时。

## 执行流程

### 步骤 1：检查 Claude Code CLI

```bash
claude --version
```

如果不可用，跳到步骤 3（降级执行）。

### 步骤 2：优先使用 sessions_spawn

```bash
sessions_spawn(
    task="<详细任务描述>",
    runtime="subagent",
    timeoutSeconds=600,
    mode="run"
)
```

### 步骤 3：降级到直接 exec

如果 subagent 系统失败，使用直接 exec：

```bash
claude -p "[任务描述]" --permission-mode bypassPermissions
```

超时时间建议 30-45s。

## 任务描述模板

```
Use Claude Code CLI to complete the following programming task:

1. [具体任务 1]
2. [具体任务 2]
3. [具体任务 3]

Requirements:
- [具体要求]
- [约束条件]

After creation, verify the files exist and report the results.
```

## 特殊情况处理

### CLI 不可用

如果 `claude` 命令不可用：
1. 报告用户 Claude Code 未安装
2. 提供安装指南
3. 询问是否继续使用直接方式

### sessions_spawn 失败

1. 检查错误原因
2. 降级到直接 exec
3. 如果直接 exec 也失败，使用 write/edit 工具（例外情况，需报告用户）

### 任务超时或被中断

如果 subagent 超时：
1. 检查已完成的部分
2. 评估任务完成度
3. 如果需要，继续用新的 subagent 任务完成剩余工作

## 任务完成验证

调用 Claude Code 后，必须：
1. 检查生成的文件是否存在
2. 验证文件内容符合预期
3. 必要时运行测试或构建命令
4. 向用户展示结果

## 与 coding-agent 的区别

- `coding-agent` 支持多种 agent（Codex, Claude Code, Pi, OpenCode）
- 本 skill 仅专注于 Claude Code CLI，执行策略更明确
- 推荐优先使用 sessions_spawn 模式，避免 exec 超时问题