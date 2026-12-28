"""M31: the domino style: one tile is one, tile n has n pips, and a fallen tile rests exactly on the next."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import domino_shapes as dm
import deck_lint
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from cyanotype_shapes import Print
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/domino"
CASE = ROOT / "evals/m14/domino/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/domino.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _shapes(paper: Print, *colors: str) -> list:
    return [q for color, shapes in paper.layers if not colors or color in colors for q in shapes]


def _bounds(shapes) -> tuple[float, float, float, float]:
    points = [p for q in shapes for p in q]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}个", "value": v} for i, v in enumerate(values, 1)]


# ---------------------------------------------------------------- shapes


def test_the_tile_in_place_n_has_n_pips() -> None:
    assert [q.pips for q in dm.trail(18)] == list(range(1, 19))
    for n in range(19):
        spots = dm.spots(n)
        assert len(set(spots)) == n and sum(v > dm.TALL / 2 for _, v in spots) == min(n, 9)
        assert all(math.dist(a, b) > 0.2 for i, a in enumerate(spots) for b in spots[:i])


@pytest.mark.parametrize("turn, gap", [(0, 1.0), (0, 1.45), (6, 1.45), (10, 2.0)])
def test_a_fallen_tile_rests_on_the_next_one(turn: float, gap: float) -> None:
    tiles = dm.settle(dm.trail(8, turns=(turn,), gaps=(gap,)), 5)
    assert [q.lean > 0.05 for q in tiles] == [True] * 5 + [False] * 3
    for a, b in zip(tiles[:5], tiles[1:6]):
        assert dm.apart(a, b)[0] == pytest.approx(0, abs=1e-6)
    for i, a in enumerate(tiles):
        assert min(v[1] for v in a.solid()) >= -1e-9
        assert all(dm.apart(a, b)[0] >= -1e-6 for b in tiles[:i])


def test_a_gap_stops_the_run() -> None:
    tiles = dm.settle([q for q in dm.trail(10) if q.pips != 4], 3)
    assert tiles[2].lean == pytest.approx(math.pi / 2) and dm.apart(tiles[2], tiles[3])[0] > 0.1
    held, camera = dm.held()
    assert [q.lean > 0 for q in held] == [True] * 4 + [False] * 8 and [q.pips for q in held if q.red] == [5]
    left, top, right, bottom = dm.extent(held, camera)
    assert left > 0 and top > 0 and right < 1280 and bottom < 720


def test_the_pips_of_the_red_tile_on_the_cover_can_be_seen() -> None:
    held, camera = dm.held()
    red, before = held[4], dm._hull(camera.see(q) for q in held[3].solid())
    for u, v in dm.spots(5):
        x, y = camera.see(red.at(0, u, v))
        sides = [(b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]) for a, b in zip(before, [*before[1:], before[0]])]
        assert not (all(s > 0 for s in sides) or all(s < 0 for s in sides))


@pytest.mark.parametrize("count, down", [(1, 0), (3, 1), (36, 4), (100, 9)])
def test_one_tile_is_one(count: int, down: int) -> None:
    paper, box = Print(), (500, 40, 740, 640)
    tiles = dm.run(paper, count, down, box)
    assert len(tiles) == count and sum(q.lean > 0 for q in tiles) == down
    assert all(dm.apart(a, b)[0] >= -1e-6 for i, a in enumerate(tiles) for b in tiles[max(0, i - 40):i] if math.hypot(a.x - b.x, a.z - b.z) < 4)
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 499.9 and right <= 1240.1 and top >= 39.9 and bottom <= 680.1


def test_a_pile_is_as_high_as_its_number() -> None:
    paper = Print()
    (a, foot), (b, low) = dm.stacks(paper, (11000, 5400), (60, 100, 700, 500), each=1000, focus=2)
    assert (low[1] - b[1]) / (foot[1] - a[1]) == pytest.approx(5400 / 11000, abs=0.01)


@pytest.mark.parametrize("draw", [
    lambda p: dm.trail(0), lambda p: dm.trail(19), lambda p: dm.trail(101, pips=6), lambda p: dm.spots(19), lambda p: dm.snake(5, 2),
    lambda p: dm.settle(dm.trail(3), 4), lambda p: dm.settle(dm.trail(3, gaps=(0.3,)), 2),
    lambda p: dm.lanes(p, (3,), (0, 0, 800, 600)), lambda p: dm.lanes(p, (1.5, 2), (0, 0, 800, 600)), lambda p: dm.lanes(p, (3, 25), (0, 0, 800, 600)), lambda p: dm.lanes(p, (3, 9), (0, 0, 800, 600), total=8), lambda p: dm.lanes(p, (3, 20), (0, 0, 200, 200)),
    lambda p: dm.run(p, 0, 0, (0, 0, 800, 600)), lambda p: dm.run(p, 101, 0, (0, 0, 800, 600)), lambda p: dm.run(p, 5, 6, (0, 0, 800, 600)), lambda p: dm.run(p, 100, 1, (0, 0, 160, 160)),
    lambda p: dm.stages(p, 1, (0, 0, 800, 300)), lambda p: dm.stages(p, 7, (0, 0, 800, 300)), lambda p: dm.stages(p, 3, (0, 0, 800, 90)),
    lambda p: dm.stacks(p, (1,), (0, 0, 800, 300)), lambda p: dm.stacks(p, (1, 200), (0, 0, 800, 300)),
    lambda p: dm.draw(p, dm.trail(2), dm.Camera((0, 1, 0), (1, 1, 0))),
])
def test_impossible_runs_are_explained(draw) -> None:
    with pytest.raises(dm.DominoError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- pages that carry numbers


def test_lanes_drop_exactly_as_many_as_they_say() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="dominolanes", focus=1, items=_items(6, 2))).iter("text")}
    assert set(words) == {"第1个", "6", "第2个", "2"} and words["6"] != words["2"]
    for value in (0, 2, 6):
        assert sum(q.lean > 0 for q in dm.settle(dm.trail(7, pips=6), value)) == value


@pytest.mark.parametrize("raw", [
    {"material": "dominorun"}, {"material": "dominorun", "count": 0}, {"material": "dominorun", "count": 101}, {"material": "dominorun", "count": True}, {"material": "dominorun", "count": 5, "lit": 6}, {"material": "dominorun", "count": 90, "box": [0, 0, 150, 150]},
    {"material": "dominolanes"}, {"material": "dominolanes", "items": _items(3)}, {"material": "dominolanes", "items": _items(1, 200)}, {"material": "dominolanes", "items": _items(1, 2.5)}, {"material": "dominolanes", "items": _items(2, 3), "focus": 3}, {"material": "dominolanes", "items": _items(2, 3), "total": 2}, {"material": "dominolanes", "items": _items(2, 3), "unit": "个特别特别长的单位", "box": [0, 0, 400, 400]},
    {"material": "knockon"}, {"material": "knockon", "items": ["甲"]}, {"material": "knockon", "items": ["甲", ""]}, {"material": "knockon", "items": ["甲", "乙"], "focus": 0}, {"material": "knockon", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "knockon", "items": ["甲", "乙"], "box": [0, 0, 500, 110]},
])
def test_impossible_materials_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


# ---------------------------------------------------------------- exemplars and the case


def test_exemplars_are_complete() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_pages_are_flat_and_can_be_projected(page: Path) -> None:
    source = page.read_text("utf-8")
    root = ET.fromstring(source)
    assert len(source.encode()) <= 480_000
    assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 300
    assert not any(e.tag.removeprefix(SVG) in {"filter", "image", "clipPath", "radialGradient", "linearGradient"} for e in root.iter())
    assert all(float(t.get("font-size")) >= 22 for t in root.iter(f"{SVG}text"))


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_the_accent_stays_rare(page: Path) -> None:
    area = 0.0
    for e in ET.parse(page).getroot().iter(f"{SVG}path"):
        if e.get("fill") in {dm.ACCENT, dm.RED}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.03 * 1280 * 720


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        ids = [g.get("id") for g in ET.parse(PAGES / f"{name}.svg").getroot().findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "domino", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_domino_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 590 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(dm.INK, dm.STRAW) >= 7 and contrast(dm.ACCENT, dm.MUSTARD) >= 4.5
    assert contrast(dm.IVORY, dm.INK) >= 7
    assert contrast(dm.IVORY, dm.RED) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一次停电的连锁反应", "一个供应商停产，波及了谁", "牵一发动全身：改一个接口", "亏损项目怎么及时止损", "The knock-on cost of a late delivery"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "domino"


def test_does_not_push_others_aside() -> None:
    assert "domino" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "domino" not in _rank(**facts)[:5]
