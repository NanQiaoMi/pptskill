#!/usr/bin/env python3
"""Content-shape → archetype fit rules (M12.2).

One table drives both directions:

* ``suggest`` ranks the top-3 archetypes for every outline page from the
  shapes of the content units it references (``content_map.json``), the
  chosen style's DNA preferences and the rhythm rule;
* ``check_slide`` is used by ``deck_lint`` (``ARCHETYPE_CONTENT_FIT``) to
  reject archetypes whose hard constraints the content cannot meet
  (e.g. ``three-pillar`` with two points, ``big-kpi`` without a number).

Both are advisory for the designer and only active when the deck has a
content map and pages reference unit ids. The table mirrors
``references/archetypes.md`` §21.5.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

# Shapes each archetype is built for. Archetypes absent here are structural
# (cover / section / closing) and accept any content.
FITS: dict[str, frozenset[str]] = {
    "big-kpi": frozenset({"quantity", "trend"}),
    "data-spotlight": frozenset({"trend", "quantity", "comparison"}),
    "three-pillar": frozenset({"parallel"}),
    "feature-grid": frozenset({"parallel", "hierarchy"}),
    "timeline": frozenset({"sequence", "trend"}),
    "process-flow": frozenset({"process", "sequence", "causal"}),
    "two-column-compare": frozenset({"comparison"}),
    "before-after": frozenset({"comparison", "trend"}),
    "table-matrix": frozenset({"comparison", "hierarchy", "quantity"}),
    "diagram-topology": frozenset({"hierarchy", "causal", "process"}),
    "statement": frozenset({"claim", "definition", "quote"}),
    "pull-quote": frozenset({"quote"}),
    "callout-focus": frozenset({"claim", "definition", "causal"}),
    "split-media": frozenset({"case", "claim", "definition", "parallel"}),
    "full-bleed-overlay": frozenset({"case", "claim", "quote"}),
    "editorial-spread": frozenset({"case", "claim", "quote", "definition"}),
    "summary-takeaways": frozenset({"parallel", "claim"}),
}

# Preferred archetypes per shape, best first (extends archetypes.md §21.3).
PRIMARY: dict[str, tuple[str, ...]] = {
    "quantity": ("big-kpi", "data-spotlight", "table-matrix"),
    "trend": ("data-spotlight", "big-kpi", "before-after", "timeline"),
    "comparison": ("two-column-compare", "before-after", "table-matrix", "data-spotlight"),
    "sequence": ("timeline", "process-flow"),
    "process": ("process-flow", "diagram-topology", "timeline"),
    "hierarchy": ("table-matrix", "diagram-topology", "feature-grid"),
    "causal": ("diagram-topology", "process-flow", "callout-focus"),
    "parallel": ("three-pillar", "feature-grid", "summary-takeaways", "split-media"),
    "quote": ("pull-quote", "statement", "full-bleed-overlay"),
    "definition": ("statement", "callout-focus", "split-media"),
    "case": ("split-media", "editorial-spread", "full-bleed-overlay"),
    "claim": ("statement", "callout-focus", "split-media"),
}

ROLE_DEFAULTS: dict[str, tuple[str, ...]] = {
    "cover": ("cover-hero", "full-bleed-overlay"),
    "section": ("section-break", "statement"),
    "toc": ("feature-grid", "summary-takeaways"),
    "ending": ("closing-cta", "summary-takeaways", "statement"),
}

WEIGHT_FACTOR = {"core": 1.0, "support": 0.7, "detail": 0.4}
_QUOTE_MARK_RE = re.compile(r"[「」“”『』]")
_DNA_ROW_RE = re.compile(r"^\|\s*\*\*(首选|可用|避用)[^|]*\|([^|]+)\|")
_ARCH_ID_RE = re.compile(r"`([a-z][a-z-]+)`")


# ---------------------------------------------------------------- page facts


def item_count(units: list[dict[str, Any]]) -> int:
    """How many parallel/ordered items a page carries.

    A single list unit counts its items; otherwise each unit is one item,
    ignoring framing claims (a headline claim plus three points is 3).
    """
    with_items = [u for u in units if u.get("items")]
    if len(with_items) == 1 and len(units) <= 2:
        return len(with_items[0]["items"])
    body = [u for u in units if u.get("shape") != "claim"]
    return len(body) if body else len(units)


def _has_number(units: list[dict[str, Any]]) -> bool:
    return any(u.get("numbers") for u in units)


def _has_shape(units: list[dict[str, Any]], *shapes: str) -> bool:
    return any(u.get("shape") in shapes for u in units)


def hard_violations(archetype: str, units: list[dict[str, Any]]) -> list[str]:
    """Reasons the content cannot fill this archetype (empty = feasible)."""
    if not units:
        return []
    count = item_count(units)
    problems: list[str] = []
    if archetype in {"big-kpi", "data-spotlight"} and not _has_number(units):
        problems.append("内容单元里没有任何数字，撑不起数字主角版式")
    elif archetype == "three-pillar" and count != 3:
        alt = "two-column-compare" if count == 2 else ("feature-grid" if 4 <= count <= 6 else "statement / callout-focus")
        problems.append(f"three-pillar 需要恰好 3 个并列点，这页是 {count} 个（改用 {alt}）")
    elif archetype == "feature-grid" and not 4 <= count <= 6:
        alt = "three-pillar" if count == 3 else ("two-column-compare" if count == 2 else "table-matrix")
        problems.append(f"feature-grid 需要 4–6 个并列点，这页是 {count} 个（改用 {alt}）")
    elif archetype in {"timeline", "process-flow"} and count < 3:
        problems.append(f"{archetype} 需要至少 3 个有序步骤/节点，这页只有 {count} 个")
    elif archetype in {"two-column-compare", "before-after"} and not (
        _has_shape(units, "comparison", "trend") or count == 2
    ):
        problems.append(f"{archetype} 需要两侧可一一对应的内容（对比/前后变化或恰好 2 个点），这页没有")
    elif archetype == "pull-quote" and not (
        _has_shape(units, "quote") or any(_QUOTE_MARK_RE.search(str(u.get("excerpt", ""))) for u in units)
    ):
        problems.append("pull-quote 需要原文里真实的引语，这页的内容单元没有引语")
    elif archetype == "statement" and count > 2:
        problems.append(f"statement 只承载一个判断，这页挂了 {count} 个内容点（拆页或改用列表类原型）")
    return problems


def soft_mismatch(archetype: str, units: list[dict[str, Any]]) -> str | None:
    fits = FITS.get(archetype)
    if fits is None or not units:
        return None
    shapes = sorted({str(u.get("shape")) for u in units})
    if fits & set(shapes):
        return None
    if archetype in {"big-kpi", "data-spotlight"} and any(
        u.get("numbers") and u.get("weight") == "core" for u in units
    ):
        return None  # a core claim anchored by a figure
    if archetype == "two-column-compare" and item_count(units) == 2:
        return None  # two points read side by side
    return (
        f"{archetype} 适合的内容形状是 {', '.join(sorted(fits))}，"
        f"这页的内容单元是 {', '.join(shapes)}"
    )


# ---------------------------------------------------------------- style DNA


def dna_preferences(style: dict[str, Any] | None, deck: Path) -> dict[str, set[str]]:
    """Parse the 首选/可用/避用 rows of the style DNA §9 table."""
    prefs: dict[str, set[str]] = {"首选": set(), "可用": set(), "避用": set()}
    if not isinstance(style, dict):
        return prefs
    try:
        import engine  # noqa: PLC0415

        path = engine._resolve_style_dna_path(style, deck)
    except Exception:  # pragma: no cover - DNA is optional context
        path = None
    if path is None or not path.is_file():
        return prefs
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _DNA_ROW_RE.match(line.strip())
        if match:
            prefs[match.group(1)].update(_ARCH_ID_RE.findall(match.group(2)))
    return prefs


# ---------------------------------------------------------------- suggest


@dataclass
class Candidate:
    archetype: str
    score: float
    reasons: list[str] = field(default_factory=list)


@dataclass
class PageSuggestion:
    index: str
    title: str
    role: str
    units: list[str]
    top: list[Candidate]
    rejected: list[tuple[str, str]]
    carriers: list[tuple[str, str]] = field(default_factory=list)
    composition: tuple[str, str, str] | None = None  # id, name, why; for the first archetype
    advice: str | None = None  # how to divide the page when it carries too much side by side

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "title": self.title,
            "role": self.role,
            "units": self.units,
            "top": [{"archetype": c.archetype, "score": round(c.score, 2), "reasons": c.reasons} for c in self.top],
            "rejected": [{"archetype": a, "reason": r} for a, r in self.rejected],
            "carriers": [{"carrier": c, "form": f} for c, f in self.carriers],
            "composition": dict(zip(("id", "name", "why"), self.composition)) if self.composition else None,
            "advice": self.advice,
        }


def _score_page(
    role: str,
    units: list[dict[str, Any]],
    prefs: dict[str, set[str]],
    history: list[str],
) -> tuple[list[Candidate], list[tuple[str, str]]]:
    scores: dict[str, Candidate] = {}

    def bump(arch: str, points: float, reason: str) -> None:
        cand = scores.setdefault(arch, Candidate(arch, 0.0))
        cand.score += points
        if reason and reason not in cand.reasons:
            cand.reasons.append(reason)

    if role in ROLE_DEFAULTS:
        for rank, arch in enumerate(ROLE_DEFAULTS[role]):
            bump(arch, 3.0 - rank, f"{role} 页的常用原型")
    else:
        for unit in units:
            shape = str(unit.get("shape"))
            factor = WEIGHT_FACTOR.get(str(unit.get("weight")), 0.7)
            for rank, arch in enumerate(PRIMARY.get(shape, ())):
                bump(arch, (3.0 - rank * 0.8) * factor, f"{unit.get('id')} 是 {shape}")
            numbers = unit.get("numbers") or []
            if numbers and shape not in {"quantity", "trend"} and unit.get("weight") == "core":
                # a core claim anchored by a figure can still be told as one big number
                bump("big-kpi", 1.6, f"{unit.get('id')} 带 {len(numbers)} 个数字，可做数字主角")
                bump("data-spotlight", 1.0, "")
        count = item_count(units)
        if count == 3:
            bump("three-pillar", 0.6, "恰好 3 个并列点")
        elif 4 <= count <= 6 and _has_shape(units, "parallel", "hierarchy"):
            bump("feature-grid", 0.6, f"{count} 个并列点")
        elif count == 2 and not _has_shape(units, "quote"):
            bump("two-column-compare", 0.4, "恰好 2 个点，可左右对照")

    rejected: list[tuple[str, str]] = []
    if role not in ROLE_DEFAULTS:
        for arch in list(scores):
            problems = hard_violations(arch, units)
            if problems:
                rejected.append((arch, problems[0]))
                del scores[arch]

    for cand in scores.values():
        if cand.archetype in prefs["首选"]:
            cand.score += 1.0
            cand.reasons.append("风格 DNA 首选")
        elif cand.archetype in prefs["避用"]:
            cand.score -= 1.5
            cand.reasons.append("风格 DNA 避用")
        if len(history) >= 2 and history[-1] == history[-2] == cand.archetype:
            cand.score -= 3.0
            cand.reasons.append("前两页已连续使用（会触发连续 3 页同原型）")
        elif history and history[-1] == cand.archetype:
            cand.score -= 0.8
            cand.reasons.append("上一页刚用过")
        elif history.count(cand.archetype) >= 2:
            cand.score -= 0.4
            cand.reasons.append("本 deck 已用 2 次以上")

    ranked = sorted(scores.values(), key=lambda c: (-c.score, c.archetype))
    return ranked[:3], rejected


def load_pages(deck: Path) -> list[dict[str, Any]]:
    """Pages with unit ids: outline.md first, storyboard content_units as fallback."""
    import content_analyze  # noqa: PLC0415

    outline = deck / "outline.md"
    if outline.is_file():
        pages = content_analyze.parse_outline_refs(outline.read_text(encoding="utf-8"))
        if any(page.get("units") for page in pages):
            return pages
    board_path = deck / "storyboard.json"
    if board_path.is_file():
        board = json.loads(board_path.read_text(encoding="utf-8"))
        return [
            {
                "index": str(slide.get("id")),
                "title": str(slide.get("message", "")),
                "role": slide.get("role"),
                "units": list(slide.get("content_units") or []),
            }
            for slide in board.get("slides", [])
            if isinstance(slide, dict)
        ]
    return []


def load_units(deck: Path) -> dict[str, dict[str, Any]]:
    path = deck / "content_map.json"
    if not path.is_file():
        raise FileNotFoundError(f"missing {path}; run `content_analyze.py prepass` first")
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(u.get("id")): u for u in data.get("units", []) if isinstance(u, dict)}


def suggest(deck: Path) -> list[PageSuggestion]:
    import composition  # noqa: PLC0415
    import page_visuals  # noqa: PLC0415

    deck = deck.resolve()
    units_by_id = load_units(deck)
    style_path = deck / "style.json"
    style = json.loads(style_path.read_text(encoding="utf-8")) if style_path.is_file() else None
    prefs = dna_preferences(style, deck)
    history: list[str] = []
    recent: list[tuple[str, composition.Composition | None]] = []
    used: list[str] = []
    out: list[PageSuggestion] = []
    for page in load_pages(deck):
        ids = [uid for uid in page.get("units") or [] if uid in units_by_id]
        units = [units_by_id[uid] for uid in ids]
        role = str(page.get("role") or "content")
        top, rejected = _score_page(role, units, prefs, history)
        if top:
            history.append(top[0].archetype)
        picked = composition.suggest(top[0].archetype, units, style, recent, used) if top else None
        recent.append((top[0].archetype if top else "", picked[0] if picked else None))
        if picked:
            used.append(f"{top[0].archetype}/{picked[0].id}")
        out.append(
            PageSuggestion(
                index=str(page.get("index")),
                title=str(page.get("title") or ""),
                role=role,
                units=ids,
                top=top,
                rejected=rejected,
                carriers=page_visuals.suggest_carriers(units, style),
                composition=(picked[0].id, picked[0].name, picked[1]) if picked else None,
                advice=composition.crowding_advice(top[0].archetype, units) if top else None,
            )
        )
    return out


def render_markdown(pages: list[PageSuggestion]) -> str:
    lines = [
        "# 版式原型建议（suggest-archetypes）",
        "",
        "> 只作建议：按内容单元形状、风格 DNA 首选/避用与节奏规则排序；最终原型与 `fit_reason` 由分镜决定。",
        "",
        "| 页 | 角色 | 内容单元 | 推荐 1 | 构图（配推荐 1） | 推荐 2 | 推荐 3 | 画面载体 | 已排除 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for page in pages:
        cells = [
            f"`{c.archetype}`<br>{'；'.join(c.reasons[:3])}" for c in page.top
        ] + ["—"] * (3 - len(page.top))
        comp = f"`{page.composition[0]}` {page.composition[1]}<br>{page.composition[2]}" if page.composition else "—"
        if page.advice:
            comp += f"<br>注意：{page.advice}"
        cells.insert(1, comp)
        rejected = "<br>".join(f"`{a}`：{r}" for a, r in page.rejected[:3]) or "—"
        carriers = "<br>".join(f"`{c}`：{form}" for c, form in page.carriers) or "—"
        lines.append(
            f"| {page.index} {page.title} | {page.role} | {', '.join(page.units) or '—'} | "
            + " | ".join(cells)
            + f" | {carriers} | {rejected} |"
        )
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- lint hook


def check_slide(slide: dict[str, Any], units_by_id: dict[str, dict[str, Any]]) -> tuple[list[str], str | None]:
    """Return (hard problems, soft mismatch) for one storyboard slide."""
    if slide.get("role") != "content":
        return [], None
    ids = slide.get("content_units") or []
    units = [units_by_id[uid] for uid in ids if uid in units_by_id]
    if not units:
        return [], None
    archetype = str(slide.get("archetype"))
    soft = None if str(slide.get("fit_reason") or "").strip() else soft_mismatch(archetype, units)
    return hard_violations(archetype, units), soft


# ---------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("deck_dir", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("-o", "--output", type=Path, help="also write the Markdown table here")
    args = parser.parse_args(argv)
    try:
        pages = suggest(args.deck_dir)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not any(page.units for page in pages):
        print(
            "error: no page references content units; add `- 内容单元：u01, …` lines to outline.md "
            "(or storyboard content_units) first",
            file=sys.stderr,
        )
        return 2
    if args.json:
        print(json.dumps([page.to_dict() for page in pages], ensure_ascii=False, indent=2))
    else:
        text = render_markdown(pages)
        if args.output:
            args.output.write_text(text, encoding="utf-8")
        print(text)
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
