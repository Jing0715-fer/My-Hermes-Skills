---
name: html-slideshow-from-zai
description: 从 z.ai 等平台抓取 HTML 幻灯片，处理格式问题，生成带翻页按钮的本地幻灯片查看器。当检测到以下链接格式时自动触发：
- `https://chat.z.ai/c/{chat_id}` 或 `chat.z.ai/c/{chat_id}`
- `https://z.ai/c/{chat_id}` 或 `z.ai/c/{chat_id}`
- 任何包含 `/c/` 路径且域名包含 z.ai 的链接
category: productivity
---

# HTML 幻灯片抓取与格式化技能

## 功能
从 z.ai 或其他来源抓取 HTML 幻灯片，处理格式问题，生成带翻页按钮的本地幻灯片演示系统。

---

## 认证配置

**z.ai Bearer Token**（已配置，优先使用）：
```
eyJhbGciOiJFUzI1NiIsInR5cCI6IkpXVCJ9.eyJpZCI6ImIxOTI3Y2MxLWQ1OTYtNDM1OC1iNmNlLTY1MTY3ZDBkZjFlYSIsImVtYWlsIjoibGlqaW5nODgwNzE1QGdtYWlsLmNvbSJ9.GBh1UMAbwWDhDZbg7uZr-d7W9YwKZEQyb3r1cYnircm9TZWKOBh3PKM-uTpkcAfbVFhQrEZRjqWbdZ-tqqjOCQ
```

**使用方式**：请求 z.ai API 时添加 Header：
```
Authorization: Bearer <token>
```

### 如何获取 z.ai Token

如果 token 失效或未配置，按以下步骤获取：

