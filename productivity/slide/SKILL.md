---
name: slide
description: 将Markdown大纲文档转换为HTML幻灯片演示系统。当用户要求制作幻灯片、PPT、演示文稿，或说"帮我做个PPT"、"生成幻灯片"时使用。
---

# 幻灯片制作技能

将Markdown大纲文档转换为精美的HTML幻灯片演示系统，支持16:9画幅、键盘翻页、全屏展示、动画效果。

## 参数说明

- `$0`: MD大纲文件路径（必需）
- `--theme <主题>`: 可选配色主题

## 支持的主题

| 主题ID | 适用场景 | 主色 | 辅色 | 强调色 |
|--------|---------|------|------|--------|
| sport | 体育/运动/赛事 | #17408B | #C9082A | #FDB927 |
| tech | 科技/互联网/AI | #0f172a | #06b6d4 | #ffffff |
| business | 商务/金融/报告 | #1e3a5f | #6b7280 | #d4af37 |
| edu | 教育/学术/培训 | #166534 | #fef3c7 | #ea580c |
| medical | 医疗/健康/生物 | #0d9488 | #ffffff | #22c55e |
| creative | 创意/设计/艺术 | #7c3aed | #ec4899 | #facc15 |
| nature | 环保/自然/公益 | #15803d | #78350f | #0ea5e9 |
| gov | 政府/党政/机关 | #dc2626 | #fbbf24 | #ffffff |

如未指定主题，根据内容自动选择合适配色。

---

## neko-style 高端模板系统

