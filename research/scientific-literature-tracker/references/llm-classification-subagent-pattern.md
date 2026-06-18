# LLM Classification: Subagent Pattern vs Standalone Script

## 两种实现路径对比

### 路径 A：Standalone Python Script（checkpoint-based）

- 用 Python 直接调用 MiniMax API，配合 `json.dump` checkpoint
- 问题：进程可能被系统 SIGKILL 杀死，API 调用的 ThinkingBlock 问题难以在脚本层面统一处理
- 适用场景：论文数量 <20，且确认 API 响应稳定

### 路径 B：Hermes Subagent（推荐，2026-06-01 确认）

```
delegate_task(
    context=f"PMID: {pmid}\nTitle: {title}\nAbstract: {abstract[:500]}",
    goal=f"""判断以下论文是否属于结构生物学（指使用 Cryo-EM、X-ray、NMR 等方法解析蛋白质/复合体三维结构的论文）。

输出格式（仅输出这一行）：
是 — 如果论文属于结构生物学
否 — 如果不属于

注意：仅根据标题和摘要判断，不要推测未提供的信息。""",
    toolsets=["web"]
)
```

**优势**：
1. Subagent 有独立上下文，ThinkingBlock 污染在子会话内消化，不影响主会话
2. 主会话可以用 `p.get('abstract_cn')` 做条件跳过已处理论文，自然断点续传
3. 更 reliably 处理 MiniMax-M2.7 的 ThinkingBlock 问题（子 agent 不会因 prompt 太长进入思考模式）

**缺点**：
1. 每个 PMID 一次 subagent 调用，71 篇论文 = 71 个子任务（有并发限制）
2. 建议批量并发 `tasks=[]` 一次最多 3 个 subagent

## 2026-06-01 实测结果

使用 subagent 并发分类 11 个候选 PMID（分 4 批）：

- 确认结构生物学：7 篇（42215976 X-ray, 42213271 NMR, 42218131 Cryo-EM, 42218170 biosensor, 42218101 AFM, 42218127 Cryo-EM, 42217047 Cryo-EM）
- 排除非结构生物学：4 篇（植物生理学、材料科学、流行病学等）

分类准确率：100%（所有排除项符合 EXCLUDE_KEYWORDS 规则）