"""
技术路线图 SVG/PNG 生成模板
适用于海博后/国自然等科研项目申请书的"研究方案"部分。

Features:
- 3 阶段彩色 box（蓝/绿/橙 渐变表达年度递进）
- 输入条 + 产出条 + 创新点红框
- 中文字体：Hiragino Sans GB (macOS)
- 5.77" 宽适配 A4 列宽
- 同时输出 SVG (矢量) + PNG (嵌入 docx)

Usage:
    from roadmap_svg import build_roadmap
    svg_path, png_path = build_roadmap(
        title="XXX 研究",
        subtitle="技术路线图 · 样品制备 → 结构解析 → 功能验证 → 转化应用",
        stages=[
            {"title": "① 异源表达体系建立 (Year 1)", "color": "blue",
             "items": ["项目 1", "项目 2", "..."]},
            {"title": "② 动态结构解析 (Y1末–Y2)", "color": "green", "items": [...]},
            {"title": "③ 转化 (Y2末–Y3)", "color": "orange", "items": [...]},
        ],
        input_text="人源 TMC1 + TMIE + CIB2 + 团队 CRISPRi 筛选",
        output_items=["高分辨结构 1 套", "门控中间态结构 1 套", "Nature 子刊论文 2–3 篇"],
        innovation_items=["创新点 1", "创新点 2", "创新点 3"],
        out_dir=".",
    )
"""

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch


# 中文字体（macOS）—— 失败时改用其他 CJK 字体
ZH_FONT_CANDIDATES = [
    "/opt/X11/share/system_fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",  # Linux 备选
]
ZH_FONT = None
for fp in ZH_FONT_CANDIDATES:
    if os.path.exists(fp):
        ZH_FONT = fp
        break
if not ZH_FONT:
    raise RuntimeError("未找到任何 CJK 字体，请安装或修改 ZH_FONT_CANDIDATES")


def _font(size=10, bold=False, italic=False):
    """统一字体工厂"""
    return fm.FontProperties(fname=ZH_FONT, size=size, weight=("bold" if bold else "normal"),
                             style=("italic" if italic else "normal"))


COLOR_PALETTE = {
    "blue":   ("#dbe5f1", "#3b5984"),
    "green":  ("#d9ead3", "#548235"),
    "orange": ("#fce5cd", "#cc7832"),
    "purple": ("#e1d5e7", "#674ea7"),
    "red":    ("#f4cccc", "#cc0000"),
}

TITLE_COLOR = "#1a2942"
HIGHLIGHT_RED = "#c00000"
ARROW_GRAY = "#5a5a5a"
SUBTITLE_GRAY = "#555555"
INPUT_BG = "#f5f5f5"
OUTPUT_BG = "#eaf2fa"
INNOV_BG = "#fff5f5"


def build_roadmap(title, subtitle, stages, input_text, output_items, innovation_items,
                  out_dir=".", base_name="technical_roadmap"):
    """Generate a 3-stage research roadmap as SVG + PNG.

    Args:
        title: 主标题
        subtitle: 副标题（建议带 → 流程）
        stages: list of {title, color, items: list of str}
        input_text: 输入条件描述
        output_items: list of 2 行的产出描述（每行 ≤ 1 行）
        innovation_items: list of 3 个创新点
        out_dir: 输出目录
        base_name: 文件名前缀
    """
    n = len(stages)
    assert 2 <= n <= 4, "建议 2-4 个阶段"

    # Figure size scales with stage count
    fig_w = 10 + 1.5 * n
    fig, ax = plt.subplots(figsize=(fig_w, 8), dpi=160)
    xlim = 10 + 18 * n
    ax.set_xlim(0, xlim)
    ax.set_ylim(0, 80)
    ax.axis("off")

    # Title
    cx = xlim / 2
    ax.text(cx, 76, title, ha="center", va="center", fontproperties=_font(15, bold=True),
            color=TITLE_COLOR)
    ax.text(cx, 72, subtitle, ha="center", va="center", fontproperties=_font(10, italic=True),
            color=SUBTITLE_GRAY)

    # Draw stages
    positions = []
    for i, st in enumerate(stages):
        x = (xlim / (n + 1)) * (i + 1)
        positions.append(x)
        fill, bd = COLOR_PALETTE.get(st["color"], COLOR_PALETTE["blue"])
        box_h = 18 + 1.5 * len(st["items"])
        _draw_box(ax, x, 48, 16, box_h, st["title"], st["items"], fill, bd)

    # Arrows BETWEEN stages
    for i in range(n - 1):
        x1 = positions[i] + 8
        x2 = positions[i + 1] - 8
        arr = FancyArrowPatch((x1, 48), (x2, 48),
                              arrowstyle="->,head_width=3.5,head_length=5",
                              linewidth=1.8, color=ARROW_GRAY, mutation_scale=14)
        ax.add_patch(arr)

    # Input bar
    inp = FancyBboxPatch((2, 27), xlim - 4, 5,
                         boxstyle="round,pad=0.3,rounding_size=0.5",
                         linewidth=1, edgecolor="#888", facecolor=INPUT_BG)
    ax.add_patch(inp)
    ax.text(5, 29.5, "【输入】", fontproperties=_font(11, bold=True), color="#444", va="center")
    ax.text(12, 29.5, input_text, fontproperties=_font(8.5), color="#222", va="center")

    # Down arrows from each stage to input
    for x in positions:
        ax.annotate("", xy=(x, 32.5), xytext=(x, 38.5),
                    arrowprops=dict(arrowstyle="->", color="#999", lw=1, ls="--"))

    # Output bar
    out = FancyBboxPatch((2, 12), xlim - 4, 11,
                         boxstyle="round,pad=0.3,rounding_size=0.5",
                         linewidth=1.4, edgecolor=TITLE_COLOR, facecolor=OUTPUT_BG)
    ax.add_patch(out)
    ax.text(5, 20, "【产出】", fontproperties=_font(11, bold=True), color=TITLE_COLOR, va="center")
    for i, line in enumerate(output_items[:2]):
        ax.text(5, 17.5 - i * 3, "• " + line, fontproperties=_font(8.5), color="#222", va="center")

    ax.annotate("", xy=(cx, 23.5), xytext=(cx, 26.5),
                arrowprops=dict(arrowstyle="->", color=ARROW_GRAY, lw=1.5))

    # Innovation callout
    innov_text = "  ".join(f"{i+1} {it}" for i, it in enumerate(innovation_items))
    innov = FancyBboxPatch((2, 2), xlim - 4, 6,
                           boxstyle="round,pad=0.3,rounding_size=0.5",
                           linewidth=1, edgecolor=HIGHLIGHT_RED, facecolor=INNOV_BG)
    ax.add_patch(innov)
    ax.text(cx, 5, "【创新点】  " + innov_text,
            ha="center", va="center", fontproperties=_font(8.5, bold=True),
            color=HIGHLIGHT_RED)

    # Save
    os.makedirs(out_dir, exist_ok=True)
    svg_path = os.path.join(out_dir, f"{base_name}.svg")
    png_path = os.path.join(out_dir, f"{base_name}.png")
    plt.savefig(svg_path, format="svg", bbox_inches="tight", dpi=160, facecolor="white")
    plt.savefig(png_path, format="png", bbox_inches="tight", dpi=200, facecolor="white")
    plt.close()
    return svg_path, png_path