已集成 [neko-style](https://github.com/iridite/slidev-templates) 专业模板，支持：

### Glow 发光效果

| Glow模式 | 效果描述 |
|---------|---------|
| `glow: full` | 全屏分布 |
| `glow: top` | 顶部分布 |
| `glow: bottom` | 底部分布 |
| `glow: left` | 左侧分布 |
| `glow: right` | 右侧分布 |
| `glow: center` | 中心分布 |
| `glow: topmost` | 顶部集中 |
| `glow: top-left` | 左上角 |

### 配色预设

| 预设 | 主色 | 适用场景 |
|------|------|---------|
| `blue` | #18549a → #12238b | 科技演讲、产品发布 |
| `rust` | #ed5132 → #ed4832 | Rust主题、创新演讲 |
| `cyan` | #32aeed → #32e5ed | AI/ML、学术演讲 |

### 语义化配色

| 颜色 | 含义 | 边框色 | 背景色 |
|------|------|--------|--------|
| Red | 问题/警告 | `red-800` | `red-800/20` |
| Green | 解决方案/成功 | `green-800` | `green-800/20` |
| Blue | 中性信息 | `blue-800` | `blue-800/20` |
| Purple | 高级功能 | `purple-800` | `purple-800/20` |
| Yellow | 性能/速度 | `yellow-800` | `yellow-800/20` |
| Cyan | 容器/云 | `cyan-800` | `cyan-800/20` |

---

## 执行流程

### Phase 0:设定执行计划

按照如下几步设定执行计划：

1.内容分析
2.创建目录结构
3.为每页生成规划文档
4.生成CSS样式（包含neko-style效果）
5.生成JS控制脚本
6.生成HTML文件

执行每一步时都要回到skill文档查看该步骤的要点，执行完毕后向主代理汇报执行结果，验收通过后再进行下一步。

### Phase 1: 内容分析

1. **读取大纲文件**
   ```
   Read $0
   ```
   如果文件为空，提示用户填充内容并停止。

2. **识别主题领域**
   - 分析标题和关键词
   - 确定行业/领域（体育，科技，商务等）
   - 选择对应配色方案
   - **优先使用 neko-style 模板以获得更美观效果**

3. **规划页面数量**
   - 根据章节结构规划，建议10-20页
   - 分页原则：
     - 封面页: 1页
     - 目录/概览: 0-1页
     - 每个主要章节: 2-4页
     - 数据/图表页: 按需
     - 总结/结语: 1页

4. **⚠️ 严格16:9比例限制（必须遵守）**
   - **每页必须严格保持16:9比例，严禁出现滚动条或内容溢出**
   - **内容分页判断规则**（在读取MD规划时执行）：
     | 内容类型 | 单页上限 | 超出则分页 |
     |---------|---------|-----------|
     | 文字 | ≤100字 | 拆分为2页 |
     | 要点列表 | ≤5条 | 拆分为2页 |
     | 代码块 | ≤10行 | 拆分或折叠 |
     | 表格 | ≤6行 | 拆分为2页 |
     | 卡片网格 | ≤6个 | 拆分为2页 |
   - **分页命名规则**：如内容过多需拆分，使用 `NN-name-a.html`、`NN-name-b.html` 命名
   - **分页指示**：在页面底部添加"续下页 →"提示

### Phase 2: 创建目录结构

在大纲文件所在目录创建：
```bash
mkdir -p ./slides ./css ./js
```

目录结构：
```
{项目目录}/
├── index.html          # 主入口（iframe模式）
├── css/style.css       # 统一样式（含neko-style效果）
├── js/main.js          # 控制脚本
└── slides/
    ├── 01-cover.md     # 页面规划文档
    ├── 01-cover.html   # 页面HTML
    └── ...
```

### Phase 3: 为每页生成规划文档

为每页创建 `slides/NN-name.md`，包含：

```markdown
# {页面标题}页规划

## 展示内容
- **页面标题**: xxx
- **副标题**: xxx（可选）

### 主要内容
- 要点列表
- 数据/引用/金句

## 版面布局
- 布局方式描述
- 重点元素位置

## 字体规划
- 页面标题: {大小}px
- 正文: {大小}px

## 动效
- 进入动画类型

## neko-style效果（可选）
- glow: top/bottom/center/left/right/full
- glowPreset: blue/rust/cyan
- semanticColor: red(问题)/green(解决方案)/blue(信息)
```

### Phase 4: 生成CSS样式

创建 `css/style.css`，必须包含：

**CSS变量（根据主题设置）**
```css
:root {
  --primary: {主色};
  --primary-dark: {主色深};
  --secondary: {辅色};
  --accent: {强调色};
  --accent-light: {强调色浅};
}

/* neko-style Glow效果 */
:root {
  --glow-color: {glowPreset主色};
  --glow-opacity: 0.3;
}
```

**neko-style 发光背景效果**
```css
.glow-bg {
  position: absolute;
  width: 150%;
  height: 150%;
  background: radial-gradient(
    ellipse at {glow-position},
    var(--glow-color) 0%,
    transparent 70%
  );
  opacity: var(--glow-opacity);
  filter: blur(80px);
  pointer-events: none;
}

/* Glow位置变体 */
.glow-top { top: -50%; left: 0; }
.glow-bottom { bottom: -50%; left: 0; }
.glow-center { top: 50%; left: 50%; transform: translate(-50%, -50%); }
.glow-left { top: 50%; left: -50%; transform: translateY(-50%); }
.glow-right { top: 50%; right: -50%; transform: translateY(-50%); }
```

**核心样式要求**
- 16:9比例容器，`overflow: hidden`
- 响应式字体使用 `clamp(min, preferred, max)`
- 卡片/表格/列表通用样式
- 动画关键帧：fadeIn, slideInLeft, slideInRight, slideInUp, scaleIn
- 延迟类：.delay-1 到 .delay-8

**语义化卡片组件**
```css
/* 问题卡片 */
.card-problem {
  border: 2px solid rgba(220, 38, 38, 0.8);
  background: rgba(220, 38, 38, 0.15);
}
.card-problem .card-header {
  background: rgba(220, 38, 38, 0.3);
  color: #fca5a5;
}

/* 解决方案卡片 */
.card-solution {
  border: 2px solid rgba(34, 197, 94, 0.8);
  background: rgba(34, 197, 94, 0.15);
}
.card-solution .card-header {
  background: rgba(34, 197, 94, 0.3);
  color: #86efac;
}

/* 信息卡片 */
.card-info {
  border: 2px solid rgba(59, 130, 246, 0.8);
  background: rgba(59, 130, 246, 0.15);
}
.card-info .card-header {
  background: rgba(59, 130, 246, 0.3);
  color: #93c5fd;
}
```

### Phase 5: 生成JS控制脚本

创建 `js/main.js`，必须实现：

```javascript
class SlideController {
  constructor() {
    this.totalSlides = N; // 总页数
    this.currentSlide = 1;
    this.init();
  }

  init() {
    this.bindKeyboard();  // ←→翻页，F全屏，Home/End首末页
    this.bindNavigation(); // 按钮点击
    this.bindTouch();      // 触摸滑动
  }

  goToSlide(num) {
    // 更新iframe src + 过渡动画
  }

  toggleFullscreen() {
    // 全屏切换
  }
}
```

**翻页映射表**
```javascript
const slideNames = ['', '01-cover', '02-xxx', ...];
```

### Phase 6: 生成HTML文件

**index.html 主入口**
```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <title>{演示标题}</title>
  <style>/* 容器+导航样式 */</style>
</head>
<body>
  <div class="presentation-container">
    <iframe id="slideFrame" src="slides/01-cover.html"></iframe>
    <div class="page-info"><span id="pageIndicator">1 / N</span></div>
    <div class="nav-controls">
      <button id="prevBtn">◀</button>
      <button id="nextBtn">▶</button>
      <button id="fullscreenBtn">⛶</button>
    </div>
  </div>
  <script src="js/main.js"></script>
</body>
</html>
```

**子页面 slides/NN-name.html（带neko-style效果）**
```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <title>{页面标题}</title>
  <link rel="stylesheet" href="../css/style.css">
  <style>
    /* neko-style Glow效果 */
    body {
      background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
      position: relative;
      overflow: hidden;
    }
    .glow-bg {
      position: absolute;
      width: 150%;
      height: 150%;
      background: radial-gradient(
        ellipse at center,
        rgba(59, 130, 246, 0.4) 0%,
        transparent 70%
      );
      filter: blur(100px);
      pointer-events: none;
    }
    .slide-content {
      position: relative;
      z-index: 1;
    }
  </style>
</head>
<body>
  <div class="glow-bg glow-center"></div>
  <div class="slide-content">
    <!-- 页面内容 -->
    <h1>{页面标题}</h1>
    <div class="page-indicator">N / 总页数</div>
  </div>
</body>
</html>
```

---

## neko-style 组件模板

### 信息卡片
```html
<div class="card-info rounded-lg overflow-hidden">
  <div class="card-header px-4 py-2 font-bold">
    <span class="text-blue-300">📋</span> 标题
  </div>
  <div class="px-4 py-3">
    内容区域
  </div>
</div>
```

### 对比卡片（问题 vs 解决方案）
```html
<div class="grid grid-cols-2 gap-6">
  <div class="card-problem rounded-lg overflow-hidden">
    <div class="card-header px-4 py-2 font-bold">❌ 问题</div>
    <div class="px-4 py-3">问题描述...</div>
  </div>
  <div class="card-solution rounded-lg overflow-hidden">
    <div class="card-header px-4 py-2 font-bold">✅ 解决方案</div>
    <div class="px-4 py-3">解决方案...</div>
  </div>
</div>
```

### 三列特性卡片
```html
<div class="grid grid-cols-3 gap-4">
  <div class="card-info rounded-lg p-6 text-center">
    <div class="text-4xl mb-2">🚀</div>
    <div class="font-bold">快速</div>
  </div>
  <div class="card-info rounded-lg p-6 text-center">
    <div class="text-4xl mb-2">🔒</div>
    <div class="font-bold">安全</div>
  </div>
  <div class="card-info rounded-lg p-6 text-center">
    <div class="text-4xl mb-2">📈</div>
    <div class="font-bold">可扩展</div>
  </div>
</div>
```

### 指标卡片
```html
<div class="grid grid-cols-4 gap-4">
  <div class="bg-yellow-500/10 border border-yellow-500/30 rounded-lg p-6 text-center">
    <div class="text-4xl font-bold text-yellow-400">99.9%</div>
    <div class="text-sm opacity-80">可用性</div>
  </div>
  <div class="bg-blue-500/10 border border-blue-500/30 rounded-lg p-6 text-center">
    <div class="text-4xl font-bold text-blue-400">50ms</div>
    <div class="text-sm opacity-80">延迟</div>
  </div>
</div>
```

---

## 设计规范

### 字体大小（基于1920x1080）

| 元素类型 | clamp()值 |
|---------|-----------|
| 主标题 | clamp(36px, 5vw, 72px) |
| 页面标题 | clamp(28px, 4vw, 48px) |
| 副标题 | clamp(18px, 2.5vw, 32px) |
| 正文 | clamp(14px, 1.5vw, 24px) |
| 备注 | clamp(10px, 1vw, 16px) |

### 内容密度（⚠️ 超出必须分页）

> **严格限制**：所有内容必须在16:9可视区域内完整显示，严禁滚动条或溢出。

| 内容类型 | 单页上限 | 判断方式 |
|---------|---------|---------|
| 文字 | ≤100字 | 字数统计 |
| 要点列表 | ≤5条 | 条目计数 |
| 代码块 | ≤10行 | 行数统计 |
| 表格 | ≤6行×5列 | 行列计数 |
| 卡片网格 | ≤6个 | 卡片计数 |

**超出处理**：
1. 优先精简文字，保留核心信息
2. 无法精简时，拆分为多页（如 `03-xxx-a.html`、`03-xxx-b.html`）
3. 在前一页底部添加"续下页 →"提示

### 动画原则

- 入场动画: 0.3-0.8秒
- 延迟递增: 0.1-0.15秒/元素
- 避免过度动画
- **统一使用 500ms 动画时长**（neko-style标准）

### 页面类型

1. **封面页**: 大标题居中 + 副标题 + 日期/地点（使用glow效果增强）
2. **内容页**: 左右分栏或网格布局
3. **数据页**: 表格(斑马纹) + 图表(进度条/柱状图)
4. **引言页**: 大字引言居中 + 作者
5. **列表页**: 2-4列网格卡片
6. **总结页**: 核心观点 + 数据来源

---

## 完成后输出

```markdown
## 幻灯片已创建完成

### 文件结构
{目录树}

### 操作说明
| 功能 | 操作 |
|------|------|
| 翻页 | ← → 或点击按钮 |
| 全屏 | F键 |
| 首末页 | Home / End |

### 使用方法
\`\`\`bash
open {index.html路径}
\`\`\`

### 设计说明
- 配色: {主题说明}
- neko-style效果: {glow效果描述}
- 页数: {N}页
```

---

## 质量检查

- [ ] **所有页面严格16:9比例，无滚动条，无内容溢出**（最重要）
- [ ] 内容超出时已拆分为多页，分页命名规范
- [ ] 字体不小于14px
- [ ] 配色一致，不超过4种主色
- [ ] 每页有页码指示
- [ ] 键盘翻页正常
- [ ] 全屏功能正常
- [ ] 动画流畅
- [ ] neko-style glow效果正常显示（如使用）

---

## 参考资源

- 原始模板: [neko-style](neko-style/)
- 详细模板参考: [templates.md](templates.md)
- Slidev官方: https://sli.dev/
