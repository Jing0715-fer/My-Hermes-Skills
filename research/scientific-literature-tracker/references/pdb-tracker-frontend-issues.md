# PDB Tracker 前端 API 已知问题（2026-06-14 最终状态）

## 已修复

### 问题 1：日历日期过滤返回空结果 ✅ 已修复
**根因**：`report/[date]` API 用 `pubMonth = '06'` 查询，但 DB 存的是 `'Jun'`。
**修复**：API 同时匹配两种格式：`WHERE a.pubYear = ? AND (a.pubMonth = ? OR a.pubMonth = ?)`

### 问题 2：影响因子（IF）始终为 null ✅ 已修复
**根因**：`PubMedArticle` 表没有 `journalIf` 字段，且文献日报论文大多没有关联 PDB 结构。
**修复**：4 层匹配架构：
1. PdbStructure 精确匹配（从 DB 构建 journalIfMap）
2. 别名映射（NORMALIZED_ALIASES，预计算归一化）
3. JOURNAL_IF_MAP 直接查找（`src/lib/journal-if-map.ts`，~200+ 期刊）
4. n-gram 模糊匹配（最后手段，长度约束 ≥ 60%）

### 问题 3：子期刊 IF 匹配到父期刊 ✅ 已修复
**根因**：n-gram 匹配太宽松，"Nature structural & molecular biology" 匹配到 "Nature"。
**修复**：
- 移除 containment 匹配
- n-gram 长度约束从 0.5 加严到 0.6
- 别名映射作为精确匹配优先于 n-gram

### 问题 4：JOURNAL_IF_MAP key 未归一化 ✅ 已修复
**根因**：IF map 的 key 是原始格式（如 `'chemical science'`），但查找时传入归一化字符串（`'chemicalscience'`）。
**修复**：在模块加载时自动归一化所有 key：
```typescript
const JOURNAL_IF_MAP: Record<string, number> = {};
for (const [key, val] of Object.entries(JOURNAL_IF_MAP_RAW)) {
  const n = normJournal(key);
  if (!JOURNAL_IF_MAP[n] || val > JOURNAL_IF_MAP[n]) {
    JOURNAL_IF_MAP[n] = val;
  }
}
```

## 注意事项

- **normJournal 正则**：`[\s.&,\-.:;()\[\]{}]` 必须包含所有标点，尤其是 `:;()[]{}`
- **standalone 模式缓存**：修改 API 路由后必须重新 build，`.next/standalone` 会缓存旧代码
- **生产 server**：`PORT=4003 NODE_ENV=production node -r dotenv/config .next/standalone/server.js`
- **PdbStructure IF=0 优先**：如果 DB 中 journalIf=0（如 Blood=0.0），PdbStructure 的值会覆盖 JOURNAL_IF_MAP

## 文件清单
- `src/lib/journal-if-map.ts` — 独立 IF 映射表
- `src/app/api/literature/papers/route.ts` — 文献列表 API
- `src/app/api/literature/report/[date]/route.ts` — 文献日报 API
