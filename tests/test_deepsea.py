"""M27: the deepsea style: a bell hangs as deep as its number, one fish is one, a lamp shows only what it reaches."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deepsea_shapes as ds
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
PAGES = REFERENCES / "exemplars/deepsea"
CASE = ROOT / "evals/m14/deepsea/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/deepsea.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values", [(4, 11, 19, 27), (11000, 5400), (1, 5, 2, 4, 3, 6)])
def test_a_bell_hangs_as_deep_as_its_number(values: tuple[float, ...]) -> None:
    out = ds.dive(Print(), values, (60, 100, 1000, 500), focus=1)
    assert [y - 100 for _, y in out] == pytest.approx([500 * v / max(values) for v in values])


@pytest.mark.parametrize(("count", "lit"), [(1, 0), (7, 7), (46, 10), (97, 3), (100, 4), (120, 37)])
def test_one_fish_is_one(count: int, lit: int) -> None:
    paper, box = Print(), (520, 60, 720, 600)
    spots = ds.shoal(paper, count, lit, box)
    assert len(spots) == count
    assert len(_shapes(paper, ds.FISH)) == 2 * (count - lit) and len(_shapes(paper, ds.FISH_LIT)) == 2 * lit  # a body and a tail each
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= box[0] - 1 and y0 >= box[1] - 1 and x1 <= box[0] + box[2] + 1 and y1 <= box[1] + box[3] + 1


def test_no_fish_touches_another() -> None:
    spots, size = ds.places(100, (520, 60, 720, 600))
    for i, (x, y) in enumerate(spots):
        assert all(abs(x - u) >= size * 3 or abs(y - v) >= size * 0.96 for u, v in spots[i + 1 :])


def test_floats_lie_at_their_depth() -> None:
    values = (400, 1000, 2500, 4000)
    out = ds.sounding(Print(), values, (100, 50, 60, 800))
    assert [y - 50 for _, y in out] == pytest.approx([800 * v / 4000 for v in values])


def test_a_lamp_reaches_exactly_so_far_and_only_tints_the_water() -> None:
    paper, levels = Print(), (150, 290, 430, 580)
    cone = ds.lamp(paper, 150, 300, 500, 0, 0.3, levels, ds.WATER[3:])
    assert max(x for x, _ in cone) == pytest.approx(650)
    x0, _, x1, _ = _bounds(_shapes(paper))
    assert 149 <= x0 and x1 == pytest.approx(650, abs=1)
    assert not {c for c, _ in paper.layers} & set(ds.WATER)


def test_water_gets_darker_all_the_way_down() -> None:
    bright = [sum(int(c[i : i + 2], 16) for i in (1, 3, 5)) for c in ds.WATER]
    assert bright == sorted(bright, reverse=True) and len(set(bright)) == len(bright)
    with pytest.raises(ds.DeepSeaError, match="多一层"):
        ds.water(Print(), (100, 200), ds.WATER)


@pytest.mark.parametrize("draw", [
    lambda p: ds.dive(p, (1,), (0, 0, 800, 600)), lambda p: ds.dive(p, (1, 90), (0, 0, 800, 600)), lambda p: ds.dive(p, (0, 3), (0, 0, 800, 600)), lambda p: ds.dive(p, (1, 2), (0, 0, 150, 600)),
    lambda p: ds.shoal(p, 0, 0, (0, 0, 800, 600)), lambda p: ds.shoal(p, 121, 0, (0, 0, 800, 600)), lambda p: ds.shoal(p, 5, 6, (0, 0, 800, 600)), lambda p: ds.shoal(p, 120, 6, (0, 0, 100, 100)),
    lambda p: ds.sounding(p, (1,), (0, 0, 80, 600)), lambda p: ds.sounding(p, (3, 2), (0, 0, 80, 600)), lambda p: ds.sounding(p, (100, 101), (0, 0, 80, 600)),
])
def test_impossible_seas_are_explained(draw) -> None:
    with pytest.raises(ds.DeepSeaError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


@pytest.mark.parametrize("material", ["divebells", "sounding"])
def test_materials_name_every_number_and_mark_one(material: str) -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material=material, focus=1, unit="米", items=_items(800, 1200))).iter("text")}
    assert set(words) == {"第1个", "1,200米", "第2个", "800米"} and words["1,200米"] != words["800米"]


def test_depths_without_a_unit_only_give_the_order() -> None:
    assert [w.text for w in ET.fromstring(_render(material="sounding", items=_items(1, 2, 3))).iter("text")] == ["第1个", "第2个", "第3个"]


@pytest.mark.parametrize("raw", [
    {"material": "shoal"}, {"material": "shoal", "count": 0}, {"material": "shoal", "count": 121}, {"material": "shoal", "count": True}, {"material": "shoal", "count": 5, "lit": 6}, {"material": "shoal", "count": 90, "box": [0, 0, 100, 100]},
    {"material": "divebells"}, {"material": "divebells", "items": _items(3)}, {"material": "divebells", "items": _items(1, 60)}, {"material": "divebells", "items": _items(2, 3), "focus": 0}, {"material": "divebells", "items": _items(12345678, 23456789, 3), "box": [0, 0, 400, 400]},
    {"material": "sounding"}, {"material": "sounding", "items": _items(3)}, {"material": "sounding", "items": _items(3, 2)}, {"material": "sounding", "items": _items(2, 3), "focus": 3}, {"material": "sounding", "items": _items(2, 3), "box": [0, 0, 100, 400]},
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
        if e.get("fill") in {ds.YELLOW, ds.LAMP, ds.FISH_LIT}:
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
    board = {"deck": "deepsea", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_deepsea_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 780 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(ds.WHITE, ds.WATER[3]) >= 4.5 and contrast(ds.LAMP, ds.WATER[4]) >= 4.5
    assert contrast(ds.INK, "#F3EBD8") >= 7 and contrast(ds.INK, "#F6CFA0") >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一次用户调研的发现", "海洋保护的十年", "看不见的成本", "市场洞察：往下问四层", "A deep dive into user research"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "deepsea"


def test_does_not_push_others_aside() -> None:
    assert "deepsea" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "deepsea" not in _rank(**facts)[:5]
