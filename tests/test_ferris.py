"""M31: the ferris style: one cabin is one, and the angle a wheel has turned is exactly its number."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import ferris_shapes as fr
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
PAGES = REFERENCES / "exemplars/ferris"
CASE = ROOT / "evals/m14/ferris/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/ferris.json").read_text("utf-8"))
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


def _pins(paper: Print) -> list[tuple[float, float]]:
    """Where the cabins hang: the middle of every small cream or orange disc of a pin at size 1."""
    out = []
    for q in _shapes(paper, fr.CREAM, fr.HERO):
        x0, y0, x1, y1 = _bounds([q])
        if len(q) == 22 and abs((x1 - x0) - (y1 - y0)) < 0.2:
            out.append(((x0 + x1) / 2, (y0 + y1) / 2))
    return out


@pytest.mark.parametrize("turn, spot", [(0, (0, 100)), (0.25, (-100, 0)), (0.5, (0, -100)), (0.75, (100, 0)), (5 / 12, (-50, -86.6))])
def test_a_turn_starts_at_the_foot_and_goes_up_the_left(turn: float, spot: tuple[float, float]) -> None:
    assert fr.at(turn, 100, 0, 0) == pytest.approx(spot, abs=0.05)


@pytest.mark.parametrize("cabins, turn", [(12, 5 / 12), (12, 0.91), (8, 0.0), (16, 0.3)])
def test_one_cabin_is_one_and_hangs_straight_down(cabins: int, turn: float) -> None:
    paper = Print()
    pins = fr.wheel(paper, 640, 360, 304, cabins=cabins, turn=turn, size=1.0, hero=1.0, riders=False)
    assert len(pins) == cabins and pins[0] == pytest.approx(fr.at(turn, 304, 640, 360))
    assert all(math.dist(p, (640, 360)) == pytest.approx(304) for p in pins)
    drawn = _pins(paper)
    assert all(any(math.dist(p, d) < 0.5 for d in drawn) for p in pins)
    floors = [_bounds([q]) for q in _shapes(paper, fr.HERO)]
    assert any(b[0] == pytest.approx(pins[0][0] - 33) and b[2] == pytest.approx(pins[0][0] + 33) and b[3] == pytest.approx(pins[0][1] + 81) for b in floors)


def test_no_lamp_that_counts_a_month_hides_behind_a_cabin() -> None:
    pins = fr.wheel(Print(), 996, 311, 304, turn=5 / 12, months=12, lit=5, ground=706, size=1.0)
    spots = fr.lamps(Print(), 996, 311, 308, 12, 5, size=8, clear=True)
    for x, y in spots:
        for i, (px, py) in enumerate(pins):
            k = 1.62 if i == 0 else 1.0
            assert not (abs(x - px) < 39 * k + 4 and py - 10 < y < py + 81 * k + 4)


@pytest.mark.parametrize("values, total", [((22, 46, 91, 63), 100), ((1, 3), 12), ((0, 5, 5), 5)])
def test_a_wheel_turns_as_far_as_its_number(values: tuple[float, ...], total: float) -> None:
    paper = Print()
    spots = fr.dials(paper, values, total, (60, 100, 1100, 420))
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 59.9 and right <= 1160.1 and top >= 99.9 and bottom <= 520.1
    arcs = _shapes(paper, fr.CREAM)
    for ((x, y), r), value in zip(spots, values):
        wide = 22 * r / 150
        full = math.pi * ((r + wide / 2) ** 2 - (r - wide / 2) ** 2)
        area = sum(abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2 for q in arcs if len(q) > 4 and all(r - wide < math.dist(p, (x, y)) < r + wide for p in q) and max(math.dist(p, (x, y)) for p in q) > r + wide * 0.49)
        assert area / full == pytest.approx(value / total, abs=0.02)


@pytest.mark.parametrize("count", [1, 3, 30, 50, 97, 100])
def test_one_hung_cabin_is_one(count: int) -> None:
    box, paper = (500, 40, 740, 640), Print()
    lit = count // 3
    pins = fr.racks(paper, count, lit, box)
    assert len({(round(x), round(y)) for x, y in pins}) == count
    bodies = [q for q in _shapes(paper, fr.HERO) if len(q) == 28]
    assert len(bodies) == lit and len([q for q in _shapes(paper, fr.LILAC) if len(q) == 28]) == count - lit
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 499.9 and right <= 1240.1 and top >= 39.9 and bottom <= 680.1


@pytest.mark.parametrize("count, lit", [(100, 91), (12, 5), (18, 18)])
def test_one_lamp_is_one(count: int, lit: int) -> None:
    paper = Print()
    assert len(fr.lamps(paper, 640, 360, 290, count, lit)) == count
    assert len(_shapes(paper, fr.LIT)) == lit and len(_shapes(paper, fr.DIM)) == count - lit


def test_tickets_and_people_are_counted() -> None:
    paper = Print()
    assert len(fr.tickets(paper, 46, 10, (30, 34, 660, 652))) == 46
    assert len([q for q in _shapes(paper, fr.CREAM) if len(q) == 10]) == 10 and len([q for q in _shapes(paper, fr.ROSE) if len(q) == 10]) == 36
    places = fr.queue(Print(), 55, 214, 298, 18.4)
    assert len(places) == 55 and places[-1] - places[0] == pytest.approx(54 * 18.4)


def test_the_case_draws_the_numbers_of_the_meeting() -> None:
    source = {p.stem[:2]: ET.parse(p).getroot() for p in CASE.glob("*.svg")}
    circles = lambda page, color: sum(e.get("d").count("M") for e in page.iter(f"{SVG}path") if e.get("fill") == color)  # noqa: E731
    assert circles(source["02"], fr.LIT) == 91 and circles(source["02"], fr.HERO) == 9
    paper = Print()
    pins = fr.wheel(paper, 985, 165, 400, turn=0.91)
    turned = math.degrees(math.atan2(985 - pins[0][0], pins[0][1] - 165)) % 360
    assert turned == pytest.approx(0.91 * 360)


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6)])
def test_the_steps_hang_on_one_rim(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = fr.climb(paper, steps, (60, 100, 1160, 380), focus=focus)
    pins = [p for p, _ in spots]
    assert len(pins) == steps and all(a[0] < b[0] for a, b in zip(pins, pins[1:]))
    assert pins[0][1] == pytest.approx(pins[-1][1])
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 59.9 and right <= 1220.1 and top >= 99.9 and bottom <= 480.1


def test_a_window_cuts_at_its_edge() -> None:
    paper = Print()
    fr.wheel(fr.Window(paper, (100, 100, 400, 300)), 400, 300, 304)
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 99.9 and top >= 99.9 and right <= 500.1 and bottom <= 400.1


@pytest.mark.parametrize("draw", [
    lambda p: fr.wheel(p, 0, 0, 300, cabins=2), lambda p: fr.wheel(p, 0, 0, 300, cabins=17), lambda p: fr.wheel(p, 0, 0, 60), lambda p: fr.wheel(p, 0, 0, 300, focus=(12,)),
    lambda p: fr.dials(p, (1, 2), 0, (0, 0, 800, 400)), lambda p: fr.dials(p, (1, 9), 8, (0, 0, 800, 400)), lambda p: fr.dials(p, (1,) * 6, 8, (0, 0, 1200, 400)), lambda p: fr.dials(p, (1, 2), 8, (0, 0, 200, 400)),
    lambda p: fr.racks(p, 0, 0, (0, 0, 800, 600)), lambda p: fr.racks(p, 101, 0, (0, 0, 800, 600)), lambda p: fr.racks(p, 3, 4, (0, 0, 800, 600)), lambda p: fr.racks(p, 100, 1, (0, 0, 200, 200)),
    lambda p: fr.climb(p, 1, (0, 0, 800, 300)), lambda p: fr.climb(p, 7, (0, 0, 800, 300)), lambda p: fr.climb(p, 6, (0, 0, 300, 300)), lambda p: fr.climb(p, 2, (0, 0, 800, 90)),
    lambda p: fr.lamps(p, 0, 0, 300, 0, 0), lambda p: fr.lamps(p, 0, 0, 300, 5, 6), lambda p: fr.lamps(p, 0, 0, 100, 120, 6),
    lambda p: fr.tickets(p, 101, 1, (0, 0, 600, 600)), lambda p: fr.tickets(p, 60, 1, (0, 0, 200, 200)), lambda p: fr.queue(p, 61, 0, 0, 10), lambda p: fr.cabin(p, 0, 0, riders=4),
])
def test_impossible_wheels_are_explained(draw) -> None:
    with pytest.raises(fr.FerrisError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_wheels_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="wheelturns", focus=1, total=2000, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "gondolas"}, {"material": "gondolas", "count": 0}, {"material": "gondolas", "count": 101}, {"material": "gondolas", "count": True}, {"material": "gondolas", "count": 5, "lit": 6}, {"material": "gondolas", "count": 90, "box": [0, 0, 150, 150]},
    {"material": "wheelturns"}, {"material": "wheelturns", "items": _items(3)}, {"material": "wheelturns", "items": _items(1, 200)}, {"material": "wheelturns", "items": _items(1, 2), "total": "三"}, {"material": "wheelturns", "items": _items(2, 3), "focus": 3}, {"material": "wheelturns", "total": 99999999, "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "ferrisrim"}, {"material": "ferrisrim", "items": ["甲"]}, {"material": "ferrisrim", "items": ["甲", ""]}, {"material": "ferrisrim", "items": ["甲", "乙"], "focus": 0}, {"material": "ferrisrim", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "ferrisrim", "items": ["甲", "乙"], "box": [0, 0, 500, 110]},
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
        if e.get("fill") in {fr.HERO}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.05 * 1280 * 720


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
    board = {"deck": "ferris", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_ferris_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 620 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(fr.CREAM, fr.DUSK) >= 7 and contrast(fr.CREAM, fr.NIGHT) >= 7
    assert contrast(fr.HERO, fr.DUSK) >= 4.5 and contrast(fr.HERO, fr.NIGHT) >= 4.5
    assert contrast(fr.NIGHT, fr.DAWN) >= 7
    assert all(contrast(c, fr.DUSK) >= 3 for c in STYLE['kit']['chart']['context_ramp'])


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一家游乐园的一年", "社区花店的春夏秋冬", "十二个月，转一圈再来", "文旅夜场怎么开", "What a Ferris wheel taught our amusement park"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "ferris"


def test_does_not_push_others_aside() -> None:
    assert "ferris" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "ferris" not in _rank(**facts)[:5]
