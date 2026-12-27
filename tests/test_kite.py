"""M28: the kite style: a kite flies exactly as high as its number, and one small kite is one."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import kite_shapes as kt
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
PAGES = REFERENCES / "exemplars/kite"
CASE = ROOT / "evals/m14/kite/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/kite.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values", [(120, 210, 340, 520), (11000, 5400), (3, 5, 2, 4, 3, 6, 7)])
def test_a_kite_flies_as_high_as_its_number(values: tuple[float, ...]) -> None:
    spots = kt.heights(Print(), values, (60, 100, 1100, 520))
    up = [620 - 26 - y for _, y in spots]
    assert [u / max(up) for u in up] == pytest.approx([v / max(values) for v in values])


@pytest.mark.parametrize("count", [1, 2, 7, 40, 46, 97, 100])
def test_one_kite_is_one_and_none_touch(count: int) -> None:
    box, paper = (500, 40, 740, 640), Print()
    spots, (_, k) = kt.flock(paper, count, count // 2, box), kt.places(count, box)
    whole = [s for _, shapes in paper.layers for s in shapes if len(s) == 4]
    assert len(spots) == len(whole) == count
    assert all(abs(a[0] - b[0]) > 200 * k or abs(a[1] - b[1]) > 290 * k for i, a in enumerate(spots) for b in spots[:i])
    points = [p for s in whole for p in s]
    assert all(499 <= x <= 1241 and 39 <= y <= 681 for x, y in points)


@pytest.mark.parametrize("state", ["frame", "blank", "painted"])
def test_the_swallow_keeps_its_outline_in_every_state(state: str) -> None:
    paper = Print()
    kt.swallow(paper, 640, 340, 0.6, state=state)
    points = [p for _, shapes in paper.layers for s in shapes for p in s]
    xs, ys = [x for x, _ in points], [y for _, y in points]
    assert min(xs) == pytest.approx(640 - 388 * 0.6, abs=6) and max(xs) == pytest.approx(640 + 388 * 0.6, abs=6)
    assert min(ys) == pytest.approx(340 - 226 * 0.6, abs=6) and max(ys) == pytest.approx(340 + 322 * 0.6, abs=8)


@pytest.mark.parametrize("bows", [2, 3, 4, 6])
def test_one_bow_is_one_step(bows: int) -> None:
    spots = kt.tail(Print(), bows, (50, 100, 1180, 340))
    assert len(spots) == bows and all(a[0] < b[0] for a, b in zip(spots, spots[1:]))


@pytest.mark.parametrize("draw", [
    lambda p: kt.heights(p, (1,), (0, 0, 800, 600)), lambda p: kt.heights(p, (1, 90), (0, 0, 800, 600)), lambda p: kt.heights(p, (1, 2), (0, 0, 100, 600)),
    lambda p: kt.flock(p, 0, 0, (0, 0, 800, 600)), lambda p: kt.flock(p, 101, 1, (0, 0, 800, 600)), lambda p: kt.flock(p, 5, 6, (0, 0, 800, 600)), lambda p: kt.flock(p, 100, 1, (0, 0, 160, 160)),
    lambda p: kt.tail(p, 1, (0, 0, 800, 300)), lambda p: kt.tail(p, 7, (0, 0, 800, 300)), lambda p: kt.tail(p, 3, (0, 0, 200, 60)), lambda p: kt.swallow(p, 0, 0, state="torn"),
])
def test_impossible_skies_are_explained(draw) -> None:
    with pytest.raises(kt.KiteError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_kites_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="kiteheights", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "kiteflock"}, {"material": "kiteflock", "count": 0}, {"material": "kiteflock", "count": 101}, {"material": "kiteflock", "count": True}, {"material": "kiteflock", "count": 5, "lit": 6}, {"material": "kiteflock", "count": 90, "box": [0, 0, 150, 150]},
    {"material": "kiteheights"}, {"material": "kiteheights", "items": _items(3)}, {"material": "kiteheights", "items": _items(1, 60)}, {"material": "kiteheights", "items": _items(2, 3), "focus": 3}, {"material": "kiteheights", "items": _items(12345678, 23456789, 3), "box": [0, 0, 400, 400]},
    {"material": "kitetail"}, {"material": "kitetail", "items": ["甲"]}, {"material": "kitetail", "items": ["甲", ""]}, {"material": "kitetail", "items": ["甲", "乙"], "focus": 0}, {"material": "kitetail", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]},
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
        if e.get("fill") in {kt.RED}:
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
    board = {"deck": "kite", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_kite_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 700 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(kt.INK, kt.SKY) >= 7 and contrast(kt.RED, kt.SKY) >= 4.5
    assert contrast(kt.CREAM, "#2A5570") >= 7
    assert contrast(kt.INK, "#F2B27A") >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["新业务的第三年", "四十个试点的进展", "一次亲子春游", "学会放手：给新任主管的一课", "Forty pilot projects and what comes next"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "kite"


def test_does_not_push_others_aside() -> None:
    assert "kite" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "kite" not in _rank(**facts)[:5]
