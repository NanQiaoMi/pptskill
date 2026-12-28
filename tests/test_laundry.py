"""M34: the laundry style: what still drips is what is not done yet."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import laundry_shapes as ls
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
PAGES = REFERENCES / "exemplars/laundry"
CASE = ROOT / "evals/m14/laundry/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/laundry.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values", [(3, 5, 8, 12), (11000, 5400), (3, 5, 2, 4, 3, 6, 1), (70, 64)])
def test_towels_hang_down_as_far_as_the_numbers(values: tuple[float, ...]) -> None:
    paper = Print()
    spots = ls.towels(paper, values, (40, 100, 1200, 520), focus=1)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 39 and x1 <= 1241 and y0 >= 99 and y1 <= 621
    line, most = 122, max(values)
    longest = max(low - line for _, low in spots)
    assert [(low - line) / longest for _, low in spots] == pytest.approx([v / most for v in values])
    cloth = _shapes(paper, ls.ROSE, ls.SNOW)
    assert _bounds(cloth)[1] == pytest.approx(line, abs=0.1) and _bounds(cloth)[3] == pytest.approx(line + longest, abs=0.1)


@pytest.mark.parametrize("what", list(ls.GARMENTS))
@pytest.mark.parametrize("drops", range(7))
def test_as_many_drops_fall_as_it_says(what: str, drops: int, monkeypatch) -> None:
    fallen, pegs = [], []
    monkeypatch.setattr(ls, "drop", lambda paper, x, y, k=1.0: fallen.append((x, y)))
    monkeypatch.setattr(ls, "peg", lambda paper, x, y, turn=0.0, k=1.0: pegs.append((x, y)))
    paper = Print()
    line = ls.rope(paper, [(0, 300), (400, 340), (900, 200)])
    low = ls.hang(paper, what, 500, line, drops=drops)
    assert len(fallen) == len(set(fallen)) == drops and all(y > low for _, y in fallen)
    assert len(pegs) == 2 and all(y == pytest.approx(ls.on(line, x)[0]) for x, y in pegs)
    assert all(math.dist(a, b) > 17 for i, a in enumerate(fallen) for b in fallen[:i])


@pytest.mark.parametrize("count, dry", [(20, 12), (1, 0), (100, 100), (9, 4), (46, 10)])
def test_those_that_are_not_dry_drip(count: int, dry: int, monkeypatch) -> None:
    paper = Print()
    ls.socks(paper, count, dry, (100, 50, 800, 620))
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 901 and y0 >= 49 and y1 <= 671
    calls = []
    monkeypatch.setattr(ls, "hang", lambda paper, what, x, line, k=1.0, drops=0, color=None, drip=1.0: calls.append((x, line[0][1], drops, color)))
    ls.socks(Print(), count, dry, (100, 50, 800, 620))
    assert len({c[:2] for c in calls}) == count and [c[2:] for c in calls] == [(0, ls.ORANGE)] * dry + [(2, ls.NAVY)] * (count - dry)


def test_the_pages_count_what_they_say(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(ls, "hang", lambda paper, what, x, line, k=1.0, drops=0, color=None, drip=1.0: calls.append((line[0][1], drops, color)))
    ls.socks(Print(), 46, 10, (610, 30, 650, 660), colors=(ls.NAVY, ls.ORANGE), across=10, wet=False)
    assert [c[2] for c in calls] == [ls.NAVY] * 10 + [ls.ORANGE] * 36 and not any(c[1] for c in calls)
    assert [sum(c[0] == y for c in calls) for y in sorted({c[0] for c in calls})] == [10, 10, 10, 10, 6]


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_one_drop_less_at_every_step(steps: int, focus: int | None, monkeypatch) -> None:
    paper = Print()
    spots = ls.drying(paper, steps, (60, 100, 1160, 420), focus=focus)
    assert [x for x, _ in spots] == pytest.approx([60 + 1160 / steps * (i + 0.5) for i in range(steps)])
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 59 and x1 <= 1221 and y0 >= 99 and y1 <= 521
    calls = []
    monkeypatch.setattr(ls, "hang", lambda paper, what, x, line, k=1.0, drops=0, color=None, drip=1.0: calls.append((drops, color)))
    ls.drying(Print(), steps, (60, 100, 1160, 420), focus=focus)
    done = focus or steps
    assert calls == [(steps - i, ls.SUN if i == focus else ls.SNOW) for i in range(1, done + 1)]


def test_a_basket_stands_on_the_ground() -> None:
    for folded in (False, True):
        paper = Print()
        top = ls.basket(paper, 600, 650, 400, folded=folded)
        x0, y0, x1, y1 = _bounds(_shapes(paper))
        assert y1 == pytest.approx(650, abs=0.5) and y0 == pytest.approx(top, abs=2) and (x0, x1) == pytest.approx((396, 804), abs=2)


@pytest.mark.parametrize("draw", [
    lambda p: ls.towels(p, (1,), (0, 0, 800, 600)), lambda p: ls.towels(p, (0, 2), (0, 0, 800, 600)), lambda p: ls.towels(p, (1, 2), (0, 0, 60, 600)), lambda p: ls.towels(p, (1, 900), (0, 0, 800, 600)),
    lambda p: ls.drying(p, 1, (0, 0, 800, 300)), lambda p: ls.drying(p, 7, (0, 0, 800, 300)), lambda p: ls.drying(p, 3, (0, 0, 800, 40)), lambda p: ls.drying(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: ls.socks(p, 0, 0, (0, 0, 800, 600)), lambda p: ls.socks(p, 101, 5, (0, 0, 800, 600)), lambda p: ls.socks(p, 5, 6, (0, 0, 800, 600)), lambda p: ls.socks(p, 60, 0, (0, 0, 90, 90)),
    lambda p: ls.garment(p, "hat", 0, 0), lambda p: ls.hang(p, "tee", 300, [(0, 0), (600, 0)], drops=7),
])
def test_impossible_drawings_are_explained(draw) -> None:
    with pytest.raises(ls.LaundryError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_every_number_has_its_name_and_one_is_marked() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="towelrow", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "sockcount"}, {"material": "sockcount", "count": 0}, {"material": "sockcount", "count": 101}, {"material": "sockcount", "count": True}, {"material": "sockcount", "count": 5, "lit": 6}, {"material": "sockcount", "count": 9, "box": [0, 0, 40, 40]},
    {"material": "towelrow"}, {"material": "towelrow", "items": _items(3)}, {"material": "towelrow", "items": _items(2, 3), "focus": 3}, {"material": "towelrow", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "drysteps"}, {"material": "drysteps", "items": ["甲"]}, {"material": "drysteps", "items": ["甲", ""]}, {"material": "drysteps", "items": ["甲", "乙"], "focus": 0}, {"material": "drysteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "drysteps", "items": ["甲", "乙"], "box": [0, 0, 200, 70]},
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
        if e.get("fill") in {"#B0122A"}:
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
    board = {"deck": "laundry", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_laundry_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 800 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert all(contrast(c, sky) >= 4.5 for c in (ls.INK, ls.RED) for sky in (ls.BLUE, ls.PALE))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["分批交付：先收回来三件", "洗衣店的一周", "晾干了再收，分批验收", "Deliver in batches: hang it out to dry"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "laundry"


def test_does_not_push_others_aside() -> None:
    assert "laundry" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "laundry" not in _rank(**facts)[:5]
