# 迭代式代码质量重构 Skill

通过多轮 LLM 评分 + subagent 执行重构动作，逐步提升代码质量分数至目标值。

## 快速开始

```bash
# 启动迭代（目标 8.0，最多 20 轮）
run iterative code quality on /path/to/project --target 8.0 --max 20

# 查看当前状态
check iterative status

# 暂停（保留进度）
pause iterative

# 恢复
resume iterative

# 终止
stop iterative
```

## 评分维度（6个，满分 10）

| # | 维度 | 评估标准 |
|---|------|---------|
| 1 | 组件大小 | ≤500行=10分，≥2000行=0分 |
| 2 | 可维护性 | useMemo 依赖 ≤5=10分，≥15=0分 |
| 3 | 重复代码 | 无重复=10分，每处重复扣0.5 |
| 4 | 测试覆盖 | 有测试文件=6分，覆盖率≥60%=10分 |
| 5 | 性能反模式 | 无内联style/大map/无虚拟化=10分 |
| 6 | E2E测试覆盖 | Playwright关键路径≥5用例=10分 |

## 工作流程

```
Round 1 → LLM评分 → 识别最低分维度 → 推荐动作 → subagent执行 → tsc验证 → 提交 → 记录 → 汇报
    ↓
Round 2 → LLM评分 → ...
    ↓
    ...
Round N → 达到目标分数 → 完成
```

## 文件结构

```
workspace-iterative-code-quality/
├── SKILL.md                    ← 主入口
├── scorer/evaluate.ts         ← LLM评分引擎
├── actions/library.ts          ← 重构动作库（10个动作）
├── tracker/round-logger.ts     ← 状态文件 + 工作日志
├── git/commit.ts               ← 自动提交 + 回滚
└── README.md                   ← 本文档
```

## 状态文件

- 状态: `memory/iterative-code-quality/state.json`
- 日志: `memory/iterative-code-quality/rounds/YYYY-MM-DD.md`

## 重构动作库

| 动作 | 适用维度 | 说明 |
|------|---------|------|
| extract-component | 组件大小 | 提取 >300 行 JSX 为独立文件 |
| split-large-file | 组件大小 | 拆分 >1500 行文件 |
| memoize-object-deps | 可维护性 | 减少 useMemo 依赖 |
| add-e2e-test | E2E测试覆盖 | Playwright 测试（≥5用例） |
| add-unit-test | 测试覆盖 | Vitest/Jest 单元测试 |
| virtualize-list | 性能反模式 | react-window 虚拟化 |
| extract-hook | 可维护性 | 提取 useXxx hook |
| extract-type | 可维护性 | 类型 → types.ts |
| remove-inline-style | 性能反模式 | 迁移内联样式 |
| wrap-in-memo | 性能反模式 | React.memo 包装 |
| dedupe-import | 可维护性/重复 | 去重 import |

## 示例输出

```
=== Round 3/20 ===
Score: 7.6/10 (↑0.4 from baseline 7.2)
Changed: extracted EvaluationToolbar (-420 lines)
New errors: 0 (TypeScript OK)
Next priority: E2E测试覆盖 (4.0)
Next action: add-e2e-test

进度: ████████░░░░ 40%
剩余: 17 rounds
```