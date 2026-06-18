---
name: slideshow-offline-bundler
description: 将任何基于 HTML 的在线幻灯片（依赖 Tailwind CDN + Google Fonts）转换为完全离线的单文件 HTML。通过 Playwright 截图 + base64 嵌入实现，保留原始翻页样式。
trigger: 当用户说"离线版"、"打包成单个文件"、"不需要网络"时自动触发
category: productivity
---

# HTML 幻灯片离线打包技能

## 功能

将任意在线 HTML 幻灯片（通常依赖 Tailwind CDN、Google Fonts 等外部资源）转换为**完全离线**的单文件 HTML，零网络依赖，双击即用。

## 核心原理

| 方案 | 问题 |
|------|------|
| 去掉 Tailwind CDN | 所有 Tailwind 工具类（`flex`、`items-center`、`w-[1280px]` 等）完全失效 → 布局崩溃 |
| 替换 CDN 为本地 CSS | Tailwind CDN 是 JIT 编译的，内含 thousands of 工具类，体积 400KB+ 的 raw CSS 无法完全覆盖 |
| **Playwright 截图 + base64** | ✅ 彻底脱离网络依赖，保留视觉效果 |

---

## 完整流程

### Step 1: 确定输入文件

**情况 A**：已有 `slides-online.html`（data URI 版本，每个 slide 完整 HTML 存在 JS 数组里）
→ 直接用，跳到 Step 2

**情况 B**：只有原始多 iframe 版本（`processed/slide_00.html` ~ `slide_19.html`）
→ 用 Step 1b 构建 data URI 版本

#### 构建 data URI 版本（slides-online.html）

```python
import urllib.parse

slides = []
for i in range(20):
    with open(f'processed/slide_{i:02d}.html', encoding='utf-8') as f:
        html = f.read()
    if not html.startswith('<!DOCTYPE'):
        html = '<!DOCTYPE html>\n' + html
    encoded = urllib.parse.quote(html, safe='')
    data_uri = f'data:text/html;charset=utf-8,{encoded}'
    slides.append(data_uri)

js_array = 'var SLIDES = [\n' + ',\n'.join(f'  "{u}"' for u in slides) + '\n];'
# 将 js_array 注入到父 HTML 的 <script> 中
```

父 HTML 模板（参考）：
```html
<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
html,body{width:100%;height:100%;overflow:hidden;background:#1a1a1a}
.slide-wrapper{position:fixed;top:0;left:0;width:100%;height:100%;display:flex;align-items:center;justify-content:center}
iframe{border:none;width:1280px;height:720px;transform-origin:center center;display:block}
/* 原始 nav/counter/progress 样式 */
</style></head>
<body>
<div class="slide-wrapper"><iframe id="slide-frame" src="about:blank"></iframe></div>
<div class="nav prev" id="prevBtn"><span>‹</span></div>
<div class="nav next" id="nextBtn"><span>›</span></div>
<div class="counter" id="counter">1/20</div>
<script>
var total = 20;
var current = 0;
var iframe = document.getElementById("slide-frame");
var SLIDES = [ /* data URIs */ ];

function showSlide(n) {
    iframe.src = SLIDES[n];
    document.getElementById("counter").textContent = (n+1) + "/" + total;
    current = n;
}
function next() { showSlide((current+1)%total); }
function prev() { showSlide((current-1+total)%total); }
document.getElementById("nextBtn").onclick = next;
document.getElementById("prevBtn").onclick = prev;
document.onkeydown = function(e) {
    if (e.key === "ArrowRight" || e.key === " ") { e.preventDefault(); next(); }
    if (e.key === "ArrowLeft") { e.preventDefault(); prev(); }
};
showSlide(0);
</script></body></html>
```

---

### Step 2: 启动 HTTP 服务器

```bash
cd /path/to/slides
python3 -m http.server 8772
```

> ⚠️ **必须用 HTTP 服务器**：`file://` 协议下 Playwright 无法加载 iframe（跨域/协议限制）

验证服务正常：
```bash
curl -s -o /dev/null -w "%{http_code}" http://localhost:8772/slides-online.html
# 期望输出: 200
```

---

### Step 3: Playwright 高分辨率截图

**关键参数：**
- `viewport={width:1920, height:1080}` + `device_scale_factor=2` → 原生 **1920×1080** 分辨率
- 截图前用 JS 隐藏所有 UI 元素
- 背景设为白色（无黑边）
- 每张幻灯片切换后等待 2500ms（等待图片完全加载）

