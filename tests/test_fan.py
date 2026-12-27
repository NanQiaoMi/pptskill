"""M27: the fan style: a fan is open as far as its number, one pleat is one, pictures bend at the folds."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import fan_shapes as fn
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
PAGES = REFERENCES / "exemplars/fan"
CASE = ROOT / "evals/m14/fan/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/fan.json").read_text("utf-8"))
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


def _angle(fan: fn.Fan) -> float:
    return fan.end - fan.start


@pytest.mark.parametrize("values", [(1200, 1900, 2600, 3400), (11000, 5400), (5, 4, 3, 2, 1)])
def test_a_fan_is_open_as_far_as_its_number(values: tuple[float, ...], monkeypatch: pytest.MonkeyPatch) -> None:
    made, real = [], fn.spread
    monkeypatch.setattr(fn, "spread", lambda *a, **k: made.append(real(*a, **k)) or made[-1])
    fn.fans(Print(), values, (40, 100, 1200, 260), focus=1)
    assert [_angle(f) for f in made] == pytest.approx([fn.PI * v / max(values) for v in values])
    assert len({f.r for f in made}) == 1


@pytest.mark.parametrize(("count", "done"), [(2, 0), (18, 18), (36, 28), (100, 91)])
def test_one_pleat_is_one(count: int, done: int) -> None:
    paper = Print()
    fan = fn.pleated(paper, count, done, (100, 60, 1000, 600))
    assert fan.folds == count
    painted = _shapes(paper, fn.TEAL, fn.mix(fn.TEAL, fn.DARK, 0.20))
    bare = _shapes(paper, fn.BLANK, fn.mix(fn.BLANK, fn.DARK, 0.10))
    assert (len(painted), len(bare)) == (done, count - done)


def test_a_picture_bends_at_every_fold_and_stays_on_the_leaf() -> None:
    fan, paper = fn.spread(640, 640, 500, 0.9, 20), Print()
    fn.sun(paper, fan, 0.5, 0.6, 0.3)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    colors = {color for color, _ in paper.layers}
    assert colors == {fn.PLUM, fn.mix(fn.PLUM, fn.DARK, 0.20)}
    assert len(_shapes(paper)) > 3
    for shape in _shapes(paper):
        assert all(fan.inner * 0.94 <= math.dist(p, (fan.x, fan.y)) <= fan.r + 0.01 for p in shape)
    assert x0 < 640 < x1 and y0 < y1 < 640


def test_every_other_pleat_lies_in_the_shade() -> None:
    fan, paper = fn.spread(640, 640, 500, 0.9, 20), Print()
    fn.leaf(paper, fan, edge=None)
    assert len(_shapes(paper, fn.TEAL)) == len(_shapes(paper, fn.mix(fn.TEAL, fn.DARK, 0.20))) == 10


def test_a_screen_stays_in_its_box() -> None:
    paper = Print()
    faces = fn.screen(paper, 4, (560, 170, 660, 420), focus=4)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert len(faces) == 4 and x0 >= 559 and y0 >= 169 and x1 <= 1221 and y1 <= 591


@pytest.mark.parametrize("draw", [
    lambda p: fn.spread(0, 0, 300, 0), lambda p: fn.spread(0, 0, 300, 2.1), lambda p: fn.spread(0, 0, 20), lambda p: fn.spread(0, 0, 300, 1, 0),
    lambda p: fn.fans(p, (1,), (0, 0, 800, 300)), lambda p: fn.fans(p, (1, 90), (0, 0, 800, 300)), lambda p: fn.fans(p, (0, 3), (0, 0, 800, 300)), lambda p: fn.fans(p, (1, 2), (0, 0, 200, 300)), lambda p: fn.fans(p, (1, 2), (0, 0, 800, 300), most=1),
    lambda p: fn.pleated(p, 1, 1, (0, 0, 800, 600)), lambda p: fn.pleated(p, 5, 6, (0, 0, 800, 600)), lambda p: fn.pleated(p, 100, 6, (0, 0, 200, 200)),
    lambda p: fn.screen(p, 1, (0, 0, 800, 600)), lambda p: fn.screen(p, 4, (0, 0, 200, 600)),
])
def test_impossible_fans_are_explained(draw) -> None:
    with pytest.raises(fn.FanError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_fans_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="openfans", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


def test_a_screen_carries_its_words_in_order() -> None:
    words = [w for w in ET.fromstring(_render(material="foldscreen", focus=2, items=["裁纸", "折纸", "上画"])).iter("text")]
    assert [w.text for w in words] == ["1", "裁纸", "2", "折纸", "3", "上画"]
    assert words[2].get("fill") == fn.CREAM and words[0].get("fill") == fn.INK


@pytest.mark.parametrize("raw", [
    {"material": "pleats"}, {"material": "pleats", "count": 1}, {"material": "pleats", "count": 101}, {"material": "pleats", "count": True}, {"material": "pleats", "count": 5, "done": 6}, {"material": "pleats", "count": 90, "box": [0, 0, 200, 200]},
    {"material": "openfans"}, {"material": "openfans", "items": _items(3)}, {"material": "openfans", "items": _items(1, 60)}, {"material": "openfans", "items": _items(2, 3), "focus": 0}, {"material": "openfans", "items": _items(12345678, 23456789, 3), "box": [0, 0, 500, 400]},
    {"material": "foldscreen"}, {"material": "foldscreen", "items": ["一"]}, {"material": "foldscreen", "items": ["一", 2]}, {"material": "foldscreen", "items": ["一", "二"], "focus": 3}, {"material": "foldscreen", "items": ["一句特别特别长的话写不下", "二"], "box": [0, 0, 300, 400]},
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
        if e.get("fill") in {fn.RED, fn.PLUM}:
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
    board = {"deck": "fan", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_fan_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 660 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(fn.INK, fn.PAPER) >= 7 and contrast(fn.RED, fn.PAPER) >= 4.5
    assert contrast(fn.CREAM, fn.NIGHT) >= 7 and contrast(fn.CREAM, fn.TEAL) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一家老字号的品牌焕新", "扇子铺的三年计划", "国风产品的新生意", "一把折扇的来历", "How a folding fan maker found new buyers"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "fan"


def test_does_not_push_others_aside() -> None:
    assert "fan" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "fan" not in _rank(**facts)[:5]
