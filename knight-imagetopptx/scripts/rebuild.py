#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rebuild.py — Knight Image-to-PPTX 重建脚本的 8 phase 骨架。

本脚本是 SKILL.md 中"强制执行契约"(Mandatory Execution Contract) 的可执行骨架。
目标:把已有的视觉幻灯(PNG / JPG / WebP / image-only PPTX / PDF 渲染页) 重建为
可编辑的 PPTX 文件,每个 phase 对应契约中的一项 required phase。

执行顺序(契约要求 8 个 phase 全部覆盖):
  1. prepare_input          — 准备输入源,确定 slide 数量 / 尺寸 / 比例
  2. visual_inventory       — 视觉清单:文本块 / 原生对象 / 资产 / 边框 / 箭头
  3. classify_assets        — 把每个非文本视觉标为 native_editable 或 imagegen_asset
  4. generate_imagegen      — 调 imagegen 模型生成所有 imagegen_asset 的透明 PNG
  5. fit_text               — 用 ppt_text_fit.py 跑文字 fit preflight
  6. build_pptx             — 用 python-pptx 合成最终可编辑 .pptx
  7. render_qa              — 渲染 PPTX 为 PNG,与参考图对比 / 局部 crop
  8. validation             — 跑 check_rebuild_assets.py 和最终验证

当前实现:scaffold 版本,只跑通 --help + CLI 解析;每个 phase 函数留 TODO,
后续逐 phase 填充具体实现。

用法:
  python3 rebuild.py --input path/to/slide.png --output-dir ./editable-replica-01
  python3 rebuild.py --input slide.png --output-dir ./out --dry-run
  python3 rebuild.py --help
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# 全局 logger —— 用 logging 而不是 print
# ---------------------------------------------------------------------------
logger = logging.getLogger("rebuild")


