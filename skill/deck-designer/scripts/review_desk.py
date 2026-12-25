#!/usr/bin/env python3
"""One local page to look through a deck and write down what to change (M14 PR O).

``engine.py review <deck>`` builds <deck>/review/index.html from what is already there: page pictures,
style samples, drafts of a page, the motion preview and the check results. The page is a plain file: no
server, no network, no upload. Notes stay in the reader's browser until they copy the list.

The pictures are copied to review/shots/ under a name made from their content, so the previous version of
a page can be compared with the present one after a fix.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import snapshot

TEMPLATE = Path(__file__).with_name("review_desk.html")
SHOT = re.compile(r"^[0-9a-f]{16}(?:-s\.jpg|\.png)$")
THUMB_WIDTH = 320
LABELS = {
    "ALIGNMENT_UNAVAILABLE": "对齐检查没有运行", "ARCHETYPE_CONTENT_FIT": "版式和内容不合", "ARCHETYPE_DIVERSITY": "版式种类太少",
    "ASSET_AGAINST_CHOICE": "用了你不要的配图", "ASSET_LOW_CONTRAST": "素材和底色太接近", "ASSET_NOT_PLACED": "素材没有放上页面",
    "ASSET_PLAN_MISSING": "还没有配图计划", "ASSET_SET_MIXED": "配图不像同一套", "ASSET_TOO_SMALL": "素材太小", "BLEED_PAGE_BUDGET": "满幅图片页的数量不合适",
    "BOUNDS_OVERLAP": "内容块重叠", "BRAND_COLOR_MISSING": "品牌色没有用上", "BRAND_LOGO_CHANGED": "标志被改动", "BRAND_OLD_ACCENT": "还留着原来的重点色",
    "CARD_COUNT": "卡片太多", "CHART_FORM_REPEAT": "图表样式重复", "COLUMN_CROWDING": "栏与栏太挤", "CONSECUTIVE_ARCHETYPE": "连续几页版式相同", "COLOUR_ONLY_KEY": "只靠颜色区分", "LINE_BREAK": "换行断得不好", "VENUE_FONT_SIZE": "这个场合字偏小",
    "CONTENT_VERTICAL_BALANCE": "上下不平衡", "CUTOUT_ASPECT_MISMATCH": "抠图比例不对", "CUTOUT_BUDGET": "抠图太多", "CUTOUT_NOT_DECORATION": "抠图标记不对",
    "CUTOUT_NOT_TRANSPARENT": "抠图不是透明底", "CUTOUT_OVER_TEXT": "抠图压住文字", "DECK_MISSING": "找不到文件夹", "ELEMENT_CROWDING": "元素太挤",
    "EMPHASIS_OVERUSE": "重点色用得太多", "FACT_TRACE": "数字找不到出处", "FONT_HIERARCHY_TOO_MANY_SIZES": "字号种类太多", "FONT_ROLE_MISMATCH": "字体不在风格里",
    "GROUP_ID_MISMATCH": "分组名对不上", "HERO_MISSING": "这页的主角没有出现", "HERO_NOT_DOMINANT": "主角不够突出", "IDEA_MISSING": "缺少画面立意",
    "INVALID_SLIDE_SELECTOR": "页码写错", "KICKER_REPETITION": "小标题重复", "LAYOUT_REPEAT": "布局重复", "LOW_CONTRAST": "字和底色太接近",
    "MIN_FONT_SIZE": "字太小", "MORPH_MISSING": "缺少形变切换", "MOTION_DISCIPLINE": "动画不合规范", "NESTED_CARD": "卡片套卡片", "PILL_TAG_COUNT": "胶囊标签太多",
    "PROGRESS_BAR_DECOR": "装饰用的进度条", "STORYBOARD_MISSING": "找不到分镜", "SVG_PARSE_ERROR": "页面文件打不开", "TEXT_BLOCK_COUNT": "文字块太多",
    "TEXT_DENSITY_EXCEEDED": "文字太多", "TRANSITION_VARIETY": "切换方式太多或太少", "TYPE_ONLY_RUN": "连续几页只有文字", "UNIT_DETACHED": "单位离数字太远",
    "VISUAL_CARRIER_MISSING": "这页缺少画面", "WHITESPACE_RATIO": "留白不合适",
}
DIMENSIONS = {
    "focal_hierarchy": "主次", "whitespace_breathing": "留白", "grid_alignment": "对齐", "typography_craft": "文字",
    "color_restraint": "用色", "image_integration": "画面", "style_consistency": "统一", "distance_legibility": "远看",
}


class ReviewDeskError(ValueError):
    """The desk cannot be built; the message says what to do first."""


def _read(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _items(value: Any) -> list[dict[str, Any]]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _older(path: Path, newest: float) -> bool:
    return path.is_file() and path.stat().st_mtime < newest


class _Shots:
    """Pictures under review/shots/, named by content."""

    def __init__(self, folder: Path) -> None:
        self.folder, self.used = folder, set()
        folder.mkdir(parents=True, exist_ok=True)

    def add(self, source: Path) -> str | None:
        from PIL import Image  # noqa: PLC0415

        if not source.is_file():
            return None
        data = source.read_bytes()
        key = hashlib.sha256(data).hexdigest()[:16]
        full, small = self.folder / f"{key}.png", self.folder / f"{key}-s.jpg"
        if not small.is_file() or not full.is_file():
            try:
                with Image.open(source) as image:
                    image.convert("RGB").resize((THUMB_WIDTH, round(THUMB_WIDTH * image.height / image.width))).save(small, quality=82)
            except OSError:
                return None
            full.write_bytes(data)
        self.used |= {full.name, small.name}
        return key

    def keep(self, key: Any) -> str | None:
        """A picture of an earlier run, if it is still there."""
        names = {f"{key}.png", f"{key}-s.jpg"}
        if not all(SHOT.match(name) and (self.folder / name).is_file() for name in names):
            return None
        self.used |= names
        return str(key)

    def tidy(self) -> None:
        for path in self.folder.iterdir():
            if SHOT.match(path.name) and path.name not in self.used:
                path.unlink()


def _refresh_pictures(deck: Path, pages: list[Path]) -> list[str]:
    """Render the pages whose picture is missing or older than the page."""
    late = []
    for page in pages:
        shot = deck / "snapshots" / f"{page.stem}.png"
        if not shot.is_file() or shot.stat().st_mtime < page.stat().st_mtime:
            late.append(page.stem)
    if not late:
        return []
    result = snapshot.render_snapshots(deck, slides=late)
    return [] if result.ok else [f"有页面没能截图：{'；'.join(result.errors)}"]


def _findings(deck: Path) -> tuple[dict[str, list[dict[str, str]]], list[dict[str, str]]]:
    pages: dict[str, list[dict[str, str]]] = {}
    whole: list[dict[str, str]] = []

    def add(slide: Any, severity: str, title: str, detail: str) -> None:
        entry = {"severity": "error" if severity == "error" else "warning", "title": title, "detail": detail}
        target = pages.setdefault(slide, []) if isinstance(slide, str) and slide else whole
        if entry not in target:
            target.append(entry)

    for item in _items(_read(deck / "validation/deck_lint.json").get("findings")):
        code = str(item.get("code") or "")
        add(item.get("slide_id"), str(item.get("severity")), LABELS.get(code, code or "检查提示"), str(item.get("message") or ""))
    categories = _read(deck / "validation/svg_quality_report.json").get("categories")
    blocking = categories.get("blocking") if isinstance(categories, dict) else None
    for item in _items(blocking.get("issues") if isinstance(blocking, dict) else None):
        add(Path(str(item.get("file") or "")).stem, "error", "导出检查没通过", str(item.get("message") or ""))
    return pages, whole


def _scores(deck: Path) -> tuple[dict[str, dict[str, Any]], dict[str, Any] | None]:
    rounds = _items(_read(deck / "validation/visual_review.json").get("rounds"))
    if not rounds:
        return {}, None
    last, pages = rounds[-1], {}
    slides = last.get("slides")
    for slide, item in (slides.items() if isinstance(slides, dict) else ()):
        if not isinstance(item, dict):
            continue
        scores = item.get("scores") if isinstance(item.get("scores"), dict) else {}
        pages[slide] = {
            "average": item.get("page_avg"),
            "items": [
                {"name": name, "score": scores[key].get("score"), "why": str(scores[key].get("observation") or "")}
                for key, name in DIMENSIONS.items() if isinstance(scores.get(key), dict)
            ],
        }
    summary = last.get("summary") if isinstance(last.get("summary"), dict) else {}
    return pages, {"round": last.get("round"), "average": summary.get("deck_avg"), "passed": summary.get("passed")}


def _drafts(deck: Path, shots: _Shots) -> dict[str, list[dict[str, Any]]]:
    found: dict[str, list[dict[str, Any]]] = {}
    root = (deck / "variants").resolve()
    for page in _items(_read(root / "plan.json").get("pages")):
        drafts = []
        for draft in _items(page.get("drafts")):
            picture = (root / str(draft.get("file") or "")).with_suffix(".png").resolve()
            key = shots.add(picture) if picture.is_relative_to(root) else None
            if key:
                drafts.append({"letter": str(draft.get("letter") or ""), "name": str(draft.get("name") or ""), "why": str(draft.get("why") or ""), "shot": key})
        if drafts:
            found[str(page.get("slide_id") or "")] = drafts
    return found


def _styles(deck: Path) -> dict[str, Any] | None:
    folder = deck / "style_samples"
    data = _read(folder / "candidates.json")
    candidates = [
        {
            "slug": str(item.get("slug") or ""), "name": str(item.get("name") or item.get("slug") or ""),
            "why": str((item.get("recommendation") or {}).get("summary") or "") if isinstance(item.get("recommendation"), dict) else "",
            "notes": [str(note) for note in item.get("brand_notes") or []],
        }
        for item in _items(data.get("candidates"))
    ]
    if not candidates or not (folder / "index.html").is_file():
        return None
    return {"page": "../style_samples/index.html", "candidates": candidates, "chosen": str(data.get("selected") or "")}


def collect(deck: Path) -> dict[str, Any]:
    """Everything the page shows. Writes the pictures and the state of this run to <deck>/review/."""
    pages = sorted((deck / "svg_output").glob("*.svg"))
    styles = _styles(deck)
    if not pages and not styles:
        raise ReviewDeskError(f"{deck} 里还没有可以看的东西：先运行 style_samples.py 出风格样稿，或先画页面")
    notices = _refresh_pictures(deck, pages) if pages else []
    newest = max((page.stat().st_mtime for page in pages), default=0.0)

    desk = deck / "review"
    shots = _Shots(desk / "shots")
    state = _read(desk / "state.json").get("pages")
    state = state if isinstance(state, dict) else {}
    findings, whole = _findings(deck)
    scores, review = _scores(deck)
    drafts = _drafts(deck, shots)

    board = _items(_read(deck / "storyboard.json").get("slides"))
    planned = {str(slide.get("id")): slide for slide in board if slide.get("id")}
    order = [*planned, *(page.stem for page in pages if page.stem not in planned)] if pages or drafts else []
    slides, kept = [], {}
    for number, slide_id in enumerate(order, 1):
        slide = planned.get(slide_id, {})
        now = shots.add(deck / "snapshots" / f"{slide_id}.png") if (deck / "svg_output" / f"{slide_id}.svg").is_file() else None
        old = state.get(slide_id) if isinstance(state.get(slide_id), dict) else {}
        before = shots.keep(old.get("before") if old.get("now") == now else old.get("now"))
        kept[slide_id] = {"now": now, "before": before}
        copy = slide.get("copy") if isinstance(slide.get("copy"), dict) else {}
        slides.append({
            "id": slide_id, "number": number, "title": str(copy.get("headline") or slide.get("message") or slide_id),
            "speech": str(slide.get("notes") or ""), "now": now, "before": before, "drafts": drafts.get(slide_id, []),
            "findings": findings.get(slide_id, []), "score": scores.get(slide_id),
        })
    shots.tidy()
    desk.joinpath("state.json").write_text(json.dumps({"pages": kept}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    preview = deck / "preview/index.html"
    for path, words in (
        (deck / "validation/deck_lint.json", "页面改过以后还没有重新检查，下面的问题可能已经过时"),
        (deck / "validation/visual_review.json", "页面改过以后还没有重新打分"),
        (preview, "页面改过以后还没有重新生成动画预演"),
    ):
        if _older(path, newest):
            notices.append(words)
    return {
        "deck": deck.name, "key": hashlib.sha256(str(deck).encode()).hexdigest()[:16],
        "title": str(_read(deck / "brief.json").get("title") or deck.name), "slides": slides, "findings": whole, "review": review,
        "checked": (deck / "validation/deck_lint.json").is_file(), "styles": styles,
        "motion": "../preview/index.html" if preview.is_file() else None, "notices": notices,
    }


def page_html(data: dict[str, Any]) -> str:
    """The template with the data inside. ``<`` is escaped, so no text can close the data block."""
    template = TEMPLATE.read_text(encoding="utf-8")
    script = re.search(r"<script>(.*?)</script>", template, re.S)
    assert script
    digest = base64.b64encode(hashlib.sha256(script[1].encode()).digest()).decode()
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return template.replace("__SCRIPT_HASH__", digest, 1).replace("__DESK_DATA__", payload, 1)


def build(deck_dir: Path | str) -> Path:
    deck = Path(deck_dir).expanduser().resolve()
    if not deck.is_dir():
        raise ReviewDeskError(f"找不到文件夹：{deck}")
    data = collect(deck)
    index = deck / "review/index.html"
    index.write_text(page_html(data), encoding="utf-8")
    return index
