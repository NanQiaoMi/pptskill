"""M31: the billiards style: one ball is one, it rolls exactly as far as its number, and the angle in is the angle out."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import billiards_shapes as bl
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
PAGES = REFERENCES / "exemplars/billiards"
CASE = ROOT / "evals/m14/billiards/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/billiards.json").read_text("utf-8"))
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


def _slope(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.degrees(math.atan2(abs(b[1] - a[1]), abs(b[0] - a[0])))


def test_the_cover_shot_is_a_real_one() -> None:
    shot, unit = bl.seven(), bl.STAGE[0]
    r = unit * bl.BALL
    assert _slope(shot.cue, shot.bank) == pytest.approx(_slope(shot.bank, shot.ghost))
    assert shot.long == pytest.approx(7 * unit) and math.dist(shot.ghost, shot.target) == pytest.approx(2 * r)
    # when they meet, the target leaves straight away from the cue ball, into the pocket
    assert bl.way(shot.ghost, shot.target) == pytest.approx(bl.way(shot.target, shot.pocket))
    paper = Print()
    assert len(bl.route(paper, shot.legs, unit)) == 7


def test_the_way_is_long_enough_and_can_be_played() -> None:
    shot, r = bl.seven(), 34.0
    for args in ((shot.target, shot.pocket, shot.bank, r, 500), (shot.target, (shot.target[0] + 200, shot.target[1] + 100), shot.bank, r, 1190)):
        with pytest.raises(bl.BilliardsError, match=r"[\u4e00-\u9fff]"):
            bl.bank_shot(*args)


@pytest.mark.parametrize("upright", [False, True])
def test_the_table_is_eight_by_four_with_six_pockets(upright: bool) -> None:
    paper = Print()
    here = bl.table(paper, 100, 100, 60, upright=upright)
    wide, high = (4, 8) if upright else (8, 4)
    rim = (bl.CUSH + bl.RAIL) * 60
    assert _bounds(_shapes(paper)) == pytest.approx((100 - rim, 100 - rim, 100 + wide * 60 + rim, 100 + high * 60 + rim), abs=0.6)
    assert len(here.pockets) == 6 == len({(round(x), round(y)) for x, y in here.pockets})
    assert here.at(8, 4) == (100 + wide * 60, 100 + high * 60)
    # seven diamonds on a long rail but for the pocket, three on a short one
    assert sum(len(q) == 4 and abs(max(math.dist(q[0], q[2]), math.dist(q[1], q[3])) - 0.13 * 60) < 0.01 for q in _shapes(paper, bl.IVORY)) == 2 * 6 + 2 * 3


@pytest.mark.parametrize("values", [(4, 12, 21, 34), (11000, 5400), (3, 5, 2, 4, 3, 6)])
def test_a_ball_rolls_as_far_as_its_number(values: tuple[float, ...]) -> None:
    paper = Print()
    spots = bl.rolls(paper, values, (60, 100, 1100, 520), r=30)
    gone = [x - 90 for x, _ in spots]
    assert [g / max(gone) for g in gone] == pytest.approx([v / max(values) for v in values])
    assert max(x for x, _ in spots) == pytest.approx(1130)


@pytest.mark.parametrize("count", [1, 3, 7, 28, 40, 97, 100])
def test_one_ball_is_one(count: int) -> None:
    box, paper = (500, 40, 740, 640), Print()
    lit = count // 3
    seats = bl.racks(paper, count, lit, box)
    r = bl.rack_places(count, box)[1]
    assert len(seats) == count and all(math.dist(a, b) >= 2 * r - 0.01 for i, a in enumerate(seats) for b in seats[:i])
    assert len(_shapes(paper, bl.CHALK)) == lit and len(_shapes(paper, "#FFFFFF")) == count
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 494 and right <= 1240.1 and top >= 39.9 and bottom <= 688
    paper = Print()
    bl.racks(paper, count, lit, box, gone=True)
    assert len(_shapes(paper, "#FFFFFF")) == count - lit and len(_shapes(paper, bl.CHALK)) == lit


@pytest.mark.parametrize("steps", [2, 3, 4, 6])
def test_every_cushion_gives_back_the_angle(steps: int) -> None:
    paper = Print()
    spots = bl.rails(paper, steps, (60, 100, 1160, 330))
    assert len(spots) == steps
    slopes = [_slope(a, b) for a, b in zip(spots, spots[1:])]
    assert slopes == pytest.approx([slopes[0]] * len(slopes)) and all((b[1] - a[1]) * (c[1] - b[1]) < 0 for a, b, c in zip(spots, spots[1:], spots[2:]))
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 59.9 and right <= 1220.1 and top >= 99.9 and bottom <= 430.1


@pytest.mark.parametrize("number", range(16))
def test_a_ball_stays_round_and_only_eight_to_fifteen_differ(number: int) -> None:
    paper = Print()
    bl.ball(paper, 0, 0, 50, number, floor=None)
    assert all(math.hypot(*p) <= 50.2 for q in _shapes(paper) for p in q)
    assert bool(_shapes(paper, bl.IVORY)) and bool(_shapes(paper, bl.BLACK)) == (number > 0)


@pytest.mark.parametrize("draw", [
    lambda p: bl.ball(p, 0, 0, 30, 16), lambda p: bl.table(p, 0, 0, 10), lambda p: bl.triangle(p, 0, 0, 20, 6),
    lambda p: bl.rolls(p, (1,), (0, 0, 800, 600)), lambda p: bl.rolls(p, (1, 900), (0, 0, 800, 600)), lambda p: bl.rolls(p, (1, 2), (0, 0, 80, 600)),
    lambda p: bl.racks(p, 0, 0, (0, 0, 800, 600)), lambda p: bl.racks(p, 101, 1, (0, 0, 800, 600)), lambda p: bl.racks(p, 5, 6, (0, 0, 800, 600)), lambda p: bl.racks(p, 100, 1, (0, 0, 160, 160)),
    lambda p: bl.rails(p, 1, (0, 0, 800, 300)), lambda p: bl.rails(p, 7, (0, 0, 800, 300)), lambda p: bl.rails(p, 3, (0, 0, 800, 90)),
    lambda p: bl.cue_rack(p, 0, 0, 9), lambda p: bl.tray(p, (0, 0, 100, 60), (1, 2, 3, 4)),
])
def test_impossible_shots_are_explained(draw) -> None:
    with pytest.raises(bl.BilliardsError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_rolls_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="ballroll", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "tenrack"}, {"material": "tenrack", "count": 0}, {"material": "tenrack", "count": 101}, {"material": "tenrack", "count": True}, {"material": "tenrack", "count": 5, "lit": 6}, {"material": "tenrack", "count": 90, "box": [0, 0, 150, 150]},
    {"material": "ballroll"}, {"material": "ballroll", "items": _items(3)}, {"material": "ballroll", "items": _items(1, 200)}, {"material": "ballroll", "items": _items(2, 3), "focus": 3}, {"material": "ballroll", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]}, {"material": "ballroll", "items": _items(2, 3, 4), "box": [0, 0, 900, 120]},
    {"material": "cushionroute"}, {"material": "cushionroute", "items": ["甲"]}, {"material": "cushionroute", "items": ["甲", ""]}, {"material": "cushionroute", "items": ["甲", "乙"], "focus": 0}, {"material": "cushionroute", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "cushionroute", "items": ["甲", "乙"], "box": [0, 0, 500, 110]},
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
        if e.get("fill") in {bl.CHALK, bl.DEEP}:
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
    board = {"deck": "billiards", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_billiards_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 470 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(bl.IVORY, bl.CLOTH) >= 7 and contrast(bl.CHALK, bl.LIT) >= 4.5
    assert contrast(bl.INK, bl.IVORY) >= 7 and contrast(bl.DEEP, bl.IVORY) >= 4.5
    assert contrast(bl.IVORY, bl.WOOD) >= 7 and contrast(bl.IVORY, bl.PLANK) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["这个季度先做哪三件", "换个角度，把丢掉的单子拿回来", "台球厅开业三个月", "十件事的轻重缓急怎么排", "What snooker taught us about what to do first"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "billiards"


def test_does_not_push_others_aside() -> None:
    assert "billiards" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "billiards" not in _rank(**facts)[:5]