```python
from playwright.sync_api import sync_playwright
import os

OUT_DIR = '/path/to/static_slides_hi'
os.makedirs(OUT_DIR, exist_ok=True)
N = 20  # 幻灯片总数

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(
        viewport={'width': 1920, 'height': 1080},
        device_scale_factor=2
    )

    print("Opening slides-online.html...")
    page.goto('http://localhost:8772/slides-online.html',
               timeout=20000, wait_until='commit')
    page.wait_for_timeout(8000)  # 等 CDN + iframe 完全加载

    # 隐藏 UI 元素 + 设白背景
    page.evaluate('''() => {
        document.querySelectorAll('.nav, .counter, #fullscreen-btn, .progress')
            .forEach(el => el.style.visibility = 'hidden');
        document.body.style.background = '#FFFFFF';
        document.documentElement.style.background = '#FFFFFF';
    }''')

    for i in range(N):
        page.evaluate(f'showSlide({i})')
        page.wait_for_timeout(2500)

        # 截取 .slide-wrapper 区域
        page.locator('.slide-wrapper').screenshot(
            path=f'{OUT_DIR}/slide_{i:02d}.png', type='png'
        )
        sz = os.path.getsize(f'{OUT_DIR}/slide_{i:02d}.png')
        print(f"  [{i+1:02d}/{N}] ({sz//1024}KB)")

    browser.close()
    print("Done!")
```

**分辨率说明：**
- `viewport=1920×1080` + `device_scale_factor=2` = 截图分辨率 **3840×2160（4K）**
- Playwright 实际按 2x 渲染，输出文件为 **1920×1080**（因 viewport 限制了视口大小）
- 如需真正 4K 输出：用 `viewport={width:3840, height:2160}`（内存占用大）

---

### Step 4: 构建单文件离线 HTML

```python
import os, base64

OUT_HTML = '/path/to/slides-offline-static.html'
SLIDES_DIR = '/path/to/static_slides_hi'
N = 20

# 1. 读取截图 → base64
slides_b64 = []
for i in range(N):
    with open(f'{SLIDES_DIR}/slide_{i:02d}.png', 'rb') as f:
        b64 = base64.b64encode(f.read()).decode()
    slides_b64.append(f'data:image/png;base64,{b64}')

js_arr = 'var SLIDES = [\n' + ',\n'.join(f'  "{s}"' for s in slides_b64) + '\n];'

# 2. HTML 模板（完全复制原始幻灯片的 CSS 样式）
html = f'''<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>幻灯片</title>
<style>
* {{margin:0;padding:0;box-sizing:border-box}}
html,body {{width:100%;height:100%;overflow:hidden;background:#1a1a1a;font-family:sans-serif}}
.slide-wrapper {{position:fixed;top:0;left:0;width:100%;height:100%;display:flex;align-items:center;justify-content:center;background:#1a1a1a}}
img.slide-img {{display:none;max-width:100%;max-height:100%;object-fit:contain;border:none}}
img.slide-img.active {{display:block}}
/* ---- 原始 nav 样式 ---- */
.nav {{position:fixed;top:50%;transform:translateY(-50%);z-index:1000;background:rgba(0,0,0,0.4);padding:20px 12px;border-radius:10px;cursor:pointer;user-select:none;transition:background 0.2s;opacity:0.8}}
.nav:hover {{background:rgba(0,0,0,0.65);opacity:1}}
.nav.prev {{left:12px}}.nav.next {{right:12px}}
.nav span {{font-size:32px;color:white;font-weight:bold;line-height:1}}
/* ---- Counter ---- */
.counter {{position:fixed;bottom:14px;left:50%;transform:translateX(-50%);background:rgba(0,0,0,0.5);color:white;padding:5px 12px;border-radius:14px;font-size:12px;z-index:1000;pointer-events:none}}
/* ---- Progress ---- */
.progress {{position:fixed;top:0;left:0;height:3px;background:#D97757;transition:width 0.3s;z-index:1001}}
/* ---- Fullscreen ---- */
#fullscreen-btn {{position:fixed;bottom:14px;left:14px;z-index:1000;background:rgba(0,0,0,0.45);color:white;border:none;border-radius:8px;padding:8px 14px;font-size:16px;cursor:pointer;display:flex;align-items:center;gap:6px;backdrop-filter:blur(6px);transition:background 0.2s;font-family:sans-serif}}
#fullscreen-btn:hover {{background:rgba(0,0,0,0.65)}}
#fullscreen-btn.fs-active {{background:rgba(217,119,87,0.85)}}
</style>
</head>
<body>
<div class="progress" id="progress"></div>
<div class="slide-wrapper">
{chr(10).join(f'<img class="slide-img" id="slide-img-{i}" src="">' for i in range(N))}
</div>
<div class="nav prev" id="prevBtn"><span>&#x2039;</span></div>
<div class="nav next" id="nextBtn"><span>&#x203A;</span></div>
<div class="counter" id="counter">1/{N}</div>
<button id="fullscreen-btn" title="全屏"><span id="fs-icon">&#x2BFD;</span><span style="font-size:12px">全屏</span></button>
<script>
{js_arr}

var total = {N};
var current = 0;

function showSlide(n) {{
    var els = document.querySelectorAll('.slide-img');
    for (var i = 0; i < els.length; i++) {{ els[i].classList.remove('active'); els[i].src = ''; }}
    var el = document.getElementById('slide-img-' + n);
    if (el) {{ el.classList.add('active'); el.src = SLIDES[n]; }}
    document.getElementById('counter').textContent = (n+1) + '/' + total;
    document.getElementById('progress').style.width = ((n+1)/total*100) + '%';
    current = n;
}}

document.getElementById('nextBtn').onclick = function() {{ showSlide((current+1)%total); }};
document.getElementById('prevBtn').onclick = function() {{ showSlide((current-1+total)%total); }};
document.onkeydown = function(e) {{
    if (e.key === 'ArrowRight' || e.key === ' ') {{ e.preventDefault(); showSlide((current+1)%total); }}
    if (e.key === 'ArrowLeft') {{ e.preventDefault(); showSlide((current-1+total)%total); }}
}};

/* Fullscreen */
var fsBtn = document.getElementById('fullscreen-btn');
fsBtn.onclick = function() {{
    if (!document.fullscreenElement) {{
        document.documentElement.requestFullscreen().catch(function(){{}});
        fsBtn.classList.add('fs-active');
    }} else {{
        document.exitFullscreen().catch(function(){{}});
        fsBtn.classList.remove('fs-active');
    }}
}};
document.addEventListener('fullscreenchange', function() {{
    if (!document.fullscreenElement) fsBtn.classList.remove('fs-active');
}});

showSlide(0);
</script>
</body>
</html>'''

with open(OUT_HTML, 'w', encoding='utf-8') as f:
    f.write(html)

size = os.path.getsize(OUT_HTML)
print(f"Written: {OUT_HTML} ({size/1024/1024:.1f} MB)")
```

