---
name: skill-directory-merger
description: 将外部目录（如 ~/.claude/skills/）中的 skill 合并到 ~/.hermes/skills/，自动去重并分类到现有 category
category: software-development
---

# Skill 目录合并

## 功能
将 `~/.claude/skills/` 等外部 skill 目录合并到 `~/.hermes/skills/`，自动跳过重复项、过期的符号链接，并按 Hermes 的 category 体系分类。

## 触发条件
- `~/.claude/skills/` 有新 skill 需要纳入 Hermes 时
- 合并不同来源的 skill 库时

---

## 完整流程

### Step 1: 扫描两边的 skill 列表

```bash
find ~/.hermes/skills/ -name "SKILL.md" | while read f; do dirname "$f" | xargs basename; done | sort -u > ~/hermes_skills.txt
ls ~/.claude/skills/ | sort > ~/claude_skills.txt
comm -12 ~/hermes_skills.txt ~/claude_skills.txt   # 重复的
```

### Step 2: 检查符号链接（常见陷阱）

`~/.claude/skills/` 中很多 skill 是指向 `/tmp/claude-skills/` 的软链，`/tmp` 重启后清空会失效。

```bash
for s in $(ls ~/.claude/skills/); do
  f="$HOME/.claude/skills/$s"
  if [ -L "$f" ] && [ ! -e "$f" ]; then
    echo "BROKEN SYMLINK: $s -> $(readlink $f)"
  fi
done
```

### Step 3: Python 分类 + 复制

```python
import os, shutil

hermes_base = os.path.expanduser("~/.hermes/skills")
claude_base = os.path.expanduser("~/.claude/skills")

# 获取 Hermes 已有的 skill 名
hermes_skills = set()
for root, dirs, files in os.walk(hermes_base):
    if "SKILL.md" in files:
        hermes_skills.add(os.path.basename(root))

# 获取外部 skill（排除重复和隐藏文件）
claude_skills = set(os.listdir(claude_base))
to_copy = claude_skills - hermes_skills

# 分类映射
def categorize(name):
    n = name.lower().replace("-", " ").replace("_", " ")
    specific = {
        "brainstorming": "productivity",
        "karpathy-guidelines": "research",
        "guard": "security",
        "impeccable": "productivity",
        "canary": "devops",
        "benchmark": "software-development",
        "codebase-onboarding": "software-development",
        "code-reviewer": "software-development",
        "pr-review-expert": "software-development",
        "autoplan": "productivity",
        "freeze": "devops", "unfreeze": "devops",
        "learned": "mlops",
        "self-improving-agent": "autonomous-ai-agents",
        "ship": "devops",
        "monorepo-navigator": "software-development",
        "incident-commander": "devops",
        "retro": "productivity",
        "runbook-generator": "devops",
        "scrum-master": "product",
        "interview-system-designer": "product",
        "tech-debt-tracker": "software-development",
        "tech-stack-evaluator": "software-development",
        "performance-profiler": "software-development",
        "dependency-auditor": "software-development",
        "database-designer": "database",
        "database-schema-designer": "database",
        "stripe-integration-expert": "product",
        "atlassian-admin": "productivity",
        "atlassian-templates": "productivity",
        "jira-expert": "productivity",
        "confluence-expert": "productivity",
        "ms365-tenant-manager": "productivity",
        "observability-designer": "devops",
        "office-hours": "productivity",
        "plan-ceo-review": "software-development",
        "plan-eng-review": "software-development",
        "plan-design-review": "software-development",
        "playwright-pro": "software-development",
        "api-design-reviewer": "software-development",
        "api-test-suite-builder": "software-development",
        "design-review": "product",
        "design-consultation": "product",
        "product-ui-design-system": "product",
        "product-ux-researcher-designer": "product",
        "tdd-guide": "software-development",
        "product-landing-page-generator": "product",
        "product-competitive-teardown": "product",
        "product-product-manager-toolkit": "product",
        "product-product-strategist": "product",
        "product-saas-scaffolder": "product",
        "product-agile-product-owner": "product",
        "senior-architect": "software-development",
        "review": "software-development",
        "qa": "software-development",
        "qa-only": "software-development",
        "skill-tester": "software-development",
        "skill-security-auditor": "security",
        "env-secrets-manager": "security",
        "senior-security": "security",
        "senior-secops": "security",
        "senior-backend": "software-development",
        "senior-frontend": "software-development",
        "senior-fullstack": "software-development",
        "senior-qa": "software-development",
        "senior-devops": "devops",
        "senior-data-engineer": "data-science",
        "senior-data-scientist": "data-science",
        "senior-ml-engineer": "mlops",
        "senior-computer-vision": "software-development",
        "senior-pm": "product",
        "senior-prompt-engineer": "mlops",
        "gstack": "mlops",
        "gstack-upgrade": "mlops",
        "rag-architect": "mlops",
        "llm-wiki-maintenance": "research",
        "release-manager": "devops",
        "changelog-generator": "devops",
        "ci-cd-pipeline-builder": "devops",
        "aws-solution-architect": "devops",
        "document-release": "devops",
        "land-and-deploy": "devops",
        "setup-deploy": "devops",
        "setup-browser-cookies": "software-development",
        "mcp-server-builder": "autonomous-ai-agents",
        "agent-designer": "autonomous-ai-agents",
        "agent-workflow-designer": "autonomous-ai-agents",
        "browse": "software-development",
        "investigate": "software-development",
        "careful": "software-development",
        "music-generation": "media",
        "email-template-builder": "productivity",
        "slide": "productivity",
        "openclaw": None,  # 明确跳过
        "openclaw-workspace": None,
    }
    if name in specific:
        return specific[name]
    # 兜底：按关键词前缀匹配
    keyword_map = {
        "marketing": "marketing",
        "product-": "product",
        "senior-": "software-development",
        "github": "github",
        "database": "database",
        "scientific": "scientific",
    }
    for prefix, cat in keyword_map.items():
        if prefix in n:
            return cat
    return None

copied = []
for skill in sorted(to_copy):
    if skill.startswith("."):
        continue  # 跳过隐藏文件
    src = os.path.join(claude_base, skill)
    # 跳过不存在的或软链
    if not os.path.isdir(src) or os.path.islink(src):
        print(f"SKIP (broken symlink or not dir): {skill}")
        continue
    cat = categorize(skill)
    if cat:
        dst = os.path.join(hermes_base, cat, skill)
        os.makedirs(os.path.join(hermes_base, cat), exist_ok=True)
        if not os.path.exists(dst):
            shutil.copytree(src, dst)
            print(f"✓ {cat}/{skill}")
            copied.append(f"{cat}/{skill}")
        else:
            print(f"SKIP (already exists): {cat}/{skill}")
    else:
        print(f"? UNCATEGORIZED: {skill}")

print(f"\nTotal copied: {len(copied)}")
```

### Step 4: 验证

```bash
# 检查总数
find ~/.hermes/skills/ -name "SKILL.md" | wc -l

# 列出新增的（按修改时间）
find ~/.hermes/skills/ -name "SKILL.md" -newer ~/hermes_skills.txt | \
  while read f; do dirname "$f" | xargs basename; done
```

---

## 常见问题

### "directory causes a cycle"
**原因**：目录里有指向上级的符号链接  
**修复**：`shutil.copytree(src, dst)` 会报错，用 `-L` 解引用复制，或跳过该目录

### 软链指向过期目录
**原因**：`/tmp/claude-skills/` 重启后清空  
**修复**：先 `readlink` 检查目标是否存在，只复制真实目录

### 同名 skill 重复
**修复**：复制前先 `os.path.exists()` 检查，已有的跳过
