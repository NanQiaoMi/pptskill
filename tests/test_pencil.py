"""M32: the pencil style: as long as what is left, and one turn of the shaving is a tenth that has been used."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import pencil_shapes as ps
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
PAGES = REFERENCES / "exemplars/pencil"
CASE = ROOT / "evals/m14/pencil/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/pencil.json").read_text("utf-8"))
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


def _long(paper: Print, *colors: str) -> float:
    left, _, right, _ = _bounds(_shapes(paper, *colors))
    return right - left


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("long", [1000, 580, 371, 232, 120, 40])
@pytest.mark.parametrize("eraser", [True, False])
def test_a_pencil_is_exactly_as_long_as_it_is_told(long: float, eraser: bool) -> None:
    paper = Print()
    ps.pencil(paper, (100, 300), 0, long, eraser=eraser)
    left, _, right, _ = _bounds(_shapes(paper))
    assert left == pytest.approx(100, abs=1.5) and right == pytest.approx(100 + long, abs=long * 0.012 + 1)


@pytest.mark.parametrize("tilt", [0, 0.4, math.pi / 2, -math.pi / 2, 2.6, math.pi])
def test_the_light_is_always_above_or_to_the_left(tilt: float) -> None:
    d = ps.Rod(Print(), (0, 0), tilt, 50)
    (x0, y0), (x1, y1) = d.flat(100, -50), d.flat(100, 50)
    assert 0.5 * (x1 - x0) + 0.85 * (y1 - y0) > 0
    assert math.dist((0, 0), ps.end_of((0, 0), tilt, 80)) == pytest.approx(80)
    assert ps.tip_of(ps.end_of((7, 9), tilt, 80), tilt, 80) == pytest.approx((7, 9))


@pytest.mark.parametrize("count, left", [(10, 5), (100, 47), (100, 8), (3, 2), (30, 0), (12, 12)])
def test_what_is_left_and_what_is_used_make_up_the_whole(count: int, left: int) -> None:
    paper = Print()
    point, _, r = ps.run(paper, count, left, (40, 100, 1200, 320))
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    whole = 1200 - 26
    assert (48 + whole - point) / whole == pytest.approx(left / count)
    assert x0 >= 30 and x1 <= 1250 and y0 >= 95 and y1 <= 425
    turns = sum(len(q) for c, q in paper.layers if c == ps.mix(ps.mix(ps.RED, ps.DK, 0.34), ps.LT, 0.15))
    assert turns == (max(1, round(10 * (1 - left / count))) if left < count else 0)


@pytest.mark.parametrize("values, full", [((80, 50, 32, 20), 100), ((11000, 5400), None), ((3, 5, 2, 4, 3, 6, 0), None)])
def test_a_standing_pencil_is_as_long_as_its_number(values: tuple[float, ...], full: float | None) -> None:
    spots = ps.bars(Print(), values, (40, 100, 1200, 520), full=full)
    foot = 617
    long = [foot - y for _, y in spots]
    top = max(long) / max(values)
    assert long == pytest.approx([v * top for v in values])
    assert [round(b[0] - a[0]) for a, b in zip(spots, spots[1:])] == [round(1200 / len(values))] * (len(values) - 1)


@pytest.mark.parametrize("count, first", [(46, 10), (5, 0), (1, 1), (33, 33)])
def test_a_stroke_is_one(count: int, first: int) -> None:
    paper = Print()
    ps.tally(paper, count, (0, 0, 600, 600), first=first)
    assert len(_shapes(paper, ps.BRICK)) == count - first and len(_shapes(paper, ps.LINE)) == first
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 0 and y0 >= 0 and x1 <= 600 and y1 <= 600


def test_the_pages_count_what_they_say() -> None:
    fills = lambda page: {e.get("fill"): e.get("d").count("M") for e in ET.parse(page).getroot().iter(f"{SVG}path")}  # noqa: E731
    marks = fills(CASE / "05_sync.svg")
    assert marks[ps.LINE] == 10 and marks[ps.BRICK] == 36
    assert ps.LINE in fills(PAGES / "cover-hero.svg") and ps.LINE not in fills(PAGES / "closing-cta.svg")


def test_what_leaves_the_page_is_cut_off() -> None:
    paper = Print()
    ps.pencil(ps.Trimmed(paper), (900, 200), 0.6, 900)
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 0 and top >= -0.01 and right <= 1280.01 and bottom <= 720.01


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_the_point_rests_on_the_step(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = ps.steps(paper, steps, (60, 100, 1160, 420), focus=focus)
    cell = 1160 / steps
    assert [x for x, _ in spots] == pytest.approx([60 + cell * (i + 0.5) for i in range(steps)])
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 58 and right <= 1222 and top >= 98 and bottom <= 522
    assert len(_shapes(paper, ps.PAPER)) == steps - (focus or steps)  # the rings that are not reached


@pytest.mark.parametrize("draw", [
    lambda p: ps.run(p, 0, 0, (0, 0, 800, 300)), lambda p: ps.run(p, 101, 1, (0, 0, 800, 300)), lambda p: ps.run(p, 5, 6, (0, 0, 800, 300)), lambda p: ps.run(p, 5, 1, (0, 0, 800, 40)),
    lambda p: ps.bars(p, (1,), (0, 0, 800, 600)), lambda p: ps.bars(p, (0, 0), (0, 0, 800, 600)), lambda p: ps.bars(p, (1, 2), (0, 0, 80, 600)), lambda p: ps.bars(p, (1, 2), (0, 0, 800, 600), full=1),
    lambda p: ps.steps(p, 1, (0, 0, 800, 300)), lambda p: ps.steps(p, 7, (0, 0, 800, 300)), lambda p: ps.steps(p, 3, (0, 0, 800, 80)), lambda p: ps.steps(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: ps.tally(p, 0, (0, 0, 300, 300)), lambda p: ps.tally(p, 5, (0, 0, 300, 300), first=6), lambda p: ps.tally(p, 90, (0, 0, 60, 60)),
])
def test_impossible_pencils_are_explained(draw) -> None:
    with pytest.raises(ps.PencilError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_pencils_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="pencilbars", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "pencilrun"}, {"material": "pencilrun", "count": 0}, {"material": "pencilrun", "count": 101}, {"material": "pencilrun", "count": True}, {"material": "pencilrun", "count": 5, "lit": 6}, {"material": "pencilrun", "count": 9, "box": [0, 0, 90, 90]},
    {"material": "pencilbars"}, {"material": "pencilbars", "items": _items(3)}, {"material": "pencilbars", "items": _items(2, 3), "focus": 3}, {"material": "pencilbars", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "pencilsteps"}, {"material": "pencilsteps", "items": ["甲"]}, {"material": "pencilsteps", "items": ["甲", ""]}, {"material": "pencilsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "pencilsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "pencilsteps", "items": ["甲", "乙"], "box": [0, 0, 500, 110]},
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
        if e.get("fill") in {"#C42C16"}:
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
    board = {"deck": "pencil", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_pencil_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 700 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(ps.INK, ps.PAPER) >= 7
    assert contrast(ps.BRICK, ps.PAPER) >= 4.5 and contrast(ps.BRICK, ps.WHITE) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["上半年额度，用到哪儿了", "年假还剩多少，怎么用", "一堂美术课的铅笔练习", "省着点用：流量配额盘点", "How much is left: quota for the second half"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "pencil"


def test_does_not_push_others_aside() -> None:
    assert "pencil" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "pencil" not in _rank(**facts)[:5]
