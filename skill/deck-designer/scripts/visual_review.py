#!/usr/bin/env python3
"""Gate G4 visual review loop for deck-designer.

Automated linting catches rule violations, not visual craft. This CLI powers a
structured, hard-to-game visual review loop where an agent with vision inspects
rendered PNGs against an 8-dimension anchored rubric and optional style+archetype
exemplars, records evidence-backed scores with round history, and gates delivery
on explicit quality thresholds.

    python visual_review.py packet work/my-deck [--exemplars <dir>]
    python visual_review.py record work/my-deck --input scores.json
    python visual_review.py check work/my-deck [--md validation/visual_review.md]
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import json
import math
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import host  # noqa: E402
from slide_selector import format_slide_scope, resolve_slide_ids  # noqa: E402

SKILL_DIR = SCRIPTS_DIR.parent
REPO_ROOT = SKILL_DIR.parent.parent
SCHEMA_PATH = SKILL_DIR / "schemas" / "visual_review.schema.json"
RUBRIC_DOC_PATH = SKILL_DIR / "references" / "visual-review.md"
DEFAULT_EXEMPLARS_DIR = SKILL_DIR / "references" / "exemplars"

DEFAULT_PACKET_DIR = Path("validation") / "review_packet"
DEFAULT_REVIEW_JSON = Path("validation") / "visual_review.json"
DEFAULT_MD_SECTION = Path("validation") / "visual_review.md"

PAGE_AVG_MIN = 4.0
DIMENSION_MIN = 3
DECK_AVG_MIN = 4.2
HIGH_SCORE_JUSTIFICATION_MIN = 4.5
_EPSILON = 1e-9

OWNING_LAYERS = ("outline", "storyboard", "style", "authoring", "image")
OWNING_LAYER_SET = frozenset(OWNING_LAYERS)

LAYER_REPAIR_GUIDANCE: dict[str, str] = {
    "outline": "回到 `outline.md` / `brief.json` 删减观点、拆页或重写主标题判断。",
    "storyboard": "回到 `storyboard.json` 更换 `archetype`、修正 `density` 或调整 `hierarchy`。",
    "style": "回到 `style.json`（及风格预设/DNA）修正色板、字体搭配或字阶比例。",
    "authoring": "回到对应页 `svg_output/<slide_id>.svg` 精修构图、网格对齐、字号断行、留白与风格手法。",
    "image": "有配图的页：回到 `image_pipeline.py` 重生/重选配图或抠图，修正安全区、色调与构图；没有配图的页：改图表、示意图或大字本身，不必去生图。",
}


@dataclass(frozen=True)
class DimensionSpec:
    key: str
    zh_name: str
    default_layer: str
    anchor_1: str
    anchor_3: str
    anchor_5: str
    look_for: str
    failure_pattern: str


DIMENSIONS: tuple[DimensionSpec, ...] = (
    DimensionSpec(
        key="focal_hierarchy",
        zh_name="焦点与层级",
        default_layer="authoring",
        anchor_1="无焦点或元素互抢，满屏同等权重平铺",
        anchor_3="可分清标题与正文，但视觉反差平淡、模板感重",
        anchor_5="2秒锁定唯一主角，主次比例与阅读动线清晰利落",
        look_for="唯一视觉主角、3秒测试、主角→次级→支撑退让层次",
        failure_pattern="等大等亮卡片平铺；空心圆/空方块 Programmer Art（封顶≤2）",
    ),
    DimensionSpec(
        key="whitespace_breathing",
        zh_name="留白与呼吸",
        default_layer="authoring",
        anchor_1="文字贴边/顶到页脚，或极端失衡的死白空洞",
        anchor_3="无越界但间距局促或机械均分，局部有死白空洞",
        anchor_5="留白形成有意的结构张力与舒适呼吸节奏",
        look_for="页边距、段距、卡片内边距、anchor 页空象限、底部缓冲",
        failure_pattern="缩字号硬塞内容；大卡片里只放两行字形成死白",
    ),
    DimensionSpec(
        key="grid_alignment",
        zh_name="网格与对齐",
        default_layer="authoring",
        anchor_1="明显错位，标题/正文/卡片边缘参差不齐",
        anchor_3="大框基本对齐，但图标中线/间距/图注细节松散",
        anchor_5="严密网格秩序与精准光学对齐，具克制建筑感",
        look_for="左对齐基线一致、多列顶底齐平、间距一致、光学对齐",
        failure_pattern="标题居中正文左对齐；居中项目符号墙；栏距不统一",
    ),
    DimensionSpec(
        key="typography_craft",
        zh_name="字体经营",
        default_layer="authoring",
        anchor_1="字号杂乱/过小、行距发糊、文字墙或严重孤字",
        anchor_3="安全可读但像默认文本框，断行与节奏平庸",
        anchor_5="字阶鲜明、断行考究、行高舒展，单靠排版即显高级",
        look_for="≤3档内容字号、≥1.25×级差、字重克制、断行与无孤字",
        failure_pattern="全页加粗；为塞长文偷缩局部字号；末行孤字",
    ),
    DimensionSpec(
        key="color_restraint",
        zh_name="色彩克制",
        default_layer="style",
        anchor_1="多色彩虹失控或低对比度灰暗发虚",
        anchor_3="未超基础色板但主次不清、强调色滥用或画面发平",
        anchor_5="高度克制、强调色精准点睛、明暗对比通透干净",
        look_for="唯一强调色克制点睛、卡片/遮罩上文字对比度、无脏阴影",
        failure_pattern="每卡一色；强调色铺满大面积底块；灰字压浅底发虚",
    ),
    DimensionSpec(
        key="image_integration",
        zh_name="图像质量与融合",
        default_layer="image",
        anchor_1="拉伸/畸变/假透明/主体压字，或 Programmer Art 占位图",
        anchor_3="清晰无拉伸但有贴纸感、硬套框或色调微割裂",
        anchor_5="色调光线自然羽化融合，或纯排版图标/图表质感精致",
        look_for="配图羽化与色调融合、安全区、cutout 克制度；无图页评图标/线条/图表品质",
        failure_pattern="照片套生硬实线边框；cutout 压字过重；无意义几何占位图（封顶≤2）",
    ),
    DimensionSpec(
        key="style_consistency",
        zh_name="风格一致性",
        default_layer="authoring",
        anchor_1="违背 style DNA / 禁止清单，滑回廉价 AI 模板",
        anchor_3="色板字体大致对上，但缺少标志性手法，像通用模板",
        anchor_5="精准兑现 style DNA 与标志性手法，整套家族感统一",
        look_for="对照 style.json / dna_doc 禁止清单与标志性手法及参考范本",
        failure_pattern="SaaS 仪表盘感（卡片套卡片+药丸标签+进度条）→ 封顶≤2（除非 DNA 明确要求）",
    ),
    DimensionSpec(
        key="distance_legibility",
        zh_name="远看可读性",
        default_layer="authoring",
        anchor_1="缩到 25% 呈均匀灰雾，无法辨认核心观点",
        anchor_3="缩到 25% 勉强见分栏，但主信息偏弱、整套节奏单调",
        anchor_5="缩到 25% 一秒可读主信息，画面剪影与整套节奏鲜明",
        look_for="25% 缩略图条下 2 秒读出主标题/核心数据与整套明暗节奏",
        failure_pattern="标题偏小发轻；满页正文成灰块；连续多页剪影雷同",
    ),
)

DIMENSION_KEYS = tuple(spec.key for spec in DIMENSIONS)
DIMENSION_BY_KEY = {spec.key: spec for spec in DIMENSIONS}

_PLACEHOLDER_PATTERNS = (
    re.compile(r"^\s*todo\b", re.IGNORECASE),
    re.compile(r"^\s*tbd\b", re.IGNORECASE),
    re.compile(r"^\s*<.*>\s*$"),
    re.compile(r"^\s*\.{3,}\s*$"),
    re.compile(r"^\s*待填写"),
    re.compile(r"^\s*填写"),
)


def _utc_now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve_output_path(deck: Path, value: Path | str) -> Path:
    raw = str(value).strip()
    if not raw:
        return (deck / DEFAULT_MD_SECTION).resolve()
    path = Path(raw).expanduser()
    if path.is_absolute():
        return path.resolve()
    return (Path.cwd() / path).resolve()


def _is_placeholder(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    return any(pattern.search(stripped) for pattern in _PLACEHOLDER_PATTERNS)


def _discover_slides(deck: Path) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Return ordered slide descriptors and optional loaded storyboard."""
    storyboard_path = deck / "storyboard.json"
    storyboard: dict[str, Any] | None = None
    if storyboard_path.is_file():
        loaded = _load_json(storyboard_path)
        if isinstance(loaded, dict) and isinstance(loaded.get("slides"), list):
            storyboard = loaded
            slides = [s for s in loaded["slides"] if isinstance(s, dict) and s.get("id")]
            if slides:
                return slides, storyboard

    snapshots_dir = deck / "snapshots"
    discovered: list[dict[str, Any]] = []
    if snapshots_dir.is_dir():
        for png in sorted(snapshots_dir.glob("*.png")):
            if png.name == "contact_sheet.png":
                continue
            discovered.append(
                {
                    "id": png.stem,
                    "role": "content",
                    "archetype": "unknown",
                    "density": "unknown",
                    "message": "",
                    "content": {},
                    "images": [],
                }
            )
    return discovered, storyboard


def _load_style(deck: Path) -> dict[str, Any] | None:
    style_path = deck / "style.json"
    if not style_path.is_file():
        return None
    try:
        data = _load_json(style_path)
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _style_id_candidates(style: dict[str, Any] | None) -> list[str]:
    if not style:
        return []
    candidates: list[str] = []
    preset = style.get("preset")
    if isinstance(preset, str) and preset.strip():
        candidates.append(preset.strip())
    engine = style.get("engine")
    if isinstance(engine, dict):
        visual_style = engine.get("visual_style")
        if isinstance(visual_style, str) and visual_style.strip():
            if visual_style.strip() not in candidates:
                candidates.append(visual_style.strip())
    return candidates


