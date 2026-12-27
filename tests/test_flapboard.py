"""M29: the flapboard style: one flap for one character, one row for one departure, and a strip lit exactly as far as its number."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import flap_shapes as fl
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
PAGES = REFERENCES / "exemplars/flapboard"
CASE = ROOT / "evals/m14/flapboard/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/flapboard.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values", [(120, 260, 410, 780), (11000, 5400), (3, 5, 2, 4, 3, 6)])
def test_a_row_is_lit_exactly_as_far_as_its_number(values: tuple[float, ...]) -> None:
    paper = Print()
    ends = fl.strips(paper, values, (100, 100, 900, 500), focus=1)
    assert [x - 100 for x, _ in ends] == pytest.approx([900 * v / max(values) for v in values])
    lit = _bounds(_shapes(paper, fl.YELLOW))
    assert lit[2] == pytest.approx(ends[0][0], abs=1.6) and lit[0] == pytest.approx(100, abs=1.6)


@pytest.mark.parametrize("count", [1, 2, 7, 40, 46, 90, 97, 100])
def test_one_flap_is_one_and_none_touch(count: int) -> None:
    paper, lit = Print(), range(1, count // 2 + 1)
    spots = fl.wall(paper, count, (500, 40, 740, 640), lit=lit)
    assert len(spots) == count and len(_shapes(paper, fl.YELLOW)) == count // 2 and len(_shapes(paper, fl.TOP)) == count - count // 2
    assert all(499.9 <= x and x + a <= 1240.1 and 39.9 <= y and y + b <= 680.1 for x, y, a, b in spots)
    assert all(abs(p[0] - q[0]) > p[2] or abs(p[1] - q[1]) > p[3] for i, p in enumerate(spots) for q in spots[:i])


@pytest.mark.parametrize("size", [80, 164, 236])
def test_every_character_sits_on_its_own_flap(size: float) -> None:
    boxes, base = fl.flaps(Print(), 62, 90, size, 4)
    for i, (x, y, w, h) in enumerate(boxes):
        middle = 62 + size * (i + 0.5)  # a full-width character is as wide as its size
        assert x + w / 2 == pytest.approx(middle) and w < size and y < base < y + h


@pytest.mark.parametrize("hour, minute, angle", [(9, 5, 272.5), (3, 0, 90), (15, 20, 100)])
def test_the_clock_shows_the_time_it_is_given(hour: int, minute: int, angle: float) -> None:
    paper = Print()
    fl.clock(paper, 0, 0, 100, hour, minute)
    hands = [s for s in _shapes(paper, fl.HALL) if len(s) == 4 and any(math.hypot(*p) < 20 for p in s)]
    tips = [max(s, key=lambda p: math.hypot(*p)) for s in hands]
    short = min(tips, key=lambda p: math.hypot(*p))
    assert (math.degrees(math.atan2(short[0], -short[1])) - angle + 180) % 360 - 180 == pytest.approx(0, abs=8)


@pytest.mark.parametrize("draw", [
    lambda p: fl.strips(p, (1,), (0, 0, 800, 600)), lambda p: fl.strips(p, (1, 900), (0, 0, 800, 600)), lambda p: fl.strips(p, (1, 2), (0, 0, 100, 600)),
    lambda p: fl.wall(p, 0, (0, 0, 800, 600)), lambda p: fl.wall(p, 101, (0, 0, 800, 600)), lambda p: fl.wall(p, 5, (0, 0, 800, 600), lit=(6,)), lambda p: fl.wall(p, 100, (0, 0, 160, 160)),
    lambda p: fl.table(p, 7, (100, 200), (0, 0, 800, 600)), lambda p: fl.table(p, 3, (500, 500), (0, 0, 800, 600)), lambda p: fl.table(p, 6, (100, 200), (0, 0, 800, 200)),
    lambda p: fl.flaps(p, 0, 0, 100, 13), lambda p: fl.clock(p, 0, 0, 100, 25, 0),
])
def test_impossible_boards_are_explained(draw) -> None:
    with pytest.raises(fl.FlapError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_strips_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="flapstrips", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


def test_a_departure_is_whole_text_on_its_row() -> None:
    rows = [{"time": "09:05", "name": "先立项目", "state": "正点"}, {"time": "10:10", "name": "试跑两城"}]
    words = {w.text: (float(w.get("y")), w.get("fill")) for w in ET.fromstring(_render(material="flaptable", focus=1, items=rows)).iter("text")}
    assert set(words) == {"09:05", "先立项目", "正点", "10:10", "试跑两城"}
    assert words["09:05"][0] == words["先立项目"][0] < words["10:10"][0] and words["09:05"][1] == fl.YELLOW != words["10:10"][1]


@pytest.mark.parametrize("raw", [
    {"material": "flapwall"}, {"material": "flapwall", "count": 0}, {"material": "flapwall", "count": 101}, {"material": "flapwall", "count": True}, {"material": "flapwall", "count": 5, "lit": 6}, {"material": "flapwall", "count": 90, "box": [0, 0, 150, 150]},
    {"material": "flapstrips"}, {"material": "flapstrips", "items": _items(3)}, {"material": "flapstrips", "items": _items(1, 200)}, {"material": "flapstrips", "items": _items(2, 3), "focus": 3}, {"material": "flapstrips", "items": _items(12345678, 23456789), "box": [0, 0, 400, 400]},
    {"material": "flaptable"}, {"material": "flaptable", "items": ["甲", "乙"]}, {"material": "flaptable", "items": [{"time": "甲", "name": "一"}]}, {"material": "flaptable", "items": [{"time": "甲", "name": ""}, {"time": "乙", "name": "二"}]},
    {"material": "flaptable", "items": [{"time": "甲", "name": "一"}, {"time": "乙", "name": "二"}], "focus": 0}, {"material": "flaptable", "items": [{"time": "甲", "name": "一个特别特别特别特别长的名字"}, {"time": "乙", "name": "二"}], "box": [0, 0, 400, 300]}, {"material": "flaptable", "items": [{"time": "甲", "name": "一"}] * 6, "box": [0, 0, 800, 200]},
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
        if e.get("fill") in {fl.YELLOW}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.17 * 1280 * 720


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
    board = {"deck": "flapboard", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_flapboard_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 850 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(fl.CREAM, fl.TOP) >= 7 and contrast(fl.YELLOW, fl.TOP) >= 4.5
    assert contrast(fl.HALL, fl.SUN) >= 7
    assert contrast(fl.HALL, "#DCD3C0") >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一个新产品的发布时刻表", "高铁站改造的半年", "下半年版本排期", "把上线计划重排一遍", "A launch schedule for the spring release"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "flapboard"


def test_does_not_push_others_aside() -> None:
    assert "flapboard" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "flapboard" not in _rank(**facts)[:5]