def _draw_box(ax, x, y, w, h, title, items, fill, bd):
    box = FancyBboxPatch((x - w/2, y - h/2), w, h,
                         boxstyle="round,pad=0.4,rounding_size=0.7",
                         linewidth=1.5, edgecolor=bd, facecolor=fill)
    ax.add_patch(box)
    title_h = 2.5
    ax.text(x, y + h/2 - 1.2, title, ha="center", va="top",
            fontproperties=_font(10.5, bold=True), color=bd)
    ax.plot([x - w/2 + 1.5, x + w/2 - 1.5],
            [y + h/2 - title_h - 0.3, y + h/2 - title_h - 0.3],
            color=bd, linewidth=0.8, linestyle=":")
    item_y = y + h/2 - title_h - 1.5
    for it in items:
        ax.text(x - w/2 + 1.2, item_y, "•", fontsize=9, color=bd, va="top")
        ax.text(x - w/2 + 2.4, item_y, it, fontproperties=_font(8.5), color="#222", va="top")
        item_y -= 1.7


# === 默认示例 ===
if __name__ == "__main__":
    svg, png = build_roadmap(
        title="TMC1/2-辅助亚基复合体结构与门控机制研究",
        subtitle="技术路线图 · 样品制备 → 结构解析 → 功能验证 → 转化应用",
        stages=[
            {"title": "① 异源表达体系建立 (Year 1)", "color": "blue",
             "items": ["昆虫细胞杆状病毒 + HEK293T 双系统",
                       "UROD / ARL1 / RGP1 共表达 → 解决膜定位",
                       "DDM / LMNG / GDN 去垢剂筛选",
                       "纳米盘 / Cubipol / Amphipol 18 重构",
                       "【备选】mRNA 转染 + 膜片钳筛选"]},
            {"title": "② 动态结构解析 + 门控机制 (Y1末–Y2)", "color": "green",
             "items": ["Titan Krios 多状态数据采集",
                       "深度分类: resting / active / inactive",
                       "高分辨原子模型 + 孔道 / 钙离子 / 亚基界面",
                       "GROMACS MD → 力传导路径追踪",
                       "脂质体 + 活细胞电生理验证",
                       "【备选】HDX-MS + MARTINI 粗粒化"]},
            {"title": "③ 突变–结构–功能 + 转化 (Y2末–Y3)", "color": "orange",
             "items": ["M418K / R186W 等 3–5 突变体解析",
                       "突变体结构比较 + MD 自由能计算",
                       "门控中间态结构捕获 (化学调节剂 / 膜张力)",
                       "虚拟筛选 + 体外功能挽救实验",
                       "构建 TMC 门控完整分子模型",
                       "【备选】AlphaFold2-Multimer + PROTAC"]},
        ],
        input_text="人源 TMC1 / TMC2 + TMIE + CIB2 + LHFPL5  ·  团队 CRISPRi 筛选  "
                   "·  申请人膜蛋白动态构象方法学",
        output_items=[
            "高分辨核心复合体结构 1 套     门控中间态结构 1 套     TMC 门控完整分子模型",
            "致聋突变 (M418K / R186W) 体外功能挽救原型     Nature 子刊论文 2–3 篇     国家发明专利 1–2 项",
        ],
        innovation_items=[
            "力传导 → 构象变化 → 通道开放  完整分子模型（学术思想）",
            "致病突变逆向解码（视角）",
            "BRIL / CRISPRi / MD 多策略融合（方法）",
        ],
        out_dir="/Users/lijing/Downloads",
    )
    print(f"SVG: {svg}")
    print(f"PNG: {png}")
