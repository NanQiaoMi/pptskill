"""M33: the dolls style: open one and the next is inside, a size smaller."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import dolls_shapes as dl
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
PAGES = REFERENCES / "exemplars/dolls"
CASE = ROOT / "evals/m14/dolls/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/dolls.json").read_text("utf-8"))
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

SCARF = [coat[2] for coat in dl.COATS]


def _count(root, color: str) -> int:
    """Every doll has one apron; it is drawn first in the colour of its scarf, then in cream: count the cream ones."""
    return sum(e.get("d").count("M") for e in root.iter(f"{SVG}path") if e.get("fill") == color)


@pytest.mark.parametrize("coat", range(5))
@pytest.mark.parametrize("h", [60, 129, 240, 640])
def test_a_doll_is_exactly_as_tall_as_it_says(coat: int, h: float) -> None:
    paper = Print()
    dl.doll(paper, 500, 700, h, coat)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert y1 == pytest.approx(700, abs=0.1) and y1 - y0 == pytest.approx(h, rel=0.01)
    assert x1 - x0 == pytest.approx(dl.WIDE * h, rel=0.03)


def test_the_two_halves_make_one_doll() -> None:
    """The lid stands on its rim: lifted back on the lower half it ends where the whole doll ends."""
    top, low = Print(), Print()
    dl.lid(top, 0, 0, 400)
    dl.opened(low, 0, 0, 400, inside=None)
    assert _bounds(_shapes(top))[1] == pytest.approx(-400 * (1 - dl.CUT), abs=2)
    assert -_bounds(_shapes(low))[1] == pytest.approx(400 * (dl.CUT + dl.WAIST * 0.17), abs=2)
    assert _bounds(_shapes(top))[2] == pytest.approx(_bounds(_shapes(low))[2], rel=0.03)


@pytest.mark.parametrize("values", [(120, 76, 52, 30), (11000, 5400), (3, 5, 2, 4, 3, 6, 1), (70, 64)])
def test_heights_follow_the_numbers(values: tuple[float, ...]) -> None:
    paper = Print()
    spots = dl.line_up(paper, values, (40, 100, 1200, 520), focus=1, shadow=None)
    highs = [614 - top for _, top in spots]
    assert [h / highs[0] for h in highs] == pytest.approx([v / values[0] for v in values])
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 39 and x1 <= 1241 and y0 >= 99 and y1 <= 621


@pytest.mark.parametrize("count, lit", [(46, 10), (1, 0), (80, 80), (9, 4), (2, 1)])
def test_one_doll_is_one(count: int, lit: int) -> None:
    paper = Print()
    dl.crowd(paper, count, lit, (100, 50, 640, 620))
    mouths = _shapes(paper, "#D4283C")
    assert len(mouths) == count
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 741 and y0 >= 49 and y1 <= 671


def test_the_pages_count_what_they_say() -> None:
    page = lambda name: ET.parse(name).getroot()  # noqa: E731
    assert _count(page(CASE / "05_sync.svg"), "#D4283C") == 46
    assert _count(page(CASE / "06_todo.svg"), "#D4283C") == 4 + 2 + 2 + 5 + 6
    assert _count(page(PAGES / "cover-hero.svg"), "#D4283C") == 5 and _count(page(PAGES / "big-kpi.svg"), "#D4283C") == 5


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_every_step_is_a_size_smaller(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = dl.opens(paper, steps, (60, 100, 1160, 420), focus=focus, shadow=None)
    cell = 1160 / steps
    assert [x for x, _ in spots] == pytest.approx([60 + cell * (i + 0.5) for i in range(steps)])
    highs = [514 - y for _, y in spots]
    assert [b / a for a, b in zip(highs, highs[1:])] == pytest.approx([0.86] * (steps - 1))
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 59 and x1 <= 1221 and y0 >= 99 and y1 <= 521


@pytest.mark.parametrize("draw", [
    lambda p: dl.line_up(p, (1,), (0, 0, 800, 600)), lambda p: dl.line_up(p, (0, 2), (0, 0, 800, 600)), lambda p: dl.line_up(p, (1, 2), (0, 0, 60, 600)), lambda p: dl.line_up(p, (1, 200), (0, 0, 800, 600)),
    lambda p: dl.opens(p, 1, (0, 0, 800, 300)), lambda p: dl.opens(p, 7, (0, 0, 800, 300)), lambda p: dl.opens(p, 3, (0, 0, 800, 40)), lambda p: dl.opens(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: dl.crowd(p, 0, 0, (0, 0, 800, 600)), lambda p: dl.crowd(p, 81, 5, (0, 0, 800, 600)), lambda p: dl.crowd(p, 5, 6, (0, 0, 800, 600)), lambda p: dl.crowd(p, 60, 0, (0, 0, 90, 90)),
])
def test_impossible_drawings_are_explained(draw) -> None:
    with pytest.raises(dl.DollsError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_every_number_has_its_name_and_one_is_marked() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="dollrow", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "dollcount"}, {"material": "dollcount", "count": 0}, {"material": "dollcount", "count": 101}, {"material": "dollcount", "count": True}, {"material": "dollcount", "count": 5, "lit": 6}, {"material": "dollcount", "count": 9, "box": [0, 0, 40, 40]},
    {"material": "dollrow"}, {"material": "dollrow", "items": _items(3)}, {"material": "dollrow", "items": _items(2, 3), "focus": 3}, {"material": "dollrow", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "dollsteps"}, {"material": "dollsteps", "items": ["甲"]}, {"material": "dollsteps", "items": ["甲", ""]}, {"material": "dollsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "dollsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "dollsteps", "items": ["甲", "乙"], "box": [0, 0, 200, 70]},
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
        if e.get("fill") in {"#9C0F27"}:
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
    board = {"deck": "dolls", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_dolls_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 640 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert all(contrast(c, wall) >= 4.5 for c in (dl.INK, dl.WINE) for wall in (dl.PINK, dl.CREAM))
    assert contrast(dl.INK, dl.FLOOR) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["用户为什么流失：一层一层追根问底", "三百张退货单的原因分析", "五个为什么：问到底", "Dig deeper: what lies under a complaint, layer by layer"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "dolls"


def test_does_not_push_others_aside() -> None:
    assert "dolls" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "dolls" not in _rank(**facts)[:5]