---

## 验证清单

- [ ] HTTP 服务器正常返回 200
- [ ] Playwright 成功截获 20 张截图（无报错）
- [ ] 截图无 UI 元素（按钮等已隐藏）
- [ ] 截图无黑边（背景为白色）
- [ ] 最终 HTML 零 CDN 依赖
- [ ] 翻页按钮样式与原始一致
- [ ] 全屏按钮功能正常
- [ ] 键盘左右箭头 / 空格翻页正常

---

## 关键教训

| 问题 | 原因 | 解决方案 |
|------|------|---------|
| 去掉 CDN 后布局崩溃 | Tailwind 工具类（`flex`、`w-[1280px]` 等）是运行时依赖 | 不能去掉 CDN → 用截图方案 |
| 黑边 | 幻灯片比例（16:9）与 viewport 不匹配 | 设背景色 + 截图时用 `locator('.slide-wrapper')` |
| 截图包含按钮 | UI 元素覆盖在幻灯片上 | `visibility:hidden` 隐藏（不是 `display:none`，后者影响布局） |
| file:// 无法加载 iframe | 跨域限制 | 必须用 HTTP 服务器 |
| 截图分辨率低 | viewport 太小（默认 1280×720） | `viewport=1920×1080, device_scale_factor=2` |
| 导航按钮无法点击 | 整个视口被图片覆盖，无可点击区域 | 截图时隐藏按钮；最终 HTML 中按钮 `z-index:1000` 在图片上层 |

---

## 典型输出路径

```
/Users/lijing/Downloads/zai-slides/
├── slides-offline-static.html   ← 最终交付物（双击即用）
├── slides-online.html          ← 中间产物（需 HTTP 服务器）
├── static_slides_hi/           ← 高清截图（1920×1080 PNG）
│   ├── slide_00.png
│   ├── slide_01.png
│   └── ...
└── processed/                  ← 原始幻灯片 HTML（iframe 分片）
    ├── slide_00.html
    └── ...
```
