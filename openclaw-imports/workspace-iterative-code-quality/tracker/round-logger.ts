/**
 * 状态追踪器
 * 管理迭代式代码质量重构的状态文件和工作日志
 */

import * as fs from 'fs';
import * as path from 'path';

export interface IterativeState {
  startedAt: string;
  updatedAt: string;
  targetScore: number;
  maxRounds: number;
  currentRound: number;
  projectPath: string;
  mainFile: string;
  scores: {
    overall: number;
    dimensions: Record<string, number>;
  };
  lastAction: string;
  commits: string[];
  status: 'running' | 'paused' | 'completed' | 'failed';
  error?: string;
}

const STATE_DIR = path.join(process.env.HOME || '', '.openclaw/workspace/memory/iterative-code-quality');
const STATE_FILE = path.join(STATE_DIR, 'state.json');
const WORKLOG_DIR = path.join(STATE_DIR, 'rounds');

/**
 * 初始化状态文件
 */
export function initState(
  projectPath: string,
  mainFile: string,
  targetScore: number = 8.0,
  maxRounds: number = 20
): IterativeState {
  ensureDirectories();

  const state: IterativeState = {
    startedAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
    targetScore,
    maxRounds,
    currentRound: 0,
    projectPath,
    mainFile,
    scores: { overall: 0, dimensions: {} },
    lastAction: '',
    commits: [],
    status: 'running',
  };

  saveState(state);
  initWorklog();

  return state;
}

/**
 * 加载状态文件
 */
export function loadState(): IterativeState | null {
  try {
    if (!fs.existsSync(STATE_FILE)) return null;
    return JSON.parse(fs.readFileSync(STATE_FILE, 'utf-8')) as IterativeState;
  } catch {
    return null;
  }
}

/**
 * 保存状态文件
 */
export function saveState(state: IterativeState): void {
  ensureDirectories();
  state.updatedAt = new Date().toISOString();
  fs.writeFileSync(STATE_FILE, JSON.stringify(state, null, 2), 'utf-8');
}

/**
 * 更新分数
 */
export function updateScore(
  overall: number,
  dimensions: Record<string, number>,
  action: string,
  commit?: string
): void {
  const state = loadState();
  if (!state) throw new Error('状态文件不存在');

  state.currentRound += 1;
  state.scores.overall = overall;
  state.scores.dimensions = dimensions;
  state.lastAction = action;
  if (commit) state.commits.push(commit);

  saveState(state);
}

/**
 * 标记完成
 */
export function markCompleted(): void {
  const state = loadState();
  if (!state) return;
  state.status = 'completed';
  saveState(state);
}

/**
 * 标记失败
 */
export function markFailed(error: string): void {
  const state = loadState();
  if (!state) return;
  state.status = 'failed';
  state.error = error;
  saveState(state);
}

/**
 * 暂停
 */
export function pause(): void {
  const state = loadState();
  if (!state) return;
  state.status = 'paused';
  saveState(state);
}

/**
 * 恢复
 */
export function resume(): void {
  const state = loadState();
  if (!state) return;
  state.status = 'running';
  saveState(state);
}

/**
 * 写入工作日志（每轮）
 */
export function logRound(round: number, data: {
  overall: number;
  prevOverall?: number;
  dimensions: Array<{ name: string; score: number; change?: number }>;
  action: string;
  changed: string[];
  commit: string;
  next: string;
  notes?: string;
}): void {
  ensureDirectories();

  const today = new Date().toISOString().slice(0, 10);
  const logFile = path.join(WORKLOG_DIR, `${today}.md`);

  const changeStr = data.prevOverall
    ? `(${data.overall >= data.prevOverall ? '+' : ''}${(data.overall - data.prevOverall).toFixed(1)} from ${data.prevOverall})`
    : '';

  const dimTable = data.dimensions
    .map(d => `| ${d.name} | ${d.score.toFixed(1)} | ${d.change ? (d.change >= 0 ? '+' : '') + d.change.toFixed(1) : '—'} |`)
    .join('\n');

  const entry = `
## Round ${round} (${new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })})
**Overall**: ${data.overall.toFixed(1)}/10 (目标 ${loadState()?.targetScore}) ${changeStr}

| 维度 | 分数 | 变化 |
|------|------|------|
${dimTable}

**本轮动作**: ${data.action}
**Changed**: ${data.changed.join(', ') || '无'}
**Commit**: ${data.commit}
**Next**: ${data.next}
${data.notes ? `\n**Notes**: ${data.notes}` : ''}

---
`;

  // 追加到今日日志
  if (fs.existsSync(logFile)) {
    const existing = fs.readFileSync(logFile, 'utf-8');
    fs.writeFileSync(logFile, existing + entry, 'utf-8');
  } else {
    const header = `# 工作日志 — ${today}\n\n`;
    fs.writeFileSync(logFile, header + entry, 'utf-8');
  }
}

/**
 * 获取当前状态摘要
 */
export function getStatus(): string {
  const state = loadState();
  if (!state) return '状态文件不存在，请先启动迭代任务';

  const progress = state.currentRound >= state.maxRounds
    ? '100%'
    : `${Math.round((state.currentRound / state.maxRounds) * 100)}%`;

  const bar = '█'.repeat(Math.floor(state.currentRound / state.maxRounds * 10)) +
              '░'.repeat(10 - Math.floor(state.currentRound / state.maxRounds * 10));

  const dimList = Object.entries(state.scores.dimensions)
    .map(([k, v]) => `${k}: ${v}`)
    .join(', ');

  return `
=== 迭代代码质量重构状态 ===

项目: ${state.projectPath}
主文件: ${state.mainFile}
目标: ${state.targetScore}/10 | 最大轮次: ${state.maxRounds}
进度: [${bar}] ${state.currentRound}/${state.maxRounds} (${progress}%)
状态: ${state.status}

当前分数: ${state.scores.overall}/10
维度分数: ${dimList}

本轮动作: ${state.lastAction || '无'}
提交记录: ${state.commits.length} 个

${state.error ? `错误: ${state.error}` : ''}

启动时间: ${new Date(state.startedAt).toLocaleString('zh-CN')}
最后更新: ${new Date(state.updatedAt).toLocaleString('zh-CN')}
`.trim();
}

function ensureDirectories(): void {
  if (!fs.existsSync(STATE_DIR)) fs.mkdirSync(STATE_DIR, { recursive: true });
  if (!fs.existsSync(WORKLOG_DIR)) fs.mkdirSync(WORKLOG_DIR, { recursive: true });
}

function initWorklog(): void {
  ensureDirectories();
}