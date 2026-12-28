"""M32: the zipper style: one pair of teeth is one, and the slider stops at the last that is closed."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import zipper_shapes as zs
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
PAGES = REFERENCES / "exemplars/zipper"
CASE = ROOT / "evals/m14/zipper/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/zipper.json").read_text("utf-8"))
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


def _line(y: float = 300, long: float = 1200) -> list:
    return [(40 + long * i / 100, y) for i in range(101)]


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("count, done", [(30, 21), (1, 0), (1, 1), (100, 91), (7, 0), (12, 12)])
def test_one_pair_is_one_and_the_slider_stops_at_the_last_closed(count: int, done: int) -> None:
    z = zs.lens(_line(), count, done)
    assert len([n for n in range(1, count + 1) if z.spot(n, 1) < z.stop]) == done
    for side in (-1, 1):
        steps = [z.spot(n + 1, side) - z.spot(n, side) for n in range(1, count)]
        assert all(s == pytest.approx(z.pitch) for n, s in enumerate(steps, 1) if n != done)
    if done:
        assert z.stop - z.start == pytest.approx(done * z.pitch)


def test_closed_teeth_interlock_and_open_ones_are_apart() -> None:
    z = zs.along(_line(), 24, 20, 8, 0.8, spread=80)
    at = {(n, s): z.side[s].at(z.spot(n, s)) for n in range(1, 21) for s in (-1, 1)}
    assert all(abs(at[n, 1][1] - at[n, -1][1]) < 0.01 and at[n, 1][0] - at[n, -1][0] == pytest.approx(z.pitch / 2, abs=0.1) for n in range(1, 9))
    assert all(at[n, 1][1] - at[n, -1][1] > 60 for n in range(10, 15))


@pytest.mark.parametrize("count, done", [(30, 21), (100, 40), (3, 1), (20, 20)])
def test_every_tooth_is_drawn_inside_the_box(count: int, done: int) -> None:
    paper = Print()
    zs.fill(paper, count, done, (40, 100, 1200, 400))
    teeth = Print()
    assert len(zs.teeth(teeth, zs.lens(_line(), count, done))) == count * 2
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 30 and right <= 1250 and top >= 95 and bottom <= 505
    assert bool(_shapes(paper, zs.LINING)) == (done < count)


@pytest.mark.parametrize("values, full", [((3, 9, 15, 21), 30), ((11000, 5400), None), ((3, 5, 2, 4, 3, 6, 0), None)])
def test_a_zipper_is_closed_as_high_as_its_number(values: tuple[float, ...], full: float | None) -> None:
    spots = zs.bars(Print(), values, (40, 100, 1200, 520), full=full)
    k = zs.size_for(520, 24 if len(values) < 5 else 18)
    foot, long = 620 - 24 * k, (24 if len(values) < 5 else 18) * zs.STEP * k
    assert [(foot - y) / long for _, y in spots] == pytest.approx([v / (full or max(values)) for v in values], abs=0.01)
    assert [round(b[0] - a[0]) for a, b in zip(spots, spots[1:])] == [round(1200 / len(values))] * (len(values) - 1)


@pytest.mark.parametrize("gone", [9, 5, 3])
def test_a_burst_zipper_lets_go_of_exactly_that_many(gone: int) -> None:
    z = zs.burst(_line(), 24, 30, 10, gone, 1.0, spread=60)
    gap = [abs(z.side[1].at(z.spot(n, 1))[1] - z.side[-1].at(z.spot(n, -1))[1]) for n in range(1, 31)]
    assert max(gap[:9] + gap[11 + gone:]) < 6 and gap[10 + gone // 2] > 40


def test_a_closed_zipper_shows_no_lining_on_the_pages() -> None:
    fills = lambda page: {e.get("fill") for e in ET.parse(page).getroot().iter(f"{SVG}path")}  # noqa: E731
    assert zs.LINING in fills(PAGES / "cover-hero.svg") and zs.LINING not in fills(PAGES / "closing-cta.svg")
    assert zs.LINING in fills(CASE / "01_cover.svg") and zs.LINING in fills(CASE / "07_close.svg")


def test_what_leaves_the_page_is_cut_off() -> None:
    paper = Print()
    zs.slider(zs.Trimmed(paper), 1200, 40, 0.2, 1.5)
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 0 and top >= -0.01 and right <= 1280.01 and bottom <= 720.01


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1)])
def test_the_slider_stops_at_the_end_of_its_step(steps: int, focus: int | None) -> None:
    paper = Print()
    studs = zs.steps(paper, steps, (60, 100, 1160, 420), focus=focus)
    cell, at = 1160 / steps, focus or steps
    assert len(studs) == steps and [x for x, _ in studs] == pytest.approx([60 + cell * (i + 0.5) for i in range(steps)])
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 50 and right <= 1230 and top >= 99 and bottom <= 521
    assert len(_shapes(paper, zs.mix(zs.DENIM, zs.NAVY, 0.45))) == steps - at  # the studs that are not reached


@pytest.mark.parametrize("draw", [
    lambda p: zs.lens(_line(), 0, 0), lambda p: zs.lens(_line(), 5, 6), lambda p: zs.along(_line(long=100), 0, 30, 30, 1.0),
    lambda p: zs.burst(_line(), 0, 10, 8, 5), lambda p: zs.burst(_line(), 0, 10, 2, 0),
    lambda p: zs.fill(p, 0, 0, (0, 0, 800, 300)), lambda p: zs.fill(p, 101, 1, (0, 0, 800, 300)), lambda p: zs.fill(p, 5, 6, (0, 0, 800, 300)), lambda p: zs.fill(p, 100, 1, (0, 0, 300, 300)),
    lambda p: zs.bars(p, (1,), (0, 0, 800, 600)), lambda p: zs.bars(p, (0, 0), (0, 0, 800, 600)), lambda p: zs.bars(p, (1, 2), (0, 0, 120, 600)), lambda p: zs.bars(p, (1, 2), (0, 0, 800, 600), full=1),
    lambda p: zs.steps(p, 1, (0, 0, 800, 300)), lambda p: zs.steps(p, 7, (0, 0, 800, 300)), lambda p: zs.steps(p, 3, (0, 0, 800, 80)), lambda p: zs.steps(p, 3, (0, 0, 800, 300), focus=4),
])
def test_impossible_zippers_are_explained(draw) -> None:
    with pytest.raises(zs.ZipperError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_zippers_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="zipbars", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "ziprun"}, {"material": "ziprun", "count": 0}, {"material": "ziprun", "count": 101}, {"material": "ziprun", "count": True}, {"material": "ziprun", "count": 5, "lit": 6}, {"material": "ziprun", "count": 90, "box": [0, 0, 250, 250]},
    {"material": "zipbars"}, {"material": "zipbars", "items": _items(3)}, {"material": "zipbars", "items": _items(2, 3), "focus": 3}, {"material": "zipbars", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "zipsteps"}, {"material": "zipsteps", "items": ["甲"]}, {"material": "zipsteps", "items": ["甲", ""]}, {"material": "zipsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "zipsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "zipsteps", "items": ["甲", "乙"], "box": [0, 0, 500, 110]},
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
        if e.get("fill") in {"#FFFFFF"}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.01 * 1280 * 720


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
    board = {"deck": "zipper", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_zipper_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 690 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(zs.CREAM, zs.DENIM) >= 7 and contrast(zs.INK, zs.CREAM) >= 7
    assert contrast(zs.THREAD, zs.DENIM) >= 4.5 and contrast('#B23A22', zs.CREAM) >= 4.5
    assert contrast(zs.INK, zs.LINING) >= 4


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["两个团队合并，三十项逐项对齐", "并购整合到哪一步了", "一家服装厂的一年", "一条拉链是怎么做出来的", "Merging two teams, one practice at a time"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "zipper"


def test_does_not_push_others_aside() -> None:
    assert "zipper" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "zipper" not in _rank(**facts)[:5]