def _find_exemplar(
    exemplars_dir: Path,
    style_ids: list[str],
    archetype: str,
    composition_id: str | None = None,
) -> tuple[Path | None, str | None]:
    import composition  # noqa: PLC0415

    if not archetype or archetype == "unknown" or not exemplars_dir.is_dir():
        return None, None
    for name in composition.exemplar_names(exemplars_dir, style_ids, archetype, composition_id):
        for style_id in style_ids:
            candidate = exemplars_dir / style_id / f"{name}.png"
            if candidate.is_file():
                return candidate, f"{style_id}/{name}"
    return None, None


def _resolve_dna_doc_path(dna_doc: str, deck: Path) -> Path | None:
    raw = Path(dna_doc).expanduser()
    if raw.is_absolute():
        return raw if raw.is_file() else None
    search_roots = [
        SKILL_DIR,
        SKILL_DIR / "references",
        deck,
        REPO_ROOT,
        Path.cwd(),
    ]
    for root in search_roots:
        candidate = (root / raw).resolve()
        if candidate.is_file():
            return candidate
    return None


def _extract_markdown_sections(
    text: str,
    keywords: tuple[str, ...],
) -> list[str]:
    """Extract content lines under headings whose title matches any keyword."""
    lines = text.splitlines()
    captured: list[str] = []
    capturing = False
    capture_level = 0
    for line in lines:
        heading_match = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if heading_match:
            level = len(heading_match.group(1))
            title = heading_match.group(2).lower()
            if any(kw in title for kw in keywords):
                capturing = True
                capture_level = level
                continue
            if capturing and level <= capture_level:
                capturing = False
                continue
        if capturing and line.strip():
            captured.append(line.rstrip())
    return captured


def _summarize_dna_doc(style: dict[str, Any] | None, deck: Path) -> dict[str, Any]:
    """Extract forbidden list and signature moves from style.json's dna_doc if present."""
    result: dict[str, Any] = {
        "present": False,
        "source": None,
        "forbidden": [],
        "signature_moves": [],
        "excerpt": [],
        "note": None,
    }
    if not style or "dna_doc" not in style or not style["dna_doc"]:
        return result

    dna_doc = style["dna_doc"]
    if isinstance(dna_doc, dict):
        result["present"] = True
        result["source"] = "inline style.json dna_doc"
        for key in ("forbidden", "forbidden_list", "anti_patterns", "dont"):
            val = dna_doc.get(key)
            if isinstance(val, list):
                result["forbidden"].extend(str(item) for item in val if str(item).strip())
        for key in ("signature_moves", "signatures", "signature", "moves"):
            val = dna_doc.get(key)
            if isinstance(val, list):
                result["signature_moves"].extend(
                    str(item) for item in val if str(item).strip()
                )
        return result

    if isinstance(dna_doc, str):
        path = _resolve_dna_doc_path(dna_doc, deck)
        result["source"] = dna_doc
        if path is None:
            result["note"] = f"dna_doc path not found (tolerated): {dna_doc}"
            return result
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            result["note"] = f"cannot read dna_doc {path}: {exc}"
            return result
        result["present"] = True
        result["source"] = str(path)
        result["forbidden"] = _extract_markdown_sections(
            text,
            ("禁止", "forbidden", "anti-pattern", "反模式", "不要", "avoid", "never"),
        )
        result["signature_moves"] = _extract_markdown_sections(
            text,
            ("标志", "招牌", "signature", "核心手法", "设计手法", "特征"),
        )
        if not result["forbidden"] and not result["signature_moves"]:
            non_empty = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
            result["excerpt"] = non_empty[:40]
        return result

    result["note"] = f"unsupported dna_doc type: {type(dna_doc).__name__}"
    return result


def _import_pillow():
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        raise RuntimeError(
            "Pillow (PIL) is required for visual_review.py packet generation "
            "but is not installed in this Python environment."
        ) from exc
    return Image, ImageDraw, ImageFont


def _cjk_font_candidates(fonts_dir: Path | None = None) -> list[Path]:
    """Return candidate font paths ordered CJK-first (local .fonts/ -> system CJK -> Latin)."""
    candidates: list[Path] = []
    local_dir = fonts_dir if fonts_dir is not None else (REPO_ROOT / ".fonts")
    if local_dir.is_dir():
        for preferred in (
            "NotoSansSC-Medium.ttf",
            "NotoSansSC-Regular.ttf",
            "NotoSansSC-Bold.ttf",
        ):
            p = local_dir / preferred
            if p.is_file():
                candidates.append(p)
        for p in sorted(local_dir.glob("NotoSansSC-*.ttf")):
            if p not in candidates and p.is_file():
                candidates.append(p)
    system_paths = (
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Supplemental/Songti.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        *host.windows_fonts("msyh.ttc", "simhei.ttf", "simsun.ttc", "arial.ttf"),
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    )
    for raw in system_paths:
        p = Path(raw)
        if p.is_file() and p not in candidates:
            candidates.append(p)
    return candidates


def _load_font(ImageFont: Any, size: int = 16, *, fonts_dir: Path | None = None) -> Any:
    for candidate in _cjk_font_candidates(fonts_dir=fonts_dir):
        try:
            return ImageFont.truetype(str(candidate), size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _compose_slide_review_image(
    slide_png: Path,
    output_png: Path,
    *,
    slide_id: str,
    archetype: str,
    exemplar_png: Path | None = None,
    exemplar_label: str | None = None,
) -> tuple[int, int]:
    """Create side-by-side (slide | exemplar) or solo labeled PNG for visual review."""
    Image, ImageDraw, ImageFont = _import_pillow()

    header_h = 40
    gap = 24
    header_bg = (24, 24, 27)
    header_fg = (244, 244, 245)
    divider_bg = (228, 228, 231)
    divider_line = (161, 161, 170)

    font = _load_font(ImageFont, size=16)

    with Image.open(slide_png) as raw_slide:
        slide_img = raw_slide.convert("RGB")
        sw, sh = slide_img.size

        if exemplar_png is not None and exemplar_png.is_file():
            with Image.open(exemplar_png) as raw_ex:
                ex_img = raw_ex.convert("RGB")
                ew, eh = ex_img.size
                if eh != sh and eh > 0:
                    target_ew = max(1, int(round(ew * (sh / eh))))
                    ex_img = ex_img.resize((target_ew, sh), Image.Resampling.LANCZOS)
                    ew = target_ew

            canvas_w = sw + gap + ew
            canvas_h = header_h + sh
            canvas = Image.new("RGB", (canvas_w, canvas_h), divider_bg)
            draw = ImageDraw.Draw(canvas)
            draw.rectangle([(0, 0), (canvas_w - 1, header_h - 1)], fill=header_bg)
            draw.text(
                (14, 11),
                f"SLIDE: {slide_id} ({archetype})",
                fill=header_fg,
                font=font,
            )
            draw.text(
                (sw + gap + 14, 11),
                f"EXEMPLAR: {exemplar_label or exemplar_png.stem}",
                fill=(253, 224, 71),
                font=font,
            )
            canvas.paste(slide_img, (0, header_h))
            mid_x = sw + gap // 2
            draw.line([(mid_x, header_h), (mid_x, canvas_h - 1)], fill=divider_line, width=2)
            canvas.paste(ex_img, (sw + gap, header_h))
        else:
            canvas_w = sw
            canvas_h = header_h + sh
            canvas = Image.new("RGB", (canvas_w, canvas_h), divider_bg)
            draw = ImageDraw.Draw(canvas)
            draw.rectangle([(0, 0), (canvas_w - 1, header_h - 1)], fill=header_bg)
            draw.text(
                (14, 11),
                f"SLIDE: {slide_id} ({archetype}) — no matching exemplar",
                fill=header_fg,
                font=font,
            )
            canvas.paste(slide_img, (0, header_h))

    output_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_png, format="PNG")
    return canvas.size


def _compose_thumbnail_strip(
    slide_entries: list[dict[str, Any]],
    output_png: Path,
    *,
    deck_name: str,
    scale: float = 0.25,
    max_cols: int = 4,
) -> tuple[int, int]:
    """Create a 25% downscaled thumbnail strip for distance-legibility review."""
    Image, ImageDraw, ImageFont = _import_pillow()

    thumbs: list[tuple[str, str, Any]] = []
    for entry in slide_entries:
        with Image.open(entry["snapshot_path"]) as raw:
            rgb = raw.convert("RGB")
            tw = max(1, int(round(rgb.width * scale)))
            th = max(1, int(round(rgb.height * scale)))
            resized = rgb.resize((tw, th), Image.Resampling.LANCZOS)
            thumbs.append((entry["id"], entry["archetype"], resized))

    cell_w = max(img.width for _, _, img in thumbs)
    cell_h = max(img.height for _, _, img in thumbs)
    cols = min(len(thumbs), max_cols)
    rows = math.ceil(len(thumbs) / cols)

    title_h = 38
    pad = 16
    caption_h = 24
    canvas_w = pad + cols * (cell_w + pad)
    canvas_h = title_h + pad + rows * (cell_h + caption_h + pad)

    canvas = Image.new("RGB", (canvas_w, canvas_h), (244, 244, 245))
    draw = ImageDraw.Draw(canvas)
    title_font = _load_font(ImageFont, size=15)
    cap_font = _load_font(ImageFont, size=13)

    draw.rectangle([(0, 0), (canvas_w - 1, title_h - 1)], fill=(24, 24, 27))
    draw.text(
        (pad, 10),
        f"25% DISTANCE LEGIBILITY STRIP — {deck_name} ({len(thumbs)} slides)",
        fill=(244, 244, 245),
        font=title_font,
    )

    for idx, (slide_id, archetype, img) in enumerate(thumbs):
        r = idx // cols
        c = idx % cols
        x = pad + c * (cell_w + pad)
        y = title_h + pad + r * (cell_h + caption_h + pad)
        canvas.paste(img, (x, y))
        draw.rectangle(
            [(x, y), (x + img.width - 1, y + img.height - 1)],
            outline=(180, 180, 186),
            width=1,
        )
        draw.text(
            (x, y + img.height + 5),
            f"{slide_id} ({archetype})",
            fill=(39, 39, 42),
            font=cap_font,
        )

    output_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_png, format="PNG")
    return canvas.size


