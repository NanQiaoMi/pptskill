"""M25: the still-life style: a vessel is as high as its number, a shadow is as long as the hour makes it, one cup is one."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import still_shapes as sl
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from cyanotype_shapes import Print
from page_visuals import text_width
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/still"
CASE = ROOT / "evals/m14/still/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/still.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _bounds(shapes) -> tuple[float, float, float, float]:
    points = [p for q in shapes for p in q]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}个", "value": v} for i, v in enumerate(values, 1)]


def _drawn(view: sl.View, v: sl.Vessel) -> tuple[float, float, float, float]:
    paper = Print()
    sl.put(paper, view, v)
    return _bounds([q for _, shapes in paper.layers for q in shapes])


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("values", [(240, 60, 180, 320), (24, 21), (11000, 5400), (5, 5, 5)])
def test_a_vessel_is_as_high_as_its_number(values: tuple[float, ...]) -> None:
    view, largest = sl.View(13, 0, 600), max(values)
    kinds = [sl.fitting(v, largest) for v in values]
    row = sl.measured(view, values, [200 + 260 * i for i in range(len(values))], 84, 410, kinds, ["cream"] * len(values))
    for v, one in zip(values, row):
        top, foot = sl.extent(view, one)
        assert foot - top == pytest.approx(410 * v / largest, abs=0.05)
        x0, y0, x1, y1 = _drawn(view, one)
        assert y1 - y0 == pytest.approx(410 * v / largest, abs=1.2) and x1 - x0 == pytest.approx(168, abs=1.5)


@pytest.mark.parametrize("hours", [(9, 11, 13, 15), (8, 12), (8.5, 10, 12, 14, 16)])
def test_a_shadow_is_as_long_as_the_sun_makes_it(hours: tuple[float, ...]) -> None:
    got = sl.daylight(Print(), sl.View(40), hours, 300, 500, 40, 200)
    for hour, (long, _, _) in zip(hours, got):
        angle = math.radians((hour - 12) * 15)
        height = math.asin(math.cos(math.radians(31)) * math.cos(angle))
        assert long == pytest.approx(1 / math.tan(height))
    noon = [long for long, _, _ in got]
    assert min(noon) == noon[min(range(len(hours)), key=lambda i: abs(hours[i] - 12))]


@pytest.mark.parametrize(("count", "done", "columns"), [(36, 31, 6), (100, 91, 10), (7, 0, 7), (12, 12, 5)])
def test_one_cup_is_one(count: int, done: int, columns: int) -> None:
    paper = Print()
    spots = sl.shelf(paper, count, done, (100, 40, 700, 640), columns)
    assert len(set(spots)) == count
    hollow = [q for color, shapes in paper.layers if color == sl.shades("cream")["mid"] for q in shapes if sl._area(q) > 0]
    near = lambda q: min(range(count), key=lambda i: math.dist(spots[i], (sum(p[0] for p in q) / len(q), max(p[1] for p in q))))  # noqa: E731
    assert {near(q) for q in hollow} == set(range(done))
    assert sum(len(shapes) for color, shapes in paper.layers if color == sl.WOOD_DARK) == 2 * (count - done)  # a ring is an outside and an inside
    x0, y0, x1, y1 = _bounds([q for _, shapes in paper.layers for q in shapes])
    assert x0 >= 99.9 and y0 >= 39 and x1 <= 800.1 and y1 <= 684


@pytest.mark.parametrize("kind", sl.KINDS)
def test_every_vessel_stands_on_its_foot_and_has_a_light_and_a_dark_side(kind: str) -> None:
    view, v = sl.View(13, 0, 500), sl.Vessel(kind, 400, 0, 90, 90 if kind in ("bowl", "cup", "lid") else 200, "sage")
    paper = Print()
    sl.put(paper, view, v)
    colors = sl.shades("sage")
    assert {colors["light"], colors["mid"], colors["dark"]} <= {color for color, _ in paper.layers}
    assert max(p[0] for q in sl.cast(view, v) for p in q) > 490  # and the shadow falls to the right
    image = Image.new("L", (800, 600))
    for color, shapes in paper.layers:
        for q in shapes:
            if sl._area(q) > 0:
                ImageDraw.Draw(image).polygon(q, fill=int(color[1:3], 16))
    row = [t for t in image.crop((300, 440, 500, 441)).getdata() if t]
    third = len(row) // 3
    if kind == "lid":
        return  # nearly flat: its light and shade lie one behind the other
    assert sum(row[:third]) > 1.15 * sum(row[-third:])  # lit from the left


@pytest.mark.parametrize("draw", [
    lambda: sl.measured(sl.View(), (), (), 80, 400, (), ()), lambda: sl.measured(sl.View(), (1, 2, 3, 4, 5, 6), range(6), 80, 400, ["jar"] * 6, ["red"] * 6), lambda: sl.measured(sl.View(), (0, 5), (0, 200), 80, 400, ["jar"] * 2, ["red"] * 2), lambda: sl.measured(sl.View(), (1, 90), (0, 200), 80, 400, ["jar"] * 2, ["red"] * 2),
    lambda: sl.sun(5), lambda: sl.daylight(Print(), sl.View(40), (9,), 0, 0, 40, 200), lambda: sl.daylight(Print(), sl.View(40), (11, 9), 0, 0, 40, 200), lambda: sl.daylight(Print(), sl.View(40), (9, 9.2), 0, 0, 40, 200),
    lambda: sl.shelf(Print(), 5, 6, (0, 0, 400, 400), 3), lambda: sl.shelf(Print(), 0, 0, (0, 0, 400, 400), 3), lambda: sl.shelf(Print(), 100, 9, (0, 0, 100, 100), 10), lambda: sl.cast(sl.View(), sl.Vessel("jar", 0, 0, 50, 90), (1, 0, 0)),
])
def test_impossible_tables_are_explained(draw) -> None:
    with pytest.raises(sl.StillError, match=r"[\u4e00-\u9fff]"):
        draw()


# ---------------------------------------------------------------- materials


def test_materials_name_every_number_and_mark_one() -> None:
    words = list(ET.fromstring(_render(material="vessels", unit="件", focus=2, items=_items(60, 320))).iter("text"))
    text = ["".join(w.itertext()) for w in words]
    assert all(any(w in line for line in text) for w in ("第1个", "60", "第2个", "320"))
    assert STYLE["palette"]["accent"] in {w.get("fill") for w in words}
    assert STYLE["palette"]["accent"] not in {w.get("fill") for w in ET.fromstring(_render(material="vessels", items=_items(60, 320))).iter("text")}


def test_materials_hand_on_their_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    seen, measured, daylight = [], sl.measured, sl.daylight
    monkeypatch.setattr(sl, "shelf", lambda p, count, done, *a, **k: seen.append((count, done)))
    monkeypatch.setattr(sl, "measured", lambda view, values, *a, **k: seen.append(tuple(values)) or measured(view, values, *a, **k))
    monkeypatch.setattr(sl, "daylight", lambda p, view, hours, *a, **k: seen.append(tuple(hours)) or daylight(p, view, hours, *a, **k))
    _render(material="shelf", count=30, done=12)
    _render(material="shelf", count=7)
    _render(material="vessels", items=_items(200, 320))
    _render(material="daylight", items=_items(9, 12.5, 15))
    assert (30, 12) in seen and (7, 7) in seen and (200, 320) in seen and (9, 12.5, 15) in seen


@pytest.mark.parametrize("raw", [
    {"material": "vessels"}, {"material": "vessels", "items": _items(5)}, {"material": "vessels", "items": _items(*range(1, 7))}, {"material": "vessels", "items": _items(5, 0)}, {"material": "vessels", "items": _items(1, 500)}, {"material": "vessels", "items": _items(5, 6), "focus": 3}, {"material": "vessels", "items": _items(5, 6), "box": [0, 0, 300, 90]},
    {"material": "daylight"}, {"material": "daylight", "items": _items(9)}, {"material": "daylight", "items": _items(11, 9)}, {"material": "daylight", "items": _items(5, 9)}, {"material": "daylight", "items": _items(9, 15), "box": [0, 0, 200, 90]},
    {"material": "shelf"}, {"material": "shelf", "count": 0}, {"material": "shelf", "count": 61}, {"material": "shelf", "count": True}, {"material": "shelf", "count": 5, "done": 6}, {"material": "shelf", "count": 60, "box": [0, 0, 90, 90]},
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
def test_at_most_one_thing_is_red(page: Path) -> None:
    """One red vessel throws one red middle tone; the shelf and the hours never use red for a cup."""
    red = {sl.shades("red", dusk)["mid"] for dusk in (0, 0.25)}
    groups = [g for g in ET.parse(page).getroot().iter(f"{SVG}g") if any(e.get("fill") in red for e in g.iter(f"{SVG}path"))]
    assert len(groups) <= 1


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
    board = {"deck": "still", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["停窑的夏天", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help"])
def test_cover_titles_are_whole_and_clear_of_the_vessels(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_still_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 640 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_wall_table_and_night() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], ground) >= 4.5 for c in ("text", "accent") for ground in (sl.WALL, sl.TABLE))
    assert contrast(colors["muted"], colors["bg"]) >= 4.5
    assert contrast(sl.CREAM, sl.NIGHT) >= 7 and contrast(sl.CREAM, sl.NIGHT_TABLE) >= 7 and contrast(sl.GLOW, sl.NIGHT) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一家手作杂货铺的四季", "新一季餐具与食器", "家居品牌的生活方式提案", "街角小店这一年"])
def test_recommended_for_things_on_a_table(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "still"


def test_does_not_push_others_aside() -> None:
    assert "still" in style_registry.flagships()
    for topic, first in (("一窑青花瓷", "porcelain"), ("森林与湿地的一年", "qinglv"), ("一座标本馆的一年", "cyanotype"), ("博物馆新展的参观动线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "still" not in _rank(**facts)[:5]
