"""M37: the kangaroo style: every jump is exactly as long as it says."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import kangaroo_shapes as kg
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
PAGES = REFERENCES / "exemplars/kangaroo"
CASE = ROOT / "evals/m14/kangaroo/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/kangaroo.json").read_text("utf-8"))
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


def test_every_jump_is_as_long_as_it_says() -> None:
    paper = Print()
    lands = kg.arcs(paper, 70, 602, [102, 204, 306, 408])
    assert lands == [70, 172, 376, 682, 1090]
    dots = [((a + c) / 2, (b + d) / 2) for a, b, c, d in map(lambda q: _bounds([q]), _shapes(paper))]
    tops = [min(y for x, y in dots if a < x < b) for a, b in zip(lands, lands[1:])]
    assert all(602 - top == pytest.approx(long * 0.38, rel=0.12) for top, long in zip(tops, (102, 204, 306, 408)))
    hidden = Print()
    kg.arcs(hidden, 70, 602, [102, 204, 306, 408], hide=(700, 980))
    assert 0 < len(_shapes(hidden)) < len(dots)


@pytest.mark.parametrize("k", [0.2, 1, 2])
def test_its_toes_are_as_high_as_it_says(k: float) -> None:
    for plain in (None, kg.SAGE):
        paper = Print()
        kg.kangaroo(paper, 700, 900, k, plain=plain)
        x0, y0, x1, y1 = _bounds(_shapes(paper))
        assert y1 == pytest.approx(900, abs=8 * k) and y0 == pytest.approx(900 - kg.TALL * k, abs=12 * k) and x1 - x0 == pytest.approx(kg.LONG * k, abs=14 * k)


@pytest.mark.parametrize("values", [(1, 2, 3, 4), (11000, 5400), (3, 5, 2, 4, 3, 6, 2), (70, 64)])
def test_each_one_has_jumped_as_high_as_its_number(values: tuple[float, ...]) -> None:
    paper = Print()
    spots = kg.leaps(paper, values, (40, 100, 1200, 520), focus=1)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 39 and x1 <= 1241 and y0 >= 99 and y1 <= 620.5
    k = min(1200 / len(values) * 0.9 / kg.LONG, 520 * 0.46 / kg.TALL)
    high = [594 - top - 456 * k for _, top in spots]
    assert [v / max(high) for v in high] == pytest.approx([v / max(values) for v in values])


@pytest.mark.parametrize("count, lit, across", [(30, 26, 5), (1, 0, None), (1, 1, None), (100, 100, None), (9, 4, None), (46, 10, 7)])
def test_as_many_count_as_it_says(count: int, lit: int, across: int | None, monkeypatch) -> None:
    paper = Print()
    spots = kg.mob(paper, count, lit, (100, 50, 800, 620), across=across)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 901 and y0 >= 49 and y1 <= 671 and len(set(spots)) == count
    calls = []
    monkeypatch.setattr(kg, "kangaroo", lambda paper, x, foot, k, plain: calls.append(plain is None))
    kg.mob(Print(), count, lit, (100, 50, 800, 620), across=across)
    assert calls == [True] * lit + [False] * (count - lit)


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_it_is_at_the_step_that_matters(steps: int, focus: int | None, monkeypatch) -> None:
    paper = Print()
    spots = kg.bounds(paper, steps, (60, 100, 1160, 420), focus=focus)
    assert [x for x, _ in spots] == pytest.approx([60 + 1160 / steps * (i + 0.5) for i in range(steps)])
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 59 and x1 <= 1221 and y0 >= 99 and y1 <= 521.5
    jumps, faint = [], []
    monkeypatch.setattr(kg, "kangaroo", lambda paper, x, foot, k: jumps.append(x - 62 * k))
    monkeypatch.setattr(kg, "arcs", lambda paper, x, foot, lengths, color, high: faint.append(color == kg.SAGE))
    kg.bounds(Print(), steps, (60, 100, 1160, 420), focus=focus)
    now = focus or steps
    assert jumps == pytest.approx([spots[now - 1][0]]) and faint == [False] * (now - 1) + [True] * (steps - now)


@pytest.mark.parametrize("draw", [
    lambda p: kg.leaps(p, (1,), (0, 0, 800, 600)), lambda p: kg.leaps(p, (0, 2), (0, 0, 800, 600)), lambda p: kg.leaps(p, (1, 2), (0, 0, 40, 600)), lambda p: kg.leaps(p, (1, 900), (0, 0, 800, 600)),
    lambda p: kg.bounds(p, 1, (0, 0, 800, 300)), lambda p: kg.bounds(p, 7, (0, 0, 800, 300)), lambda p: kg.bounds(p, 3, (0, 0, 800, 50)), lambda p: kg.bounds(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: kg.mob(p, 0, 0, (0, 0, 800, 600)), lambda p: kg.mob(p, 101, 5, (0, 0, 800, 600)), lambda p: kg.mob(p, 5, 6, (0, 0, 800, 600)), lambda p: kg.mob(p, 60, 0, (0, 0, 90, 90)),
])
def test_impossible_drawings_are_explained(draw) -> None:
    with pytest.raises(kg.KangarooError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_every_number_has_its_name_and_one_is_marked() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="leaprow", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "kangaroocount"}, {"material": "kangaroocount", "count": 0}, {"material": "kangaroocount", "count": 101}, {"material": "kangaroocount", "count": True}, {"material": "kangaroocount", "count": 5, "lit": 6}, {"material": "kangaroocount", "count": 9, "box": [0, 0, 40, 40]},
    {"material": "leaprow"}, {"material": "leaprow", "items": _items(3)}, {"material": "leaprow", "items": _items(2, 3), "focus": 3}, {"material": "leaprow", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "hopsteps"}, {"material": "hopsteps", "items": ["甲"]}, {"material": "hopsteps", "items": ["甲", ""]}, {"material": "hopsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "hopsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "hopsteps", "items": ["甲", "乙"], "box": [0, 0, 200, 70]},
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
        if e.get("fill") in {"#FFE36E"}:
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
    board = {"deck": "kangaroo", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_kangaroo_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 640 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert all(contrast(c, ground) >= 4.5 for c in (kg.WHITE, kg.SUN) for ground in (kg.GRASS, kg.SHADE))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一跳比一跳远：四个季度", "业绩翻番的一年", "先蓄力，再跳得更远", "The big leap: four quarters"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "kangaroo"


def test_does_not_push_others_aside() -> None:
    assert "kangaroo" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "kangaroo" not in _rank(**facts)[:5]
