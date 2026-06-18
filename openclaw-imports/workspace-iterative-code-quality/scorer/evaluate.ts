/**
 * 评分引擎 - 通过外部 LLM 评分
 * 调用当前会话模型对代码质量进行多维度评分
 */

import { execSync } from 'child_process';
import * as fs from 'fs';
import * as path from 'path';

export interface DimensionScore {
  name: string;
  nameZh: string;
  score: number;      // 0-10
  issues: string[];
  recommendations: string[];
}

export interface ScoreResult {
  overall: number;    // 0-10，加权平均
  dimensions: DimensionScore[];
  timestamp: string;
  model: string;
}

const DIMENSION_WEIGHTS = {
  componentSize: 0.20,
  maintainability: 0.20,
  duplication: 0.15,
  testCoverage: 0.15,
  performanceAntiPattern: 0.15,
  e2eCoverage: 0.15,
};

const E2E_MIN_CASES = 5; // E2E 测试最低关键路径用例数

/**
 * 主评分函数
 */
export async function evaluateCodeQuality(
  projectPath: string,
  mainFile: string,
  previousScore?: ScoreResult
): Promise<ScoreResult> {
  // 读取主文件内容（截取前 2000 行避免 token 过多）
  const mainFilePath = path.join(projectPath, mainFile);
  const mainContent = readFileWithLimit(mainFilePath, 2000);

  // 收集项目基本信息
  const projectInfo = collectProjectInfo(projectPath, mainFile);

  // 构建评分 prompt
  const prompt = buildScoringPrompt(mainContent, projectInfo, previousScore);

  // 调用 LLM 评分（使用 exec 调用 claude 或直接通过进程调用）
  const llmResponse = await callLLM(prompt);

  // 解析结果
  const result = parseLLMResponse(llmResponse);

  return result;
}

function readFileWithLimit(filePath: string, maxLines: number): string {
  try {
    const content = fs.readFileSync(filePath, 'utf-8');
    const lines = content.split('\n');
    if (lines.length <= maxLines) return content;
    return lines.slice(0, maxLines).join('\n') + `\n\n... [文件共 ${lines.length} 行，已截断]`;
  } catch {
    return `// 无法读取文件: ${filePath}`;
  }
}

function collectProjectInfo(projectPath: string, mainFile: string): string {
  const info: string[] = [];

  // 1. 组件文件行数
  const mainFilePath = path.join(projectPath, mainFile);
  try {
    const content = fs.readFileSync(mainFilePath, 'utf-8');
    const lineCount = content.split('\n').length;
    info.push(`- 主文件 ${mainFile}: ${lineCount} 行`);

    // 扫描所有 .tsx 文件
    const allTsx = execSync(`find "${projectPath}/src" -name "*.tsx" -not -path "*/node_modules/*" 2>/dev/null | xargs wc -l 2>/dev/null | tail -1`, { encoding: 'utf-8', timeout: 5000 }).trim();
    info.push(`- 所有 TSX 文件: ${allTsx}`);
  } catch {
    info.push(`- 无法获取文件行数`);
  }

  // 2. useMemo 依赖情况
  try {
    const memos = execSync(`grep -n "useMemo" "${mainFilePath}" 2>/dev/null | wc -l`, { encoding: 'utf-8', timeout: 5000 }).trim();
    info.push(`- useMemo 使用次数: ${memos}`);
  } catch {}

  // 3. E2E 测试文件
  try {
    const e2eFiles = execSync(`find "${projectPath}" -name "*.spec.ts" -o -name "*.cy.ts" 2>/dev/null | grep -v node_modules`, { encoding: 'utf-8', timeout: 5000 }).trim();
    const e2eCount = e2eFiles ? e2eFiles.split('\n').length : 0;
    info.push(`- E2E 测试文件数: ${e2eCount}`);
    if (e2eFiles) info.push(`  文件: ${e2eFiles.split('\n').join(', ')}`);
  } catch {}

  // 4. package.json 依赖（是否有 react-window）
  try {
    const pkg = JSON.parse(fs.readFileSync(path.join(projectPath, 'package.json'), 'utf-8'));
    const hasReactWindow = pkg.dependencies?.['react-window'] || pkg.devDependencies?.['react-window'];
    info.push(`- react-window: ${hasReactWindow ? '已安装' : '未安装'}`);
    const hasPlaywright = pkg.devDependencies?.['playwright'];
    info.push(`- Playwright: ${hasPlaywright ? '已安装' : '未安装'}`);
  } catch {}

  return info.join('\n');
}

