---
name: html-slideshow-debug
description: Fix broken HTML slideshows — slides showing at once, or pages 3+ blank
---

# HTML Slideshow Debug

Fix broken HTML slideshows (all slides showing at once, or later slides blank).

## Symptoms
- All slides display simultaneously (CSS broken)
- Pages 3+ show blank/no content
- Browser shows old cached version after fix

## Diagnosis Workflow

### Step 1: Open in browser, use console to inspect
```javascript
// Check how many slides exist
document.querySelectorAll('.slide').length  // Should be N

// Check which slide is active
document.querySelector('.slide.active')?.id

// Check a specific slide has content
document.querySelector('#s3')?.innerHTML?.length  // > 0 means content exists

// Check if slide is hidden by CSS
getComputedStyle(document.querySelector('#s3')).display  // 'none' = hidden correctly

// Check for CSS double-brace issues
document.body.innerHTML.includes('{{')  // true = unfixed CSS bug
```

### Step 2: Fix CSS double-brace bug (slides showing at once)
The `{{` pattern in CSS breaks all rules. Fix:
```bash
# Use Python for safe blanket replacement in CSS block only (lines 1-54)
python3 -c "
with open('file.html', 'r') as f:
    lines = f.readlines()
for i, line in enumerate(lines[:60], 1):
    if '{{' in line and i <= 60:
        print(f'Line {i}: {line.rstrip()}')
"
```
Then fix with Python, replacing `{{` → `{` in CSS section only.

### Step 3: Hard refresh after any HTML/CSS fix
```
Cmd + Shift + R  (Mac)
Ctrl + Shift + R  (Windows/Linux)
```
Browser cache will show stale version otherwise — common reason users think fix didn't work.

### Step 4: If pages 3+ still blank, inspect inline styles
Check for corrupted `style=""` attributes in slide HTML content:
```javascript
// Find empty/broken style attributes
document.querySelectorAll('[style=""]').length

// Check a specific card's style
document.querySelector('#s3 .card')?.getAttribute('style')
```

## Root Causes Seen
1. **CSS `{{` double braces**: Interpreted as literal `{`, breaks all CSS rules → all slides visible at once
2. **Browser cache**: Stale file shown after fix → hard refresh required
3. **Corrupted inline `style=""`**: Empty style attributes in card divs reset styles to default, making content invisible
4. **`</script>` tag in embedded content**: Slides stored as JS string arrays; if slide HTML contains `</script>`, it prematurely closes the outer `<script>` tag, corrupting the entire page. **Fix**: Escape as `<\\/script>` in the source string.
5. **Full `<html>/<head>/<body>` in slide content**: When slides are saved as standalone HTML files and loaded via iframe, keeping the full document structure can cause style conflicts. **Fix**: Strip to just body inner content.
6. **Fixed-size slides not scaling**: Slides with fixed pixel dimensions (e.g. 1280x720) don't fill browser windows of different sizes. **Fix**: Use CSS `transform: scale()` on iframe container to proportionally fit content.

## Case Study: LLM Wiki 幻灯片 (42页大型幻灯片)
- **Symptom**: 幻灯片有黑色边框空隙，内容未铺满页面；中文显示时有时出现\uunicode
- **Root cause #1**: 幻灯片内容含完整`<html>/<head>/<body>`标签，当通过iframe srcdoc内嵌时会破坏DOM结构
- **Root cause #2**: 幻灯片原始尺寸1280x720固定，当窗口比例不同时无法铺满
- **Diagnosis**: `browser_console`检查 `document.querySelectorAll('iframe').length`
- **Fix #1 (内容隔离)**: 将每张幻灯片保存为独立HTML文件到`processed/`目录，去除每张的`<html>/<head>/<body>`标签，只保留内部内容。然后用`iframe.src`加载，而不是srcdoc
- **Fix #2 (铺满问题)**: 在iframe容器上使用CSS `transform: scale()` 根据容器尺寸等比缩放内容，配合`transform-origin: top left`
- **中文unicode问题**: JSON.stringify时正确处理中文字符，避免`\uXXXX`转义
- **翻页按钮**: 放左右两侧，`background: rgba(0,0,0,0.3)`半透明减少遮挡

### 处理大型多页幻灯片的推荐流程
1. 提取幻灯片数组到JSON：`python3 -c "import json; ..." /tmp/slides.json`
2. 清洗每张幻灯片：去除`<html>/<head>/<body>`标签，保留内部内容
3. 保存为独立HTML文件：`processed/slide_00-N.html`
4. 创建主页面：用iframe按需加载各幻灯片，加上CSS缩放铺满容器

## File
- `/Users/lijing/Documents/my note/LLM Wiki/wiki/syntheses/LLM-Wiki-幻灯片-完整版.html`
- `/Users/lijing/Downloads/llm-wiki-slides/processed/` — 处理后的42张幻灯片
- `/Users/lijing/Downloads/llm-wiki-slides/index.html` — 幻灯片查看器
