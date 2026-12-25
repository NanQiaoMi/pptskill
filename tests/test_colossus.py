"""M17: the colossus style: one thing larger than the page; every cut is measured on the real outline."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import pytest
import slice_shapes as solid
import style_recommend
import style_registry
import style_samples
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/colossus"
LAUNCH = ROOT / "evals/m14/colossus/launch/svg_output"
STYLE = style_registry.read_preset("colossus")
RED, CREAM, HALF, DARK, YOLK, SHADOW, INK = "#BE1E10", "#FFF6E6", "#F0DBBF", "#DCBE99", "#FFDB57", "#8C1208", "#3A0B06"
SVG = "{http://www.w3.org/2000/svg}"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "big-kpi": "content", "data-spotlight": "content",
    "statement": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render(raw, STYLE))


def _page(name: str) -> ET.Element:
    return ET.parse(PAGES / f"{name}.svg").getroot()


def _points(d: str) -> solid.Shape:
    numbers = [float(v) for v in re.findall(r"-?\d+\.?\d*", d)]
    return list(zip(numbers[::2], numbers[1::2]))


def _areas(root: ET.Element, group: str | None = None) -> list[tuple[str, float]]:
    """Fill and area of every path, in drawing order."""
    if group:
        root = next(g for g in root.iter(f"{SVG}g") if g.get("id") == group)
    return [(p.get("fill"), sum(solid.area(_points(run)) for run in p.get("d").split("M")[1:])) for p in root.iter() if p.tag.removeprefix(SVG) == "path"]


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_flat_and_large() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    known = {RED, CREAM, HALF, DARK, YOLK, SHADOW, INK, "#FFFFFF"}
    bleeding = 0
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = _page(name)
        assert len([e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle"}]) <= 60, name
        assert not any(e.get("filter") or e.get("opacity") for e in root.iter()), name
        assert not list(root.iter(f"{SVG}linearGradient")), name
        spots = [p for e in root.iter(f"{SVG}path") for p in _points(e.get("d"))]
        assert all(-0.1 <= x <= 1280.1 and -0.1 <= y <= 720.1 for x, y in spots), name
        bleeding += any(x < 0.1 or x > 1279.9 or y < 0.1 or y > 719.9 for x, y in spots)
        shades = {e.get("fill") for e in root.iter()} - {None, "none"} - known
        assert len(shades) <= 3, (name, shades)  # the darker sides and the shine of the yolk
    assert bleeding >= 5


def test_exemplar_cuts_match_their_numbers() -> None:
    page = _page("data-spotlight")
    parts = _areas(page, "egg-diagram")
    whole = next(a for color, a in parts if color == DARK)
    assert next(a for color, a in parts if color == YOLK) / whole == pytest.approx(0.27, abs=0.004)


def test_the_sliced_egg_is_seen_whole_and_its_visible_areas_are_five_two_three() -> None:
    page = _page("big-kpi")
    for path in page.iter(f"{SVG}path"):
        assert all(0 < x < 1280 and 0 < y < 720 for x, y in _points(path.get("d")))  # nothing is hidden behind the page edge
    kept = [a for color, a in _areas(page, "keep-diagram") if color != SHADOW][0]
    rent, egg = (a for color, a in _areas(page, "cost-diagram") if color == DARK)
    whole = kept + rent + egg
    assert [egg / whole, rent / whole, kept / whole] == pytest.approx([0.5, 0.2, 0.3], abs=0.002)


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        ids = [g.get("id") for g in _page(name).findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "colossus", "canvas": "ppt169", "language": "zh-CN", "motion_language": "apple", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


def test_text_colors_are_readable_where_the_guide_puts_them() -> None:
    theme = chart_kit.build_theme(STYLE)
    assert (theme.accent, theme.bg) == (YOLK, RED)
    for ink, ground in ((CREAM, RED), (YOLK, RED), (CREAM, SHADOW), (INK, CREAM), (INK, YOLK), (INK, HALF), (INK, DARK)):
        assert chart_kit.contrast(ink, ground) >= 4.5, (ink, ground)


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("body", sorted(solid.BODIES))
def test_shapes_fill_their_box_and_cuts_keep_the_ratio(body: str) -> None:
    shape = solid.BODIES[body](640, 360, 500, 260)
    xs, ys = [p[0] for p in shape], [p[1] for p in shape]
    assert max(xs) - min(xs) == pytest.approx(1000, rel=0.02) and max(ys) - min(ys) == pytest.approx(520, rel=0.04)
    for axis in (0, 1):
        for values in ([1, 1], [58, 42], [5, 20, 10, 65]):
            parts = solid.pieces(shape, solid.cuts(shape, values, axis), axis)
            assert [solid.area(p) / solid.area(shape) for p in parts] == pytest.approx([v / sum(values) for v in values], abs=1e-6)
    dark, half, light = map(solid.area, solid.tones(shape))
    assert dark > half > light > dark * 0.5


def test_on_page_and_snapped_lose_nothing() -> None:
    egg = solid.egg(1000, 360, 600, 500)
    seen = solid.on_page(egg)
    assert all(0 <= x <= 1280 and 0 <= y <= 720 for x, y in seen)
    assert solid.on_page(solid.shift(egg, 5000, 0)) == []
    whole = solid.egg(640, 400, 500, 280)
    upper, lower = solid.snapped(whole, 420, 8, 60, 3)
    assert solid.area(upper) + solid.area(lower) == pytest.approx(solid.area(whole), rel=1e-6)


# ---------------------------------------------------------------- materials


@pytest.mark.parametrize("body,share", [("egg", 0.27), ("egg", 0.03), ("puddle", 0.3), ("pebble", 0.58), ("capsule", 0.42), ("pebble", 0.8)])
@pytest.mark.parametrize("side", ["left", "center", "right"])
def test_the_inside_takes_exactly_its_share(body: str, share: float, side: str) -> None:
    root = _render(material="core", body=body, share=share, side=side, box=[60, 60, 1160, 600])
    parts = _areas(root)
    whole = next(a for color, a in parts if color == DARK)
    assert next(a for color, a in parts if color == YOLK) / whole == pytest.approx(share, abs=0.003)


@pytest.mark.parametrize("body", sorted(solid.BODIES))
@pytest.mark.parametrize("values", [[1, 1], [58, 42], [30, 20, 25, 25], [1, 2, 3, 4, 3, 2]])
def test_each_slice_is_as_large_as_its_value(body: str, values: list[float]) -> None:
    root = _render(material="slices", body=body, box=[40, 60, 1200, 600], items=[{"value": v, "label": ""} for v in values])
    parts = [a for color, a in _areas(root) if color == DARK]
    assert [a / sum(parts) for a in parts] == pytest.approx([v / sum(values) for v in values], abs=0.003)


def test_only_the_focus_slice_is_yellow() -> None:
    items = [{"name": "甲", "value": 40}, {"name": "乙", "value": 30}, {"name": "丙", "value": 30}]
    fills = [c for c, _ in _areas(_render(material="slices", box=[40, 60, 1200, 600], items=items, focus="乙"))]
    assert fills.count(YOLK) == 1 and fills.count(CREAM) == 2


@pytest.mark.parametrize("raw", [
    {"material": "core", "share": 0.9}, {"material": "core", "share": 0.01}, {"material": "core", "side": "top"}, {"material": "core", "body": "cat"},
    {"material": "core", "inner": "27%"}, {"material": "core", "side": "center", "rest": {"label": "73%"}}, {"material": "core", "box": [0, 0, 200, 120]},
    {"material": "core", "share": 0.05, "inner": {"label": "五个百分点以上", "name": "很长很长很长很长的说明"}},
    {"material": "slices", "items": [{"value": 1}]}, {"material": "slices", "items": [{"value": 1}] * 7}, {"material": "slices", "items": [{"value": 0}, {"value": 1}]},
    {"material": "slices", "items": [{"value": True}, {"value": 1}]}, {"material": "slices", "items": [{"value": 1}, {"value": 99}]},
    {"material": "slices", "focus": "无", "items": [{"name": "有", "value": 1}] * 2}, {"material": "slices", "box": [0, 0, 300, 200], "items": [{"value": 1}] * 2},
    {"material": "slices", "items": [{"name": "一段长得怎么也放不下的名字", "value": 1}, {"name": "二", "value": 9}]}])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match="[一-鿿]"):
        _render(**{"box": [60, 60, 1160, 600], **raw})


# ---------------------------------------------------------------- the launch deck


def test_launch_pages_draw_their_numbers() -> None:
    read = lambda page: ET.parse(LAUNCH / f"{page}.svg").getroot()  # noqa: E731
    holes = [p for p in read("02_commute").iter() if p.get("fill") == INK and p.tag.removeprefix(SVG) in {"path", "circle"}]
    # a hole is written as "M left centre, then two arcs of one radius"
    dots = [tuple(map(float, m)) for p in holes for m in re.findall(r"M(-?[\d.]+) (-?[\d.]+)a([\d.]+)", p.get("d"))]
    assert len(dots) == 72
    assert all(0 < x and x + 2 * r < 1280 and r < y < 720 - r for x, y, r in dots)
    assert len([p for p in holes if "a" not in p.get("d")]) == 1  # the microphone on the stem: this is an earbud
    case = read("06_battery")
    single, rest = (max(a for _, a in _areas(case, f"{part}-diagram")) for part in ("buds", "case"))
    assert single / (single + rest) == pytest.approx(11 / 40, abs=0.003)


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一颗蛋，撑起早点摊", "声屿 Aria", "客户为什么愿意再来第二次：一家社区门店十二年的会员经营和三次取舍", "One Egg Keeps the Breakfast Stall Open"])
def test_cover_titles_are_whole(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_colossus_cover(STYLE, sample))
    head = next(g for g in root.iter(f"{SVG}g") if g.get("id") == "headline")
    lines = ["".join(t.itertext()) for t in head.iter(f"{SVG}text")]
    assert "".join(lines).replace(" ", "") == title.replace(" ", "")
    assert max(float(t.get("y")) for t in head.iter(f"{SVG}text")) < 600


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "product-launch", "topic": "单品上市：一款咖啡豆"}, {"purpose": "keynote", "topic": "一家餐饮小店的故事"},
    {"purpose": "case-study", "topic": "消费品爆款复盘"}])
def test_recommended_for_one_thing(facts: dict) -> None:
    assert "colossus" in _rank(**facts)[:2]


@pytest.mark.parametrize("facts", [
    {"purpose": "exec-report", "topic": "董事会季度复盘", "data_density": 80}, {"purpose": "exec-report", "topic": "餐饮集团董事会季度复盘", "data_density": 80},
    {"purpose": "training", "topic": "合规培训"}, {"purpose": "exec-report", "topic": "财务审计"}])
def test_not_recommended_for_boards_finance_or_compliance(facts: dict) -> None:
    assert "colossus" not in _rank(**facts)[:5]