1. 在浏览器中打开 [chat.z.ai](https://chat.z.ai)，并登录你的账户
2. 打开浏览器的**开发者工具**（按 `F12` 或 `Cmd+Option+I`）
3. 切换到 **Console（控制台）** 标签
4. 粘贴以下代码并回车：

```javascript
copy(JSON.stringify({
  token: localStorage.getItem('token'),
  locale: localStorage.getItem('locale')
}, null, 2));
console.log('✅ Token 已复制到剪贴板');
```

5. 控制台输出 `✅ Token 已复制到剪贴板` 后，将复制到的 JSON 粘贴给 AI
6. AI 会提取 `token` 字段并更新 skill 配置

---

## 触发条件
- 需要将 z.ai 或类似平台的 HTML 幻灯片转为本地可浏览文件时
- 原始幻灯片使用 Tailwind CSS + Material Icons + 背景图片

---

## z.ai 幻灯片抓取流程

### Step 1: 获取 Chat ID

从 URL 提取：`https://chat.z.ai/c/{chat_id}`

### Step 2: 用 Token 获取 Chat 元数据

```python
import urllib.request, json

TOKEN = "eyJhbGciOiJFUzI1NiIsInR5cCI6IkpXVCJ9..."
CHAT_ID = "<chat_id>"

url = f"https://chat.z.ai/api/v1/chats/{CHAT_ID}"
req = urllib.request.Request(url, headers={
    'Authorization': f'Bearer {TOKEN}',
    'Accept': 'application/json'
})
data = json.loads(urllib.request.urlopen(req).read())
```

### Step 3: 获取消息内容

消息内容通过 `https://chat.z.ai/api/v1/chats/{chat_id}` 返回，但内容字段可能为空（PPT 作为 artifact 存储）。

### Step 4: 使用 Playwright 渲染页面提取 artifact

如果 API 返回的消息内容为空，使用 Playwright 带上 token 渲染页面，从 DOM 中提取 artifact 内容：

```python
from playwright.sync_api import sync_playwright

TOKEN = "eyJhbGciOiJFUzI1NiIsInR5cCI6IkpXVCJ9..."

def fetch_slide_artifact(chat_id, token):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        )
        page = context.new_page()
        
        # Set token in localStorage before navigation
        page.goto('https://chat.z.ai/', timeout=15000)
        page.evaluate(f"localStorage.setItem('token', '{token}')")
        
        # Navigate to chat
        page.goto(f'https://chat.z.ai/c/{chat_id}', timeout=30000)
        page.wait_for_timeout(8000)  # Wait for PPT to render
        
        # Extract artifact/slide content from DOM
        # Look for iframe src, slide content divs, or raw HTML
        content = page.content()
        browser.close()
        return content
```

### Step 5: 提取 slides 数组

artifact 内容通常包含 `slides = [...]` 数组：

```python
import re, json

def extract_slides(html_content):
    # Pattern 1: slides = [...]
    match = re.search(r'slides\s*=\s*(\[\{.*\}\])', html_content, re.DOTALL)
    if match:
        return json.loads(match.group(1))
    
    # Pattern 2: Base64 encoded
    match = re.search(r'data\s*=\s*["\']([^"\']+)["\']', html_content)
    if match:
        import base64
        decoded = base64.b64decode(match.group(1)).decode()
        match = re.search(r'slides\s*=\s*(\[\{.*\}\])', decoded, re.DOTALL)
        if match:
            return json.loads(match.group(1))
    
    return None
```

---

## 完整流程（从 HTML 文件处理）

### Step 1: 创建工作目录

```bash
mkdir -p /Users/lijing/Downloads/llm-wiki-slides/processed
cd /Users/lijing/Downloads/llm-wiki-slides
```

### Step 2: 启动 HTTP 服务器（用于 iframe 加载）

```bash
cd /Users/lijing/Downloads/llm-wiki-slides
python3 -m http.server 8766
```

> **注意**：必须用 HTTP 服务器打开，不能直接用 `file://` 协议（否则 iframe 加载会有跨域问题）

### Step 3: 提取幻灯片数组

原始文件通常是单行压缩的 HTML，包含 `slides = [...]` 数组。

使用 `execute_code` 提取：

```python
import re, json

with open('原始文件.html', 'r', encoding='utf-8') as f:
    raw = f.read()

# 提取 slides 数组
match = re.search(r'slides\s*=\s*(\[\{.*?\}\])', raw, re.DOTALL)
slides_json = match.group(1)
slides = json.loads(slides_json)

# 查看数量
print(f"共 {len(slides)} 张幻灯片")
```

### Step 4: 检查原始结构

每张幻灯片通常有 `slideContent` 字段，内含 HTML 内容。

### Step 5: 过滤有效幻灯片

有些幻灯片可能为空或重复，需要过滤：

```python
valid_slides = []
for i, s in enumerate(slides):
    content = s.get('slideContent', '')
    if content and len(content.strip()) > 100:
        valid_slides.append(content)
```

### Step 6: 处理每张幻灯片的 HTML

原始 HTML 有以下常见问题需要修复：

#### 6.1 转义 `</script>` 标签

```python
processed = content.replace('</script>', '<\\/script>')
```

#### 6.2 去除冗余外层标签

```python
# 去除 <html>, <head>, <body> 等外层标签，只保留内部的幻灯片内容
for tag in ['<html>', '</html>', '<head>', '</head>', '<body>', '</body>']:
    processed = processed.replace(tag, '')
```

#### 6.3 添加 Material Icons + Tailwind CSS + 高度样式（关键！）

**顺序很重要**：Material Icons 必须在前，Tailwind 在后。

每个子幻灯片文件需要自带 `<style>` 块定义 `.ppt-slide` 的高度和 flex 布局，否则 `flex items-center justify-center` 无法生效（父容器没有定义高度）。

```python
header = (
    '<link href="https://fonts.googleapis.com/icon?family=Material+Icons" rel="stylesheet">\n'
    '<script src="https://cdn.tailwindcss.com"></script>\n'
    '<style>\n'
    '.ppt-slide {\n'
    '    height: 720px !important;\n'
    '    max-height: 720px !important;\n'
    '    overflow: hidden !important;\n'
    '    display: flex !important;\n'
    '    flex-direction: column !important;\n'
    '    align-items: center !important;\n'
    '    justify-content: center !important;\n'
    '    box-sizing: border-box !important;\n'
    '    position: relative !important;\n'
    '}\n'
    '.ppt-slide > * {\n'
    '    max-height: 720px !important;\n'
    '    overflow: hidden !important;\n'
    '}\n'
    '</style>\n'
)
processed = header + processed
```

**⚠️ 调试教训**：
- 仅靠父级 iframe 的 `scale()` 缩放**不够**，子幻灯片必须自己声明 `height: 720px !important`
- `flex items-center justify-center` 需要父容器有明确高度，否则不生效
- Material Icons link 必须在 Tailwind script **之前**，否则图标加载顺序错乱

#### 6.4 保存到 processed 目录

```python
fname = f"processed/slide_{i:02d}.html"
with open(fname, 'w', encoding='utf-8') as f:
    f.write(processed)
```

### Step 7: 创建 index.html 幻灯片查看器

```html
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>幻灯片</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:100%;height:100%;overflow:hidden;background:#1a1a1a}
body{font-family:sans-serif}
.slide-wrapper{
  position:fixed;top:0;left:0;width:100%;height:100%;
  display:flex;align-items:center;justify-content:center;
}
iframe{
  border:none;
  width:1280px;
  height:720px;
  transform-origin:center center;
  background:#fff;display:block;
}
.nav{position:fixed;top:50%;transform:translateY(-50%);z-index:1000;background:rgba(0,0,0,0.4);padding:20px 12px;border-radius:10px;cursor:pointer;user-select:none;transition:background 0.2s;opacity:0.8}
.nav:hover{background:rgba(0,0,0,0.65);opacity:1}
.nav.prev{left:12px}
.nav.next{right:12px}
.nav span{font-size:32px;color:white;font-weight:bold;line-height:1}
.counter{position:fixed;bottom:14px;left:50%;transform:translateX(-50%);background:rgba(0,0,0,0.5);color:white;padding:5px 12px;border-radius:14px;font-size:12px;z-index:1000}
.progress{position:fixed;top:0;left:0;height:3px;background:#2962FF;transition:width 0.3s;z-index:1001}
</style>
</head>
<body>
<div class="progress" id="progress"></div>
<div class="slide-wrapper"><iframe id="slide-frame" src="processed/slide_00.html"></iframe></div>
<div class="nav prev" id="prevBtn"><span>‹</span></div>
<div class="nav next" id="nextBtn"><span>›</span></div>
<div class="counter" id="counter">1/N</div>
<script>
var total = N; // 幻灯片总数
var c = 0;
var iframe = document.getElementById("slide-frame");

function scaleIframe() {
  var w = window.innerWidth;
  var h = window.innerHeight;
  var scaleX = w / 1280;
  var scaleY = h / 720;
  var scale = Math.min(scaleX, scaleY);
  iframe.style.transform = "scale(" + scale + ")";
}

function update() {
    iframe.src = "processed/slide_" + String(c).padStart(2,"0") + ".html";
    document.getElementById("counter").textContent = (c+1) + "/" + total;
    document.getElementById("progress").style.width = ((c+1)/total*100) + "%";
    scaleIframe();
}
function n() { c = (c+1)%total; update(); }
function p() { c = (c-1+total)%total; update(); }
document.getElementById("nextBtn").onclick = n;
document.getElementById("prevBtn").onclick = p;
document.onkeydown = function(e) { 
    if(e.key==="ArrowRight"||e.key===" ") { e.preventDefault(); n(); }
    if(e.key==="ArrowLeft") { e.preventDefault(); p(); }
};
window.addEventListener("resize", scaleIframe);
scaleIframe();
</script>
</body>
</html>
```

---

## 幻灯片高度不一致处理规则

**背景**：某些幻灯片内容偏高（如 764px、808px、788px），超出标准 720px 高度限制，需要在 720px 内完整显示。

**处理原则**：header 固定 100px 高度不缩放，内容区域（`.flex-grow`）整体缩放适配剩余空间。

**处理步骤**：

1. **解析 DOM 结构**：识别每张幻灯片的 `.slide-title` 区域（或 header）和 `.flex-grow` 内容区域
2. **判断是否需要缩放**：如果幻灯片总高度 > 720px，则对内容区进行缩放
3. **计算缩放比例**：
   - 可用高度 = 720 - 100 = 620px
   - scale 比例 = 620 / 内容区高度
4. **注入缩放样式**：
   ```css
   .slide-title {
       height: 100px !important;
       flex-shrink: 0 !important;
   }
   .flex-grow {
       transform: scale(X);
       transform-origin: top center;
   }
   ```


**常见 tall slides**：`5(764)`, `22(808)`, `27(788)`, `36(788)` — 均已应用缩放规则。


**⚠️ 重要提醒**：
- 标题区设置 `height: 100px !important; flex-shrink: 0` 保持固定不缩放
- 内容区用 `transform: scale(X)` 缩放，`transform-origin: top center` 确保标题对齐
- 缩放比例保留 3 位小数
- 内容区高度 ≤ 620px 时不需要缩放（scale = 1）

---

## 常见问题修复

### 内容溢出 720px 高度（高度不一致）
**原因**：某些幻灯片原始高度超过 720px（常见于内容较多的幻灯片）
**修复**：在子幻灯片 HTML 的 `<style>` 块中，对 `.flex-grow` 内容区注入 `transform: scale(X)`，标题区固定 100px。详见上方「幻灯片高度不一致处理规则」。

### 内容不居中
**原因**：`.ppt-slide` 缺少显式 `height: 720px !important` 定义，导致 `flex items-center justify-center` 失效（父容器无明确高度）  \
**修复**：在每个子幻灯片 HTML 中添加 `<style>.ppt-slide { height: 720px !important; display: flex !important; ... }</style>`

### 多次处理后出现重复标签
**原因**：每次处理都会追加 CDN 标签和 style 块，导致重复   \
**修复**：处理前先用正则清理所有已存在的 `link[Material+Icons]`、`script[tailwindcss]`、`style[ppt-slide]` 标签，再添加干净的 header

### 图标显示为文字
**原因**：缺少 Material Icons 字体链接，或链接顺序在 Tailwind 之后  \
**修复**：添加 `<link href="https://fonts.googleapis.com/icon?family=Material+Icons" rel="stylesheet">`（必须在 Tailwind script 之前）

### 格式错乱（Tailwind 类不生效）
**原因**：缺少 Tailwind CSS CDN  \
**修复**：添加 `<script src="https://cdn.tailwindcss.com"></script>`

### 幻灯片内容无法滚动
**原因**：iframe 内容被 `overflow:hidden` 截断  \
**修复**：如果需要滚动，在子幻灯片中添加 `body { overflow-y: auto !important; }`，但通常缩放后不需要

### `</script>` 导致 HTML 解析失败
**原因**：子幻灯片内容中的 `</script>` 被浏览器识别为脚本结束标签  \
**修复**：转义为 `<\\/script>`

---

## 格式调整准则

| 问题 | 原因 | 修复位置 |
|------|------|---------|
| 图标变文字 | 缺 Material Icons 或顺序错误 | 子幻灯片 HTML 头部（必须在 Tailwind 前） |
| 格式全乱 | 缺 Tailwind CSS | 子幻灯片 HTML 头部 |
| 内容不居中 | `.ppt-slide` 无显式高度，`flex` 失效 | 子幻灯片 HTML 的 `<style>` 块 |
| 溢出屏幕 | 尺寸不匹配 | 父级 index.html 的 scaleIframe() + 子幻灯片 height:720px |
| 背景图不显示 | CDN 失效 | 检查图片 URL 或内联图片 |
| 中文乱码 | 字符集不对 | 确认 `<meta charset="utf-8">` |
| 重复标签 | 多次处理叠加 | 处理前先清理已有 CDN/style 标签 |

---

## 幻灯片高度不一致处理规则

**背景**：某些幻灯片内容偏高，超出 720px 高度限制，需要在 720px 内完整显示。

**处理原则**：header 固定 100px 高度不缩放，内容区域整体缩放适配剩余空间。

**处理步骤**：

1. **解析 DOM 结构**：识别每张幻灯片的 `.slide-title` 区域（或 header）和 `.flex-grow` 内容区域

2. **判断是否需要缩放**：如果幻灯片总高度 > 720px，则对内容区进行缩放

3. **计算缩放比例**：
   ```
   可用高度 = 720 - 100 = 620px
   内容区高度 = slideHeight - 100
   scale 比例 = 620 / 内容区高度
   ```

4. **注入缩放样式**：在子幻灯片 HTML 的 `<style>` 块中添加内容区缩放规则：
   ```css
   .slide-title {
       height: 100px !important;
       flex-shrink: 0 !important;
   }
   .flex-grow {
       transform: scale(X);
       transform-origin: top center;
       /* X = 620 / (slideHeight - 100)，保留3位小数 */
   }
   ```

5. **常见 tall slides 高度**：
   - 764px → scale 比例 ≈ 0.934（内容区 664px）
   - 808px → scale 比例 ≈ 0.836（内容区 708px）
   - 788px → scale 比例 ≈ 0.903（内容区 688px）

6. **检测脚本**（Python）：
   ```python
   import re

   def get_slide_height(slide_html):
       # 查找幻灯片总高度（如 764px, 808px 等）
       match = re.search(r'\.ppt-slide[^\{]*\{[^{]*height:\s*(\d+)px', slide_html, re.DOTALL)
       if match:
           return int(match.group(1))
       # 备用：从 flex-grow 的 transform scale 推算
       match = re.search(r'transform:\s*scale\(([\d.]+)\)', slide_html)
       if match:
           scale = float(match.group(1))
           return int(100 + 620 / scale)
       return 720  # 默认
   ```

**⚠️ 重要提醒**：
- 标题区（`.slide-title`）设置 `height: 100px !important; flex-shrink: 0` 保持固定
- 内容区（`.flex-grow`）用 `transform: scale(X)` 缩放
- `transform-origin: top center` 确保标题区对齐
- 缩放比例保留 3 位小数，避免浮点误差
- 如果内容区本身高度 ≤ 620px，则不需要缩放（scale = 1）

---

## 翻页按钮设计准则

- **位置**：左右两侧垂直居中
- **样式**：半透明黑色背景 `rgba(0,0,0,0.4)`，hover 时加深
- **图标**：使用 `‹` 和 `›` 字符，32px 白色加粗
- **交互**：点击和键盘左右箭头/空格键均可翻页
- **进度**：顶部 3px 蓝色进度条 + 底部居中页码计数器

---

## 验证步骤

1. 打开 `http://localhost:8766`
2. 检查第一张幻灯片图标是否显示（不是文字）
3. 键盘左右翻页，检查是否流畅
4. 调整浏览器窗口大小，检查缩放是否正确
5. 检查进度条是否随翻页更新

---

## 关键参数速查

| 参数 | 值 | 说明 |
|------|-----|------|
| 幻灯片原始尺寸 | 1280×720 | 根据实际情况调整 |
| 缩放方式 | `scale = min(w/1280, h/720)` | 等比缩放 fit 屏幕 |
| HTTP 端口 | 8766 | 自定义即可 |
| 翻页按钮位置 | `left:12px` / `right:12px` | 距边缘 12px |
| 进度条颜色 | `#2962FF` | Anthropic 蓝色 |