def _build_scores_template(
    slide_ids: list[str],
    intents: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    slides_block: dict[str, Any] = {}
    intents = intents or {}
    for slide_id in slide_ids:
        slides_block[slide_id] = {
            "scores": {
                spec.key: {
                    "score": 3,
                    "observation": f"TODO: 写出在 {slide_id} 画面中真实看到的「{spec.zh_name}」具体事实",
                }
                for spec in DIMENSIONS
            },
            "overall_note": f"TODO: 概括 {slide_id} 整体观感（若均分≥4.5，必须写明能经受专业设计师挑剔评审的具体理由）",
            "rework": [],
        }
        intent = intents.get(slide_id)
        if intent:
            slides_block[slide_id]["intent"] = {
                "met": False,
                "observation": (
                    f"TODO: 这页想让观众感到「{intent.get('feeling', '')}」、焦点是「{intent.get('focal', '')}」；"
                    "写出画面里能证明达成或未达成的具体事实（未达成时 focal_hierarchy ≤ 3）"
                ),
            }
            if intent.get("visual_idea"):
                slides_block[slide_id]["intent"]["idea_conveyed"] = False
    return {
        "reviewer": "agent",
        "notes": "",
        "slides": slides_block,
    }


def _render_packet_markdown(
    *,
    deck: Path,
    deck_name: str,
    style: dict[str, Any] | None,
    dna_summary: dict[str, Any],
    exemplars_dir: Path,
    thumbnail_strip: Path,
    slide_entries: list[dict[str, Any]],
    template_payload: dict[str, Any],
    scope_label: str | None = None,
    merge_hint: bool = False,
) -> str:
    matched_count = sum(1 for item in slide_entries if item["exemplar_path"] is not None)
    lines: list[str] = [
        f"# Visual Review Packet — {deck_name}",
        "",
        f"- Deck: `{deck}`",
        f"- Generated: `{_utc_now_iso()}`",
        f"- Slides: `{len(slide_entries)}`（匹配参考范本 `{matched_count}/{len(slide_entries)}` 页）",
        f"- Exemplars dir: `{exemplars_dir}`",
        f"- Full rubric: `{RUBRIC_DOC_PATH}`",
    ]
    if scope_label:
        lines.append(f"- Scope: **partial** (`{scope_label}`)")
    lines.extend(
        [
            "",
            "## 1. 风格 DNA 摘要（Style DNA）",
            "",
        ]
    )

    if style is None:
        lines.append("- 未找到 `style.json`（已容错跳过；请按通用专业演示标准评审）。")
        lines.append("")
    else:
        palette = style.get("palette") or {}
        type_cfg = style.get("type") or {}
        engine_cfg = style.get("engine") or {}
        lines.extend(
            [
                f"- 名称 / 预设：`{style.get('name', '—')}` / `{style.get('preset', '—')}`",
                f"- 引擎映射：`visual_style={engine_cfg.get('visual_style', '—')}`, `mode={engine_cfg.get('mode', '—')}`, `motion={style.get('motion_language', '—')}`",
                f"- 色板：`bg={palette.get('bg', '—')}`, `text={palette.get('text', '—')}`, `muted={palette.get('muted', '—')}`, `accent={palette.get('accent', '—')}`, `surface={palette.get('surface', '—')}`, `border={palette.get('border', '—')}`",
                f"- 字体：`latin={type_cfg.get('latin', '—')}`, `cjk={type_cfg.get('cjk', '—')}`, `body_px={type_cfg.get('body_px', '—')}`, `scale={type_cfg.get('scale', '—')}`",
                f"- 形状语言：{style.get('shape_language', '—')}",
                f"- 图像方向：{style.get('image_direction', '—')}",
            ]
        )
        if dna_summary["present"]:
            lines.append(f"- DNA 文档：`{dna_summary['source']}`")
            if dna_summary["forbidden"]:
                lines.append("")
                lines.append("### 禁止清单（Forbidden）")
                lines.append("")
                for item in dna_summary["forbidden"]:
                    lines.append(item if item.lstrip().startswith("-") else f"- {item}")
            if dna_summary["signature_moves"]:
                lines.append("")
                lines.append("### 标志性手法（Signature Moves）")
                lines.append("")
                for item in dna_summary["signature_moves"]:
                    lines.append(item if item.lstrip().startswith("-") else f"- {item}")
            if dna_summary["excerpt"]:
                lines.append("")
                lines.append("### DNA 摘录")
                lines.append("")
                lines.extend(dna_summary["excerpt"])
        elif dna_summary["note"]:
            lines.append(f"- DNA 文档说明：{dna_summary['note']}")
        else:
            lines.append("- DNA 文档：未在 `style.json` 中配置 `dna_doc`（按上述 `shape_language` / `image_direction` 评审）。")
        lines.append("")

    lines.extend(
        [
            "## 2. 25% 远看缩略图条（先看整套再看单页）",
            "",
            f"- 25% Thumbnail strip: `{thumbnail_strip}`",
        ]
    )
    contact_sheet = deck / "snapshots" / "contact_sheet.png"
    if contact_sheet.is_file():
        lines.append(f"- Contact sheet: `{contact_sheet}`")
    lines.extend(
        [
            "",
            "> 看图顺序：先看 `thumbnail_strip_25pct.png` 评估每页的 **远看可读性（`distance_legibility`）** 与整套节奏，再逐张查看下方 100% 对比图。",
            "",
            "## 3. 逐页评审清单",
            "",
        ]
    )

    for entry in slide_entries:
        lines.append(f"### `{entry['id']}` — `{entry['archetype']}`（role: `{entry['role']}`, density: `{entry['density']}`）")
        lines.append("")
        lines.append(f"- 评审图（原页 | 范本）：`{entry['review_image_path']}`")
        lines.append(f"- 原始 100% 截图：`{entry['snapshot_path']}`")
        if entry["exemplar_path"]:
            lines.append(
                f"- 匹配参考范本：`{entry['exemplar_path']}`（`{entry['exemplar_label']}`）"
            )
        else:
            lines.append("- 匹配参考范本：无（仅展示原页）")
        if entry["message"]:
            lines.append(f"- 核心观点（message）：{entry['message']}")
        intent = entry.get("design_intent")
        if intent:
            lines.append(
                f"- **设计意图（逐页核对，填 `intent.met` / `intent.observation`）**：想让观众感到"
                f"「{intent.get('feeling', '')}」；焦点 `{intent.get('focal', '')}`；"
                f"阅读路径 `{intent.get('reading_path', '')}`；留白 `{intent.get('whitespace', '')}`"
            )
            idea = intent.get("visual_idea")
            if idea:
                lines.append(
                    "- **画面立意（先遮住文案看图，写下你猜到的意思，再对照；填 `intent.idea_conveyed`）**："
                    f"应当传达「{idea.get('meaning', '')}」；画的是 {idea.get('image', '')}"
                )
        visual = entry.get("visual")
        if visual:
            lines.append(
                f"- 计划画面（`image_integration` 按它是否做到来打分）：`{visual.get('carrier', '')}`，"
                f"要让观众看懂：{visual.get('job', '')}"
            )
        content_obj = entry.get("content") or {}
        if isinstance(content_obj, dict) and content_obj:
            compact_items = [
                f"{k}={str(v)[:80]}"
                for k, v in content_obj.items()
                if v is not None and str(v).strip()
            ]
            if compact_items:
                lines.append(f"- 分镜内容要点：{' | '.join(compact_items[:6])}")
        images_list = entry.get("images") or []
        if images_list:
            img_desc = ", ".join(
                f"{img.get('id', '?')}({img.get('kind', 'photo')}/{img.get('role', '?')})"
                for img in images_list
                if isinstance(img, dict)
            )
            lines.append(f"- 分镜配图槽位：{img_desc}")
        else:
            lines.append("- 分镜配图槽位：无（纯排版页，评 `image_integration` 时评估图标/线条/图表/视觉载体融合度）")
        lines.append("")

    lines.extend(
        [
            "## 4. 八维评分量表与反注水规则",
            "",
            "| 维度键名 | 中文名 | 1 分锚点 | 3 分锚点 | 5 分锚点 | 默认归属层 | 常见失败模式 |",
            "|---|---|---|---|---|---|---|",
        ]
    )
    for spec in DIMENSIONS:
        lines.append(
            f"| `{spec.key}` | {spec.zh_name} | {spec.anchor_1} | {spec.anchor_3} | "
            f"{spec.anchor_5} | `{spec.default_layer}` | {spec.failure_pattern} |"
        )

    lines.extend(
        [
            "",
            "### 反打分膨胀规则（必须遵守）",
            "",
            "1. **逐项引用可见观察**：每个维度必须填写具体、可核验的画面观察（位置、比例、颜色、文字），禁止空泛夸奖或保留 `TODO`。",
            "2. **高分自证（≥ 4.5）**：任何单页综合均分 ≥ 4.5 时，`overall_note` 必须用一句话说明为什么它能经受专业设计师的挑剔评审。",
            "3. **范本上限**：存在匹配参考范本时，不得无理由在某维度打出高于范本的分数；若确有超越，必须在 `observation` 中写明可见超越之处。",
            "4. **模板感硬封顶**：SaaS 仪表盘感（卡片套卡片+药丸标签+进度条）→ `style_consistency ≤ 2`（除非 DNA 明确要求）；Programmer Art 空心占位图 → `focal_hierarchy ≤ 2` 且 `image_integration ≤ 2`。",
            "",
            "### 通过阈值",
            "",
            f"- 单页均分 ≥ **{PAGE_AVG_MIN:.1f}**，且单页任意维度 ≥ **{DIMENSION_MIN}**；",
            f"- 整套均分 ≥ **{DECK_AVG_MIN:.1f}**。",
            "",
            "## 5. 待填写 JSON 模板",
            "",
            "可复制下方 JSON（或直接编辑同目录 `scores_template.json` 另存为 `scores.json`），填完后运行：",
            "",
            "```bash",
            (
                f"python skill/deck-designer/scripts/visual_review.py record {deck} "
                f"--input {deck / DEFAULT_PACKET_DIR / 'scores.json'}"
                + (" --merge-previous" if merge_hint else "")
            ),
            f"python skill/deck-designer/scripts/visual_review.py check {deck} --md {deck / DEFAULT_MD_SECTION}",
            "```",
            "",
            "```json",
            json.dumps(template_payload, ensure_ascii=False, indent=2),
            "```",
            "",
        ]
    )
    return "\n".join(lines)


@dataclass
class PacketResult:
    ok: bool
    packet_dir: Path
    packet_md: Path | None = None
    thumbnail_strip: Path | None = None
    template_json: Path | None = None
    slide_images: list[Path] = field(default_factory=list)
    exemplars_matched: int = 0
    errors: list[str] = field(default_factory=list)
    rebuilt_slides: list[str] = field(default_factory=list)
    reused_slides: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "packet_dir": str(self.packet_dir),
            "packet_md": str(self.packet_md) if self.packet_md else None,
            "thumbnail_strip": str(self.thumbnail_strip) if self.thumbnail_strip else None,
            "template_json": str(self.template_json) if self.template_json else None,
            "slide_images": [str(p) for p in self.slide_images],
            "exemplars_matched": self.exemplars_matched,
            "errors": list(self.errors),
            "rebuilt_slides": list(self.rebuilt_slides),
            "reused_slides": list(self.reused_slides),
        }


