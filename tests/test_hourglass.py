"""M32: the hourglass style: one layer of sand is one share, every layer has the same area, and nothing is lost on the way down."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import hourglass_shapes as hs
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
PAGES = REFERENCES / "exemplars/hourglass"
CASE = ROOT / "evals/m14/hourglass/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/hourglass.json").read_text("utf-8"))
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


@pytest.mark.parametrize("share", [1 / 11, 0.1, 0.3, 0.5, 0.7, 10 / 11, 1])
@pytest.mark.parametrize("kind", ["pile", "bowl"])
def test_the_same_share_takes_the_same_area_above_and_below(kind: str, share: float) -> None:
    shape = getattr(hs, kind)(hs.level(kind, share))
    assert hs.area(shape) / hs.total() == pytest.approx(share, abs=1e-4)


def test_the_sand_never_leaves_the_glass() -> None:
    for kind in ("pile", "bowl"):
        for x, y in getattr(hs, kind)(hs.level(kind, 1)):
            assert abs(x) <= hs.ri(y) + 1.5 and (kind == "bowl") == (y <= hs.NECK)
    assert all(3 <= hs.ri(y) < hs.ro(y) for y in range(hs.BASE[-1], hs.BASE[1]))


@pytest.mark.parametrize("parts, left", [(10, 3), (11, 10), (4, 0), (4, 4), (30, 8), (1, 1)])
def test_every_layer_is_there(parts: int, left: int) -> None:
    paper = Print()
    hs.hourglass(paper, 300, 620, 590, parts=parts, left=left, detail=0, runs=False)
    above, below = _shapes(paper, hs.TEAL) + _shapes(paper, hs.TEAL2), _shapes(paper, hs.IVORY) + _shapes(paper, hs.IVORY2)
    assert len(above) == left and len(below) == parts - left
    areas = sorted(hs.area(s) for s in above)
    assert areas == pytest.approx([hs.total() * (i + 1) / parts for i in range(left)], rel=0.02)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 300 - 216 and x1 <= 300 + 216 and y0 >= 620 - 607 and y1 <= 620 + 42


def test_a_glass_on_its_side_stands_still_and_lies_level() -> None:
    paper = Print()
    hs.lying(paper, 100, 600, 590, parts=10, left=3)
    for color, count in ((hs.TEAL, 2), (hs.TEAL2, 1), (hs.IVORY, 4), (hs.IVORY2, 3)):
        assert len(_shapes(paper, color)) == count
    top = _shapes(paper, hs.TEAL)[0]
    high = min(y for _, y in top)
    assert sum(abs(y - high) < 0.3 for _, y in top) >= 2
    assert _bounds(_shapes(paper))[2] > 640


@pytest.mark.parametrize("values, each", [((2, 1.5, 1, 0.5), 0.5), ((11000, 5400), 1000), ((3, 5, 2, 4, 3, 6, 0), None)])
def test_sand_stands_as_high_as_its_number(values: tuple[float, ...], each: float | None) -> None:
    paper = Print()
    spots = hs.tubes(paper, values, (40, 100, 1200, 520), focus=1, each=each)
    assert len({round(y, 3) for _, y in spots}) == 1 and min(y for _, y in spots) >= 100
    step, foot, high = 1200 / len(values), {}, {}
    for color in (hs.TEAL, hs.TEAL2, hs.IVORY, hs.IVORY2):
        for shape in _shapes(paper, color):
            i = int((shape[0][0] - 40) // step)
            foot[i] = max(foot.get(i, 0), shape[0][1])
            high[i] = min(high.get(i, 999), shape[-1][1])
    tall = {i: foot[i] - high[i] for i in foot}
    assert len(tall) == sum(v > 0 for v in values)
    assert [tall[i] / tall[values.index(max(values))] for i in tall] == pytest.approx([values[i] / max(values) for i in tall])


@pytest.mark.parametrize("count, first", [(46, 10), (1, 0), (91, 91), (9, 4), (45, 0)])
def test_a_grain_is_one(count: int, first: int) -> None:
    paper = Print()
    assert hs.grains(paper, count, (100, 50, 600, 600), first=first) == count
    assert len(_shapes(paper, hs.TEAL)) == count - first and len(_shapes(paper, hs.IVORY)) == first
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 701 and y0 >= 49 and y1 <= 651


def test_the_pages_count_what_they_say() -> None:
    count = lambda color: sum(e.get("d").count("M") for e in ET.parse(CASE / "05_sync.svg").getroot().iter(f"{SVG}path") if e.get("fill") == color)  # noqa: E731
    assert (count(hs.IVORY2_D), count(hs.TEAL_D)) == (10, 36)


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_a_glass_runs_out_after_the_other(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = hs.steps(paper, steps, (60, 100, 1160, 420), focus=focus)
    cell = 1160 / steps
    assert [x for x, _ in spots] == pytest.approx([60 + cell * (i + 0.5) for i in range(steps)])
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 58 and right <= 1222 and top >= 98 and bottom <= 522
    done = steps if focus is None else focus - 1
    assert len(_shapes(paper, hs.IVORY)) == done * 2 + (focus is not None)


@pytest.mark.parametrize("draw", [
    lambda p: hs.hourglass(p, 0, 0, 400, parts=0, left=0), lambda p: hs.hourglass(p, 0, 0, 400, parts=31, left=1), lambda p: hs.hourglass(p, 0, 0, 400, parts=5, left=6), lambda p: hs.run(p, 5, 1, (0, 0, 800, 90)),
    lambda p: hs.tubes(p, (1,), (0, 0, 800, 600)), lambda p: hs.tubes(p, (0, 0), (0, 0, 800, 600)), lambda p: hs.tubes(p, (1, 2), (0, 0, 80, 600)), lambda p: hs.tubes(p, (1, 200), (0, 0, 800, 600), each=1),
    lambda p: hs.steps(p, 1, (0, 0, 800, 300)), lambda p: hs.steps(p, 7, (0, 0, 800, 300)), lambda p: hs.steps(p, 3, (0, 0, 800, 60)), lambda p: hs.steps(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: hs.grains(p, 0, (0, 0, 300, 300)), lambda p: hs.grains(p, 5, (0, 0, 300, 300), first=6), lambda p: hs.grains(p, 90, (0, 0, 60, 60)),
])
def test_impossible_sand_is_explained(draw) -> None:
    with pytest.raises(hs.HourglassError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_glasses_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="sandtubes", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "sandglass"}, {"material": "sandglass", "count": 0}, {"material": "sandglass", "count": 31}, {"material": "sandglass", "count": True}, {"material": "sandglass", "count": 5, "lit": 6}, {"material": "sandglass", "count": 9, "box": [0, 0, 90, 90]},
    {"material": "sandtubes"}, {"material": "sandtubes", "items": _items(3)}, {"material": "sandtubes", "items": _items(2, 3), "focus": 3}, {"material": "sandtubes", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "sandsteps"}, {"material": "sandsteps", "items": ["甲"]}, {"material": "sandsteps", "items": ["甲", ""]}, {"material": "sandsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "sandsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "sandsteps", "items": ["甲", "乙"], "box": [0, 0, 500, 110]},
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
        if e.get("fill") in {"#0B4F4E"}:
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
    board = {"deck": "hourglass", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_hourglass_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 760 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(hs.INK, hs.WALL) >= 7
    assert contrast(hs.ACCENT, hs.WALL) >= 4.5 and contrast(hs.ACCENT, hs.IVORY) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["十周的项目，最后三周怎么排", "工期来不及了，砍哪些", "截止日前的一个月", "给新人讲时间管理", "Running out of time: weeks left before the deadline"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "hourglass"


def test_does_not_push_others_aside() -> None:
    assert "hourglass" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "hourglass" not in _rank(**facts)[:5]
