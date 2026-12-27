"""M25: the pool style: a fingertip is exactly at its number, a floor is as deep as its number, one float is one."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import numpy as np
import pool_shapes as ps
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
PAGES = REFERENCES / "exemplars/pool"
CASE = ROOT / "evals/m14/pool/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/pool.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
SKIN = {tone for pair in ps.SKINS for tone in pair}


def _shapes(paper: Print, *colors: str) -> list:
    return [q for color, shapes in paper.layers if not colors or color in colors for q in shapes]


def _bounds(shapes) -> tuple[float, float, float, float]:
    points = [p for q in shapes for p in q]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize(("values", "total"), [((23, 50, 12, 36), 50), ((11000, 5400), 11000), ((70,), 100), ((1.5, 2.25, 3), 4)])
def test_a_fingertip_is_exactly_at_its_number(values: tuple[float, ...], total: float) -> None:
    paper, box = Print(), (180.0, 160.0, 900.0, 104.0 * len(values))
    tips = ps.race(paper, values, total, box, focus=1)
    for i, (v, (x, y)) in enumerate(zip(values, tips)):
        lane = [q for q in _shapes(paper, *SKIN) if abs(sum(p[1] for p in q) / len(q) - y) < 52]
        assert x == pytest.approx(180 + 900 * v / total)
        assert _bounds(lane)[2] == pytest.approx(x, abs=0.01), i
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 180 - 56 and y0 >= 146 and x1 <= 1094 and y1 <= 174 + box[3] + 8


def test_a_lane_rope_has_as_many_floats_as_asked() -> None:
    water = ps.Water(3, 100)
    for count in (1, 5, 50):
        paper, under = Print(), Print()
        middles = ps.rope(paper, under, water, (10, 300), count, 20)
        assert len(middles) == count and middles[-1][0] - middles[0][0] == pytest.approx(20 * (count - 1))
        assert sum(len(q) == 8 for q in _shapes(paper, ps.FOAM, ps.BLUE)) == count
        assert len(_shapes(under)) == count


@pytest.mark.parametrize("depths", [(0.6, 1.2, 2, 3.8), (30, 95, 60, 45, 20, 70), (5, 5), (3, 1)])
def test_a_floor_is_as_deep_as_its_number(depths: tuple[float, ...]) -> None:
    paper = Print()
    spots = ps.soundings(paper, depths, (100, 200, 1000, 400), focus=1)
    assert [(y - 200) / 400 * max(depths) for _, y in spots] == pytest.approx(list(depths))
    weights = sorted((q for q in _shapes(paper, ps.RED, ps.NAVY) if len(q) == 4), key=lambda q: min(p[0] for p in q))
    assert [max(p[1] for p in q) for q in weights] == pytest.approx([y for _, y in spots])


@pytest.mark.parametrize(("count", "done", "columns"), [(24, 21, 4), (100, 91, 20), (7, 0, 7), (12, 12, 5)])
def test_one_float_is_one(count: int, done: int, columns: int) -> None:
    paper = Print()
    spots = ps.winding(paper, count, done, (100, 60, 900, 600), columns)
    assert len({(round(a), round(b)) for a, b in spots}) == count
    assert sum(len(q) == 8 for q in _shapes(paper, ps.FOAM, ps.BLUE)) == done
    assert len(_shapes(paper, ps.LINE)) == count - done
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 100 and y0 >= 60 and x1 <= 1000 and y1 <= 660


def test_loose_floats_are_all_there_and_apart() -> None:
    paper = Print()
    spots = ps.adrift(paper, 46, 10, (560, 14, 704, 694), size=58)
    assert len(spots) == 46 and len(_shapes(paper, ps.BLUE)) == 36 and sum(len(q) == 8 for q in _shapes(paper, ps.FOAM)) == 10
    assert min(((a - c) ** 2 + (b - d) ** 2) ** 0.5 for i, (a, b) in enumerate(spots) for c, d in spots[:i]) >= 58


@pytest.mark.parametrize("pose", ps.POSES)
def test_figures_stand_where_they_are_put(pose: str) -> None:
    paper = Print()
    ps.figure(paper, pose, 640, 400, 1.5)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    if pose in {"glide", "stroke"}:
        assert x1 == pytest.approx(640, abs=0.01)
    else:
        assert y1 == pytest.approx(400, abs=22) and x0 < 640 < x1
    dry, wet = Print(), Print()
    ps.figure(dry, pose, 640, 400, 1.5, line=0)
    ps.figure(wet, pose, 640, 400, 1.5, line=350)
    assert _bounds(_shapes(wet)) == pytest.approx((x0, y0, x1, y1))
    assert ps.INK not in {c for c, _ in dry.layers}  # everything under water takes on its colour


@pytest.mark.parametrize("stroke", ps.STROKES)
def test_a_swimmer_from_above_reaches_exactly_to_the_point(stroke: str) -> None:
    paper = Print()
    ps.swimmer(paper, ps.Water(3, 100), 700, 300, stroke=stroke, splash=False)
    assert _bounds(_shapes(paper, *SKIN))[2] == pytest.approx(700, abs=0.01)


def test_still_water_has_no_net_of_light() -> None:
    water, box = ps.Water(11, 120), (0, 0, 1280, 720)
    rough = np.full((720, 1280), 0.05)
    rough[:, :640] = 1.0
    glow, bright = water.net(box, rough)
    assert bright and _bounds(bright)[2] < 700 and _bounds(glow)[2] < 700
    assert water.light()[0].mean() == pytest.approx(1.0, abs=0.35)
    again = ps.Water(11, 120).net(box, rough)
    assert again == (glow, bright)


@pytest.mark.parametrize("name", ps.THINGS)
def test_things_on_the_deck_can_be_cut_off(name: str) -> None:
    paper = Print()
    ps.put(paper, name, 500, 500, 1.0, 0.3, box=(480, 480, 100, 100))  # wide enough to reach the rim of the ring
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 480 - 1e-6 and y0 >= 480 - 1e-6 and x1 <= 580 + 1e-6 and y1 <= 580 + 1e-6


@pytest.mark.parametrize("draw", [
    lambda p: ps.race(p, (), 10, (100, 100, 900, 100)), lambda p: ps.race(p, (1,) * 7, 10, (100, 0, 900, 700)), lambda p: ps.race(p, (0, 5), 10, (100, 100, 900, 200)), lambda p: ps.race(p, (11, 5), 10, (100, 100, 900, 200)), lambda p: ps.race(p, (0.1, 9), 10, (100, 100, 900, 200)), lambda p: ps.race(p, (5, 9), 10, (100, 100, 900, 80)), lambda p: ps.race(p, (5, 9), 10, (100, 100, 900, 200), floats=400),
    lambda p: ps.soundings(p, (3,), (0, 0, 900, 300)), lambda p: ps.soundings(p, (3, 0), (0, 0, 900, 300)), lambda p: ps.soundings(p, (1, 100), (0, 0, 900, 300)), lambda p: ps.soundings(p, (1, 2, 3, 4, 5, 6), (0, 0, 300, 300)),
    lambda p: ps.winding(p, 5, 6, (0, 0, 500, 500), 3), lambda p: ps.winding(p, 100, 5, (0, 0, 100, 100), 10), lambda p: ps.adrift(p, 46, 20, (0, 0, 700, 700)), lambda p: ps.adrift(p, 400, 5, (0, 0, 300, 300)),
    lambda p: ps.figure(p, "dance", 0, 0), lambda p: ps.swimmer(p, ps.Water(), 0, 0, stroke="walk"), lambda p: ps.put(p, "whale", 0, 0), lambda p: ps.Water(3, 5), lambda p: ps.along(p, (0, 300), (100, 200), 50, 9), lambda p: ps.rope(p, p, ps.Water(), (0, 0), 0, 20),
])
def test_impossible_pools_are_explained(draw) -> None:
    with pytest.raises(ps.PoolError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}个", "value": v} for i, v in enumerate(values, 1)]


def test_materials_name_every_number_and_mark_one() -> None:
    words = list(ET.fromstring(_render(material="lanes", unit="米", total=50, focus=2, items=_items(23, 50))).iter("text"))
    assert [w.text for w in words] == ["第1个", "23 米", "第2个", "50 米", "0", "50 米"]
    assert [w.get("fill") for w in words[1:4:2]] == [STYLE["palette"][c] for c in ("text", "accent")]
    words = list(ET.fromstring(_render(material="depths", unit="人", focus=1, items=_items(1200, 2200))).iter("text"))
    assert [w.text for w in words] == ["第1个", "1,200 人", "第2个", "2,200 人"]
    assert words[1].get("fill") == STYLE["palette"]["accent"]


def test_materials_hand_on_their_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    seen, race = [], ps.race
    monkeypatch.setattr(ps, "winding", lambda p, count, done, *a, **k: seen.append((count, done)))
    monkeypatch.setattr(ps, "race", lambda p, values, total, *a, **k: seen.append((tuple(values), total, k["floats"])) or race(p, values, total, *a, **k))
    _render(material="floats", count=30, done=12)
    _render(material="floats", count=7)
    _render(material="lanes", items=_items(20, 50))
    _render(material="lanes", items=_items(20, 50), total=100)
    assert seen == [(30, 12), (7, 7), ((20, 50), 50, 50), ((20, 50), 100, 50)]


@pytest.mark.parametrize("raw", [
    {"material": "lanes"}, {"material": "lanes", "items": _items(1, 2, 3, 4, 5, 6, 7)}, {"material": "lanes", "items": _items(3, 0)}, {"material": "lanes", "items": _items(1, 900)}, {"material": "lanes", "items": _items(3, 5), "total": 4}, {"material": "lanes", "items": _items(3, 5), "total": True}, {"material": "lanes", "items": _items(3, 5), "focus": 3}, {"material": "lanes", "items": _items(3, 5), "box": [0, 0, 500, 300]}, {"material": "lanes", "items": _items(3, 5), "box": [0, 0, 900, 120]},
    {"material": "depths"}, {"material": "depths", "items": _items(3)}, {"material": "depths", "items": _items(0, 3)}, {"material": "depths", "items": _items(1, 90)}, {"material": "depths", "items": _items(2, 3), "focus": 0}, {"material": "depths", "items": _items(2, 3), "box": [0, 0, 900, 200]}, {"material": "depths", "items": [{"name": "很长很长很长很长很长的名字", "value": v} for v in (3, 5, 4)], "box": [0, 0, 700, 400]},
    {"material": "floats"}, {"material": "floats", "count": 0}, {"material": "floats", "count": 101}, {"material": "floats", "count": True}, {"material": "floats", "count": 5, "done": 6}, {"material": "floats", "count": 90, "box": [0, 0, 230, 120]},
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
def test_red_stays_rare(page: Path) -> None:
    """Red is for caps, one marked thing and the words that matter; never a surface."""
    area = 0.0
    for e in ET.parse(page).getroot().iter(f"{SVG}path"):
        if e.get("fill") in {ps.RED, ps.WINE}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.012 * 1280 * 720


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
    board = {"deck": "pool", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["游到对岸", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_on_the_deck(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_pool_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 510 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_deck_sky_deep_water_and_night() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(ps.WHITE, ps.LINE) >= 4.5
    assert contrast(ps.WHITE, ps.NIGHT_DECK) >= 7 and contrast(ps.LAMP, ps.NIGHT_DECK) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一个午间游泳班的八个星期", "健身房会员的年度训练计划", "第一次跑完马拉松", "社区泳池的夏季活动", "A summer camp learns swimming"])
def test_recommended_for_getting_there_stroke_by_stroke(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "pool"


def test_does_not_push_others_aside() -> None:
    assert "pool" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "pool" not in _rank(**facts)[:5]