def _setup_logging(verbose: bool = False) -> None:
    """配置根 logger:INFO/DEBUG 级别 + 简短时间戳 + 写到 stderr。"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stderr,
        force=True,
    )


# ---------------------------------------------------------------------------
# Phase 1: 准备输入
# ---------------------------------------------------------------------------
def phase1_prepare_input(input_path: Path, workdir: Path) -> dict:
    """
    Phase 1 — 准备输入。

    TODO:
      - 校验 input_path 存在并扩展名合法(.png/.jpg/.jpeg/.webp/.pdf/.pptx)
      - 如果是 image-only PPTX 或 PDF:渲染每页到 PNG,每页一个 ref_image
      - 如果是图片集合:保留顺序,每张 = 一张目标 slide
      - 记录:slide_count, slide_size (px), aspect_ratio, page_w_h, source_filenames
      - 在 workdir 下建 subdir: ref/, assets/source/, assets/final/, render/
      - 返回 dict 给 phase2 消费
    """
    logger.info("phase1_prepare_input: input=%s workdir=%s", input_path, workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    # 临时占位结果,后续 phase 实现后替换
    return {
        "input_path": str(input_path),
        "workdir": str(workdir),
        "slide_count": 1,            # TODO
        "slide_size_px": (1920, 1080),  # TODO
        "aspect_ratio": 16 / 9,      # TODO
        "ref_images": [],            # TODO: List[Path]
        "output_target": str(workdir / "output.pptx"),
        "_status": "scaffold",       # 标记骨架状态
    }


# ---------------------------------------------------------------------------
# Phase 2: 视觉清单
# ---------------------------------------------------------------------------
def phase2_visual_inventory(workdir: Path, ref_image: Path) -> dict:
    """
    Phase 2 — 视觉清单(visual inventory)。

    TODO:
      - 对 ref_image 做 OCR / 视觉分析,识别:
        title, subtitle, body_text, cards, panels, arrows, connectors, icons, labels, footer
      - 给每个非文本视觉分配 stable ID,如 process_log_parse / output_excel_sheet
      - 记录每个 asset 的近似 bbox 和 target visual size
      - 输出结构化 dict,供 phase3 分类
    """
    logger.info("phase2_visual_inventory: ref_image=%s", ref_image)
    return {
        "text_blocks": [],     # TODO: [{role, content, bbox}]
        "native_objects": [],  # TODO: [{id, type, bbox}]
        "image_assets": [],    # TODO: [{id, role, bbox, candidate_kind}]
        "connectors": [],      # TODO: [{id, from, to, style}]
        "_status": "scaffold",
    }


# ---------------------------------------------------------------------------
# Phase 3: 资产分类
# ---------------------------------------------------------------------------
def phase3_classify_assets(inventory: dict) -> dict:
    """
    Phase 3 — 资产分类。

    TODO:
      - 按 SKILL.md "Non-Negotiable Image-Generation Gate" 对每个非文本视觉分类:
        * native_editable:面板、圆角矩形、普通单箭头、表格、分割线、小数字徽章等
        * imagegen_asset:图标 / 抽象图 / 流带箭头 / 迁移流 / 复杂徽章 / 人物 / 设备 / 场景
      - 对 imagegen_asset:同时记录参考颜色角色(前景 stroke/fill, 内部细节色, 容器色)
      - 输出 dict 给 phase4 调 imagegen,phase6 落 PPT
    """
    logger.info("phase3_classify_assets: %d candidates", len(inventory.get("image_assets", [])))
    return {
        "native_editable": [],  # TODO
        "imagegen_asset": [],   # TODO: [{id, kind, color_role, prompt_hint, target_size_px}]
        "_status": "scaffold",
    }


# ---------------------------------------------------------------------------
# Phase 4: 调 imagegen 生成图标
# ---------------------------------------------------------------------------
def phase4_generate_imagegen(workdir: Path, classified: dict, mock: bool) -> dict:
    """
    Phase 4 — 调 image generation 模型生成所有 imagegen_asset。

    TODO:
      - mock=True:用占位透明 PNG 替代(不调外部 API)
      - mock=False:对每个 imagegen_asset 拼 prompt,显式声明:
        * C×R / N×M 网格尺寸(若用 sheet)
        * 颜色角色(hex 采样)
        * chroma-key #FF00FF 背景(若要 chroma-key 后处理)
        * 安全区 / 留白 / 不裁切 / 不溢出 / 不跨格
      - 源 sheet 存 assets/source/,切完后的独立透明 PNG 存 assets/final/
      - 落 asset_manifest.json(prompt / source path / final path / cleanup ops)
      - 输 chroma-key 后处理(per-cell edge-sampled adaptive threshold)
      - alpha centroid 重定位 / 透明画布 padding >= 10px
    """
    logger.info(
        "phase4_generate_imagegen: %d assets, mock=%s",
        len(classified.get("imagegen_asset", [])),
        mock,
    )
    return {
        "generated_assets": [],  # TODO: [{id, final_path, source_path, prompt, color_role}]
        "manifest_path": str(workdir / "assets" / "asset_manifest.json"),
        "_status": "scaffold",
        "_mock": mock,
    }


# ---------------------------------------------------------------------------
# Phase 5: 文字 fit preflight
# ---------------------------------------------------------------------------
def phase5_fit_text(workdir: Path, inventory: dict) -> dict:
    """
    Phase 5 — 文字 fit preflight。

    TODO:
      - 对 inventory 中所有 text_blocks 调 scripts/ppt_text_fit.py:
        * 传 --text=<value> (避免 minus-leading trap)
        * 传 --box <W>x<H> 参考像素 bbox
        * 传 --font "Microsoft YaHei" / 英文用 Arial,加 bold 状态
        * 传 --max-pt / --min-pt / --max-lines 锁参考行数
      - 落 text_fit_report.json(compact:called / notfits / exceptions / key_long_texts)
      - 异常路径:无法 fit 的小标签 / 徽章记 exceptions[],提供 bbox + reason
      - 中文必须用 ppt_text_fit 的强制 UTF-8 stdout,避免 JSON parse 失败
    """
    logger.info("phase5_fit_text: %d text blocks", len(inventory.get("text_blocks", [])))
    return {
        "called": 0,         # TODO
        "notfits": [],       # TODO: [{text, box, reason}]
        "exceptions": [],    # TODO: [{text, bbox, reason}]
        "key_long_texts": [],
        "report_path": str(workdir / "text_fit_report.json"),
        "_status": "scaffold",
    }


# ---------------------------------------------------------------------------
# Phase 6: 构建 PPTX
# ---------------------------------------------------------------------------
def phase6_build_pptx(
    workdir: Path,
    classified: dict,
    assets: dict,
    text_fit: dict,
) -> Path:
    """
    Phase 6 — 用 python-pptx 构建最终 .pptx。

    TODO:
      - 读 text_fit["recommended_pt"] 初始化第一个 build size
      - 顺序:原生容器/卡片 → imagegen icon → 文本(契约 layer-order 规则:
        "preserve native internal order, only lift icons and text")
      - 用 MSO_SHAPE.ROUNDED_RECTANGLE 后调 shape.adjustments[0] = 0.025-0.10
      - 中文 run 必须设 a:latin / a:ea / a:cs typeface,避免回退 Songti
      - 复杂可视对象(图标 / 流带)按 alpha bbox 缩放,按 alpha centroid 对齐
      - LibreOffice 转 PDF 在 phase7 做;本 phase 只产 .pptx
      - 返回最终 .pptx 路径
    """
    logger.info("phase6_build_pptx: assets=%d text_blocks_known=%s",
                len(assets.get("generated_assets", [])),
                text_fit.get("called", "?"))
    pptx_path = workdir / "output.pptx"
    # TODO: 用 python-pptx 真正构造
    return pptx_path


# ---------------------------------------------------------------------------
# Phase 7: 渲染 QA
# ---------------------------------------------------------------------------
def phase7_render_qa(workdir: Path, pptx_path: Path) -> dict:
    """
    Phase 7 — 渲染 PPTX → PNG,与参考图对比 + 局部 crop。

    TODO:
      - 用 LibreOffice / PowerPoint 把 pptx_path 渲染到 render/ 为 PNG
      - 全页 render 与 ref_image 做 side-by-side 对比
      - 紧区域 crop:图标按钮、密集卡片、表格、底部 tag、右侧工具栏
        存到 render/crop/<id>.png
      - 检查:icon 裁切、icon 大小、箭头方向、文本换行、卡片描边、对齐、留白
      - 多页输入:逐页 render + 逐页对比
    """
    logger.info("phase7_render_qa: pptx=%s", pptx_path)
    return {
        "rendered_pages": [],  # TODO: List[Path]
        "crops": [],           # TODO: List[Path]
        "comparison_dir": str(workdir / "render"),
        "_status": "scaffold",
    }


# ---------------------------------------------------------------------------
# Phase 8: 验证
# ---------------------------------------------------------------------------
def phase8_validation(workdir: Path, classified: dict, assets: dict) -> dict:
    """
    Phase 8 — 验证:check_rebuild_assets.py + 写最终执行报告。

    TODO:
      - 跑 scripts/check_rebuild_assets.py --asset-dir workdir/assets/final
      - 写 rebuild_execution_report.json(compact final summary):
        input_prepared / visual_inventory_done / asset_classification_done /
        imagegen_assets_done / text_fit_done / pptx_built / render_qa_done /
        local_crop_qa_done / validation_done
      - 任何 phase 未完成要在报告里写明 blocker,不要静默跳过
      - 多 phase 状态:done / partial / blocked,带 reason
    """
    logger.info("phase8_validation: %d imagegen assets",
                len(assets.get("generated_assets", [])))
    report = {
        "input_prepared": False,             # TODO
        "visual_inventory_done": False,      # TODO
        "asset_classification_done": False,  # TODO
        "imagegen_assets_done": False,       # TODO
        "text_fit_done": False,              # TODO
        "pptx_built": False,                 # TODO
        "render_qa_done": False,             # TODO
        "local_crop_qa_done": False,         # TODO
        "validation_done": False,            # TODO
        "blockers": [],
    }
    report_path = workdir / "rebuild_execution_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"report_path": str(report_path), "report": report, "_status": "scaffold"}


# ---------------------------------------------------------------------------
# 主编排
# ---------------------------------------------------------------------------
def _run_pipeline(
    input_path: Path,
    output_dir: Path,
    dry_run: bool,
    use_mock_imagegen: bool,
) -> int:
    """
    顺序跑 8 个 phase。任何 phase 抛错就中止并返回非零 exit code。
    """
    logger.info("=== Knight Image-to-PPTX scaffold pipeline ===")
    logger.info("input=%s output_dir=%s dry_run=%s mock=%s",
                input_path, output_dir, dry_run, use_mock_imagegen)

    workdir = output_dir.resolve()
    workdir.mkdir(parents=True, exist_ok=True)

    # Phase 1
    p1 = phase1_prepare_input(input_path, workdir)
    logger.info("[phase1] done: slide_count=%s", p1.get("slide_count"))

    # Phase 2 (单页 scaffold:取第一张 ref_image;多页时循环)
    ref_images: list[Path] = [Path(p) for p in p1.get("ref_images", [])] or [input_path]
    p2 = phase2_visual_inventory(workdir, ref_images[0])
    logger.info("[phase2] done: %d text blocks, %d image assets",
                len(p2.get("text_blocks", [])),
                len(p2.get("image_assets", [])))

    # Phase 3
    p3 = phase3_classify_assets(p2)
    logger.info("[phase3] done: native=%d imagegen=%d",
                len(p3.get("native_editable", [])),
                len(p3.get("imagegen_asset", [])))

    # Phase 4
    p4 = phase4_generate_imagegen(workdir, p3, mock=use_mock_imagegen)
    logger.info("[phase4] done: %d generated", len(p4.get("generated_assets", [])))

    # Phase 5
    p5 = phase5_fit_text(workdir, p2)
    logger.info("[phase5] done: called=%s notfits=%d exceptions=%d",
                p5.get("called"), len(p5.get("notfits", [])),
                len(p5.get("exceptions", [])))

    # Phase 6
    pptx_path = phase6_build_pptx(workdir, p3, p4, p5)
    logger.info("[phase6] done: pptx=%s", pptx_path)

    # Phase 7
    p7 = phase7_render_qa(workdir, pptx_path)
    logger.info("[phase7] done: %d rendered pages, %d crops",
                len(p7.get("rendered_pages", [])),
                len(p7.get("crops", [])))

    # Phase 8
    p8 = phase8_validation(workdir, p3, p4)
    logger.info("[phase8] done: report=%s", p8.get("report_path"))

    if dry_run:
        logger.warning("--dry-run: 跳过实际落盘,只跑骨架占位 (8 phase 全部 scaffold 状态)")

    logger.info("=== pipeline finished (scaffold) ===")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _build_arg_parser() -> argparse.ArgumentParser:
    """构造 argparse: --input / --output-dir / --dry-run / --use-mock-imagegen / --help。"""
    parser = argparse.ArgumentParser(
        prog="rebuild",
        description=(
            "Knight Image-to-PPTX 重建脚本骨架:8 phase 流水线,"
            "把视觉幻灯(PNG/JPG/WebP/PDF/image-only PPTX) 重建为可编辑 .pptx。"
            "当前为 scaffold:每个 phase 函数留 TODO,仅 CLI + 编排完整。"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例:\n"
            "  python3 rebuild.py --input slide.png --output-dir ./editable-replica-01\n"
            "  python3 rebuild.py --input slide.png --output-dir ./out --dry-run\n"
            "  python3 rebuild.py --input slide.png --output-dir ./out --use-mock-imagegen\n"
        ),
    )
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="输入源文件路径:PNG / JPG / JPEG / WebP / PDF / image-only PPTX。",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="工作目录:ref/ assets/source/ assets/final/ render/ 都在其下,output.pptx 也产于此。",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只跑 8 phase 骨架,跳过实际落盘 / 外部 API 调用。",
    )
    parser.add_argument(
        "--use-mock-imagegen",
        action="store_true",
        help="imagegen phase 用占位透明 PNG,不调外部 image generation 模型。",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="打开 DEBUG 级别日志。",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI 入口:解析参数 + 调 _run_pipeline。"""
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    _setup_logging(verbose=args.verbose)

    if not args.input.exists():
        logger.error("--input 不存在: %s", args.input)
        return 2

    return _run_pipeline(
        input_path=args.input,
        output_dir=args.output_dir,
        dry_run=args.dry_run,
        use_mock_imagegen=args.use_mock_imagegen,
    )


if __name__ == "__main__":
    raise SystemExit(main())
