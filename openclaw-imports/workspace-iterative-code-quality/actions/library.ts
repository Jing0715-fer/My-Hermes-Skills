/**
 * 重构动作库
 * 定义所有可执行的重构动作及其适用维度
 */

export interface RefactorAction {
  name: string;           // 动作标识符
  label: string;          // 中文标签
  description: string;    // 动作描述
 适用维度: string[];      // 适用维度列表
  pattern: string;        // 匹配模式（文件路径、代码特征）
  executor: string;      // 执行方式：subagent | write | edit
  timeout: number;        // 超时时间（秒）
}

export const ACTION_LIBRARY: RefactorAction[] = [
  {
    name: 'extract-component',
    label: '提取组件',
    description: '将大型组件中 >300 行的 JSX 块提取为独立文件',
    适用维度: ['componentSize', 'maintainability'],
    pattern: '*.tsx > 1500 lines',
    executor: 'subagent',
    timeout: 300,
  },
  {
    name: 'split-large-file',
    label: '拆分大文件',
    description: '将 >1500 行的文件按功能（hooks/components/utils）拆分为多个文件',
    适用维度: ['componentSize'],
    pattern: '*.tsx > 1500 lines',
    executor: 'subagent',
    timeout: 400,
  },
  {
    name: 'memoize-object-deps',
    label: 'Memo化对象依赖',
    description: '将频繁变化的状态提取为稳定的 config 对象，减少 useMemo 依赖数量',
    适用维度: ['maintainability'],
    pattern: 'useMemo deps >= 10',
    executor: 'subagent',
    timeout: 200,
  },
  {
    name: 'add-e2e-test',
    label: '添加E2E测试',
    description: '为关键用户路径编写 Playwright 测试（搜索、排序、详情查看等 ≥5 用例）',
    适用维度: ['e2eCoverage'],
    pattern: 'no e2e tests',
    executor: 'subagent',
    timeout: 400,
  },
  {
    name: 'add-unit-test',
    label: '添加单元测试',
    description: '为关键组件添加 Vitest/Jest 单元测试',
    适用维度: ['testCoverage'],
    pattern: 'no unit tests',
    executor: 'subagent',
    timeout: 300,
  },
  {
    name: 'virtualize-list',
    label: '虚拟化列表',
    description: '对 >100 条目的列表集成 react-window 实现虚拟滚动',
    适用维度: ['performanceAntiPattern'],
    pattern: 'list > 100 items no virtualization',
    executor: 'subagent',
    timeout: 350,
  },
  {
    name: 'extract-hook',
    label: '提取自定义Hook',
    description: '将组件内逻辑提取为 useXxx 自定义 hook',
    适用维度: ['maintainability'],
    pattern: 'complex component logic',
    executor: 'subagent',
    timeout: 200,
  },
  {
    name: 'extract-type',
    label: '提取类型定义',
    description: '将内联类型和接口提取到单独的 types.ts 文件',
    适用维度: ['maintainability'],
    pattern: 'inline types',
    executor: 'subagent',
    timeout: 150,
  },
  {
    name: 'remove-inline-style',
    label: '移除内联样式',
    description: '将内联 style 对象迁移到 CSS module 或 Tailwind class',
    适用维度: ['performanceAntiPattern'],
    pattern: 'inline styles',
    executor: 'subagent',
    timeout: 200,
  },
  {
    name: 'wrap-in-memo',
    label: '包装React.memo',
    description: '对频繁渲染但不依赖变化的组件加 React.memo 避免无效重渲染',
    适用维度: ['performanceAntiPattern'],
    pattern: 're-render frequently',
    executor: 'subagent',
    timeout: 150,
  },
  {
    name: 'dedupe-import',
    label: '去重导入',
    description: '合并重复 import，清理未使用的 import',
    适用维度: ['maintainability', 'duplication'],
    pattern: 'duplicate imports',
    executor: 'subagent',
    timeout: 100,
  },
  {
    name: 'fix-ts-errors',
    label: '修复TypeScript错误',
    description: '修复当前 TypeScript 编译错误',
    适用维度: ['maintainability'],
    pattern: 'tsc errors > 0',
    executor: 'subagent',
    timeout: 200,
  },
];

/**
 * 根据维度获取推荐动作列表
 */
export function getActionsForDimension(dimension: string): RefactorAction[] {
  return ACTION_LIBRARY.filter(a => a.适用维度.includes(dimension));
}

/**
 * 获取所有可用动作
 */
export function getAllActions(): RefactorAction[] {
  return ACTION_LIBRARY;
}

/**
 * 根据动作名获取动作定义
 */
export function getActionByName(name: string): RefactorAction | undefined {
  return ACTION_LIBRARY.find(a => a.name === name);
}