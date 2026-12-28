"""M32: the sushi style: one plate is one, and where a plate has been taken an empty ring stays on the belt."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import sushi_shapes as ss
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
PAGES = REFERENCES / "exemplars/sushi"
CASE = ROOT / "evals/m14/sushi/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/sushi.json").read_text("utf-8"))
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


def test_the_belt_is_read_by_its_length() -> None:
    path = ss.Path([(0, 0), (4, 1), (6, 5), (9, 9)])
    assert path.on(0) == pytest.approx((0, 0), abs=0.01) and path.on(path.long) == pytest.approx((9, 9), abs=0.1)
    spots = [path.on(1 + i) for i in range(8)]
    assert [math.dist(a, b) for a, b in zip(spots, spots[1:])] == pytest.approx([1] * 7, abs=0.05)
    assert math.dist(path.on(3), path.on(3, 1.2)) == pytest.approx(1.2)


def test_what_is_further_away_comes_out_smaller_and_higher() -> None:
    eye = ss.Camera()
    near, mid, far = (eye.spot(1, z) for z in (-4, 0, 8))
    assert near.k > mid.k > far.k and near.y > mid.y > far.y
    assert ss.Spot(100, 200, 50).spot(1, 0).x == 150


@pytest.mark.parametrize("count, full", [(12, 7), (100, 91), (1, 1), (5, 0), (30, 30), (7, 3)])
def test_every_place_has_a_plate_or_a_ring(count: int, full: int) -> None:
    paper = Print()
    spots = ss.seats(paper, count, full, (40, 60, 1200, 600), ground="")
    assert len(spots) == count and len({(round(s.x), round(s.y)) for s in spots}) == count
    assert len(_shapes(paper, ss.PLATE["red"])) == count - full and len(_shapes(paper, ss.PLATE["blue"])) >= full
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 38 and x1 <= 1244 and y0 >= 58 and y1 <= 662


@pytest.mark.parametrize("values", [(9, 8, 6, 5), (11000, 5400), (3, 5, 2, 4, 3, 6, 1), (0.4, 1.1)])
def test_a_stack_is_as_high_as_its_number(values: tuple[float, ...]) -> None:
    paper = Print()
    spots = ss.bars(paper, values, (40, 100, 1200, 520), focus=1)
    low, high = min(values), max(values)
    top = {v: y for v, (_, y) in zip(values, spots)}
    assert [(top[low] - top[v]) / (top[low] - top[high]) for v in values] == pytest.approx([(v - low) / (high - low) for v in values])
    assert min(top.values()) >= 99
    if max(values) <= 12 and all(isinstance(v, int) for v in values):
        assert len(_shapes(paper, ss.CREAM)) == sum(values)


@pytest.mark.parametrize("count, first", [(46, 10), (1, 0), (80, 80), (9, 4), (23, 0)])
def test_an_egg_is_one(count: int, first: int) -> None:
    paper = Print()
    assert ss.roe(paper, ss.Spot(640, 400, 240), count, first=first) == count
    assert len(_shapes(paper, "#FF6F2C")) == count - first and len(_shapes(paper, "#FFD9A8")) == first


@pytest.mark.parametrize("kind", list(ss.KINDS))
@pytest.mark.parametrize("k", [16, 50, 126])
def test_every_kind_lies_on_its_plate(kind: str, k: float) -> None:
    paper = Print()
    (ss.tiny if k < 32 else ss.dish)(paper, ss.Spot(400, 400, k), "yellow", kind)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 400 - 1.05 * k and x1 <= 400 + 1.45 * k and y0 >= 400 - 1.6 * k and y1 <= 400 + 1.05 * k


def test_the_pages_count_what_they_say() -> None:
    count = lambda page, color: sum(e.get("d").count("M") for e in ET.parse(CASE / f"{page}.svg").getroot().iter(f"{SVG}path") if e.get("fill") == color)  # noqa: E731
    assert (count("05_sync", "#FFD9A8"), count("05_sync", "#FF6F2C")) == (10, 36)
    assert (count("02_drop", ss.PLATE["red"]), count("02_drop", ss.PLATE["blue"])) == (9, 91)


def test_what_leaves_the_page_is_cut_off() -> None:
    paper = Print()
    ss.piece(ss.Trimmed(paper), "salmon", ss.Spot(1000, 300, 560))
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 0 and top >= -0.01 and right <= 1280.01 and bottom <= 720.01


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_the_belt_carries_plates_as_far_as_it_has_got(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = ss.steps(paper, steps, (60, 100, 1160, 420), focus=focus, ground="")
    cell = 1160 / steps
    assert [x for x, _ in spots] == pytest.approx([60 + cell * (i + 0.5) for i in range(steps)])
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 58 and right <= 1222 and top >= 98 and bottom <= 522
    assert len(_shapes(paper, ss.RICE2)) >= (focus or steps) * 2


@pytest.mark.parametrize("draw", [
    lambda p: ss.seats(p, 0, 0, (0, 0, 800, 300)), lambda p: ss.seats(p, 101, 1, (0, 0, 800, 300)), lambda p: ss.seats(p, 5, 6, (0, 0, 800, 300)), lambda p: ss.seats(p, 100, 1, (0, 0, 200, 90)),
    lambda p: ss.bars(p, (1,), (0, 0, 800, 600)), lambda p: ss.bars(p, (0, 0), (0, 0, 800, 600)), lambda p: ss.bars(p, (1, 2), (0, 0, 80, 600)), lambda p: ss.bars(p, (1, 200), (0, 0, 800, 600), each=1),
    lambda p: ss.steps(p, 1, (0, 0, 800, 300)), lambda p: ss.steps(p, 7, (0, 0, 800, 300)), lambda p: ss.steps(p, 3, (0, 0, 800, 60)), lambda p: ss.steps(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: ss.roe(p, ss.Spot(0, 0, 100), 0), lambda p: ss.roe(p, ss.Spot(0, 0, 100), 5, first=6), lambda p: ss.food(p, "pizza", ss.Spot(0, 0, 100), "red"),
])
def test_impossible_plates_are_explained(draw) -> None:
    with pytest.raises(ss.SushiError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_stacks_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="platestack", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "beltseats"}, {"material": "beltseats", "count": 0}, {"material": "beltseats", "count": 101}, {"material": "beltseats", "count": True}, {"material": "beltseats", "count": 5, "lit": 6}, {"material": "beltseats", "count": 90, "box": [0, 0, 90, 90]},
    {"material": "platestack"}, {"material": "platestack", "items": _items(3)}, {"material": "platestack", "items": _items(2, 3), "focus": 3}, {"material": "platestack", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "beltsteps"}, {"material": "beltsteps", "items": ["甲"]}, {"material": "beltsteps", "items": ["甲", ""]}, {"material": "beltsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "beltsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "beltsteps", "items": ["甲", "乙"], "box": [0, 0, 500, 90]},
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
        if e.get("fill") in {"#FF8F5E"}:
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
    board = {"deck": "sushi", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_sushi_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 700 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(ss.CREAM, ss.BG) >= 7
    assert contrast(ss.SALMON, ss.BG) >= 4.5 and contrast(ss.INK, ss.CREAM) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["本季需求池，挑哪几个做", "一家日料店的开业筹备", "十个选题，这期只拿几个", "寿司师傅的一天", "Pick and choose: the product backlog for Q3"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "sushi"


def test_does_not_push_others_aside() -> None:
    assert "sushi" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "sushi" not in _rank(**facts)[:5]
