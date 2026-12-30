#!/usr/bin/env python3
"""Compositions of the eight most used archetypes (M13 PR K).

An archetype says what a page is; a composition says where its weight sits. Every archetype here
has a default (the blueprint in references/archetypes.md) and 2-3 others that move the title, the
weight, the proportion or the bleed. ``suggest`` picks one per page and avoids what the previous
two pages look like; ``zones_px`` turns a composition into module boxes on the style's own grid.

    composition.py list [three-pillar] [--style style.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import style_registry  # noqa: E402

W, H = 1280.0, 720.0
FOOTER_TOP = 616.0
RECENT_SIMILARITY = 0.55  # two pages this alike read as the same layout
Box = tuple[float, float, float, float]
Units = list[dict[str, Any]]


@dataclass(frozen=True)
class Composition:
    """``zones``: module -> (first column, last column, top, bottom).

    Columns count 1-12; 0 / 13 reach the left / right edge of the page. Top and bottom are shares
    of the height between the top margin and the footer; -1 / 2 reach the page edge.
    """

    id: str
    name: str
    title: str  # where the title stands
    weight: str  # where the heaviest element stands
    ratio: str  # main split, in columns or rows
    bleed: str  # edge(s) the page runs off, or "none"
    when: str
    zones: dict[str, tuple[float, float, float, float]]
    centered: bool = False
    fits: Callable[[Units], str | None] = lambda units: None


def _shape(units: Units, *shapes: str) -> bool:
    return any(u.get("shape") in shapes for u in units)


def _one_core(units: Units) -> str | None:
    body = [u for u in units if u.get("shape") != "claim"]
    if len(body) == 3 and sum(u.get("weight") == "core" for u in body) == 1:
        return "三点里有一点明显更重要"
    return None


def _one_leads(units: Units) -> str | None:
    if reason := _one_core(units):
        return reason
    body = [u for u in units if u.get("shape") != "claim"]
    if len(body) == 3 and any(u.get("numbers") for u in body) and len({u.get("shape") for u in body}) > 1:
        return "三块内容形式不同，并排会挤：一块做主，两块做辅"
    return None


def _progressive(units: Units) -> str | None:
    return "三点是递进关系" if _shape(units, "sequence", "process", "trend") else None


def _long_items(units: Units) -> str | None:
    longest = max((len(str(i)) for u in units for i in u.get("items") or []), default=0)
    return "每点有完整的一句话，横排更好读" if longest > 14 else None


def _many_numbers(units: Units) -> str | None:
    return "数据点多，图表需要整页宽度" if sum(len(u.get("numbers") or []) for u in units) >= 6 else None


def _numeric_compare(units: Units) -> str | None:
    return "两边都有数字，上下排便于对齐比较" if sum(len(u.get("numbers") or []) for u in units) >= 4 else None


def _winner(units: Units) -> str | None:
    return "结论偏向一边" if any(u.get("shape") == "comparison" and u.get("weight") == "core" for u in units) else None


C = Composition
CATALOG: dict[str, tuple[Composition, ...]] = {
    "cover-hero": (
        C("split", "左题右图", "左上", "左", "8:4", "none", "有一张竖图；标题两行以内",
          {"kicker": (1, 8, 0, .06), "headline": (1, 8, .14, .52), "subtitle": (1, 8, .58, .72),
           "meta": (1, 8, .84, .94), "media": (9, 12, .06, .9)}),
        C("bottom-title", "上图下题", "左下", "上", "6:4（上下）", "上、左、右", "有一张横图，画面本身就能定调",
          {"media": (0, 13, -1, .58), "headline": (1, 8, .66, .98), "subtitle": (9, 12, .68, .84),
           "meta": (9, 12, .88, .98)}),
        C("half-bleed", "半幅出血", "左中", "右", "5:7", "上、右、下", "主体是人物、产品或建筑，图比字重要",
          {"kicker": (1, 5, 0, .06), "headline": (1, 5, .3, .66), "subtitle": (1, 5, .7, .82),
           "meta": (1, 5, .9, .98), "media": (6, 13, -1, 2)}),
        C("type-wall", "大字封面", "左下", "下", "12", "none", "没有合适的图；标题 8 字以内",
          {"kicker": (1, 5, 0, .06), "subtitle": (8, 12, 0, .14), "headline": (1, 12, .36, .88),
           "meta": (1, 12, .92, 1)}),
    ),
    "statement": (
        C("top-left", "左上大字", "左上", "上", "12", "none", "判断加一句支撑，最稳妥",
          {"kicker": (1, 4, 0, .06), "headline": (1, 12, .12, .5), "support": (1, 9, .58, .78)}),
        C("low-left", "大字压底", "左下", "下", "12", "none", "转折或收束：先留空，再落下结论",
          {"support": (8, 12, 0, .24), "headline": (1, 11, .46, 1)}),
        C("margin-note", "窄栏旁注", "右侧宽栏", "右", "3:9", "none", "判断需要一条旁注：定义、出处或反例",
          {"support": (1, 3, .1, .9), "headline": (4, 12, .1, .72)},
          fits=lambda u: "有定义或原因可以做旁注" if _shape(u, "definition", "causal") else None),
        C("center", "居中独白", "正中", "中", "12", "none", "全场停下来听的一句话",
          {"headline": (2, 11, .22, .66), "support": (3, 10, .74, .88)}, centered=True),
    ),
    "big-kpi": (
        C("left-number", "左数右注", "左上", "左", "7:5", "none", "数字旁边要放参照或分项",
          {"label": (1, 7, 0, .16), "metric": (1, 7, .24, .62), "context": (1, 7, .68, .96),
           "side-note": (8, 12, .2, .96)}),
        C("bottom-number", "数字压底", "左上", "下", "4:6（上下）", "none", "数字短（4 字符以内），越大越好",
          {"label": (1, 6, 0, .24), "context": (8, 12, 0, .24), "metric": (1, 12, .34, 1)}),
        C("right-number", "左注右数", "左中", "右", "4:8", "none", "先说背景，再亮出数字",
          {"label": (1, 4, .12, .4), "context": (1, 4, .48, .88), "metric": (5, 12, .12, .88)}),
        C("center-number", "居中数字", "数字下方", "中", "12", "none", "发布会式的震撼页",
          {"metric": (2, 11, .12, .58), "label": (2, 11, .64, .76), "context": (3, 10, .84, .96)}, centered=True),
    ),
    "data-spotlight": (
        C("left-metric", "左数右图", "左上", "左", "4:8", "none", "一个数字领着一张图",
          {"headline": (1, 12, 0, .16), "metric": (1, 4, .24, .56), "insight": (1, 4, .62, .9),
           "chart": (5, 12, .22, 1)}),
        C("chart-wide", "图表通栏", "左上", "下", "2:8（上下）", "none", "趋势长、数据点多，图要占满宽度",
          {"headline": (1, 8, 0, .13), "insight": (1, 8, .16, .24), "metric": (9, 12, 0, .24),
           "chart": (1, 12, .32, 1)}, fits=_many_numbers),
        C("chart-left", "左图右数", "右上", "左", "8:4", "none", "先看图，再给结论",
          {"chart": (1, 8, 0, 1), "headline": (9, 12, 0, .3), "metric": (9, 12, .38, .64),
           "insight": (9, 12, .7, 1)}),
    ),
    "two-column-compare": (
        C("even", "左右对等", "左上", "左右均等", "6:6", "none", "两边地位相同，留给观众判断",
          {"headline": (1, 12, 0, .18), "left": (1, 6, .26, .82), "right": (7, 12, .26, .82),
           "verdict": (1, 12, .88, 1)}),
        C("tilted", "偏重一边", "左上窄栏", "右", "4:8", "上、右、下", "你有明确立场：旧的收窄，新的铺开",
          {"headline": (1, 4, 0, .3), "left": (1, 4, .42, 1), "right": (5, 13, -1, 2)}, fits=_winner),
        C("stacked", "上下两行", "左侧竖栏", "右", "4:8", "none", "按同一指标比较，数字上下对齐",
          {"headline": (1, 4, 0, .5), "verdict": (1, 4, .64, 1), "left": (5, 12, 0, .46),
           "right": (5, 12, .54, 1)}, fits=_numeric_compare),
        C("versus", "两半对撞", "左下", "上", "6:6", "上、左、右", "反差强烈，两边各用一种底色",
          {"left": (0, 6.5, -1, .64), "right": (6.5, 13, -1, .64), "headline": (1, 8, .74, 1),
           "verdict": (9, 12, .74, 1)}),
    ),
    "three-pillar": (
        C("columns", "三栏并列", "左上", "三栏均等", "4:4:4", "none", "三点同等重要，每点很短",
          {"headline": (1, 12, 0, .18), "p1": (1, 4, .3, .94), "p2": (5, 8, .3, .94), "p3": (9, 12, .3, .94)}),
        C("lead", "一主两辅", "左上", "左", "7:5", "none", "三点里有一点更重要",
          {"headline": (1, 12, 0, .16), "p1": (1, 7, .24, 1), "p2": (8, 12, .24, .59), "p3": (8, 12, .65, 1)},
          fits=_one_leads),
        C("rows", "左题右列", "左侧竖栏", "右", "4:8", "none", "每点有一句完整说明",
          {"headline": (1, 4, 0, .5), "p1": (5, 12, 0, .3), "p2": (5, 12, .35, .65), "p3": (5, 12, .7, 1)},
          fits=_long_items),
        C("steps", "阶梯抬升", "左上", "右下", "4:4:4（错落）", "下", "三点逐级递进",
          {"headline": (1, 8, 0, .2), "p1": (1, 4, .62, 2), "p2": (5, 8, .44, 2), "p3": (9, 12, .26, 2)},
          fits=_progressive),
    ),
    "pull-quote": (
        C("wide", "通栏引语", "左中", "左", "12", "none", "引语长，需要整行",
          {"kicker": (1, 4, 0, .06), "quote": (1, 12, .14, .66), "attribution": (1, 8, .76, .94)}),
        C("portrait", "人像配语", "右侧", "右", "5:7", "上、左、下", "有说话人或现场的照片",
          {"media": (0, 5, -1, 2), "quote": (6, 12, .08, .66), "attribution": (6, 12, .76, .96)}),
        C("low-quote", "引语压底", "左下", "下", "3:7（上下）", "none", "先报出说话人，再落下这句话",
          {"attribution": (1, 6, 0, .16), "quote": (1, 11, .42, 1)}),
        C("margin", "署名旁栏", "右侧宽栏", "右", "3:9", "none", "署名带身份或背景，值得单独一栏",
          {"attribution": (1, 3, .08, .9), "quote": (4, 12, .08, .8)}),
    ),
    "closing-cta": (
        C("left-stack", "左侧堆叠", "左上", "左", "8:4", "none", "一句收束加一个动作，右侧放品牌图形",
          {"headline": (1, 8, .14, .46), "cta": (1, 8, .54, .68), "contact": (1, 8, .76, .92),
           "mark": (9, 12, .14, .7)}),
        C("center", "居中收束", "正中", "中", "12", "none", "发布会式收尾",
          {"headline": (2, 11, .16, .58), "cta": (3, 10, .66, .78), "contact": (3, 10, .84, .94)}, centered=True),
        C("action-band", "底部行动带", "左上", "下", "6:4（上下）", "左、右、下", "行动比感谢重要",
          {"headline": (1, 11, .06, .52), "cta": (1, 7, .74, 1), "contact": (8, 12, .74, 1)}),
        C("next-steps", "左题右步骤", "左侧竖栏", "右", "5:7", "none", "要会后做 2–3 件事，写明谁和何时",
          {"headline": (1, 5, 0, .5), "contact": (1, 5, .78, 1), "cta": (6, 12, 0, 1)},
          fits=lambda u: "有明确的后续步骤" if _shape(u, "process", "sequence", "parallel") else None),
    ),
}


def get(archetype: str, composition: str) -> Composition | None:
    return next((c for c in CATALOG.get(archetype, ()) if c.id == composition), None)


def is_default(archetype: str, composition: str | None) -> bool:
    options = CATALOG.get(archetype)
    return not composition or not options or options[0].id == composition


def zones_px(comp: Composition, style: dict[str, Any] | None = None) -> dict[str, Box]:
    """Module boxes (x, y, width, height) on this style's grid."""
    grid = (style or {}).get("grid") or {}
    mx, my, gutter = (float(grid.get(k, d)) for k, d in (("margin_x", 80), ("margin_y", 64), ("gutter", 24)))
    col = (W - 2 * mx - 11 * gutter) / 12
    span = FOOTER_TOP - my

    def left(c: float) -> float:
        if c == 0:
            return 0.0
        return W / 2 if c == 6.5 else mx + (c - 1) * (col + gutter)

    def right(c: float) -> float:
        if c == 13:
            return W
        return W / 2 if c == 6.5 else mx + c * col + (c - 1) * gutter

    def level(v: float) -> float:
        return 0.0 if v == -1 else H if v == 2 else my + v * span

    return {
        name: (round(left(a)), round(level(t)), round(right(b)) - round(left(a)), round(level(d)) - round(level(t)))
        for name, (a, b, t, d) in comp.zones.items()
    }