def build_review_packet(
    deck_dir: Path | str,
    *,
    exemplars_dir: Path | str | None = None,
    slides: str | Sequence[str] | None = None,
) -> PacketResult:
    """Build validation/review_packet/ from snapshots/*.png, storyboard, style, and exemplars."""
    deck = Path(deck_dir).expanduser().resolve()
    packet_dir = deck / DEFAULT_PACKET_DIR
    errors: list[str] = []

    if not deck.is_dir():
        return PacketResult(
            ok=False,
            packet_dir=packet_dir,
            errors=[f"deck directory does not exist: {deck}"],
        )

    snapshots_dir = deck / "snapshots"
    if not snapshots_dir.is_dir():
        return PacketResult(
            ok=False,
            packet_dir=packet_dir,
            errors=[
                f"missing snapshots directory: {snapshots_dir}. "
                f"Run `python skill/deck-designer/scripts/snapshot.py {deck} --contact-sheet` first."
            ],
        )

    all_slides, storyboard = _discover_slides(deck)
    if not all_slides:
        return PacketResult(
            ok=False,
            packet_dir=packet_dir,
            errors=[
                f"no slide snapshots found in {snapshots_dir}. "
                f"Run `python skill/deck-designer/scripts/snapshot.py {deck} --contact-sheet` first."
            ],
        )

    selected_ids: list[str] | None = None
    selected_set: set[str] | None = None
    if slides is not None:
        try:
            selected_ids = resolve_slide_ids(
                [str(s["id"]) for s in all_slides], slides
            )
            selected_set = set(selected_ids)
        except ValueError as exc:
            return PacketResult(
                ok=False,
                packet_dir=packet_dir,
                errors=[str(exc)],
            )

    missing_snapshots: list[str] = []
    for slide in all_slides:
        snap = snapshots_dir / f"{slide['id']}.png"
        if not snap.is_file():
            missing_snapshots.append(str(snap))
    if missing_snapshots:
        return PacketResult(
            ok=False,
            packet_dir=packet_dir,
            errors=[
                "missing slide snapshot PNG(s): "
                + ", ".join(missing_snapshots)
                + f". Run `python skill/deck-designer/scripts/snapshot.py {deck} --contact-sheet` first."
            ],
        )

    try:
        _import_pillow()
    except RuntimeError as exc:
        return PacketResult(ok=False, packet_dir=packet_dir, errors=[str(exc)])

    style = _load_style(deck)
    style_ids = _style_id_candidates(style)
    dna_summary = _summarize_dna_doc(style, deck)

    resolved_exemplars_dir = (
        Path(exemplars_dir).expanduser().resolve()
        if exemplars_dir is not None
        else DEFAULT_EXEMPLARS_DIR.resolve()
    )

    packet_dir.mkdir(parents=True, exist_ok=True)
    deck_name = (
        str(storyboard.get("deck"))
        if isinstance(storyboard, dict) and storyboard.get("deck")
        else deck.name
    )

    slide_entries: list[dict[str, Any]] = []
    slide_images: list[Path] = []
    rebuilt_slides: list[str] = []
    reused_slides: list[str] = []
    exemplars_matched = 0

    for slide in all_slides:
        slide_id = str(slide["id"])
        archetype = str(slide.get("archetype") or "unknown")
        snap_path = snapshots_dir / f"{slide_id}.png"
        exemplar_path, exemplar_label = _find_exemplar(
            resolved_exemplars_dir, style_ids, archetype, slide.get("composition")
        )
        if exemplar_path is not None:
            exemplars_matched += 1

        review_png = packet_dir / f"{slide_id}.png"
        if selected_set is None or slide_id in selected_set or not review_png.is_file():
            _compose_slide_review_image(
                snap_path,
                review_png,
                slide_id=slide_id,
                archetype=archetype,
                exemplar_png=exemplar_path,
                exemplar_label=exemplar_label,
            )
            rebuilt_slides.append(slide_id)
        else:
            reused_slides.append(slide_id)

        slide_images.append(review_png)
        slide_entries.append(
            {
                "id": slide_id,
                "role": str(slide.get("role") or "content"),
                "archetype": archetype,
                "density": str(slide.get("density") or "unknown"),
                "message": str(slide.get("message") or ""),
                "content": slide.get("content") if isinstance(slide.get("content"), dict) else {},
                "images": slide.get("images") if isinstance(slide.get("images"), list) else [],
                "snapshot_path": str(snap_path),
                "review_image_path": str(review_png),
                "exemplar_path": str(exemplar_path) if exemplar_path else None,
                "exemplar_label": exemplar_label,
                "design_intent": slide.get("design_intent") if isinstance(slide.get("design_intent"), dict) else None,
                "visual": slide.get("visual") if isinstance(slide.get("visual"), dict) else None,
            }
        )

    thumbnail_strip = packet_dir / "thumbnail_strip_25pct.png"
    _compose_thumbnail_strip(slide_entries, thumbnail_strip, deck_name=deck_name)

    template_ids = (
        selected_ids
        if selected_ids is not None
        else [entry["id"] for entry in slide_entries]
    )
    template_payload = _build_scores_template(
        template_ids,
        {entry["id"]: entry["design_intent"] for entry in slide_entries if entry.get("design_intent")},
    )
    template_json = packet_dir / "scores_template.json"
    template_json.write_text(
        json.dumps(template_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    scope_label = (
        format_slide_scope(selected_ids, len(slide_entries))
        if selected_ids is not None
        else None
    )

    manifest_path = packet_dir / "manifest.json"
    manifest_payload: dict[str, Any] = {
        "generated_at": _utc_now_iso(),
        "deck": deck_name,
        "deck_dir": str(deck),
        "scope": "partial" if selected_ids is not None else "full",
        "style_ids": style_ids,
        "exemplars_dir": str(resolved_exemplars_dir),
        "thumbnail_strip": str(thumbnail_strip),
        "slides": [
            {
                "id": item["id"],
                "archetype": item["archetype"],
                "snapshot_path": item["snapshot_path"],
                "review_image_path": item["review_image_path"],
                "exemplar_path": item["exemplar_path"],
                "exemplar_label": item["exemplar_label"],
            }
            for item in slide_entries
        ],
    }
    if selected_ids is not None:
        manifest_payload["selected_slides"] = list(selected_ids)
    manifest_path.write_text(
        json.dumps(manifest_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    packet_md = packet_dir / "review_packet.md"
    packet_md.write_text(
        _render_packet_markdown(
            deck=deck,
            deck_name=deck_name,
            style=style,
            dna_summary=dna_summary,
            exemplars_dir=resolved_exemplars_dir,
            thumbnail_strip=thumbnail_strip,
            slide_entries=slide_entries,
            template_payload=template_payload,
            scope_label=scope_label,
            merge_hint=selected_ids is not None,
        ),
        encoding="utf-8",
    )

    return PacketResult(
        ok=True,
        packet_dir=packet_dir,
        packet_md=packet_md,
        thumbnail_strip=thumbnail_strip,
        template_json=template_json,
        slide_images=slide_images,
        exemplars_matched=exemplars_matched,
        errors=errors,
        rebuilt_slides=rebuilt_slides,
        reused_slides=reused_slides,
    )


def _load_schema_validator() -> Draft202012Validator:
    schema = _load_json(SCHEMA_PATH)
    return Draft202012Validator(schema)


# Lint findings that put a hard ceiling on a review dimension. A model reviewer
# tends to grade its own pages generously; when the geometry check has already
# measured a hole or a crowded page, the matching score may not exceed the cap
# until the SVG is fixed (M9 cold start: two pages with 30% empty bottoms were
# self-scored 4+/5 on whitespace).
LINT_SCORE_CAPS: dict[str, tuple[str, int]] = {
    "CONTENT_VERTICAL_BALANCE": ("whitespace_breathing", 3),
    "WHITESPACE_RATIO": ("whitespace_breathing", 3),
    "HERO_NOT_DOMINANT": ("focal_hierarchy", 3),
    "HERO_MISSING": ("focal_hierarchy", 3),
    "EMPHASIS_OVERUSE": ("color_restraint", 3),
    # M13: what the page shows besides words
    "VISUAL_CARRIER_MISSING": ("image_integration", 3),
    "TYPE_ONLY_RUN": ("image_integration", 3),
    "LAYOUT_REPEAT": ("style_consistency", 3),
    "CHART_FORM_REPEAT": ("style_consistency", 3),
    # M14: how the page divides its width, and how often a deck changes its page colour
    "COLUMN_CROWDING": ("whitespace_breathing", 3),
    "BLEED_PAGE_BUDGET": ("style_consistency", 3),
}
# Findings that must be fixed before any score is recorded: a wrong fact is never
# compensated by a good-looking page.
LINT_RECORD_BLOCKERS = frozenset({"FACT_TRACE"})
# M12.4: a slide whose declared design intent is not achieved cannot score above 3
# on focal hierarchy (no 9th dimension, thresholds unchanged).
INTENT_UNMET_FOCAL_CAP = 3
IDEA_UNMET_IMAGE_CAP = 3  # a picture that does not say its visual_idea without the copy


def _lint_score_caps(deck: Path) -> tuple[dict[str, list[tuple[str, int, str]]], str | None]:
    """Return {slide_id: [(dimension, cap, lint_code)]} from a fresh deck_lint pass."""
    try:
        import deck_lint  # noqa: PLC0415 - optional, sibling script

        report = deck_lint.lint_deck(deck, include_deck_rules=False)
    except Exception as exc:  # pragma: no cover - defensive: never block on lint crash
        return {}, f"deck_lint unavailable, lint-based score caps skipped: {exc}"
    caps: dict[str, list[tuple[str, int, str]]] = {}
    for finding in report.findings:
        if finding.code in LINT_RECORD_BLOCKERS and finding.slide_id:
            bucket = caps.setdefault(str(finding.slide_id), [])
            entry = ("", 0, finding.code)
            if entry not in bucket:
                bucket.append(entry)
            continue
        rule = LINT_SCORE_CAPS.get(finding.code)
        if rule is None or not finding.slide_id:
            continue
        entry = (rule[0], rule[1], finding.code)
        slide_ids = (
            finding.details["slides"]
            if finding.code in deck_lint.MULTI_SLIDE_CODES
            else [finding.slide_id]
        )
        for slide_id in slide_ids:
            bucket = caps.setdefault(str(slide_id), [])
            if entry not in bucket:
                bucket.append(entry)
    return caps, None


def validate_scores_payload(
    deck: Path,
    payload: Any,
) -> tuple[list[str], list[str]]:
    """Validate filled scores JSON against schema and deck-level semantic rules."""
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(payload, dict):
        return ["scores JSON root must be an object"], warnings

    validator = _load_schema_validator()
    for err in sorted(validator.iter_errors(payload), key=lambda e: list(e.absolute_path)):
        path_str = ".".join(str(p) for p in err.absolute_path) or "<root>"
        errors.append(f"schema error at {path_str}: {err.message}")

    slides_obj = payload.get("slides")
    if not isinstance(slides_obj, dict) or not slides_obj:
        if not errors:
            errors.append("slides must be a non-empty object keyed by slide id")
        return errors, warnings

    expected_slides, _ = _discover_slides(deck)
    expected_ids = [str(s["id"]) for s in expected_slides]
    expected_set = set(expected_ids)

    if expected_set:
        for slide_id in sorted(slides_obj.keys()):
            if slide_id not in expected_set:
                errors.append(
                    f"unknown slide id '{slide_id}' (expected one of: {', '.join(expected_ids)})"
                )
        for slide_id in expected_ids:
            if slide_id not in slides_obj:
                errors.append(f"missing review entry for slide '{slide_id}'")

    intents_by_slide = {
        str(s["id"]): s["design_intent"]
        for s in expected_slides
        if isinstance(s.get("design_intent"), dict)
    }
    lint_caps, lint_warning = _lint_score_caps(deck)
    if lint_warning:
        warnings.append(lint_warning)

    for slide_id, entry in slides_obj.items():
        if not isinstance(entry, dict):
            continue
        entry_scores = entry.get("scores")
        for dim_key, cap, code in lint_caps.get(str(slide_id), []):
            if code in LINT_RECORD_BLOCKERS:
                errors.append(
                    f"slide '{slide_id}': deck_lint reports {code} (a number not found in the source "
                    "material); fix the SVG or register it in storyboard `derived` before recording scores"
                )
                continue
            dim_val = entry_scores.get(dim_key) if isinstance(entry_scores, dict) else None
            raw = dim_val.get("score") if isinstance(dim_val, dict) else None
            if isinstance(raw, int) and not isinstance(raw, bool) and raw > cap:
                errors.append(
                    f"slide '{slide_id}'.{dim_key}.score = {raw} but deck_lint reports {code} on this "
                    f"slide; score it <= {cap} (or fix the SVG and re-run deck_lint) before recording"
                )
        declared_intent = intents_by_slide.get(str(slide_id))
        intent_entry = entry.get("intent")
        if declared_intent and not isinstance(intent_entry, dict):
            errors.append(
                f"slide '{slide_id}': storyboard declares design_intent "
                f"(feeling {declared_intent.get('feeling', '')!r}); add intent.met / intent.observation"
            )
        if isinstance(intent_entry, dict):
            observation = intent_entry.get("observation")
            if not isinstance(observation, str) or _is_placeholder(observation):
                errors.append(f"slide '{slide_id}': intent.observation must be a concrete fact (not TODO/blank)")
            focal = (entry_scores or {}).get("focal_hierarchy") if isinstance(entry_scores, dict) else None
            focal_score = focal.get("score") if isinstance(focal, dict) else None
            if (
                intent_entry.get("met") is False
                and isinstance(focal_score, int)
                and not isinstance(focal_score, bool)
                and focal_score > INTENT_UNMET_FOCAL_CAP
            ):
                errors.append(
                    f"slide '{slide_id}'.focal_hierarchy.score = {focal_score} but intent.met is false; "
                    f"score it <= {INTENT_UNMET_FOCAL_CAP} (or fix the page so the design intent is met)"
                )
            if (declared_intent or {}).get("visual_idea"):
                conveyed = intent_entry.get("idea_conveyed")
                image = (entry_scores or {}).get("image_integration") if isinstance(entry_scores, dict) else None
                image_score = image.get("score") if isinstance(image, dict) else None
                if not isinstance(conveyed, bool):
                    errors.append(f"slide '{slide_id}': storyboard declares a visual_idea; add intent.idea_conveyed (true/false)")
                elif (
                    not conveyed
                    and isinstance(image_score, int)
                    and not isinstance(image_score, bool)
                    and image_score > IDEA_UNMET_IMAGE_CAP
                ):
                    errors.append(
                        f"slide '{slide_id}'.image_integration.score = {image_score} but intent.idea_conveyed is false; "
                        f"score it <= {IDEA_UNMET_IMAGE_CAP} (or redraw the picture so it says the idea)"
                    )
        overall_note = entry.get("overall_note")
        if not isinstance(overall_note, str) or _is_placeholder(overall_note):
            errors.append(
                f"slide '{slide_id}': overall_note must be a non-empty concrete summary (not TODO/blank)"
            )

        scores = entry.get("scores")
        numeric_scores: list[int] = []
        if isinstance(scores, dict):
            for dim_key in DIMENSION_KEYS:
                dim_val = scores.get(dim_key)
                if not isinstance(dim_val, dict):
                    continue
                raw_score = dim_val.get("score")
                if isinstance(raw_score, bool) or not isinstance(raw_score, int):
                    errors.append(
                        f"slide '{slide_id}'.{dim_key}.score must be an integer 1..5, got {raw_score!r}"
                    )
                elif not (1 <= raw_score <= 5):
                    errors.append(
                        f"slide '{slide_id}'.{dim_key}.score must be between 1 and 5, got {raw_score}"
                    )
                else:
                    numeric_scores.append(raw_score)

                obs = dim_val.get("observation")
                if not isinstance(obs, str) or _is_placeholder(obs):
                    errors.append(
                        f"slide '{slide_id}'.{dim_key}.observation must cite a concrete visual observation (not blank/TODO)"
                    )

        rework = entry.get("rework")
        if isinstance(rework, list):
            for idx, item in enumerate(rework):
                if not isinstance(item, dict):
                    continue
                layer = item.get("owning_layer")
                if layer not in OWNING_LAYER_SET:
                    errors.append(
                        f"slide '{slide_id}'.rework[{idx}].owning_layer must be one of {list(OWNING_LAYERS)}, got {layer!r}"
                    )
                action = item.get("action")
                if not isinstance(action, str) or _is_placeholder(action):
                    errors.append(
                        f"slide '{slide_id}'.rework[{idx}].action must be a concrete non-empty action"
                    )

        if len(numeric_scores) == len(DIMENSION_KEYS):
            avg = sum(numeric_scores) / len(numeric_scores)
            min_s = min(numeric_scores)
            if (
                avg + _EPSILON >= HIGH_SCORE_JUSTIFICATION_MIN
                and isinstance(overall_note, str)
                and len(overall_note.strip()) < 10
            ):
                warnings.append(
                    f"slide '{slide_id}' scored {avg:.2f} (>= {HIGH_SCORE_JUSTIFICATION_MIN:.1f}) "
                    "with a very short overall_note; include a concrete designer-critique justification."
                )
            if (avg + _EPSILON < PAGE_AVG_MIN or min_s < DIMENSION_MIN) and not rework:
                warnings.append(
                    f"slide '{slide_id}' is below threshold (avg={avg:.2f}, min={min_s}) "
                    "with empty rework[]; check will infer owning_layer from lowest dimensions."
                )

    # Deduplicate errors while preserving order
    deduped_errors = list(dict.fromkeys(errors))
    return deduped_errors, warnings


def evaluate_round(round_data: dict[str, Any]) -> dict[str, Any]:
    """Evaluate a recorded round against pass thresholds and group failures by owning_layer."""
    slides_map: dict[str, Any] = round_data.get("slides") or {}
    slide_results: dict[str, dict[str, Any]] = {}
    failing_by_layer: dict[str, list[dict[str, Any]]] = {layer: [] for layer in OWNING_LAYERS}

    page_avgs: list[float] = []
    min_dim_overall: int | None = None
    failing_slide_ids: list[str] = []

    for slide_id, entry in slides_map.items():
        scores = entry.get("scores") or {}
        score_values = {
            key: int(scores[key]["score"])
            for key in DIMENSION_KEYS
            if key in scores and isinstance(scores[key], dict)
        }
        vals = list(score_values.values())
        page_avg = sum(vals) / len(vals) if vals else 0.0
        min_score = min(vals) if vals else 0
        page_avgs.append(page_avg)
        min_dim_overall = min_score if min_dim_overall is None else min(min_dim_overall, min_score)

        fail_reasons: list[str] = []
        if page_avg + _EPSILON < PAGE_AVG_MIN:
            fail_reasons.append(f"page_avg {page_avg:.2f} < {PAGE_AVG_MIN:.1f}")
        low_dims = [k for k, v in score_values.items() if v < DIMENSION_MIN]
        for dim_key in low_dims:
            fail_reasons.append(
                f"{dim_key} ({DIMENSION_BY_KEY[dim_key].zh_name}) = {score_values[dim_key]} < {DIMENSION_MIN}"
            )

        slide_passed = len(fail_reasons) == 0
        if not slide_passed:
            failing_slide_ids.append(slide_id)

        slide_results[slide_id] = {
            "archetype": entry.get("archetype", "unknown"),
            "page_avg": round(page_avg, 2),
            "min_score": min_score,
            "low_dimensions": low_dims,
            "passed": slide_passed,
            "fail_reasons": fail_reasons,
            "overall_note": entry.get("overall_note", ""),
            "rework": entry.get("rework") or [],
            "scores": scores,
        }
        if isinstance(entry.get("intent"), dict):
            slide_results[slide_id]["intent_met"] = bool(entry["intent"].get("met"))

    deck_avg = sum(page_avgs) / len(page_avgs) if page_avgs else 0.0
    reasons: list[str] = []
    if failing_slide_ids:
        reasons.append(
            f"{len(failing_slide_ids)}/{len(slides_map)} slide(s) failed per-slide thresholds "
            f"(page_avg >= {PAGE_AVG_MIN:.1f}, min_dim >= {DIMENSION_MIN}): "
            + ", ".join(failing_slide_ids)
        )
    if deck_avg + _EPSILON < DECK_AVG_MIN:
        reasons.append(f"deck_avg {deck_avg:.2f} < {DECK_AVG_MIN:.1f}")

    passed = len(reasons) == 0

    # Determine which slides to include in failing_by_layer:
    # - Always include slides that failed per-slide thresholds.
    # - If all slides individually passed but deck_avg < 4.2, include slides with page_avg < 4.2
    #   so the agent has actionable targets to lift the deck average.
    target_slide_ids = list(failing_slide_ids)
    if not target_slide_ids and not passed:
        target_slide_ids = [
            sid
            for sid, res in slide_results.items()
            if res["page_avg"] + _EPSILON < DECK_AVG_MIN
        ]

    for slide_id in target_slide_ids:
        res = slide_results[slide_id]
        rework_items = res["rework"]
        if rework_items:
            for item in rework_items:
                layer = item.get("owning_layer", "authoring")
                if layer not in failing_by_layer:
                    failing_by_layer[layer] = []
                failing_by_layer[layer].append(
                    {
                        "slide_id": slide_id,
                        "page_avg": res["page_avg"],
                        "min_score": res["min_score"],
                        "dimension": item.get("dimension"),
                        "action": item.get("action", ""),
                        "fail_reasons": res["fail_reasons"]
                        or [f"page_avg {res['page_avg']:.2f} < deck target {DECK_AVG_MIN:.1f}"],
                    }
                )
        else:
            # Infer owning_layer from failing dimensions or lowest-scoring dimensions
            scores = res["scores"]
            low_dims = res["low_dimensions"]
            if not low_dims and scores:
                min_val = min(int(scores[k]["score"]) for k in DIMENSION_KEYS if k in scores)
                low_dims = [
                    k for k in DIMENSION_KEYS if k in scores and int(scores[k]["score"]) == min_val
                ]
            inferred_layers = list(
                dict.fromkeys(DIMENSION_BY_KEY[d].default_layer for d in low_dims)
            ) or ["authoring"]
            dim_labels = ", ".join(
                f"{d}={scores[d]['score']}" for d in low_dims if d in scores
            )
            for layer in inferred_layers:
                failing_by_layer[layer].append(
                    {
                        "slide_id": slide_id,
                        "page_avg": res["page_avg"],
                        "min_score": res["min_score"],
                        "dimension": low_dims[0] if len(low_dims) == 1 else None,
                        "action": f"提升低分维度（{dim_labels}）— {LAYER_REPAIR_GUIDANCE[layer]}",
                        "fail_reasons": res["fail_reasons"]
                        or [f"page_avg {res['page_avg']:.2f} < deck target {DECK_AVG_MIN:.1f}"],
                    }
                )

    non_empty_by_layer = {k: v for k, v in failing_by_layer.items() if v}

    return {
        "round": round_data.get("round"),
        "timestamp": round_data.get("timestamp"),
        "reviewer": round_data.get("reviewer", "agent"),
        "status": "PASS" if passed else "FAIL",
        "passed": passed,
        "thresholds": {
            "page_avg_min": PAGE_AVG_MIN,
            "dimension_min": DIMENSION_MIN,
            "deck_avg_min": DECK_AVG_MIN,
        },
        "slide_count": len(slide_results),
        "passing_slides": len(slide_results) - len(failing_slide_ids),
        "failing_slides": len(failing_slide_ids),
        "deck_avg": round(deck_avg, 2),
        "min_dimension_score": min_dim_overall if min_dim_overall is not None else 0,
        "reasons": reasons,
        "slides": slide_results,
        "failing_by_layer": non_empty_by_layer,
    }


@dataclass
class RecordResult:
    ok: bool
    review_path: Path
    round_number: int | None = None
    evaluation: dict[str, Any] | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "review_path": str(self.review_path),
            "round": self.round_number,
            "evaluation": self.evaluation,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
        }


def _merge_previous_round_scores(
    deck: Path,
    payload: Any,
    review_path: Path,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Merge partial-rework slide scores onto the latest recorded round."""
    if not isinstance(payload, dict):
        return None, ["scores JSON root must be an object"]
    partial_slides = payload.get("slides")
    if not isinstance(partial_slides, dict) or not partial_slides:
        return None, ["slides must be a non-empty object keyed by slide id"]

    if not review_path.is_file():
        return None, [
            f"cannot merge previous round: no existing visual review recorded at {review_path}"
        ]
    try:
        history = _load_json(review_path)
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"cannot parse existing visual review {review_path}: {exc}"]

    rounds = history.get("rounds") if isinstance(history, dict) else None
    if not isinstance(rounds, list) or not rounds:
        return None, [
            f"cannot merge previous round: no recorded rounds found in {review_path}"
        ]
    prev_round = rounds[-1]
    prev_slides = prev_round.get("slides") if isinstance(prev_round, dict) else None
    if not isinstance(prev_slides, dict) or not prev_slides:
        return None, ["cannot merge previous round: latest round has no slides"]

    expected_slides, _ = _discover_slides(deck)
    expected_ids = [str(s["id"]) for s in expected_slides] or list(prev_slides.keys())
    expected_set = set(expected_ids)

    unknown = sorted(sid for sid in partial_slides if sid not in expected_set)
    if unknown:
        return None, [
            f"unknown slide id(s) {', '.join(unknown)} "
            f"(expected one of: {', '.join(expected_ids)})"
        ]

    merged_slides: dict[str, Any] = {}
    for sid in expected_ids:
        if sid in partial_slides:
            merged_slides[sid] = copy.deepcopy(partial_slides[sid])
        elif sid in prev_slides and isinstance(prev_slides[sid], dict):
            prev_entry = prev_slides[sid]
            merged_slides[sid] = {
                "scores": copy.deepcopy(prev_entry.get("scores", {})),
                "overall_note": str(prev_entry.get("overall_note", "")),
                "rework": [
                    {
                        "owning_layer": item["owning_layer"],
                        **({"dimension": item["dimension"]} if item.get("dimension") else {}),
                        "action": item["action"],
                    }
                    for item in (prev_entry.get("rework") or [])
                    if isinstance(item, dict)
                ],
            }
            if isinstance(prev_entry.get("intent"), dict):
                merged_slides[sid]["intent"] = copy.deepcopy(prev_entry["intent"])
        else:
            return None, [
                f"cannot merge previous round: slide '{sid}' missing from both "
                "input and previous round"
            ]

    merged: dict[str, Any] = {"slides": merged_slides}
    reviewer = payload.get("reviewer") or prev_round.get("reviewer")
    if isinstance(reviewer, str) and reviewer.strip():
        merged["reviewer"] = reviewer.strip()
    if isinstance(payload.get("notes"), str):
        merged["notes"] = payload["notes"]
    return merged, []


def record_review(
    deck_dir: Path | str,
    scores_path: Path | str,
    *,
    merge_previous: bool = False,
) -> RecordResult:
    """Validate scores JSON and append a new round to validation/visual_review.json."""
    deck = Path(deck_dir).expanduser().resolve()
    review_path = deck / DEFAULT_REVIEW_JSON

    if not deck.is_dir():
        return RecordResult(
            ok=False,
            review_path=review_path,
            errors=[f"deck directory does not exist: {deck}"],
        )

    input_path = Path(scores_path).expanduser()
    if not input_path.is_absolute():
        if not input_path.is_file() and (deck / input_path).is_file():
            input_path = deck / input_path
        input_path = input_path.resolve()
    if not input_path.is_file():
        return RecordResult(
            ok=False,
            review_path=review_path,
            errors=[f"scores input file does not exist: {input_path}"],
        )

    try:
        payload = _load_json(input_path)
    except (OSError, json.JSONDecodeError) as exc:
        return RecordResult(
            ok=False,
            review_path=review_path,
            errors=[f"cannot parse scores JSON {input_path}: {exc}"],
        )

    if merge_previous:
        merged_payload, merge_errors = _merge_previous_round_scores(
            deck, payload, review_path
        )
        if merge_errors or merged_payload is None:
            return RecordResult(
                ok=False,
                review_path=review_path,
                errors=merge_errors,
            )
        payload = merged_payload

    errors, warnings = validate_scores_payload(deck, payload)
    if errors:
        return RecordResult(
            ok=False,
            review_path=review_path,
            errors=errors,
            warnings=warnings,
        )

    slides_meta, storyboard = _discover_slides(deck)
    archetype_by_id = {str(s["id"]): str(s.get("archetype") or "unknown") for s in slides_meta}
    deck_name = (
        str(storyboard.get("deck"))
        if isinstance(storyboard, dict) and storyboard.get("deck")
        else deck.name
    )

    # Read packet manifest if present to log exemplar usage
    exemplars_used: dict[str, str | None] = {}
    manifest_path = deck / DEFAULT_PACKET_DIR / "manifest.json"
    if manifest_path.is_file():
        try:
            manifest = _load_json(manifest_path)
            for item in manifest.get("slides", []):
                if isinstance(item, dict) and item.get("id"):
                    exemplars_used[str(item["id"])] = item.get("exemplar_label")
        except (OSError, json.JSONDecodeError):
            pass

    existing_history: dict[str, Any] = {
        "schema_version": 1,
        "deck": deck_name,
        "thresholds": {
            "page_avg_min": PAGE_AVG_MIN,
            "dimension_min": DIMENSION_MIN,
            "deck_avg_min": DECK_AVG_MIN,
        },
        "rounds": [],
    }
    if review_path.is_file():
        try:
            loaded = _load_json(review_path)
            if isinstance(loaded, dict) and isinstance(loaded.get("rounds"), list):
                existing_history = loaded
        except (OSError, json.JSONDecodeError):
            pass

    round_number = len(existing_history["rounds"]) + 1

    # Preserve storyboard slide order when writing the round
    ordered_ids = [str(s["id"]) for s in slides_meta if str(s["id"]) in payload["slides"]]
    for sid in payload["slides"]:
        if sid not in ordered_ids:
            ordered_ids.append(sid)

    round_slides: dict[str, Any] = {}
    for sid in ordered_ids:
        entry = payload["slides"][sid]
        round_slides[sid] = {
            "archetype": archetype_by_id.get(sid, "unknown"),
            "scores": {
                dim_key: {
                    "score": int(entry["scores"][dim_key]["score"]),
                    "observation": entry["scores"][dim_key]["observation"].strip(),
                }
                for dim_key in DIMENSION_KEYS
            },
            "overall_note": entry["overall_note"].strip(),
            "rework": [
                {
                    "owning_layer": item["owning_layer"],
                    **(
                        {"dimension": item["dimension"]}
                        if item.get("dimension")
                        else {}
                    ),
                    "action": item["action"].strip(),
                }
                for item in entry["rework"]
            ],
        }
        if isinstance(entry.get("intent"), dict):
            round_slides[sid]["intent"] = {
                "met": bool(entry["intent"]["met"]),
                "observation": str(entry["intent"]["observation"]).strip(),
            }
            if "idea_conveyed" in entry["intent"]:
                round_slides[sid]["intent"]["idea_conveyed"] = entry["intent"]["idea_conveyed"]

    round_record: dict[str, Any] = {
        "round": round_number,
        "timestamp": _utc_now_iso(),
        "reviewer": str(payload.get("reviewer") or "agent").strip(),
        "notes": str(payload.get("notes") or "").strip(),
        "input_file": str(input_path),
        "exemplars_used": exemplars_used,
        "warnings": warnings,
        "slides": round_slides,
    }
    evaluation = evaluate_round(round_record)
    round_record["summary"] = {
        "status": evaluation["status"],
        "passed": evaluation["passed"],
        "slide_count": evaluation["slide_count"],
        "passing_slides": evaluation["passing_slides"],
        "failing_slides": evaluation["failing_slides"],
        "deck_avg": evaluation["deck_avg"],
        "min_dimension_score": evaluation["min_dimension_score"],
        "reasons": evaluation["reasons"],
        "failing_by_layer": evaluation["failing_by_layer"],
    }
    for sid, slide_eval in evaluation["slides"].items():
        round_record["slides"][sid]["page_avg"] = slide_eval["page_avg"]
        round_record["slides"][sid]["min_score"] = slide_eval["min_score"]
        round_record["slides"][sid]["passed"] = slide_eval["passed"]
        round_record["slides"][sid]["fail_reasons"] = slide_eval["fail_reasons"]

    existing_history["deck"] = deck_name
    existing_history["thresholds"] = evaluation["thresholds"]
    existing_history["rounds"].append(round_record)

    review_path.parent.mkdir(parents=True, exist_ok=True)
    review_path.write_text(
        json.dumps(existing_history, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    return RecordResult(
        ok=True,
        review_path=review_path,
        round_number=round_number,
        evaluation=evaluation,
        warnings=warnings,
    )


def check_review(
    deck_dir: Path | str,
    *,
    round_number: int | None = None,
) -> tuple[bool, dict[str, Any], list[dict[str, Any]]]:
    """Load validation/visual_review.json, evaluate latest (or chosen) round, return (passed, eval, rounds)."""
    deck = Path(deck_dir).expanduser().resolve()
    review_path = deck / DEFAULT_REVIEW_JSON
    if not review_path.is_file():
        return (
            False,
            {
                "status": "FAIL",
                "passed": False,
                "error": (
                    f"no visual review recorded at {review_path}. "
                    "Run `visual_review.py packet` and `visual_review.py record` first."
                ),
                "reasons": ["missing validation/visual_review.json"],
                "failing_by_layer": {},
                "slides": {},
            },
            [],
        )

    try:
        data = _load_json(review_path)
    except (OSError, json.JSONDecodeError) as exc:
        return (
            False,
            {
                "status": "FAIL",
                "passed": False,
                "error": f"cannot parse {review_path}: {exc}",
                "reasons": [f"invalid JSON in {review_path}"],
                "failing_by_layer": {},
                "slides": {},
            },
            [],
        )

    rounds = data.get("rounds") if isinstance(data, dict) else None
    if not isinstance(rounds, list) or not rounds:
        return (
            False,
            {
                "status": "FAIL",
                "passed": False,
                "error": f"no review rounds recorded in {review_path}",
                "reasons": ["empty rounds history"],
                "failing_by_layer": {},
                "slides": {},
            },
            [],
        )

    selected: dict[str, Any] | None = None
    if round_number is None:
        selected = rounds[-1]
    else:
        for item in rounds:
            if isinstance(item, dict) and item.get("round") == round_number:
                selected = item
                break
        if selected is None:
            return (
                False,
                {
                    "status": "FAIL",
                    "passed": False,
                    "error": f"round {round_number} not found in {review_path} (have {len(rounds)} round(s))",
                    "reasons": [f"round {round_number} not found"],
                    "failing_by_layer": {},
                    "slides": {},
                },
                rounds,
            )

    evaluation = evaluate_round(selected)
    return bool(evaluation["passed"]), evaluation, rounds


def render_markdown_section(
    evaluation: dict[str, Any],
    rounds: list[dict[str, Any]],
    deck_dir: Path | str | None = None,
) -> str:
    """Render a qa-report.md-compatible Markdown section for Gate G4."""
    status = evaluation.get("status", "FAIL")
    round_no = evaluation.get("round", "—")
    lines: list[str] = [
        f"## Visual Review (Gate G4 — Round {round_no})",
        "",
    ]
    if deck_dir is not None:
        lines.append(f"- Deck: `{Path(deck_dir).expanduser().resolve()}`")
    if evaluation.get("error"):
        lines.extend(
            [
                f"- Visual review: **FAIL**",
                f"- Error: {evaluation['error']}",
                "",
            ]
        )
        return "\n".join(lines)

    lines.extend(
        [
            f"- Visual review: **{status}** (Round {round_no}, `{evaluation.get('timestamp', '—')}`)",
            f"- Deck avg: **{evaluation['deck_avg']:.2f}** (threshold ≥ {DECK_AVG_MIN:.1f})",
            f"- Slides passing: **{evaluation['passing_slides']}/{evaluation['slide_count']}** (page avg ≥ {PAGE_AVG_MIN:.1f}, min dim ≥ {DIMENSION_MIN})",
            f"- Min dimension score: **{evaluation['min_dimension_score']}**",
            "",
            "### 1. Per-Slide Scores",
            "",
            "| Slide | Archetype | 焦点 | 留白 | 对齐 | 字体 | 色彩 | 图像 | 风格 | 远看 | Avg | Status |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )

    for slide_id, sdata in (evaluation.get("slides") or {}).items():
        scores = sdata.get("scores") or {}
        dim_cells = [
            str(scores[k]["score"]) if k in scores else "—"
            for k in DIMENSION_KEYS
        ]
        s_status = "PASS" if sdata.get("passed") else "FAIL"
        lines.append(
            f"| `{slide_id}` | `{sdata.get('archetype', '—')}` | "
            + " | ".join(dim_cells)
            + f" | **{sdata['page_avg']:.2f}** | `{s_status}` |"
        )
    lines.append("")

    failing_by_layer = evaluation.get("failing_by_layer") or {}
    lines.extend(["### 2. Rework by Owning Layer", ""])
    if not failing_by_layer:
        lines.extend(["- 无。所有页面与整套均分均达视觉评审阈值。", ""])
    else:
        for layer in OWNING_LAYERS:
            items = failing_by_layer.get(layer)
            if not items:
                continue
            lines.append(f"#### `{layer}` — {LAYER_REPAIR_GUIDANCE[layer]}")
            lines.append("")
            for item in items:
                dim_tag = f" [{item['dimension']}]" if item.get("dimension") else ""
                action = str(item.get("action", "")).replace("\n", " ")
                lines.append(
                    f"- `{item['slide_id']}` (avg={item['page_avg']:.2f}, min={item['min_score']}){dim_tag}: {action}"
                )
            lines.append("")

    decision_section_no = 3
    if len(rounds) > 1:
        decision_section_no = 4
        lines.extend(
            [
                "### 3. Review Round History",
                "",
                "| Round | Timestamp | Deck Avg | Passing Slides | Status |",
                "|---:|---|---:|---|---|",
            ]
        )
        for rnd in rounds:
            ev = evaluate_round(rnd)
            lines.append(
                f"| {ev.get('round', '—')} | `{ev.get('timestamp', '—')}` | "
                f"{ev['deck_avg']:.2f} | {ev['passing_slides']}/{ev['slide_count']} | `{ev['status']}` |"
            )
        lines.append("")

    lines.extend(
        [
            f"### {decision_section_no}. Visual Gate Decision",
            "",
            (
                "- 视觉评审 **PASS**，可与其他 G4 检查合并放行。"
                if evaluation.get("passed")
                else "- 视觉评审 **FAIL**（"
                + "；".join(evaluation.get("reasons") or [])
                + "）。按上方 `owning_layer` 返工后重跑 `snapshot.py` 与新一轮 `visual_review.py`（最多 2 轮自动返工）。"
            ),
            "",
        ]
    )
    return "\n".join(lines)


def _print_check_human(evaluation: dict[str, Any]) -> None:
    if evaluation.get("error"):
        print("Visual review: FAIL")
        print(f"ERROR: {evaluation['error']}")
        return

    status = evaluation["status"]
    round_no = evaluation.get("round", "?")
    print(
        f"Visual review (Round {round_no}): {status} "
        f"(deck_avg={evaluation['deck_avg']:.2f} [>={DECK_AVG_MIN:.1f}], "
        f"passing={evaluation['passing_slides']}/{evaluation['slide_count']}, "
        f"min_dim={evaluation['min_dimension_score']} [>={DIMENSION_MIN}])"
    )
    for slide_id, sdata in (evaluation.get("slides") or {}).items():
        tag = "PASS" if sdata["passed"] else "FAIL"
        reason_str = f" — {'; '.join(sdata['fail_reasons'])}" if sdata["fail_reasons"] else ""
        print(
            f"  {tag:4} {slide_id} ({sdata.get('archetype', 'unknown')}): "
            f"avg={sdata['page_avg']:.2f}, min={sdata['min_score']}{reason_str}"
        )

    if evaluation.get("reasons"):
        print("Failure reasons:")
        for reason in evaluation["reasons"]:
            print(f"  - {reason}")

    failing_by_layer = evaluation.get("failing_by_layer") or {}
    if failing_by_layer:
        print("Failing slides by owning_layer:")
        for layer in OWNING_LAYERS:
            items = failing_by_layer.get(layer)
            if not items:
                continue
            print(f"  [{layer}] ({len(items)} item(s)) — {LAYER_REPAIR_GUIDANCE[layer]}")
            for item in items:
                dim_tag = f" ({item['dimension']})" if item.get("dimension") else ""
                print(
                    f"    - {item['slide_id']} (avg={item['page_avg']:.2f}, min={item['min_score']}){dim_tag}: "
                    f"{item['action']}"
                )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Gate G4 visual review loop (packet, record, check) for deck-designer."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_packet = sub.add_parser(
        "packet",
        help="Build validation/review_packet/ with side-by-side PNGs, 25%% strip, and review_packet.md.",
    )
    p_packet.add_argument("deck_dir", type=Path, help="Deck working directory")
    p_packet.add_argument(
        "--exemplars",
        type=Path,
        default=None,
        help="Override exemplars directory (default: skill/deck-designer/references/exemplars)",
    )
    p_packet.add_argument(
        "--slides",
        default=None,
        help="Only rebuild side-by-side PNGs and scores template for selected slides (e.g. '03,05')",
    )
    p_packet.add_argument(
        "--no-page-check",
        action="store_true",
        help="Skip the check-pages requirement; only for decks that were not drawn with this Skill",
    )
    p_packet.add_argument("--json", action="store_true", help="Print JSON summary to stdout")

    p_record = sub.add_parser(
        "record",
        help="Validate filled scores JSON and append round to validation/visual_review.json.",
    )
    p_record.add_argument("deck_dir", type=Path, help="Deck working directory")
    p_record.add_argument(
        "--input",
        dest="input_file",
        type=Path,
        required=True,
        help="Path to filled scores JSON",
    )
    p_record.add_argument(
        "--merge-previous",
        action="store_true",
        help="Merge partial-rework slide scores onto the latest recorded round",
    )
    p_record.add_argument("--json", action="store_true", help="Print JSON summary to stdout")

    p_check = sub.add_parser(
        "check",
        help="Evaluate latest review round against thresholds (exit 0 PASS / 1 FAIL).",
    )
    p_check.add_argument("deck_dir", type=Path, help="Deck working directory")
    p_check.add_argument(
        "--round",
        type=int,
        default=None,
        help="Inspect a specific 1-based round number (default: latest)",
    )
    p_check.add_argument(
        "--md",
        nargs="?",
        const="",
        default=None,
        help=(
            "Write a qa-report.md-ready Markdown section (bare --md writes to "
            "<deck>/validation/visual_review.md; explicit relative paths resolve "
            "relative to CWD; pass '-' to print Markdown to stdout)"
        ),
    )
    p_check.add_argument("--json", action="store_true", help="Print JSON evaluation to stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "packet":
        if not args.no_page_check and args.deck_dir.expanduser().is_dir():
            import engine  # noqa: PLC0415 - only the command needs it

            chosen = None
            if args.slides is not None:
                known = [str(s["id"]) for s in _discover_slides(args.deck_dir.expanduser().resolve())[0]]
                with contextlib.suppress(ValueError):  # build_review_packet explains a wrong selector
                    chosen = resolve_slide_ids(known, args.slides)
            if stale := engine.unchecked_pages(args.deck_dir, chosen):
                print(
                    f"ERROR: not checked since they were drawn or changed: {', '.join(stale)}. "
                    f"Run `engine.py check-pages {args.deck_dir}` until it passes, then review.",
                    file=sys.stderr,
                )
                return 1
        result = build_review_packet(
            args.deck_dir,
            exemplars_dir=args.exemplars,
            slides=args.slides,
        )
        if args.json:
            print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        else:
            if result.ok:
                print(f"Review packet ready: {result.packet_dir}")
                print(f"  Markdown: {result.packet_md}")
                print(f"  25% strip: {result.thumbnail_strip}")
                print(f"  Template: {result.template_json}")
                print(
                    f"  Slide images: {len(result.slide_images)} "
                    f"(rebuilt={len(result.rebuilt_slides)}, reused={len(result.reused_slides)}, "
                    f"exemplars matched: {result.exemplars_matched})"
                )
            else:
                for err in result.errors:
                    print(f"ERROR: {err}", file=sys.stderr)
        return 0 if result.ok else 1

    if args.command == "record":
        result = record_review(
            args.deck_dir,
            args.input_file,
            merge_previous=args.merge_previous,
        )
        if args.json:
            print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        else:
            if result.ok:
                ev = result.evaluation or {}
                print(
                    f"Recorded visual review Round {result.round_number} -> {result.review_path} "
                    f"[{ev.get('status', '?')}, deck_avg={ev.get('deck_avg', 0):.2f}]"
                )
                for warn in result.warnings:
                    print(f"WARNING: {warn}")
            else:
                for err in result.errors:
                    print(f"ERROR: {err}", file=sys.stderr)
        return 0 if result.ok else 1

    if args.command == "check":
        deck = args.deck_dir.expanduser().resolve()
        passed, evaluation, rounds = check_review(deck, round_number=args.round)

        if args.md is not None:
            md_text = render_markdown_section(evaluation, rounds, deck)
            if args.md == "-":
                print(md_text)
            else:
                md_path = _resolve_output_path(deck, args.md)
                md_path.parent.mkdir(parents=True, exist_ok=True)
                md_path.write_text(md_text, encoding="utf-8")
                if not args.json:
                    print(f"Visual review Markdown: {md_path}")

        if args.json:
            print(json.dumps(evaluation, ensure_ascii=False, indent=2))
        elif args.md != "-":
            _print_check_human(evaluation)
        return 0 if passed else 1

    return 2


if __name__ == "__main__":
    host.use_utf8_stdio()
    raise SystemExit(main())
