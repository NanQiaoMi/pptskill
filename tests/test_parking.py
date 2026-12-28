"""M33: the parking style: a car takes up one place, and an empty place is empty."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import parking_shapes as pk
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
PAGES = REFERENCES / "exemplars/parking"
CASE = ROOT / "evals/m14/parking/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/parking.json").read_text("utf-8"))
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

LAMP = "#FFF6CF"  # every car has two headlamps, and nothing else is that colour


def _cars(shapes) -> int:
    return len(shapes) // 2


@pytest.mark.parametrize("turn", [pk.UP, pk.RIGHT, pk.DOWN, pk.LEFT])
@pytest.mark.parametrize("long", [60, 170, 430])
def test_a_car_is_as_long_as_it_says_and_looks_where_it_goes(turn: float, long: float) -> None:
    paper = Print()
    pk.car(paper, 600, 360, pk.RED, long, turn, shadow=None)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert max(x1 - x0, y1 - y0) == pytest.approx(long, rel=0.02)
    lx = sum(x for s in _shapes(paper, LAMP) for x, _ in s) / sum(len(s) for s in _shapes(paper, LAMP)) - 600
    ly = sum(y for s in _shapes(paper, LAMP) for _, y in s) / sum(len(s) for s in _shapes(paper, LAMP)) - 360
    assert lx * math.sin(turn) - ly * math.cos(turn) > 0.35 * long


@pytest.mark.parametrize("values, cell", [((9, 6, 5, 3), 1), ((11000, 5400), 1000), ((3, 5, 2, 4, 3, 6, 1), None), ((70, 64), None)])
def test_a_line_is_as_long_as_its_number(values: tuple[float, ...], cell: float | None) -> None:
    paper = Print()
    spots = pk.queues(paper, values, (40, 100, 1200, 520), focus=1, cell=cell, floor="#123456", shadow=None)
    wides = [max(x for x, _ in s) - min(x for x, _ in s) for s in sorted(_shapes(paper, "#123456"), key=lambda s: s[0][1])]
    assert [v / wides[0] for v in wides] == pytest.approx([v / values[0] for v in values])
    assert [40 + v for v in wides] == pytest.approx([right for right, _ in spots])
    if cell:
        assert _cars(_shapes(paper, LAMP)) == sum(int(v // cell) for v in values)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 36 and x1 <= 1244 and y0 >= 99 and y1 <= 621


@pytest.mark.parametrize("count, taken", [(46, 10), (1, 0), (100, 100), (9, 4), (24, 18)])
def test_one_car_is_one(count: int, taken: int) -> None:
    paper = Print()
    places = pk.lot(paper, count, taken, (100, 50, 640, 620), shadow=None)
    assert len(places) == count == len(set(places)) and _cars(_shapes(paper, LAMP)) == taken
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 741 and y0 >= 49 and y1 <= 671
    full = Print()
    pk.lot(full, count, taken, (100, 50, 640, 620), rest=pk.CLOUD, shadow=None)
    assert _cars(_shapes(full, LAMP)) == count


def test_the_pages_count_what_they_say() -> None:
    count = lambda page, color: sum(e.get("d").count("M") for e in ET.parse(page).getroot().iter(f"{SVG}path") if e.get("fill") == color)  # noqa: E731
    assert count(CASE / "05_sync.svg", LAMP) == 2 * 46 and count(CASE / "02_drop.svg", LAMP) == 2 * 10
    assert count(PAGES / "two-column-compare.svg", LAMP) == 2 * (12 + 9) and count(PAGES / "data-spotlight.svg", LAMP) == 2 * 23


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_one_car_leaves_at_every_step(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = pk.leaving(paper, steps, (60, 100, 1160, 420), focus=focus, shadow=None)
    cell = 1160 / steps
    assert [x for x, _ in spots] == pytest.approx([60 + cell * (i + 0.5) for i in range(steps)])
    assert _cars(_shapes(paper, LAMP)) == steps - (focus or steps) + 1
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 59 and x1 <= 1221 and y0 >= 99 and y1 <= 521


@pytest.mark.parametrize("draw", [
    lambda p: pk.queues(p, (1,), (0, 0, 800, 600)), lambda p: pk.queues(p, (0, 2), (0, 0, 800, 600)), lambda p: pk.queues(p, (1, 2), (0, 0, 40, 600)), lambda p: pk.queues(p, (1, 200), (0, 0, 800, 600), cell=1),
    lambda p: pk.leaving(p, 1, (0, 0, 800, 300)), lambda p: pk.leaving(p, 7, (0, 0, 800, 300)), lambda p: pk.leaving(p, 3, (0, 0, 800, 40)), lambda p: pk.leaving(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: pk.lot(p, 0, 0, (0, 0, 800, 600)), lambda p: pk.lot(p, 101, 5, (0, 0, 800, 600)), lambda p: pk.lot(p, 5, 6, (0, 0, 800, 600)), lambda p: pk.lot(p, 60, 0, (0, 0, 90, 90)),
])
def test_impossible_drawings_are_explained(draw) -> None:
    with pytest.raises(pk.ParkingError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_every_number_has_its_name_and_one_is_marked() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="carqueue", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "lotcount"}, {"material": "lotcount", "count": 0}, {"material": "lotcount", "count": 101}, {"material": "lotcount", "count": True}, {"material": "lotcount", "count": 5, "lit": 6}, {"material": "lotcount", "count": 9, "box": [0, 0, 40, 40]},
    {"material": "carqueue"}, {"material": "carqueue", "items": _items(3)}, {"material": "carqueue", "items": _items(2, 3), "focus": 3}, {"material": "carqueue", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "lotsteps"}, {"material": "lotsteps", "items": ["甲"]}, {"material": "lotsteps", "items": ["甲", ""]}, {"material": "lotsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "lotsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "lotsteps", "items": ["甲", "乙"], "box": [0, 0, 200, 70]},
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
        if e.get("fill") in {"#FFCF3D"}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.05 * 1280 * 720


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
    board = {"deck": "parking", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_parking_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 640 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert all(contrast(c, floor) >= 4.5 for c in (pk.WHITE, pk.YELLOW) for floor in (pk.ASPHALT, pk.DARK))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["同时在做的项目太多，先停三个", "年中盘点：哪些事占着位", "二十个车位，停了十四辆", "Too many projects at capacity: stop starting"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "parking"


def test_does_not_push_others_aside() -> None:
    assert "parking" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "parking" not in _rank(**facts)[:5]
