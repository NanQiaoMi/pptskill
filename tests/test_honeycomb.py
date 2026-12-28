"""M31: the honeycomb style: one cell is one, an empty one is still missing, and honey stands as high as its number."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import honeycomb_shapes as hc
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
PAGES = REFERENCES / "exemplars/honeycomb"
CASE = ROOT / "evals/m14/honeycomb/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/honeycomb.json").read_text("utf-8"))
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


EMPTY_FLOOR = "#2C1407"  # one lozenge of this colour lies at the bottom of every empty cell


def _rings(page: Path, color: str) -> int:
    return sum(e.get("d").count("M") for e in ET.parse(page).getroot().iter(f"{SVG}path") if e.get("fill") == color)


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("capped, honey", [(58, 35), (0, 91), (0, 0), (100, 0)])
def test_a_frame_holds_a_hundred_cells_and_shows_what_is_missing(capped: int, honey: int) -> None:
    paper = Print()
    kinds = [kind for *_, kind in hc.frame(paper, 100, 100, 46, capped, honey)]
    assert len(kinds) == 100 and kinds.count("capped") == capped and kinds.count("honey") == honey
    assert len(_shapes(paper, hc.CAP, "#F2CC70")) == capped
    assert len(_shapes(paper, hc.HONEY)) == honey
    assert len(_shapes(paper, EMPTY_FLOOR)) == 100 - capped - honey


@pytest.mark.parametrize("count", [1, 2, 3, 7, 37, 50, 97, 100])
def test_one_cell_is_one(count: int) -> None:
    paper, full = Print(), count // 3
    spots = hc.fill(paper, count, full, (500, 40, 740, 640))
    assert len(spots) == count == len({(round(x), round(y)) for x, y in spots})
    assert len(_shapes(paper, hc.HONEY)) == full and len(_shapes(paper, EMPTY_FLOOR)) == count - full
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 499.9 and right <= 1240.1 and top >= 39.9 and bottom <= 680.1


def test_cells_touch_and_do_not_overlap() -> None:
    spots = hc.lattice((5, 4, 5), 0, 0, 60)
    near = [min(math.dist(a, b) for b in spots if a != b) for a in spots]
    assert len(spots) == 14 and near == pytest.approx([60] * 14)


@pytest.mark.parametrize("values, full", [((12, 35, 61, 93), 100), ((11000, 5400), None), ((3, 5, 2, 4, 3, 6, 7), None)])
def test_the_honey_stands_as_high_as_its_number(values: tuple[float, ...], full: float | None) -> None:
    paper = Print()
    tops = hc.jars(paper, values, (60, 100, 1160, 500), full=full)
    high = [_bounds([q])[3] - _bounds([q])[1] for q in _shapes(paper, hc.HONEY)]
    assert len(tops) == len(values) and [u / max(high) for u in high] == pytest.approx([v / max(values) for v in values])
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 59.9 and right <= 1220.1 and top >= 99.5 and bottom <= 600.1


@pytest.mark.parametrize("k", [1.0, 5.0])
def test_a_bee_has_six_legs_and_two_pairs_of_wings(k: float) -> None:
    paper = Print()
    hc.bee(paper, 0, 0, k, load=None)
    assert len(_shapes(paper, "#6B4526")) == 3  # the far legs
    assert len(_shapes(paper, "#F3FAFC")) == 2 and len(_shapes(paper, "#B9D7E3")) == 2
    left, _, right, bottom = _bounds(_shapes(paper))
    assert -90 * k <= left and right <= 55 * k and bottom <= 40 * k


@pytest.mark.parametrize("count, here", [(12, 11), (46, 10), (1, 1)])
def test_one_bee_is_one(count: int, here: int) -> None:
    paper = Print()
    assert len(hc.swarm(paper, count, here, (0, 0, 1200, 600))) == count
    assert len(_shapes(paper, "#6A4226")) == here * 2  # two eyes each
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 0 and right <= 1200 and top >= 0 and bottom <= 600


def test_honey_hangs_straight_down_even_from_a_tilted_frame() -> None:
    paper = Print()
    hc.drip(paper, 300, 100, 140)
    left, _, right, bottom = _bounds(_shapes(paper, hc.HONEY))
    assert (left + right) / 2 == pytest.approx(300) and bottom == pytest.approx(240)


def test_what_leaves_the_page_is_cut_off() -> None:
    paper = Print()
    hc.bee(hc.Trimmed(paper), 1240, 40, 3)
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 0 and top >= -0.01 and right <= 1280.01 and bottom <= 720


def test_a_hive_stands_on_its_line_with_one_box_for_every_colour() -> None:
    paper = Print()
    boxes = hc.hive(paper, 400, 600, 1.2, boxes=(hc.PAINT, "#A9CBD8", hc.CAP, hc.BERRY))
    assert len(boxes) == 4 and [round(b[1] - a[1]) for a, b in zip(boxes, boxes[1:])] == [110] * 3
    assert _bounds(_shapes(paper))[3] == pytest.approx(600)


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1)])
def test_the_bee_stops_at_the_step_that_matters(steps: int, focus: int | None) -> None:
    paper = Print()
    heads = hc.beeline(paper, steps, (60, 100, 1160, 420), focus=focus)
    assert len(heads) == steps and all(a[0] < b[0] for a, b in zip(heads, heads[1:]))
    x, stop = _bounds(_shapes(paper, "#F3FAFC")), heads[(focus or steps) - 1][0]
    assert x[0] < stop < x[2] + 40
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 59.9 and right <= 1220.1 and top >= 99.9 and bottom <= 520.1


@pytest.mark.parametrize("page, empty", [
    (PAGES / "cover-hero.svg", 7), (CASE / "01_cover.svg", 9), (CASE / "02_drop.svg", 9), (CASE / "07_close.svg", 5),
])
def test_the_pages_show_the_number_they_name(page: Path, empty: int) -> None:
    assert _rings(page, EMPTY_FLOOR) == empty


@pytest.mark.parametrize("draw", [
    lambda p: hc.comb(p, [(0, 0, "jam")], 50), lambda p: hc.frame(p, 0, 0, 40, 80, 40),
    lambda p: hc.fill(p, 0, 0, (0, 0, 800, 600)), lambda p: hc.fill(p, 101, 1, (0, 0, 800, 600)), lambda p: hc.fill(p, 5, 6, (0, 0, 800, 600)), lambda p: hc.fill(p, 100, 1, (0, 0, 160, 160)),
    lambda p: hc.jars(p, (1,), (0, 0, 800, 600)), lambda p: hc.jars(p, (1, 900), (0, 0, 800, 600)), lambda p: hc.jars(p, (1, 2), (0, 0, 80, 600)), lambda p: hc.jars(p, (1, 2), (0, 0, 800, 600), full=1),
    lambda p: hc.beeline(p, 1, (0, 0, 800, 300)), lambda p: hc.beeline(p, 7, (0, 0, 800, 300)), lambda p: hc.beeline(p, 3, (0, 0, 800, 100)), lambda p: hc.beeline(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: hc.swarm(p, 61, 1, (0, 0, 800, 600)), lambda p: hc.swarm(p, 5, 6, (0, 0, 800, 600)), lambda p: hc.swarm(p, 60, 1, (0, 0, 200, 200)),
    lambda p: hc.drip(p, 0, 0, 20), lambda p: hc.hive(p, 0, 0, boxes=()), lambda p: hc.open_box(p, 0, 0, 700, 60, frames=5, missing=6), lambda p: hc.jar(p, 0, 0, 100, 200, 1.2),
])
def test_impossible_combs_are_explained(draw) -> None:
    with pytest.raises(hc.HoneycombError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_jars_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="honeyjars", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "combfill"}, {"material": "combfill", "count": 0}, {"material": "combfill", "count": 101}, {"material": "combfill", "count": True}, {"material": "combfill", "count": 5, "lit": 6}, {"material": "combfill", "count": 90, "box": [0, 0, 150, 150]},
    {"material": "honeyjars"}, {"material": "honeyjars", "items": _items(3)}, {"material": "honeyjars", "items": _items(1, 200)}, {"material": "honeyjars", "items": _items(2, 3), "focus": 3}, {"material": "honeyjars", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "beeline"}, {"material": "beeline", "items": ["甲"]}, {"material": "beeline", "items": ["甲", ""]}, {"material": "beeline", "items": ["甲", "乙"], "focus": 0}, {"material": "beeline", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "beeline", "items": ["甲", "乙"], "box": [0, 0, 500, 110]},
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
        if e.get("fill") in {hc.BERRY}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.04 * 1280 * 720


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
    board = {"deck": "honeycomb", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_honeycomb_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 540 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(hc.INK, hc.SKY) >= 7 and contrast(hc.INK, hc.CREAM) >= 7
    assert contrast(hc.ACCENT, hc.SKY) >= 4.5 and contrast(hc.ACCENT, hc.CREAM) >= 4.5
    assert contrast(hc.INK, hc.HONEY) >= 4.5 and contrast(hc.INK, "#F6CF72") >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一份任务清单，还差几格", "集体成果：一百篇手册怎么写出来的", "一家养蜂场的一年", "蜂群怎么过冬", "What a honeybee colony taught our team"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "honeycomb"


def test_does_not_push_others_aside() -> None:
    assert "honeycomb" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "honeycomb" not in _rank(**facts)[:5]
