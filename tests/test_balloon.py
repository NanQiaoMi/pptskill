"""M32: the balloon style: a sack of sand less is a piece of rope higher, and what was thrown out lies on the ground."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import balloon_shapes as bn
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
PAGES = REFERENCES / "exemplars/balloon"
CASE = ROOT / "evals/m14/balloon/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/balloon.json").read_text("utf-8"))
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


def _baskets(paper: Print) -> list[tuple[float, float]]:
    """The middle and the bottom of each basket, from left to right."""
    out = []
    for q in _shapes(paper, bn.WICKER):
        x0, _, x1, y1 = _bounds([q])
        out.append(((x0 + x1) / 2, y1))
    return sorted(out)


def test_it_rises_one_piece_for_each_sack() -> None:
    assert [bn.height(2, n) for n in range(4)] == [0, 76, 152, 228]
    for off in range(7):
        paper = Print()
        bn.balloon(paper, 300, 700, 0.5, dropped=off)
        (_, low), = _baskets(paper)
        assert 700 - low == pytest.approx(off * bn.STEP * 0.5, abs=0.01)
        assert len(_shapes(paper, bn.SACK)) == 6 - off


@pytest.mark.parametrize("values, cell", [((5, 4, 2, 1, 0), 1), ((11000, 5400), 1000), ((3, 5, 2, 4, 3, 6, 0), None), ((70, 64), None)])
def test_a_basket_is_as_high_as_its_number(values: tuple[float, ...], cell: float | None) -> None:
    paper = Print()
    spots = bn.climb(paper, values, (40, 100, 1200, 520), focus=1, cell=cell)
    highs = [610 - low for _, low in _baskets(paper)]
    assert [h / max(highs) for h in highs] == pytest.approx([v / max(values) for v in values], abs=0.004)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 39 and x1 <= 1241 and y0 >= 98 and y1 <= 621
    assert min(y for _, y in spots) == pytest.approx(y0, abs=2)


def test_the_rope_is_counted_from_the_ground() -> None:
    paper = Print()
    bn.balloon(paper, 300, 700, 1, high=250, cell=100, slots=0, detail=1)
    rope = [_bounds([q]) for q in _shapes(paper, bn.RED, bn.TEAL) if _bounds([q])[2] - _bounds([q])[0] < 16 and _bounds([q])[1] > 445]
    assert sorted(b[3] - b[1] for b in rope) == pytest.approx([50, 100, 100], abs=2)


@pytest.mark.parametrize("count, left", [(6, 3), (12, 3), (12, 12), (1, 0), (3, 3), (7, 0)])
def test_no_sack_is_lost(count: int, left: int) -> None:
    paper = Print()
    bn.ballast(paper, count, left, (40, 60, 1200, 600))
    assert len(_shapes(paper, bn.SACK)) == count
    (mid, low), = _baskets(paper)
    aboard = [q for q in _shapes(paper, bn.SACK) if abs(_bounds([q])[0] - mid) < 90 and _bounds([q])[3] <= low + 10]
    assert len(aboard) == left
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 38 and x1 <= 1242 and y0 >= 58 and y1 <= 662


@pytest.mark.parametrize("count, first", [(46, 10), (1, 0), (78, 78), (9, 4), (45, 0)])
def test_a_sack_is_one(count: int, first: int) -> None:
    paper = Print()
    assert bn.pile(paper, count, (100, 50, 640, 620), first=first) == count
    assert len(_shapes(paper, bn.RED)) == count - first + first  # a red sack, or the red cord of a pale one
    assert len(_shapes(paper, bn.SACK)) == first
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 741 and y0 >= 49 and y1 <= 671


def test_the_pages_count_what_they_say() -> None:
    count = lambda page, color: sum(e.get("d").count("M") for e in ET.parse(page).getroot().iter(f"{SVG}path") if e.get("fill") == color)  # noqa: E731
    assert (count(CASE / "05_sync.svg", bn.SACK), count(CASE / "05_sync.svg", bn.RED)) == (10, 46)
    assert count(CASE / "06_todo.svg", bn.SACK) == 24 and count(CASE / "07_close.svg", bn.SACK) == 4 + 4  # and those of the balloon far away
    assert count(PAGES / "two-column-compare.svg", bn.SACK) == 12 and count(PAGES / "section-break.svg", bn.SACK) == 6


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_every_step_is_one_sack_lighter(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = bn.steps(paper, steps, (60, 100, 1160, 420), focus=focus)
    cell = 1160 / steps
    assert [x for x, _ in spots] == pytest.approx([60 + cell * (i + 0.5) for i in range(steps)])
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 58 and right <= 1222 and top >= 98 and bottom <= 522
    done = focus or steps
    highs = [510 - low for _, low in _baskets(paper)]
    assert highs == pytest.approx([highs[0] * (i + 1) if i < done else 0 for i in range(steps)], abs=0.05) and highs[0] > 5
    assert len(_shapes(paper, bn.SACK)) == sum(steps - (i + 1 if i < done else 0) for i in range(steps))


@pytest.mark.parametrize("draw", [
    lambda p: bn.climb(p, (1,), (0, 0, 800, 600)), lambda p: bn.climb(p, (0, 0), (0, 0, 800, 600)), lambda p: bn.climb(p, (1, 2), (0, 0, 80, 600)), lambda p: bn.climb(p, (1, 200), (0, 0, 800, 600), cell=1),
    lambda p: bn.steps(p, 1, (0, 0, 800, 300)), lambda p: bn.steps(p, 7, (0, 0, 800, 300)), lambda p: bn.steps(p, 3, (0, 0, 800, 60)), lambda p: bn.steps(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: bn.ballast(p, 0, 0, (0, 0, 800, 600)), lambda p: bn.ballast(p, 13, 5, (0, 0, 800, 600)), lambda p: bn.ballast(p, 5, 6, (0, 0, 800, 600)), lambda p: bn.ballast(p, 5, 5, (0, 0, 90, 90)),
    lambda p: bn.pile(p, 0, (0, 0, 300, 300)), lambda p: bn.pile(p, 5, (0, 0, 300, 300), first=6), lambda p: bn.pile(p, 70, (0, 0, 90, 90)),
])
def test_impossible_flights_are_explained(draw) -> None:
    with pytest.raises(bn.BalloonError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_balloons_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="balloonclimb", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "ballast"}, {"material": "ballast", "count": 0}, {"material": "ballast", "count": 13}, {"material": "ballast", "count": True}, {"material": "ballast", "count": 5, "lit": 6}, {"material": "ballast", "count": 9, "box": [0, 0, 90, 90]},
    {"material": "balloonclimb"}, {"material": "balloonclimb", "items": _items(3)}, {"material": "balloonclimb", "items": _items(2, 3), "focus": 3}, {"material": "balloonclimb", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "balloonsteps"}, {"material": "balloonsteps", "items": ["甲"]}, {"material": "balloonsteps", "items": ["甲", ""]}, {"material": "balloonsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "balloonsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "balloonsteps", "items": ["甲", "乙"], "box": [0, 0, 500, 110]},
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
        if e.get("fill") in {"#B52B15"}:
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
    board = {"deck": "balloon", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_balloon_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 700 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert all(contrast(c, sky) >= 4.5 for c in (bn.INK, bn.ACCENT) for sky in bn.SKY[:2])
    assert contrast(bn.INK, bn.FIELD_L) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["六件老事，今年停掉三件", "给团队减负，轻装上阵", "断舍离：砍掉哪些功能", "Doing less: letting go of old projects"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "balloon"


def test_does_not_push_others_aside() -> None:
    assert "balloon" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "balloon" not in _rank(**facts)[:5]
