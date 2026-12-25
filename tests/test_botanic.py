"""M16: the botanic style: one leaf is one, a branch is as long as its value, red is for fruit only."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/botanic"
STYLE = style_registry.read_preset("botanic")
GREENS = texture_kit.Greens.of(chart_kit.build_theme(STYLE))
INK, PAPER, HOT, CARD = "#1F2F28", "#EEF1E6", "#C92B17", "#FBFBF4"
SVG = "{http://www.w3.org/2000/svg}"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
Points = list[tuple[float, float]]


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render(raw, STYLE))


def _page(name: str) -> ET.Element:
    return ET.parse(PAGES / f"{name}.svg").getroot()


def _group(name: str, group: str) -> ET.Element:
    return next(g for g in _page(name).iter(f"{SVG}g") if g.get("id") == group)


def _parts(d: str) -> list[Points]:
    """Every closed or open run of a path, by the points it goes through (curves by their end points)."""
    runs = []
    for run in d.split("M")[1:]:
        points: Points = []
        for command, body in re.findall(r"([CQL]?)([^CQLZ]+)", run):
            numbers = [float(v) for v in re.findall(r"-?\d+\.?\d*", body)]
            pairs = list(zip(numbers[::2], numbers[1::2]))
            points += pairs[-1:] if command in ("C", "Q") else pairs
        runs.append(points)
    return runs


def _shapes(root: ET.Element, color: str, stroke: str | None = None) -> list[Points]:
    return [p for e in root.iter() if e.tag.removeprefix(SVG) == "path" and e.get("fill") == color and e.get("stroke") == stroke for p in _parts(e.get("d"))]


def _inside(x: float, y: float, shape: Points) -> bool:
    hit = False
    for (ax, ay), (bx, by) in zip(shape, shape[1:] + shape[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            hit = not hit
    return hit


def _touch(a: Points, b: Points) -> bool:
    if max(p[0] for p in a) < min(p[0] for p in b) or max(p[0] for p in b) < min(p[0] for p in a):
        return False
    side = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])  # noqa: E731
    crossed = any(side(p, q, r) * side(p, q, s) < 0 and side(r, s, p) * side(r, s, q) < 0 for p, q in zip(a, a[1:] + a[:1]) for r, s in zip(b, b[1:] + b[:1]))
    return crossed or _inside(*a[0], b) or _inside(*b[0], a)


def _leaves(root: ET.Element) -> tuple[list[Points], list[Points]]:
    return _shapes(root, GREENS.light), _shapes(root, GREENS.dry)


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    seeds = {"#F6C9A8", "#F3DFA6"}  # only the sliced fruit on the last page
    known = {INK, PAPER, HOT, CARD, chart_kit._mix(HOT, PAPER, 0.45), *vars(GREENS).values()}
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = _page(name)
        assert len([e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle"}]) <= 60, name
        assert not any(e.get("filter") or e.get("opacity") or e.get("rx") for e in root.iter()), name
        assert not list(root.iter(f"{SVG}linearGradient")), name
        colors = {e.get(k) for e in root.iter() for k in ("fill", "stroke")} - {None, "none"}
        assert colors <= known | (seeds if name == "closing-cta" else set()), name


def test_exemplar_plants_match_their_numbers() -> None:
    green, dry = _leaves(_group("data-spotlight", "branch-diagram"))
    assert (len(green), len(dry)) == (42, 8)
    fruit = _shapes(_group("big-kpi", "fruit-diagram"), HOT, INK)
    assert len(fruit) == 31 + 4 and sum(p[0][0] < 880 for p in fruit) == 4
    assert len(_shapes(_group("statement", "back-branch"), CARD, INK)) == 9
    depths = []
    for side in ("shallow", "deep"):
        body = _shapes(_group("two-column-compare", f"{side}-diagram"), GREENS.root)
        depths.append(max(y for run in body for _x, y in run) - 336)
    assert depths[1] / depths[0] == pytest.approx(5, rel=0.03)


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
    board = {"deck": "botanic", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- counted leaves and measured branches


@pytest.mark.parametrize("species", sorted(texture_kit.LEAVES))
@pytest.mark.parametrize("counts", [
    [(3, 3), (7, 2), (12, 2), (20, 1)], [(1, 0)], [(0, 5), (9, 0)], [(10, 10), (10, 10), (10, 10), (10, 10)], [(29, 5)], [(4, 1)] * 6])
def test_every_leaf_is_drawn_once_and_none_touch(species: str, counts: list[tuple[int, int]]) -> None:
    items = [{"name": "段", "green": g, "withered": d} for g, d in counts]
    root = _render(material="leaves", species=species, box=[64, 150, 1152, 480], items=items)
    green, dry = _leaves(root)
    assert (len(green), len(dry)) == (sum(g for g, _ in counts), sum(d for _, d in counts))
    every = green + dry
    for i, one in enumerate(every):
        assert all(64 <= x <= 1216 and 150 <= y <= 630 for x, y in one)
        assert not any(_touch(one, other) for other in every[i + 1:])
    if len(every) > 20:  # a natural branch: the largest leaf is much longer than the smallest
        sizes = sorted(math.dist(one[0], max(one, key=lambda p: math.dist(one[0], p))) for one in every)
        assert sizes[-1] > sizes[0] * 1.3


def test_leaves_stay_in_their_stretch_and_leave_room_for_words() -> None:
    items = [{"name": "一", "green": 8, "withered": 0}, {"name": "二", "green": 0, "withered": 9}]
    green, dry = _leaves(_render(material="leaves", box=[64, 150, 1152, 480], items=items))
    middle = lambda one: sum(p[0] for p in one) / len(one)  # noqa: E731
    assert max(map(middle, green)) < min(map(middle, dry))
    green, dry = _leaves(_render(material="leaves", box=[40, 130, 1200, 530], clear=[56, 140, 430, 140], items=[{"name": "一", "green": 30, "withered": 9}]))
    assert not any(56 < x < 486 and 140 < y < 280 for one in green + dry for x, y in one)


@pytest.mark.parametrize("species", sorted(texture_kit.LEAVES))
@pytest.mark.parametrize("values", [[8120, 6350, 3410, 720], [5, 5], [46, 38, 21, 9, 30], [1, 2, 3, 4, 5, 6]])
def test_a_branch_is_as_long_as_its_value(species: str, values: list[float]) -> None:
    items = [{"name": "枝", "value": v} for v in values]
    root = _render(material="plant", species=species, box=[40, 100, 1200, 600], items=items)
    stem, *branches = _shapes(root, GREENS.stem)
    assert len(branches) == len(values)
    long = []
    for outline in branches:
        half = len(outline) // 2
        line = [((a + c) / 2, (b + d) / 2) for (a, b), (c, d) in zip(outline[:half], outline[half:][::-1])]
        long.append(sum(math.dist(p, q) for p, q in zip(line, line[1:])))
    share = sum(long) / sum(values)
    assert [v / share for v in long] == pytest.approx(values, rel=0.01)


def test_parts_of_the_plant_can_be_left_out() -> None:
    items = [{"name": "甲", "value": 5, "fruit": 7}, {"name": "乙", "value": 4, "withered": True}]
    draw = lambda **extra: _render(material="plant", species="coffee", box=[40, 120, 1200, 540], items=items, **extra)  # noqa: E731
    whole = draw()
    assert len(_shapes(whole, HOT, INK)) == 7 and _shapes(whole, GREENS.dry) and len(_shapes(whole, GREENS.root)) > 5
    assert not any(_leaves(draw(leaf=False)))
    assert len(_shapes(draw(root=False), GREENS.root)) == 1  # only the withered branch is brown


def test_a_tap_root_is_exactly_as_deep_as_asked() -> None:
    import random

    for seed in range(12):
        bodies, _hairs = texture_kit.roots(300, 100, 200, 60 + seed * 25, 16, random.Random(seed))
        assert max(y for run in _parts(bodies) for _x, y in run) - 100 == pytest.approx(60 + seed * 25, abs=1.5)


@pytest.mark.parametrize("raw", [
    {"material": "leaves", "items": []}, {"material": "leaves", "items": [{"green": 1}] * 7}, {"material": "leaves", "items": [{"green": 0}]}, {"material": "leaves", "items": [{"green": 2.5}]},
    {"material": "leaves", "items": [{"green": True}]}, {"material": "leaves", "items": [{"green": -1, "withered": 3}]}, {"material": "leaves", "items": [{"green": 60}, {"green": 31}]},
    {"material": "leaves", "species": "rose", "items": [{"green": 3}]}, {"material": "leaves", "clear": [1, 2], "items": [{"green": 3}]}, {"material": "leaves", "box": [40, 150, 400, 160], "items": [{"name": "一", "green": 3}]},
    {"material": "leaves", "items": [{"name": "一段长得放不下的名字", "green": 1}, {"name": "二", "green": 60}]},
    {"material": "plant", "items": [{"value": 1}]}, {"material": "plant", "items": [{"value": 1}] * 7}, {"material": "plant", "items": [{"value": 0}, {"value": 1}]}, {"material": "plant", "items": [{"value": True}, {"value": 1}]},
    {"material": "plant", "items": [{"value": 1, "fruit": 41}, {"value": 1}]}, {"material": "plant", "focus": "无", "items": [{"name": "有", "value": 1}] * 2},
    {"material": "plant", "box": [0, 0, 300, 600], "items": [{"name": "枝", "value": 1}] * 2}, {"material": "plant", "box": [0, 0, 1200, 220], "items": [{"value": 1}] * 6}])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match="[一-鿿]"):
        _render(**{"box": [40, 150, 1200, 450], **raw})


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一家种子店的十二年", "声屿 Aria", "客户为什么愿意再来第二次：一家社区门店十二年的会员经营和三次取舍", "Twelve Years of a Seed Shop"])
def test_cover_titles_are_whole_and_clear_of_the_plant(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_botanic_cover(STYLE, sample))
    head = next(g for g in root.iter(f"{SVG}g") if g.get("id") == "headline")
    lines = ["".join(t.itertext()) for t in head.iter(f"{SVG}text")]
    assert "".join(lines).replace(" ", "") == title.replace(" ", "")
    assert max(float(t.get("y")) for t in head.iter(f"{SVG}text")) < 500


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "case-study", "topic": "老客户复购与客户留存"}, {"purpose": "keynote", "topic": "品牌成长史"},
    {"purpose": "case-study", "topic": "有机农场的农产品"}, {"purpose": "training", "topic": "师徒制人才培养计划"}])
def test_recommended_for_growth(facts: dict) -> None:
    assert "botanic" in _rank(**facts)[:2]


@pytest.mark.parametrize("facts", [
    {"purpose": "exec-report", "topic": "董事会季度复盘", "data_density": 80}, {"purpose": "exec-report", "topic": "会员复购 董事会季度复盘", "data_density": 80},
    {"purpose": "training", "topic": "合规培训"}, {"purpose": "exec-report", "topic": "财务审计"}])
def test_not_recommended_for_boards_finance_or_compliance(facts: dict) -> None:
    assert "botanic" not in _rank(**facts)[:5]


def test_landscape_topics_stay_with_the_landscape_style() -> None:
    assert _rank(purpose="case-study", topic="文旅景区的生态环保")[0] == "qinglv"
