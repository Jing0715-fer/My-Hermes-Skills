---
name: workspace-iterative-code-quality
description: |
  长程代码审查评分迭代 Skill。通过外部 LLM 多轮评分 + subagent 执行重构，
  使代码质量分数达到目标值。支持自动提交、进度追踪、暂停/恢复。

  触发条件：
  - 用户说 "迭代重构"、"iterative refactor"、"代码质量提升"
  - 包含目标分数（如 "8.0/10"）和项目路径

  执行流程：
  1. 解析参数（targetScore, projectPath, maxRounds, dimensions）
  2. 初始化状态文件（state.json）
  3. 循环执行 N 轮：评分 → 推荐动作 → 执行 → 提交 → 记录
  4. 达到目标或最大轮次后报告结果

  评分维度（6个，满分10）：
  - 组件大小（文件行数、可维护性阈值）
  - 可维护性（useMemo依赖数量、props复杂度）
  - 重复代码（结构相似代码块）
  - 测试覆盖（单元测试）
  - 性能反模式（内联style、大map、无虚拟化）
  - E2E测试覆盖（Playwright/Cypress，关键路径 ≥5 用例）

  执行后端：sessions_spawn(subagent) + write/edit（fallback）
  评分引擎：外部LLM（当前会话模型）
  状态文件：memory/iterative-code-quality/state.json
  工作日志：memory/iterative-code-quality/worklog.md
---

# 迭代式代码质量重构 — 执行入口

## 状态文件
状态保存在 `memory/iterative-code-quality/state.json`。

## 评分维度（6个，满分10）

| # | 维度 | 评估方式 |
|---|------|---------|
| 1 | 组件大小 | 文件行数（≤500满分，≥2000零分） |
| 2 | 可维护性 | useMemo依赖数量（≤5满分，≥15零分） |
| 3 | 重复代码 | 结构相似代码块检测 |
| 4 | 测试覆盖 | 单元测试文件存在性和覆盖率 |
| 5 | 性能反模式 | 内联style、大map、无虚拟化列表 |
| 6 | E2E测试覆盖 | Playwright/Cypress，关键路径≥5用例 |

## 执行流程

```
while (round < maxRounds && overallScore < targetScore):
    1. LLM评分 → { overall, dimensions[], issues[] }
    2. 识别最低分维度（优先级队列）
    3. LLM推荐重构动作
    4. subagent执行
    5. tsc验证 → 失败则git reset --hard HEAD~1
    6. git commit -m "Round N: [维度] [action]"
    7. 写 worklog.md
    8. 更新 state.json
    9. 报告进度
```

## 状态字段

```json
{
  "startedAt": "2026-05-16T00:00:00Z",
  "targetScore": 8.0,
  "maxRounds": 20,
  "currentRound": 3,
  "projectPath": "/path/to/project",
  "mainFile": "pdb-tracker.tsx",
  "scores": {
    "overall": 7.6,
    "dimensions": {
      "componentSize": 6.5,
      "maintainability": 7.0,
      "duplication": 8.0,
      "testCoverage": 5.0,
      "performanceAntiPattern": 8.0,
      "e2eCoverage": 4.0
    }
  },
  "lastAction": "add-e2e-test",
  "commits": ["abc1234", "def5678"],
  "status": "running|paused|completed|failed"
}
```

## 工作日志格式

`memory/iterative-code-quality/worklog.md`:

```markdown
# 工作日志 — 2026-05-16

## Round 3 (14:32)
**Overall**: 7.6/10 (目标 8.0) | 上轮 7.2 (+0.4)

| 维度 | 分数 | 变化 |
|------|------|------|
| 组件大小 | 6.5 | +1.0 |
| 可维护性 | 7.0 | +0.5 |
| E2E测试覆盖 | 4.0 | +2.0 |

**本轮动作**: add-e2e-test (添加 PDB 列表 E2E 测试)
**Changed**: `tests/pdb-list.spec.ts` (+120 行)
**Commit**: `abc1234`
**Next**: 继续 E2E → 提升到 6.0+

---
```

## Git 策略

- 每轮提交：`git commit -m "Round N: [维度] [action] (+X.X)"`
- 无额外 backup 文件，commit 即备份
- 失败回滚：`git reset --hard HEAD~1`

## 触发命令

```
# 启动迭代
run iterative code quality on /path/to/project --target 8.0 --max 20

# 查看状态
check iterative status

# 暂停
pause iterative

# 恢复
resume iterative

# 终止
stop iterative
```