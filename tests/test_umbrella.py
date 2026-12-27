"""M27: the umbrella style: one umbrella is one person, a canopy is divided and a gauge filled exactly by the numbers."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import umbrella_shapes as um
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
PAGES = REFERENCES / "exemplars/umbrella"
CASE = ROOT / "evals/m14/umbrella/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/umbrella.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values", [(90, 150, 270, 210), (11000, 5400), (1, 5, 2, 4, 3, 6, 7)])
def test_water_stands_as_high_as_its_number(values: tuple[float, ...]) -> None:
    tubes = um.gauges(Print(), values, (60, 100, 1100, 520))
    foot = 100 + 520 - 16 - 6
    heights = [foot - level for _, level in tubes]
    assert [h / max(heights) for h in heights] == pytest.approx([v / max(values) for v in values])
    assert min(level for _, level in tubes) > 126  # below the brim


@pytest.mark.parametrize("values", [(45, 25, 18, 12), (1, 1), (80, 6, 6, 6), (5, 1, 4, 2, 3, 6)])
def test_a_canopy_is_divided_exactly(values: tuple[float, ...]) -> None:
    shares = um.canopy(Print(), values, 640, 360, 300)
    turn = -math.pi / 2
    for (_, angle), value in zip(shares, values):
        wide = 2 * math.pi * value / sum(values)
        assert angle == pytest.approx(turn + wide / 2)
        turn += wide


@pytest.mark.parametrize("count", [1, 2, 7, 46, 97, 100, 120])
def test_one_umbrella_is_one_person_and_none_touch(count: int, monkeypatch: pytest.MonkeyPatch) -> None:
    seen, real = [], um.brolly
    monkeypatch.setattr(um, "brolly", lambda *a, **k: seen.append((a, k)) or real(*a, **k))
    done, box = count // 2, (500, 40, 740, 640)
    spots = um.crowd(Print(), count, done, box)
    r = um.places(count, box)[1]
    assert len(spots) == len(seen) == count and sum(k["shadow"] is not None for _, k in seen) == done
    assert all(math.dist(a, b) >= 2 * r for i, a in enumerate(spots) for b in spots[:i])
    assert all(500 <= x - r and x + r <= 1240 and 40 <= y - r and y + r <= 680 for x, y in spots)


def test_every_panel_reaches_the_ribs() -> None:
    paper = Print()
    um.brolly(paper, 400, 300, 120, (um.NAVY,), shadow=None, feet=False)
    panels = [s for _, shapes in paper.layers for s in shapes if len(s) == 10]
    assert len(panels) == 8 and all(math.dist(p, (400, 300)) == pytest.approx(120) for s in panels for p in (s[1], s[-1]))


def test_the_light_comes_from_the_upper_left() -> None:
    assert contrast(um.lit(um.TEAL, 0.75), um.WHITE) > contrast(um.TEAL, um.WHITE) > contrast(um.lit(um.TEAL, 0.75 + math.pi), um.WHITE)


def test_rain_and_ripples_keep_off_the_words() -> None:
    keep = (100, 100, 500, 300)
    paper = Print()
    um.ripples(paper, 200, um.PAGE, "#111111", keep=keep)
    um.rain(paper, 200, um.PAGE, "#222222", keep=keep)
    points = [p for _, shapes in paper.layers for s in shapes for p in s]
    assert points and not any(102 < x < 598 and 102 < y < 398 for x, y in points)


@pytest.mark.parametrize("draw", [
    lambda p: um.crowd(p, 0, 0, (0, 0, 800, 600)), lambda p: um.crowd(p, 121, 1, (0, 0, 800, 600)), lambda p: um.crowd(p, 5, 6, (0, 0, 800, 600)), lambda p: um.crowd(p, 100, 5, (0, 0, 200, 200)),
    lambda p: um.canopy(p, (1,), 0, 0, 200), lambda p: um.canopy(p, (1, 90), 0, 0, 200), lambda p: um.canopy(p, (1, 2), 0, 0, 60), lambda p: um.canopy(p, (0, 2), 0, 0, 200),
    lambda p: um.gauges(p, (1,), (0, 0, 800, 600)), lambda p: um.gauges(p, (1, 90), (0, 0, 800, 600)), lambda p: um.gauges(p, (1, 2), (0, 0, 120, 600)),
])
def test_impossible_streets_are_explained(draw) -> None:
    with pytest.raises(um.UmbrellaError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


@pytest.mark.parametrize("material", ["raingauges", "canopyshares"])
def test_materials_name_every_number_and_mark_one(material: str) -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material=material, focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


def test_words_beside_a_canopy_never_overlap() -> None:
    for values in ((80, 6, 6, 6), (6, 6, 6, 80), (30, 5, 5, 5, 5, 50)):
        spots = [(float(w.get("x")), float(w.get("y"))) for w in ET.fromstring(_render(material="canopyshares", items=_items(*values))).iter("text")]
        for i, (x, y) in enumerate(spots):
            assert all(abs(x - u) > 200 or abs(y - v) >= 28 for u, v in spots[:i]), values


@pytest.mark.parametrize("raw", [
    {"material": "brollies"}, {"material": "brollies", "count": 0}, {"material": "brollies", "count": 121}, {"material": "brollies", "count": True}, {"material": "brollies", "count": 5, "lit": 6}, {"material": "brollies", "count": 90, "box": [0, 0, 160, 160]},
    {"material": "canopyshares"}, {"material": "canopyshares", "items": _items(3)}, {"material": "canopyshares", "items": _items(1, 60)}, {"material": "canopyshares", "items": _items(2, 3), "focus": 0}, {"material": "canopyshares", "items": _items(2, 3), "box": [0, 0, 300, 300]},
    {"material": "raingauges"}, {"material": "raingauges", "items": _items(3)}, {"material": "raingauges", "items": _items(1, 60)}, {"material": "raingauges", "items": _items(2, 3), "focus": 3}, {"material": "raingauges", "items": _items(12345678, 23456789, 3), "box": [0, 0, 400, 400]},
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
        if e.get("fill") in {um.RED, um.CORAL}:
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
    board = {"deck": "umbrella", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_umbrella_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 680 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(um.INK, um.MIST) >= 7 and contrast(um.RED, um.MIST) >= 4.5
    assert contrast(um.WHITE, um.STONES[3]) >= 4.5 and contrast("#F9D95C", um.STONES[3]) >= 4
    assert contrast(um.INK, "#E4DCC7") >= 7 and contrast(um.RED, "#E4DCC7") >= 4


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["雨季的门店客流", "梅雨季的到店人数", "天气怎么影响到店人数", "家庭保障计划", "How rainy days change foot traffic"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "umbrella"


def test_does_not_push_others_aside() -> None:
    assert "umbrella" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "umbrella" not in _rank(**facts)[:5]