def similarity(a: Composition, b: Composition) -> float:
    """0-1: how much of each page's area finds a module of the same place and size on the other."""
    def one_way(first: list[Box], second: list[Box]) -> float:
        area = sum(w * h for _, _, w, h in first)
        return sum(w * h * max(_iou((x, y, w, h), other) for other in second) for x, y, w, h in first) / area

    one, two = list(zones_px(a).values()), list(zones_px(b).values())
    return min(one_way(one, two), one_way(two, one))


def _iou(a: Box, b: Box) -> float:
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    inter = max(0.0, w) * max(0.0, h)
    return inter / (a[2] * a[3] + b[2] * b[3] - inter)


def suggest(
    archetype: str,
    units: Units,
    style: dict[str, Any] | None = None,
    recent: list[tuple[str, Composition | None]] | None = None,
    used: list[str] | None = None,
) -> tuple[Composition, str] | None:
    """Best composition for a page and why. ``recent``: the previous pages, newest last."""
    return next(iter(ranking(archetype, units, style, recent, used)), None)


def ranking(
    archetype: str,
    units: Units,
    style: dict[str, Any] | None = None,
    recent: list[tuple[str, Composition | None]] | None = None,
    used: list[str] | None = None,
) -> list[tuple[Composition, str]]:
    """Every composition of the archetype with a reason, best first."""
    options = CATALOG.get(archetype, ())
    preset = str((style or {}).get("preset") or (style or {}).get("id") or "")
    ranked: list[tuple[float, int, Composition, str]] = []
    for rank, comp in enumerate(options):
        score, why = -0.1 * rank, comp.when
        reason = comp.fits(units)
        if reason:
            score, why = score + 1.0, reason
        if comp.centered and not style_registry.kit(preset).centered:
            score -= 2.0
        score -= 0.5 * (used or []).count(f"{archetype}/{comp.id}")
        for _arch, before in (recent or [])[-2:]:
            if before and similarity(comp, before) >= RECENT_SIMILARITY:
                score -= 3.0
        ranked.append((score, -rank, comp, why))
    return [(comp, why) for _score, _rank, comp, why in sorted(ranked, key=lambda r: r[:2], reverse=True)]


