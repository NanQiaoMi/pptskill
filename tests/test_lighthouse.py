"""M31: the lighthouse style: the angle a light sweeps is the share it covers, a beam is exactly as long as its number, one boat is one."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import lighthouse_shapes as lh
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
PAGES = REFERENCES / "exemplars/lighthouse"
CASE = ROOT / "evals/m14/lighthouse/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/lighthouse.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values", [(8, 19, 34, 52), (11000, 5400), (3, 5, 2, 4, 3, 6)])
def test_a_beam_is_as_long_as_its_number(values: tuple[float, ...]) -> None:
    paper = Print()
    tips = lh.reach(paper, values, (60, 100, 1100, 520), left=100, right=120, focus=1)
    lamp = 60 + 100 + 24 * min(520 / len(values) * 0.80, 150.0) / 101
    long = [x - lamp for x, _ in tips]
    assert [u / max(long) for u in long] == pytest.approx([v / max(values) for v in values])
    assert max(x for x, _ in tips) == pytest.approx(1040)
    lit = [q for q in _shapes(paper, lh.LIGHT[1]) if _bounds([q])[2] - _bounds([q])[0] > 40]
    assert len(lit) == 1 and _bounds(lit)[2] == pytest.approx(tips[0][0], abs=0.5)
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 59.9 and right <= 1160.1 and top >= 99.9 and bottom <= 620.1


def _area(shape) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(shape, [*shape[1:], shape[0]]))) / 2


@pytest.mark.parametrize("count, lit", [(1, 1), (3, 1), (12, 5), (25, 18), (25, 0), (40, 39), (100, 9), (100, 37), (97, 60)])
def test_the_light_covers_the_share_and_the_boats(count: int, lit: int) -> None:
    paper, start = Print(), 200.0
    spots = lh.sweep(paper, count, lit, (640, 360), 330, start=start)
    turn = [(math.degrees(math.atan2(x - 640, 360 - y)) - start) % 360 for x, y in spots]
    assert len(spots) == count and sum(t < 360 * lit / count for t in turn) == lit and all(t < 360 * lit / count for t in turn[:lit])
    assert sum(_area(q) for q in _shapes(paper, lh.LIGHT[2])) == pytest.approx(math.pi * 330**2 * lit / count, rel=0.004)
    assert len(_shapes(paper, lh.RED)) == lit
    assert min((math.dist(a, b) for i, a in enumerate(spots) for b in spots[:i]), default=99) > 15


@pytest.mark.parametrize("lit", [9, 37, 50])
def test_no_boat_lies_across_the_edge_of_the_light(lit: int) -> None:
    paper = Print()
    lh.sweep(paper, 100, lit, (0, 0), 330, box=(-400, -400, 800, 800))
    for color, wanted in ((lh.INK, True), (lh.DARK["wave"], False)):
        boats = [q for q in _shapes(paper, color) if _bounds([q])[2] - _bounds([q])[0] < 60]
        assert len(boats) == (lit if wanted else 100 - lit)
        for hull in boats:
            assert all((math.degrees(math.atan2(x, -y)) % 360 < 360 * lit / 100) == wanted for x, y in hull)


def test_a_boat_is_lit_only_inside_the_beam() -> None:
    paper = Print()
    boats = ((138, 562, 1.0), (404, 612, 0.86), (600, 536, 0.56), (700, 632, 0.9), (500, 492, 0.34), (286, 692, 0.98))
    assert lh.seascape(paper, boats) == [True, False, False, False, False, False]
    assert len(_shapes(paper, lh.RED)) == 2  # one boat, two red sails
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= -0.1 and right <= 1280.1 and top >= -0.1 and bottom <= 720.1
    assert lh.covered((1000, 172), (0, 172 + 1000 * math.tan(math.radians(26.9))), 9, 27) and not lh.covered((1000, 172), (0, 172 + 1000 * math.tan(math.radians(27.1))), 9, 27)


@pytest.mark.parametrize("marks", ["bands", "checks", "stripes", "spiral"])
def test_the_tower_stands_on_its_foot_and_narrows(marks: str) -> None:
    paper = Print()
    lamp = lh.tower(paper, 0, 0, marks=marks)
    left, top, right, bottom = _bounds(_shapes(paper))
    assert lamp == (0, -424) and top == pytest.approx(-548, abs=1) and 0 < bottom < 30 and -99 < left and right < 99
    assert lh.girth(-334) < lh.girth(-200) < lh.girth(-14)


@pytest.mark.parametrize("draw, high", [(lh.telescope, 180), (lh.bell, 176), (lh.desk, 140), (lh.storm, 108), (lh.beacon, 102)])
def test_everything_stands_on_its_line(draw, high: float) -> None:
    paper = Print()
    draw(paper, 0, 0, 1.0)
    left, top, right, bottom = _bounds(_shapes(paper))
    assert -120 <= left and right <= 120 and -high <= top and -0.1 <= bottom <= 0.6


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6)])
def test_every_landing_is_higher_by_the_same_rise(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = lh.climb(paper, steps, (60, 100, 1160, 520), focus=focus)
    rises = [a[1] - b[1] for a, b in zip(spots, spots[1:])]
    assert len(spots) == steps and min(rises) > 14 and max(rises) == pytest.approx(min(rises)) and all(a[0] < b[0] for a, b in zip(spots, spots[1:]))
    assert len(_shapes(paper, "#F2A33A")) == (steps if focus is None else 1)  # flames
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 56.9 and right <= 1220.1 and top >= 99.9 and bottom <= 620.1


@pytest.mark.parametrize("rows, left, right", [(10, 3, 10), (7, 0, 7), (12, 5, 11)])
def test_a_night_that_was_kept_has_writing(rows: int, left: int, right: int) -> None:
    paper = Print()
    lh.logbook(paper, (100, 300, 980, 360), rows=rows, left=left, right=right)
    lines = {(x0 > 590, round((y0 + y1) / 2 / 8)) for x0, y0, x1, y1 in (_bounds([q]) for q in _shapes(paper, lh.INK)) if x1 - x0 < 90}
    assert (sum(not side for side, _ in lines), sum(side for side, _ in lines)) == (left, right)


def test_the_tag_hangs_in_the_room_it_belongs_to() -> None:
    paper = Print()
    rooms = lh.section(paper, 400, 690, 276, 640, 4, mark=4, spare=1)
    assert len(rooms) == 4 and all(a[1] > b[1] for a, b in zip(rooms, rooms[1:]))
    x0, y0, x1, y1 = _bounds(_shapes(paper, lh.RED))
    x, y, w, h = rooms[3]
    assert x < x0 and x1 < x + w and y < y0 and y1 < y + h


@pytest.mark.parametrize("draw", [
    lambda p: lh.reach(p, (1,), (0, 0, 800, 600)), lambda p: lh.reach(p, (1, 900), (0, 0, 800, 600)), lambda p: lh.reach(p, (1, 2), (0, 0, 800, 90)), lambda p: lh.reach(p, (1, 0), (0, 0, 800, 600)),
    lambda p: lh.sweep(p, 0, 0, (300, 300), 300), lambda p: lh.sweep(p, 101, 1, (300, 300), 300), lambda p: lh.sweep(p, 5, 6, (300, 300), 300), lambda p: lh.sweep(p, 100, 1, (100, 100), 90),
    lambda p: lh.climb(p, 1, (0, 0, 800, 400)), lambda p: lh.climb(p, 7, (0, 0, 800, 400)), lambda p: lh.climb(p, 3, (0, 0, 800, 120)), lambda p: lh.climb(p, 3, (0, 0, 800, 400), focus=4),
    lambda p: lh.logbook(p, (0, 0, 800, 400), rows=3), lambda p: lh.logbook(p, (0, 0, 300, 400)), lambda p: lh.logbook(p, (0, 0, 800, 400), left=11),
    lambda p: lh.section(p, 400, 600, 270, 560, 7), lambda p: lh.section(p, 400, 600, 270, 560, 4, mark=5), lambda p: lh.section(p, 400, 600, 60, 560, 4), lambda p: lh.tower(p, 0, 0, marks="dots"),
])
def test_impossible_lights_are_explained(draw) -> None:
    with pytest.raises(lh.LighthouseError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_beams_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="beamreach", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]
    assert all(contrast(color, lh.NIGHT) >= 4.5 for color in words.values())


@pytest.mark.parametrize("raw", [
    {"material": "beamsweep"}, {"material": "beamsweep", "count": 0}, {"material": "beamsweep", "count": 101}, {"material": "beamsweep", "count": True}, {"material": "beamsweep", "count": 5, "lit": 6}, {"material": "beamsweep", "count": 90, "box": [0, 0, 150, 150]},
    {"material": "beamreach"}, {"material": "beamreach", "items": _items(3)}, {"material": "beamreach", "items": _items(1, 200)}, {"material": "beamreach", "items": _items(2, 3), "focus": 3}, {"material": "beamreach", "items": _items(12345678, 23456789, 13000000), "box": [0, 0, 400, 400]},
    {"material": "lampstairs"}, {"material": "lampstairs", "items": ["甲"]}, {"material": "lampstairs", "items": ["甲", ""]}, {"material": "lampstairs", "items": ["甲", "乙"], "focus": 0}, {"material": "lampstairs", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "lampstairs", "items": ["甲", "乙"], "box": [0, 0, 500, 160]},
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
        if e.get("fill") in {lh.RED, lh.ACCENT}:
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
    board = {"deck": "lighthouse", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_lighthouse_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 560 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(lh.INK, lh.LIGHT[2]) >= 7 and contrast(lh.ACCENT, lh.LIGHT[2]) >= 4.5
    assert contrast(lh.CREAM, lh.NIGHT) >= 7 and contrast(lh.AMBER, lh.NIGHT) >= 4.5
    assert contrast(lh.CREAM, lh.DEEP) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["夜班值守组的头一年", "照亮盲区：六处没人看的地方", "预警系统上线半年", "一座灯塔的长期守望", "What an on-call rotation taught our lookout team"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "lighthouse"


def test_does_not_push_others_aside() -> None:
    assert "lighthouse" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "lighthouse" not in _rank(**facts)[:5]
