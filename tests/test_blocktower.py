"""M33: the blocktower style: what is taken out leaves a hole and lies beside the tower."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import blocks_shapes as bk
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
PAGES = REFERENCES / "exemplars/blocktower"
CASE = ROOT / "evals/m14/blocktower/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/blocktower.json").read_text("utf-8"))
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

TOPS = [w[0] for w in (*bk.WOOD, *bk.GOLD)]


def _tops(paper: Print) -> int:
    """One pale face on top of every block."""
    return len(_shapes(paper, *TOPS))


def test_flattening_keeps_the_outline_and_drops_what_is_hidden() -> None:
    full, flat = Print(), Print()
    bk.pulls(full, 4, (60, 100, 1160, 420), flat=False)
    bk.pulls(flat, 4, (60, 100, 1160, 420))
    assert _bounds(_shapes(flat)) == pytest.approx(_bounds(_shapes(full)), abs=0.2)
    assert len({c for c, _ in flat.layers}) <= len(flat.layers) <= 14


@pytest.mark.parametrize("count, left", [(36, 32), (54, 40), (7, 5), (3, 3), (20, 14)])
def test_no_block_is_lost(count: int, left: int) -> None:
    paper = Print()
    bk.standing(paper, count, left, (40, 40, 1200, 640), shadow=None, flat=False)
    assert _tops(paper) == count
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 38 and x1 <= 1242 and y0 >= 38 and y1 <= 682
    assert bk.tower(Print(), 0, 0, layers=math.ceil(count / 3), out=bk.holes(math.ceil(count / 3), count - left), last=count - 3 * (math.ceil(count / 3) - 1)) == left


def test_every_layer_keeps_something_to_stand_on() -> None:
    for layers in range(3, 19):
        for off in range(2 * (layers - 2) + 1):
            try:
                out = bk.holes(layers, off)
            except bk.BlocksError:
                break
            assert len(set(out)) == off and all(0 < z < layers - 1 for z, _ in out)
            for z in range(layers):
                gone = {i for q, i in out if q == z}
                assert len(gone) <= 1 or gone == {0, 2}


@pytest.mark.parametrize("values, cell", [((11, 9, 7, 5, 4), 1), ((11000, 5400), 1000), ((3, 5, 2, 4, 3, 6, 1), None), ((70, 64), None)])
def test_a_tower_is_as_high_as_its_number(values: tuple[float, ...], cell: float | None) -> None:
    paper = Print()
    spots = bk.towers(paper, values, (40, 100, 1200, 520), focus=1, cell=cell, shadow=None)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 38 and x1 <= 1242 and y0 >= 98 and y1 <= 622
    k = min(1200 / len(values) * 0.90 / (2 * bk.HALF), 520 / (max(values) / (cell or 1) * bk.HIGH + bk.BACK + 6)) if cell else None
    highs = [616 - top for _, top in spots]
    if k:
        assert [h - bk.BACK * k for h in highs] == pytest.approx([v / cell * bk.HIGH * k for v in values], abs=0.01)
    assert sorted(highs) == [highs[i] for i in sorted(range(len(values)), key=lambda i: values[i])]


@pytest.mark.parametrize("count, first", [(46, 10), (1, 0), (78, 78), (9, 4), (45, 0)])
def test_a_block_is_one(count: int, first: int) -> None:
    paper = Print()
    assert bk.heap(paper, count, (100, 50, 640, 620), first=first) == count
    assert len(_shapes(paper, bk.WOOD[0][0])) == first and len(_shapes(paper, bk.STAIN[0][0])) == count - first
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 741 and y0 >= 49 and y1 <= 671


def test_the_pages_count_what_they_say() -> None:
    count = lambda page, *colors: sum(e.get("d").count("M") for e in ET.parse(page).getroot().iter(f"{SVG}path") if e.get("fill") in colors)  # noqa: E731
    assert (count(CASE / "05_sync.svg", bk.WOOD[0][0]), count(CASE / "05_sync.svg", bk.STAIN[0][0])) == (10, 36)
    assert count(PAGES / "two-column-compare.svg", *TOPS) == 72 and count(PAGES / "cover-hero.svg", *TOPS) == 36
    assert count(CASE / "06_todo.svg", *TOPS) == 4 * 33


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_every_step_takes_one_more_out(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = bk.pulls(paper, steps, (60, 100, 1160, 420), focus=focus, flat=False)
    cell = 1160 / steps
    assert [x for x, _ in spots] == pytest.approx([60 + cell * (i + 0.5) for i in range(steps)])
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 56 and right <= 1224 and top >= 98 and bottom <= 522
    assert _tops(paper) == steps * 3 * max(9, steps + 2)


@pytest.mark.parametrize("draw", [
    lambda p: bk.towers(p, (1,), (0, 0, 800, 600)), lambda p: bk.towers(p, (0, 2), (0, 0, 800, 600)), lambda p: bk.towers(p, (1, 2), (0, 0, 80, 600)), lambda p: bk.towers(p, (1, 200), (0, 0, 800, 600), cell=1),
    lambda p: bk.pulls(p, 1, (0, 0, 800, 300)), lambda p: bk.pulls(p, 7, (0, 0, 800, 300)), lambda p: bk.pulls(p, 3, (0, 0, 800, 40)), lambda p: bk.pulls(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: bk.standing(p, 2, 1, (0, 0, 800, 600)), lambda p: bk.standing(p, 55, 5, (0, 0, 800, 600)), lambda p: bk.standing(p, 5, 6, (0, 0, 800, 600)), lambda p: bk.standing(p, 12, 0, (0, 0, 800, 600)), lambda p: bk.standing(p, 30, 28, (0, 0, 90, 90)),
    lambda p: bk.heap(p, 0, (0, 0, 300, 300)), lambda p: bk.heap(p, 5, (0, 0, 300, 300), first=6), lambda p: bk.heap(p, 70, (0, 0, 90, 90)),
])
def test_impossible_drawings_are_explained(draw) -> None:
    with pytest.raises(bk.BlocksError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_every_number_has_its_name_and_one_is_marked() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="blocktowers", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "blockcount"}, {"material": "blockcount", "count": 0}, {"material": "blockcount", "count": 101}, {"material": "blockcount", "count": True}, {"material": "blockcount", "count": 5, "lit": 6}, {"material": "blockcount", "count": 9, "box": [0, 0, 40, 40]},
    {"material": "blocktowers"}, {"material": "blocktowers", "items": _items(3)}, {"material": "blocktowers", "items": _items(2, 3), "focus": 3}, {"material": "blocktowers", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "blocksteps"}, {"material": "blocksteps", "items": ["甲"]}, {"material": "blocksteps", "items": ["甲", ""]}, {"material": "blocksteps", "items": ["甲", "乙"], "focus": 0}, {"material": "blocksteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "blocksteps", "items": ["甲", "乙"], "box": [0, 0, 200, 70]},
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
        if e.get("fill") in {"#FFE14D"}:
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
    board = {"deck": "blocktower", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_blocktower_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 660 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert all(contrast(c, wall) >= 4.5 for c in (bk.CREAM, bk.YELLOW) for wall in (bk.RED, bk.DEEP))
    assert contrast(bk.INK, bk.CREAM) >= 7 and contrast(bk.RED, bk.CREAM) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["审批流程瘦身：少几道签字", "三十六道手续，抽掉四道", "给老系统去依赖", "Fewer approvals and the tower still stands"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "blocktower"


def test_does_not_push_others_aside() -> None:
    assert "blocktower" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "blocktower" not in _rank(**facts)[:5]
