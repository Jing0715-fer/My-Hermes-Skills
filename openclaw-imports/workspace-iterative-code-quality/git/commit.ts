/**
 * Git 操作封装
 * 自动提交、回滚逻辑
 */

import { execSync } from 'child_process';
import * as fs from 'fs';
import * as path from 'path';

export interface CommitResult {
  success: boolean;
  commitHash?: string;
  message?: string;
  error?: string;
}

/**
 * 执行 git add + commit
 */
export function autoCommit(message: string, projectPath: string): CommitResult {
  try {
    // 检查是否有变更
    const status = execSync('git status --porcelain', { encoding: 'utf-8', cwd: projectPath, timeout: 5000 });
    if (!status.trim()) {
      return { success: false, message: 'No changes to commit' };
    }

    // git add .
    execSync('git add -A', { cwd: projectPath, timeout: 5000 });

    // git commit
    const hash = execSync(`git commit -m "${message.replace(/"/g, '\\"')}"`, {
      cwd: projectPath,
      encoding: 'utf-8',
      timeout: 10000,
    });

    // 获取 commit hash
    const hashLine = execSync('git rev-parse HEAD', { cwd: projectPath, encoding: 'utf-8', timeout: 5000 }).trim();

    return { success: true, commitHash: hashLine.slice(0, 8), message };
  } catch (e: any) {
    // 如果 commit 失败（比如没有变更），返回失败
    const msg = e.stderr?.toString() || e.message || 'Unknown error';
    if (msg.includes('nothing to commit')) {
      return { success: false, message: 'nothing to commit' };
    }
    return { success: false, error: msg };
  }
}

/**
 * 回滚到上一个 commit
 */
export function rollback(projectPath: string): CommitResult {
  try {
    const hash = execSync('git rev-parse HEAD', { cwd: projectPath, encoding: 'utf-8', timeout: 5000 }).trim();
    execSync('git reset --hard HEAD~1', { cwd: projectPath, timeout: 10000 });
    return { success: true, commitHash: hash.slice(0, 8), message: 'Rolled back' };
  } catch (e: any) {
    return { success: false, error: e.message };
  }
}

/**
 * 检查 TypeScript 编译是否通过
 */
export function checkTypeScript(projectPath: string): { success: boolean; errors: string[] } {
  try {
    const result = execSync('npx tsc --noEmit 2>&1', {
      cwd: projectPath,
      encoding: 'utf-8',
      timeout: 60000,
    });
    return { success: true, errors: [] };
  } catch (e: any) {
    const output = e.stdout?.toString() || e.stderr?.toString() || '';
    const errors = output.split('\n').filter(line => line.includes('error TS'));
    return { success: false, errors: errors.slice(0, 20) }; // 最多取 20 条
  }
}

/**
 * 获取文件行数
 */
export function getFileLines(filePath: string): number {
  try {
    const content = fs.readFileSync(filePath, 'utf-8');
    return content.split('\n').length;
  } catch {
    return -1;
  }
}

/**
 * 检查文件是否存在
 */
export function fileExists(filePath: string): boolean {
  return fs.existsSync(filePath);
}

/**
 * 获取 git log（简化）
 */
export function getGitLog(projectPath: string, limit: number = 5): string {
  try {
    return execSync(`git log --oneline -${limit}`, { cwd: projectPath, encoding: 'utf-8', timeout: 5000 });
  } catch {
    return '无法获取 git log';
  }
}