function buildScoringPrompt(mainContent: string, projectInfo: string, previousScore?: ScoreResult): string {
  const prevContext = previousScore
    ? `\n上一轮评分:\n${JSON.stringify(previousScore, null, 2)}`
    : '\n（首次评分，无上轮数据）';

  return `你是一个代码质量评审专家。请对以下代码进行多维度评分。

## 项目信息
${projectInfo}

## 评分维度（6个，每个 0-10 分）

| 维度 | 说明 | 评估标准 |
|------|------|---------|
| 组件大小 | 文件行数和组件复杂度 | ≤500行=10分，≥2000行=0分，中间按比例 |
| 可维护性 | useMemo依赖数量、props接口 | 依赖≤5=10分，≥15=0分 |
| 重复代码 | 重复的代码块 | 无重复=10分，每处重复扣0.5 |
| 测试覆盖 | 单元测试覆盖 | 有测试文件=6分，覆盖率≥60%=10分 |
| 性能反模式 | 内联style、大map、无虚拟化 | 无=10分，每处扣1分 |
| E2E测试覆盖 | Playwright/Cypress，关键路径≥5用例 | ≥5用例=10分，<5用例按比例 |

## 代码内容（截取）
\`\`\`typescript
${mainContent}
\`\`\`

${prevContext}

## 输出要求

请输出 JSON 格式的评分结果（不要有其他内容）：

\`\`\`json
{
  "overall": 7.8,
  "dimensions": [
    {
      "name": "componentSize",
      "nameZh": "组件大小",
      "score": 6.5,
      "issues": ["pdb-tracker.tsx 超过 11000 行", "entity-panel.tsx 超过 6000 行"],
      "recommendations": ["将 EvaluationToolbar 提取为独立组件", "将 BatchPreviewContent 分离到单独文件"]
    },
    {
      "name": "maintainability",
      "nameZh": "可维护性",
      "score": 6.0,
      "issues": ["sortedEntries useMemo 有 15 个依赖"],
      "recommendations": ["将 filter/sort 状态提取为单一 config 对象", "减少 useMemo 依赖数量"]
    },
    {
      "name": "duplication",
      "nameZh": "重复代码",
      "score": 8.0,
      "issues": [],
      "recommendations": []
    },
    {
      "name": "testCoverage",
      "nameZh": "测试覆盖",
      "score": 5.0,
      "issues": ["缺少测试文件"],
      "recommendations": ["添加组件单元测试"]
    },
    {
      "name": "performanceAntiPattern",
      "nameZh": "性能反模式",
      "score": 7.5,
      "issues": ["列表超过 100 条但未虚拟化"],
      "recommendations": ["集成 react-window 实现虚拟化"]
    },
    {
      "name": "e2eCoverage",
      "nameZh": "E2E测试覆盖",
      "score": 4.0,
      "issues": ["E2E 测试用例少于 5 个"],
      "recommendations": ["添加关键路径 E2E 测试：列表搜索、排序、详情查看"]
    }
  ]
}
\`\`\`

请严格输出 JSON，不要有其他文字。`;
}

async function callLLM(prompt: string): Promise<string> {
  // 通过 sessions_spawn 内部通信调用 LLM
  // 不使用 exec，避免超时限制
  try {
    const session = await sessions_spawn({
      mode: 'run',
      runtime: 'subagent',
      task: `请执行以下评分任务，返回 JSON 格式结果（不要有其他内容）：

${prompt}`,
      timeoutSeconds: 120,
    });
    return session;
  } catch (e) {
    throw new Error(`LLM 调用失败: ${e}`);
  }
}

function parseLLMResponse(response: string): ScoreResult {
  // 尝试提取 JSON
  const jsonMatch = response.match(/\{[\s\S]*\}/);
  if (!jsonMatch) {
    throw new Error(`无法解析 LLM 返回结果: ${response.slice(0, 200)}`);
  }

  try {
    const result = JSON.parse(jsonMatch[0]);

    // 验证并补充字段
    return {
      overall: typeof result.overall === 'number' ? result.overall : 5.0,
      dimensions: Array.isArray(result.dimensions) ? result.dimensions : [],
      timestamp: new Date().toISOString(),
      model: 'minimax/MiniMax-M2',
    };
  } catch {
    throw new Error(`JSON 解析失败: ${jsonMatch[0].slice(0, 200)}`);
  }
}

/**
 * 推荐下一个重构动作
 */
export async function recommendAction(
  score: ScoreResult,
  projectPath: string,
  mainFile: string
): Promise<{ action: string; targetDimension: string; reason: string }> {
  // 找最低分维度
  const sortedDims = [...score.dimensions].sort((a, b) => a.score - b.score);
  const lowestDim = sortedDims[0];

  // 根据维度匹配动作
  const actionMap: Record<string, string[]> = {
    componentSize: ['extract-component', 'split-large-file'],
    maintainability: ['memoize-object-deps', 'extract-hook', 'extract-type'],
    duplication: ['dedupe-import', 'extract-common'],
    testCoverage: ['add-unit-test'],
    performanceAntiPattern: ['virtualize-list', 'remove-inline-style', 'wrap-in-memo'],
    e2eCoverage: ['add-e2e-test'],
  };

  const actions = actionMap[lowestDim.name] || ['extract-component'];
  const action = actions[0];

  return {
    action,
    targetDimension: lowestDim.nameZh,
    reason: `${lowestDim.nameZh} 最低分 ${lowestDim.score}，推荐动作: ${action}。主要问题: ${lowestDim.issues.join('; ')}`,
  };
}

/**
 * 计算加权总分
 */
export function calculateOverall(dimensions: DimensionScore[]): number {
  let total = 0;
  for (const dim of dimensions) {
    const weight = DIMENSION_WEIGHTS[dim.name as keyof typeof DIMENSION_WEIGHTS] || 0.15;
    total += dim.score * weight;
  }
  return Math.round(total * 10) / 10;
}