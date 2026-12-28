"""M32: the archery style: one arrow is one try, how many rings off it sits is how far off it was, and the ones that missed are in the grass."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import archery_shapes as ar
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
PAGES = REFERENCES / "exemplars/archery"
CASE = ROOT / "evals/m14/archery/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/archery.json").read_text("utf-8"))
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

HOLE, TIP = "#1A120C", "#5C6670"  # there is one of the first where an arrow sits in a target, one of the second for each arrow in the grass


def _centres(paper: Print, color: str) -> list[tuple[float, float]]:
    return [(sum(x for x, _ in q) / len(q), sum(y for _, y in q) / len(q)) for q in _shapes(paper, color)]


def test_an_arrow_sits_as_many_rings_off_as_it_was() -> None:
    paper, shots = Print(), [(0.5, 320), (1.5, 84), (2.5, 304), (4.3, 118), (6.2, 250), (10, 0)]
    ar.target(paper, 600, 360, 300, shots)
    assert [math.dist(c, (600, 360)) / 30 for c in _centres(paper, HOLE)] == pytest.approx([r for r, _ in shots], abs=0.01)


def test_the_target_on_the_lawn_holds_the_same_rings() -> None:
    shots = [(0.5, 320), (1.5, 84), (2.5, 304), (4.3, 118), (6.2, 250)]
    field = ar.Range(shots, miss=23)
    for (rings, _), (root, _, _) in zip(shots, field.arrows()):
        assert math.dist(root, field.C) / ar.RING == pytest.approx(rings)
        u, v = field.on_face(root)
        assert math.hypot(u, v) / ar.RING == pytest.approx(rings)
    (root, _, _), = field.strays()
    assert root[1] == 0 and math.dist(root, field.C) / ar.RING == pytest.approx(23)


def test_the_average_is_the_dashed_ring() -> None:
    paper = Print()
    ar.target(paper, 600, 360, 300, [(2, 0), (4, 90)], mean=3)
    assert sum([2, 4]) / 2 == 3
    dashes = [q for q in _shapes(paper, ar.WHITE) if all(87 <= math.dist(p, (600, 360)) <= 93 for p in q)]
    assert len(dashes) == 20


def test_pulled_arrows_leave_their_holes() -> None:
    drawn = {}
    for holes in (False, True):
        paper = Print()
        ar.Range([(1, 0), (3, 90)], holes=holes, stuck=[(-2, 0), (-1.5, 0)]).lay(paper)
        drawn[holes] = (len(_shapes(paper, HOLE)), len(_shapes(paper, "#3B0A09")))  # the nock is there once for each arrow
    assert drawn == {False: (2, 4), True: (2, 2)}


@pytest.mark.parametrize("values, ring", [((0.5, 1.5, 2.5, 4.3, 6.2), 1), ((11000, 5400), 2000), ((3, 5, 2, 4, 3, 6, 0), None), ((70, 64), None)])
def test_an_arrow_is_as_far_up_as_its_number(values: tuple[float, ...], ring: float | None) -> None:
    paper = Print()
    spots = ar.strips(paper, values, (40, 100, 1200, 520), ring=ring)
    assert len({round(y, 3) for _, y in spots}) == 1 and min(y for _, y in spots) >= 99
    ys = [y for _, y in sorted(_centres(paper, HOLE))]
    foot = max(y for q in _shapes(paper, "#FFD335") for _, y in q)
    top = max(values)
    assert [(foot - y) / (foot - min(ys)) for y in ys] == pytest.approx([v / top for v in values], abs=0.002)
    if ring:
        high = (foot - min(y for q in _shapes(paper, "#F8F4E8") for _, y in q)) / 10
        assert [(foot - y) / high * ring for y in ys] == pytest.approx(values, abs=top * 0.003)


@pytest.mark.parametrize("count, on", [(12, 9), (60, 38), (3, 3), (5, 0), (1, 1), (60, 60)])
def test_every_arrow_is_there(count: int, on: int) -> None:
    paper = Print()
    ar.hits(paper, count, on, (40, 60, 1200, 600))
    assert len(_shapes(paper, HOLE)) == on and len(_shapes(paper, TIP)) == count - on
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 38 and x1 <= 1242 and y0 >= 58 and y1 <= 662


def test_the_pages_count_what_they_say() -> None:
    count = lambda page, color: sum(e.get("d").count("M") for e in ET.parse(CASE / page).getroot().iter(f"{SVG}path") if e.get("fill") == color)  # noqa: E731
    assert (count("05_sync.svg", "#8C897B"), count("05_sync.svg", "#7E1512")) == (10, 36)
    assert count("06_todo.svg", HOLE) == 4


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_the_arrows_come_closer_at_every_step(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = ar.steps(paper, steps, (60, 100, 1160, 420), focus=focus)
    cell = 1160 / steps
    assert [x for x, _ in spots] == pytest.approx([60 + cell * (i + 0.5) for i in range(steps)])
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 58 and right <= 1222 and top >= 98 and bottom <= 522
    far = [[math.dist(c, spot) for c in _centres(paper, HOLE) if abs(c[0] - spot[0]) < cell / 2] for spot in spots]
    done = focus or steps
    assert [len(f) for f in far] == [3] * done + [0] * (steps - done)
    assert all(max(b) < min(a) for a, b in zip(far, far[1:done]))


@pytest.mark.parametrize("draw", [
    lambda p: ar.Range([(11, 0)]), lambda p: ar.Range(miss=8), lambda p: ar.target(p, 300, 300, 100, [(10.5, 0)]),
    lambda p: ar.strips(p, (1,), (0, 0, 800, 600)), lambda p: ar.strips(p, (0, 0), (0, 0, 800, 600)), lambda p: ar.strips(p, (1, 2), (0, 0, 80, 600)), lambda p: ar.strips(p, (1, 11), (0, 0, 800, 600), ring=1),
    lambda p: ar.steps(p, 1, (0, 0, 800, 300)), lambda p: ar.steps(p, 7, (0, 0, 800, 300)), lambda p: ar.steps(p, 3, (0, 0, 800, 60)), lambda p: ar.steps(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: ar.hits(p, 0, 0, (0, 0, 800, 600)), lambda p: ar.hits(p, 61, 5, (0, 0, 800, 600)), lambda p: ar.hits(p, 5, 6, (0, 0, 800, 600)), lambda p: ar.hits(p, 5, 5, (0, 0, 80, 80)), lambda p: ar.hits(p, 60, 0, (0, 0, 420, 180)),
])
def test_impossible_shots_are_explained(draw) -> None:
    with pytest.raises(ar.ArcheryError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_strips_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="targetstrips", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "targethits"}, {"material": "targethits", "count": 0}, {"material": "targethits", "count": 61}, {"material": "targethits", "count": True}, {"material": "targethits", "count": 5, "lit": 6}, {"material": "targethits", "count": 9, "box": [0, 0, 90, 90]},
    {"material": "targetstrips"}, {"material": "targetstrips", "items": _items(3)}, {"material": "targetstrips", "items": _items(2, 3), "focus": 3}, {"material": "targetstrips", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "targetsteps"}, {"material": "targetsteps", "items": ["甲"]}, {"material": "targetsteps", "items": ["甲", ""]}, {"material": "targetsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "targetsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "targetsteps", "items": ["甲", "乙"], "box": [0, 0, 500, 110]},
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
        if e.get("fill") in {"#98101A"}:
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
    board = {"deck": "archery", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_archery_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 720 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(ar.INK, ar.GRASS) >= 7
    assert contrast(ar.RED, ar.GRASS) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["六次销售预测，准不准", "预测偏差复盘", "投放命中率怎么提高", "指标校准：一轮一轮往靶心靠", "Forecast accuracy: how far off target were we"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "archery"


def test_does_not_push_others_aside() -> None:
    assert "archery" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "archery" not in _rank(**facts)[:5]
