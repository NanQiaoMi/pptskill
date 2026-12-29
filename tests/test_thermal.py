"""M38: the thermal style: ten colours from cold to hot, and a spot covers exactly as much as its number."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import thermal_shapes as th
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
PAGES = REFERENCES / "exemplars/thermal"
CASE = ROOT / "evals/m14/thermal/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/thermal.json").read_text("utf-8"))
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


def _area(ring) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, [*ring[1:], ring[0]]))) / 2


def test_warmer_lies_on_colder() -> None:
    paper = Print()
    th.heat(paper, th.hand(640, 600, 1.2))
    order = [th.RAMP.index(color) for color, _ in paper.layers]
    assert order == sorted(order) and order[-1] == 9
    size = {color: sum(map(_area, shapes)) for color, shapes in paper.layers}
    warm = [size[c] for c in th.RAMP[3:]]
    assert warm == sorted(warm, reverse=True)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= -0.1 and y0 >= -0.1 and x1 <= 1280.1 and y1 <= 720.1


def test_a_hand_that_has_been_gone_longer_is_colder() -> None:
    fresh, old = th.hand(640, 600), th.hand(640, 600, hot=0.5)
    assert old.max() == pytest.approx(fresh.max() / 2) and th.region(old, 0.9)._raw() == []


@pytest.mark.parametrize("area, bands, stretch", [(40000, 7.6, 1), (9000, 2, 1.9), (3000, 1, 0.7)])
def test_a_spot_covers_what_it_says(area: float, bands: float, stretch: float) -> None:
    paper = Print()
    th.spot(paper, 500, 300, area, bands, stretch=stretch, seed=2)
    assert len(_shapes(paper)) == math.ceil(bands) and max(map(_area, _shapes(paper))) == pytest.approx(area, rel=1e-6)


@pytest.mark.parametrize("values", [(1, 2, 3, 4), (11000, 5400), (3, 5, 2, 4, 3, 6, 2), (70, 64)])
def test_each_spot_covers_as_much_as_its_number(values: tuple[float, ...], monkeypatch) -> None:
    paper, areas, spot = Print(), [], th.spot
    monkeypatch.setattr(th, "spot", lambda paper, x, y, area, bands, **more: (areas.append((area, bands)), spot(paper, x, y, area, bands, **more)))
    spots = th.warmth(paper, values, (40, 100, 1200, 520))
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 39 and x1 <= 1241 and y0 >= 99 and y1 <= 621 and len(spots) == len(values)
    assert [a / max(q for q, _ in areas) for a, _ in areas] == pytest.approx([v / max(values) for v in values])
    assert sorted(areas) == sorted(areas, key=lambda q: q[1])


@pytest.mark.parametrize("count, lit, across", [(30, 26, 5), (1, 0, None), (1, 1, None), (100, 100, None), (9, 4, None), (46, 10, 7)])
def test_as_many_count_as_it_says(count: int, lit: int, across: int | None) -> None:
    paper = Print()
    spots = th.warm_spots(paper, count, lit, (100, 50, 800, 620), across=across)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 901 and y0 >= 49 and y1 <= 671 and len(set(spots)) == count
    assert len(_shapes(paper, th.RAMP[4])) == lit and len(_shapes(paper, th.RAMP[2])) == count - lit


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_it_is_at_the_step_that_matters(steps: int, focus: int | None, monkeypatch) -> None:
    paper = Print()
    spots = th.heating(paper, steps, (60, 100, 1160, 420), focus=focus)
    assert [x for x, _ in spots] == pytest.approx([60 + 1160 / steps * (i + 0.5) for i in range(steps)])
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 59 and x1 <= 1221 and y0 >= 99 and y1 <= 521.5
    hot = []
    monkeypatch.setattr(th, "spot", lambda paper, x, y, area, bands, **more: hot.append((area, bands)))
    th.heating(Print(), steps, (60, 100, 1160, 420), focus=focus)
    assert len(hot) == (focus or steps) and hot == sorted(hot) and hot[-1][1] == pytest.approx(7.6)


@pytest.mark.parametrize("draw", [
    lambda p: th.warmth(p, (1,), (0, 0, 800, 600)), lambda p: th.warmth(p, (0, 2), (0, 0, 800, 600)), lambda p: th.warmth(p, (1, 2), (0, 0, 40, 600)), lambda p: th.warmth(p, (1, 900), (0, 0, 800, 600)),
    lambda p: th.heating(p, 1, (0, 0, 800, 300)), lambda p: th.heating(p, 7, (0, 0, 800, 300)), lambda p: th.heating(p, 3, (0, 0, 800, 50)), lambda p: th.heating(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: th.warm_spots(p, 0, 0, (0, 0, 800, 600)), lambda p: th.warm_spots(p, 101, 5, (0, 0, 800, 600)), lambda p: th.warm_spots(p, 5, 6, (0, 0, 800, 600)), lambda p: th.warm_spots(p, 60, 0, (0, 0, 90, 90)),
])
def test_impossible_drawings_are_explained(draw) -> None:
    with pytest.raises(th.ThermalError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_every_number_has_its_name_and_one_is_marked() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="heatspots", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "heatcount"}, {"material": "heatcount", "count": 0}, {"material": "heatcount", "count": 101}, {"material": "heatcount", "count": True}, {"material": "heatcount", "count": 5, "lit": 6}, {"material": "heatcount", "count": 9, "box": [0, 0, 40, 40]},
    {"material": "heatspots"}, {"material": "heatspots", "items": _items(3)}, {"material": "heatspots", "items": _items(2, 3), "focus": 3}, {"material": "heatspots", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "heatsteps"}, {"material": "heatsteps", "items": ["甲"]}, {"material": "heatsteps", "items": ["甲", ""]}, {"material": "heatsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "heatsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "heatsteps", "items": ["甲", "乙"], "box": [0, 0, 200, 70]},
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
        if e.get("fill") in {"#FFC637"}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.2 * 1280 * 720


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
    board = {"deck": "thermal", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_thermal_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 620 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert all(contrast(c, ground) >= 4.5 for c in (th.WHITE, th.GOLD, th.LILAC) for ground in th.RAMP[:3])


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["散场以后，余温还在", "这场活动热度有多高", "商品页热力图：哪里最热", "Afterglow: the buzz after the launch"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "thermal"


def test_does_not_push_others_aside() -> None:
    assert "thermal" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "thermal" not in _rank(**facts)[:5]