ONE_FOCUS = frozenset({"big-kpi", "data-spotlight", "before-after"})


def crowding_advice(archetype: str, units: Units) -> str | None:
    """A page built around one number that is asked to carry several sets of data."""
    groups = sum(bool(u.get("numbers")) for u in units if u.get("shape") != "claim")
    if archetype not in ONE_FOCUS or groups < 2:
        return None
    return f"这页有 {groups} 组数据，别排成一行：一组配图做主，其余放到下方或写成一句注释；放不下就拆成两页"


def exemplar_names(exemplars_dir: Path, style_ids: list[str], archetype: str, composition: str | None) -> list[str]:
    """File stems to look for, best first: the page's composition, the archetype's default page,
    then any other composition of it (a reference for the finish, if not for the layout)."""
    others = sorted({p.stem for s in style_ids for p in (exemplars_dir / s).glob(f"{archetype}--*.*")})
    first = [] if is_default(archetype, composition) else [f"{archetype}--{composition}"]
    return list(dict.fromkeys([*first, archetype, *others]))


def spec_lines(slide: dict[str, Any], style: dict[str, Any] | None) -> list[str]:
    """Lines of the authoring brief for one slide."""
    comp = get(str(slide.get("archetype")), str(slide.get("composition") or ""))
    if comp is None:
        return []
    boxes = "; ".join(f"`{name}` {x:g} {y:g} {w:g} {h:g}" for name, (x, y, w, h) in zones_px(comp, style).items())
    lines = [
        f"- **Composition**: `{comp.id}` ({comp.name}) — title {comp.title}; weight {comp.weight}; split {comp.ratio}; "
        f"bleeds: {comp.bleed}. It replaces the archetype's default blueprint; do not fall back to title-top-left plus equal columns.",
        f"  - Zones (x y width height): {boxes}. Move an edge by up to 40px if the content needs it; keep the proportion.",
    ]
    if comp.bleed != "none":
        lines.append(
            "  - Bleed means the image or colour ground reaches the page edge; text stays inside the margins."
        )
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    show = sub.add_parser("list", help="print compositions with module boxes")
    show.add_argument("archetype", nargs="?", choices=sorted(CATALOG))
    show.add_argument("--style", type=Path)
    args = parser.parse_args(argv)
    style = json.loads(args.style.read_text(encoding="utf-8")) if args.style else None
    for archetype, options in CATALOG.items():
        if args.archetype in (None, archetype):
            print(f"\n{archetype}")
            for comp in options:
                boxes = "  ".join(f"{n}={x:g},{y:g},{w:g},{h:g}" for n, (x, y, w, h) in zones_px(comp, style).items())
                print(f"  {comp.id} {comp.name}｜{comp.when}\n    {boxes}")
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    sys.exit(main())
