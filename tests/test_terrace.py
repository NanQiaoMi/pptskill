"""M26: the terrace style: one field is one, a step is as high as its number, falling water is as wide as its number."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import terrace_shapes as tr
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
PAGES = REFERENCES / "exemplars/terrace"
CASE = ROOT / "evals/m14/terrace/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/terrace.json").read_text("utf-8"))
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


@pytest.mark.parametrize("count", [1, 2, 7, 13, 40, 46, 97, 100])
def test_one_field_is_one(count: int) -> None:
    land = tr.plots(count, (500, 40, 740, 640))
    spots = tr.order(land)
    assert len(spots) == count
    paper = Print()
    tr.paint(paper, land, lambda k, j: tr.WATER)
    assert len(_shapes(paper, tr.WATER)) == count
    for spot in spots:  # every field can be seen
        _, _, wide, deep = land.middle(*spot)
        assert wide > 25 and deep > 12, spot


def test_fields_stay_in_their_box_and_their_level() -> None:
    box = (500, 40, 740, 640)
    land = tr.plots(60, box)
    for k, j in tr.order(land):
        shape = land.field(k, j)
        assert all(box[0] - 1 <= x <= box[0] + box[2] + 1 and box[1] - 1 <= y <= box[1] + box[3] + 1 for x, y in shape)
        assert all(land.at(k, x) - 0.5 <= y <= max(land.at(k + 1, x), land.at(k, x) + land.lips[k] * 0.55) + 0.5 for x, y in shape)


@pytest.mark.parametrize("seed", [12, 31, 61, 232])
def test_a_hillside_fills_the_page_and_grows_towards_us(seed: int) -> None:
    land = tr.slope(300, 15, seed=seed)
    assert min(land.lines[-1]) >= 736
    assert all(low > top for a, b in zip(land.lines, land.lines[1:]) for top, low in zip(a, b))
    assert land.lips[0] < 3 < 10 < land.lips[-1]


@pytest.mark.parametrize("values", [(210, 270, 340, 420), (11000, 5400), (1, 5, 2, 4, 3, 6)])
def test_a_step_is_as_high_as_its_number(values: tuple[float, ...]) -> None:
    tops = tr.stairs(Print(), values, (60, 100, 900, 530), focus=1)
    assert [630 - y for _, y in tops] == pytest.approx([500 * v / max(values) for v in values])


def test_falling_water_is_as_wide_as_its_number() -> None:
    values, paper = (100, 76, 48, 20), Print()
    tr.cascade(paper, values, (300, 100, 600, 520))
    falls = sorted((shape for shape in _shapes(paper, tr.WATER_DEEP)), key=lambda q: min(y for _, y in q))
    wide = [max(x for x, _ in q) - min(x for x, _ in q) for q in falls]
    assert wide == pytest.approx([600 * 0.52 * v / 100 for v in values])


@pytest.mark.parametrize("draw", [
    lambda p: tr.plots(0, (0, 0, 800, 600)), lambda p: tr.plots(101, (0, 0, 800, 600)), lambda p: tr.plots(80, (0, 0, 200, 200)),
    lambda p: tr.stairs(p, (1,), (0, 0, 800, 600)), lambda p: tr.stairs(p, (1, 90), (0, 0, 800, 600)), lambda p: tr.stairs(p, (0, 3), (0, 0, 800, 600)), lambda p: tr.stairs(p, (1, 2), (0, 0, 150, 600)),
    lambda p: tr.cascade(p, (1,), (0, 0, 800, 600)), lambda p: tr.cascade(p, (1, 0), (0, 0, 800, 600)), lambda p: tr.cascade(p, (3, 2), (0, 0, 800, 150)),
])
def test_impossible_fields_are_explained(draw) -> None:
    with pytest.raises(tr.TerraceError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_what_is_not_done_lies_dry(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = []
    monkeypatch.setattr(tr, "paint", lambda paper, land, look, **k: seen.append([look(*spot) for spot in tr.order(land)]))
    _render(material="paddies", count=40, done=31)
    _render(material="paddies", count=12)
    assert [len(c) for c in seen] == [40, 12]
    assert seen[0].count(tr.DRY) == 9 and set(seen[0][31:]) == {tr.DRY} and tr.DRY not in seen[1]


@pytest.mark.parametrize("material", ["stairfields", "cascade"])
def test_materials_name_every_number_and_mark_one(material: str) -> None:
    words = list(ET.fromstring(_render(material=material, focus=1, items=_items(1200, 800))).iter("text"))
    assert {w.text for w in words} == {"第1个", "1,200", "第2个", "800"}
    fills = {w.text: w.get("fill") for w in words}
    assert fills["1,200"] != fills["800"]


def test_a_low_step_carries_its_number_on_top() -> None:
    words = {w.text: w for w in ET.fromstring(_render(material="stairfields", items=_items(100, 10))).iter("text")}
    assert words["10"].get("fill") == STYLE["palette"]["text"] and words["100"].get("fill") == tr.SHINE


@pytest.mark.parametrize("raw", [
    {"material": "paddies"}, {"material": "paddies", "count": 0}, {"material": "paddies", "count": 101}, {"material": "paddies", "count": True}, {"material": "paddies", "count": 5, "done": 6}, {"material": "paddies", "count": 90, "box": [0, 0, 200, 200]},
    {"material": "stairfields"}, {"material": "stairfields", "items": _items(3)}, {"material": "stairfields", "items": _items(1, 60)}, {"material": "stairfields", "items": _items(2, 3), "focus": 0}, {"material": "stairfields", "items": _items(12345678, 23456789, 3), "box": [0, 0, 300, 400]},
    {"material": "cascade"}, {"material": "cascade", "items": _items(3)}, {"material": "cascade", "items": _items(1, 2, 3, 4, 5, 6)}, {"material": "cascade", "items": _items(2, 3), "focus": 3}, {"material": "cascade", "items": _items(2, 3), "box": [0, 0, 300, 400]},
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
        if e.get("fill") in {tr.RED}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.02 * 1280 * 720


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
    board = {"deck": "terrace", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_terrace_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 1130 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(tr.INK, tr.SKY) >= 7 and contrast(tr.RED, tr.SKY) >= 4.5
    assert contrast(tr.MOON, tr.NIGHT) >= 7 and contrast(tr.SHINE, tr.BANK) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一个村子的四十年", "稻田里的一年", "从春耕到秋收", "大米品牌的粮食故事", "Rice terraces and the village harvest"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "terrace"


def test_does_not_push_others_aside() -> None:
    assert "terrace" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "terrace" not in _rank(**facts)[:5]
