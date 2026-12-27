"""M28: the stamp style: one stamp is one matter, and a strip is as long as its number."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import stamp_shapes as ps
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
PAGES = REFERENCES / "exemplars/stamp"
CASE = ROOT / "evals/m14/stamp/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/stamp.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values", [(4, 9, 16, 24), (11000, 5400), (1, 5, 2, 4, 3, 6, 7)])
def test_a_strip_is_as_long_as_its_number(values: tuple[float, ...]) -> None:
    tops = ps.strips(Print(), values, (60, 100, 1100, 520), focus=1)
    assert [620 - y for _, y in tops] == pytest.approx([520 * v / max(values) for v in values])


@pytest.mark.parametrize("count", [1, 7, 36, 46, 97, 100])
def test_one_stamp_is_one(count: int) -> None:
    paper, gone = Print(), tuple(range(2, count, 11))
    spots = ps.sheet(paper, count, (500, 40, 740, 640), gone=gone)
    whole = [s for s in _shapes(paper, ps.PAPER) if len(s) == 4]
    assert len(spots) == len(set(spots)) == count and len(whole) == count - len(gone)
    assert all(499.9 <= x and x + w <= 1240.1 and 39.9 <= y and y + h <= 680.1 for x, y, w, h in spots)


def test_done_stamps_are_cancelled_and_torn_ones_are_not() -> None:
    marks = lambda **k: sum(len(s) > 30 for s in _shapes(_sheet(**k), ps.INK))  # noqa: E731
    def _sheet(**k):
        paper = Print()
        ps.sheet(paper, 20, (0, 0, 600, 600), **k)
        return paper
    assert marks() == 0 and marks(done=range(1, 8)) == 7 and marks(done=range(1, 8), gone=(3,)) == 6


def test_the_edge_has_whole_bites_and_even_ones() -> None:
    edge = ps.perforated(0, 0, 240, 286)
    assert all(-0.01 <= x <= 240.01 and -0.01 <= y <= 286.01 for x, y in edge)
    assert {(0, 0), (240, 0), (240, 286), (0, 286)} <= {(round(x, 2), round(y, 2)) for x, y in edge}


@pytest.mark.parametrize("scene", sorted(ps.SCENES))
def test_a_scene_stays_inside_its_stamp(scene: str) -> None:
    paper = Print()
    ps.stamp(paper, 400, 300, 286, scene, shadow=None)
    points = [p for color, shapes in paper.layers[1:] for s in shapes for p in s]
    assert points and all(299.9 <= x <= 500.1 and 179.9 <= y <= 420.1 for x, y in points)


@pytest.mark.parametrize("stops", [2, 3, 4, 6])
def test_the_route_never_runs_through_a_postmark(stops: int) -> None:
    paper = Print()
    spots = ps.route(paper, stops, (50, 100, 1180, 320))
    dashes = _shapes(paper, ps.BLUE)
    r = min(1180 / stops * 0.27, 320 * 0.34, 70)
    assert dashes and min(math.dist(p, s) for d in dashes for p in d for s in spots) > r


@pytest.mark.parametrize("draw", [
    lambda p: ps.sheet(p, 0, (0, 0, 800, 600)), lambda p: ps.sheet(p, 101, (0, 0, 800, 600)), lambda p: ps.sheet(p, 9, (0, 0, 800, 600), done=(10,)), lambda p: ps.sheet(p, 100, (0, 0, 160, 160)),
    lambda p: ps.strips(p, (1,), (0, 0, 800, 600)), lambda p: ps.strips(p, (1, 90), (0, 0, 800, 600)), lambda p: ps.strips(p, (1, 2), (0, 0, 100, 600)),
    lambda p: ps.route(p, 1, (0, 0, 800, 300)), lambda p: ps.route(p, 7, (0, 0, 800, 300)), lambda p: ps.route(p, 4, (0, 0, 200, 60)), lambda p: ps.stamp(p, 0, 0, 100, "camel"),
])
def test_impossible_mail_is_explained(draw) -> None:
    with pytest.raises(ps.StampError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_strips_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="stampstrips", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "stampsheet"}, {"material": "stampsheet", "count": 0}, {"material": "stampsheet", "count": 101}, {"material": "stampsheet", "count": True}, {"material": "stampsheet", "count": 5, "done": 3, "gone": 3}, {"material": "stampsheet", "count": 90, "box": [0, 0, 160, 160]},
    {"material": "stampstrips"}, {"material": "stampstrips", "items": _items(3)}, {"material": "stampstrips", "items": _items(1, 60)}, {"material": "stampstrips", "items": _items(2, 3), "focus": 3}, {"material": "stampstrips", "items": _items(12345678, 23456789, 3), "box": [0, 0, 400, 400]},
    {"material": "postroute"}, {"material": "postroute", "items": ["甲"]}, {"material": "postroute", "items": ["甲", ""]}, {"material": "postroute", "items": ["甲", "乙"], "focus": 0}, {"material": "postroute", "items": ["一个特别特别长的名字", "乙"], "box": [0, 0, 300, 300]},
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
        if e.get("fill") in {ps.RED}:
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
    board = {"deck": "stamp", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_stamp_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 660 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(ps.INK, ps.KRAFT) >= 7 and contrast(ps.RED, ps.KRAFT) >= 4.5
    assert contrast(ps.PAPER, "#24557A") >= 7 and contrast("#F6D98A", "#24557A") >= 4.5
    assert contrast(ps.INK, "#F0A868") >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["写给三年后的自己：一份三年计划", "一百封客户来信", "一座城市的明信片", "毕业寄语", "Postcards from our first ten cities"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "stamp"


def test_does_not_push_others_aside() -> None:
    assert "stamp" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "stamp" not in _rank(**facts)[:5]
