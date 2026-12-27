"""M30: the steamer style: one steamer is one serving, a pile is exactly as high as its number, and only what is ready is hot."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import steamer_shapes as sr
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
PAGES = REFERENCES / "exemplars/steamer"
CASE = ROOT / "evals/m14/steamer/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/steamer.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values", [(120, 260, 480, 860), (11000, 5400), (3, 5, 2, 4, 3, 6, 7)])
def test_a_pile_is_as_high_as_its_number(values: tuple[float, ...]) -> None:
    paper = Print()
    spots = sr.piles(paper, values, (60, 100, 1100, 420), focus=1)
    up = [520 - y for _, y in spots]
    assert [u / max(up) for u in up] == pytest.approx([v / max(values) for v in values])
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 59.9 and right <= 1160.1 and top >= 99.9 and bottom == pytest.approx(520)


def test_only_what_is_marked_is_hot() -> None:
    hot, cold = Print(), Print()
    sr.piles(hot, (4, 5), (60, 100, 600, 420), focus=2)
    sr.basket(cold, 300, 300, 200, 60, warm=False)
    assert {c for c, _ in cold.layers}.isdisjoint({sr.BAMBOO, sr.SPLIT, sr.BAND})
    left, _, right, _ = _bounds(_shapes(hot, sr.BAMBOO))
    assert left > 360 and right < 660


@pytest.mark.parametrize("count", [1, 2, 7, 36, 46, 97, 100])
def test_one_steamer_is_one_and_none_touch(count: int) -> None:
    box, paper = (500, 40, 740, 640), Print()
    ready = count // 2
    spots, (_, r) = sr.spread(paper, count, ready, box), sr.places(count, box)
    assert len(spots) == count and all(math.dist(a, b) > 2 * r for i, a in enumerate(spots) for b in spots[:i])
    assert len(_shapes(paper, sr.BAND)) == ready and len(_shapes(paper, sr.COLD_BAND)) == count - ready
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 499.9 and right <= 1240.1 and top >= 39.9 and bottom <= 680.1


@pytest.mark.parametrize("draw", [sr.dumpling, sr.siumai, sr.bun, sr.roll])
def test_every_piece_sits_on_its_line(draw) -> None:
    paper = Print()
    draw(paper, 0, 0, 1.0)
    left, top, right, bottom = _bounds(_shapes(paper))
    assert -55 <= left and right <= 55 and top >= -66 and -4 <= bottom <= 4


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6)])
def test_one_steamer_is_one_step(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = sr.course(paper, steps, (60, 100, 1160, 320), focus=focus)
    assert len(spots) == steps and all(a[0] < b[0] for a, b in zip(spots, spots[1:]))
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 59.9 and right <= 1220.1 and top >= 99.9 and bottom <= 420.1


@pytest.mark.parametrize("draw", [
    lambda p: sr.piles(p, (1,), (0, 0, 800, 600)), lambda p: sr.piles(p, (1, 900), (0, 0, 800, 600)), lambda p: sr.piles(p, (1, 2), (0, 0, 100, 600)),
    lambda p: sr.spread(p, 0, 0, (0, 0, 800, 600)), lambda p: sr.spread(p, 101, 1, (0, 0, 800, 600)), lambda p: sr.spread(p, 5, 6, (0, 0, 800, 600)), lambda p: sr.spread(p, 100, 1, (0, 0, 160, 160)),
    lambda p: sr.course(p, 1, (0, 0, 800, 300)), lambda p: sr.course(p, 7, (0, 0, 800, 300)), lambda p: sr.course(p, 3, (0, 0, 200, 300)),
])
def test_impossible_tables_are_explained(draw) -> None:
    with pytest.raises(sr.SteamerError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_piles_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="steampiles", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "steamspread"}, {"material": "steamspread", "count": 0}, {"material": "steamspread", "count": 101}, {"material": "steamspread", "count": True}, {"material": "steamspread", "count": 5, "lit": 6}, {"material": "steamspread", "count": 90, "box": [0, 0, 150, 150]},
    {"material": "steampiles"}, {"material": "steampiles", "items": _items(3)}, {"material": "steampiles", "items": _items(1, 200)}, {"material": "steampiles", "items": _items(2, 3), "focus": 3}, {"material": "steampiles", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "steamcourse"}, {"material": "steamcourse", "items": ["甲"]}, {"material": "steamcourse", "items": ["甲", ""]}, {"material": "steamcourse", "items": ["甲", "乙"], "focus": 0}, {"material": "steamcourse", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "steamcourse", "items": ["甲", "乙"], "box": [0, 0, 500, 100]},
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
        if e.get("fill") in {sr.GOLD}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.06 * 1280 * 720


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
    board = {"deck": "steamer", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_steamer_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 640 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(sr.CREAM, sr.JADE) >= 7 and contrast(sr.GOLD, sr.JADE) >= 4.5
    assert contrast(sr.CREAM, sr.CLOTH) >= 7
    assert contrast("#5E1F14", sr.GOLD) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["新菜单上线的头三个月", "一家茶楼的早茶", "后厨改造怎么做", "食堂这学期换了什么", "How our kitchen got dim sum out faster"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "steamer"


def test_does_not_push_others_aside() -> None:
    assert "steamer" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "steamer" not in _rank(**facts)[:5]
