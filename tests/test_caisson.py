"""M23: the caisson style: square within square, each as large as its number, with one flower in the middle."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import caisson_shapes as cs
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
PAGES = REFERENCES / "exemplars/caisson"
CASE = ROOT / "evals/m14/caisson/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/caisson.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _bounds(paper: Print) -> tuple[float, float, float, float]:
    points = [p for _, shapes in paper.layers for q in shapes for p in q]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


def _area(points) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, [*points[1:], points[0]]))) / 2


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("values", [(48, 24, 12, 6, 3), (120, 90, 20), (100, 8), (9, 4)])
@pytest.mark.parametrize("bare", [False, True])
def test_a_square_covers_as_much_as_its_number(values: tuple[float, ...], bare: bool) -> None:
    paper = Print()
    squares = cs.nested(paper, values, 640, 360, 300, bare=bare)
    assert [(h / 300) ** 2 for h, _, _ in squares] == pytest.approx([v / values[0] for v in values])
    drawn = sorted((_area(q) for color, shapes in paper.layers if color == cs.INK for q in shapes if len(q) == 4), reverse=True)[: len(values)]
    assert [a / drawn[0] for a in drawn] == pytest.approx([v / values[0] for v in values], rel=1e-6)
    assert _bounds(paper) == pytest.approx((340, 60, 940, 660))


def test_every_square_lies_inside_the_one_around_it() -> None:
    for values in ((48, 24, 12, 6, 3), (10, 5.2, 2.6), (30, 29 * 0.8, 3), (100, 49, 24)):
        squares = cs.nested(Print(), values, 0, 0, 300)
        for (h, turn, _), (inner, other, _) in zip(squares, squares[1:]):
            corner, tilt = inner * math.sqrt(2), other + math.pi / 4 - turn
            assert max(abs(corner * math.cos(tilt)), abs(corner * math.sin(tilt))) <= h + 1e-6


def test_the_flower_and_the_lotus_stay_in_their_place() -> None:
    paper = Print()
    cs.flower(paper, [(500, 300)], 100)
    assert _bounds(paper) == pytest.approx((400, 200, 600, 400), abs=0.5)
    paper = Print()
    cs.bloom(paper, 12, 5, 500, 300, 200)
    x0, y0, x1, y1 = _bounds(paper)
    assert x0 >= 299.9 and y0 >= 99.9 and x1 <= 700.1 and y1 <= 500.1


@pytest.mark.parametrize(("count", "done", "columns"), [(25, 18, 5), (100, 91, 10), (46, 0, 8), (12, 12, 4)])
@pytest.mark.parametrize("fallen", [False, True])
def test_one_panel_is_one(count: int, done: int, columns: int, fallen: bool) -> None:
    paper = Print()
    spots = cs.coffers(paper, count, done, (0, 0, 640, 640), columns, fallen=fallen)
    assert len({(round(a), round(b)) for a, b in spots}) == count
    side = 640 / max(columns, math.ceil(count / columns)) * 0.8

    def panels(*colors: str) -> int:
        return sum(len(q) == 4 and abs(_area(q) - side**2) < 1 for color, shapes in paper.layers if color in colors for q in shapes)

    assert panels(cs.BLUE, cs.RED, cs.DEEP) == done and panels(cs.INK if fallen else cs.WALL) == count - done
    x0, y0, x1, y1 = _bounds(paper)
    assert x0 >= -1e-6 and y0 >= -1e-6 and x1 <= 640 + 1e-6 and y1 <= 640 + 1e-6


def test_as_many_petals_as_asked() -> None:
    for count, done in ((12, 9), (4, 4), (24, 0), (3, 1)):
        paper = Print()
        cs.bloom(paper, count, done, 0, 0, 200)
        great = [(color, len(shapes)) for color, shapes in paper.layers if shapes and max(_area(q) for q in shapes) > 0]
        assert great[0] == (cs.INK, count)
        assert dict(great[1:3] if 0 < done < count else great[1:2]) == {k: v for k, v in ((cs.RED, done), (cs.WALL, count - done)) if v}


@pytest.mark.parametrize("draw", [
    lambda p: cs.nested(p, (3,), 0, 0, 300), lambda p: cs.nested(p, (3, 3), 0, 0, 300), lambda p: cs.nested(p, (3, 6), 0, 0, 300), lambda p: cs.nested(p, (3, 0), 0, 0, 300),
    lambda p: cs.nested(p, (1000, 1), 0, 0, 300), lambda p: cs.nested(p, (100, 98), 0, 0, 300), lambda p: cs.flower(p, [(0, 0)], 0), lambda p: cs.flower(p, [(0, 0)], 50, 3), lambda p: cs.flower(p, [(0, 0)], 50, stage=4),
    lambda p: cs.bloom(p, 2, 1, 0, 0, 100), lambda p: cs.bloom(p, 6, 7, 0, 0, 100), lambda p: cs.coffers(p, 5, 6, (0, 0, 500, 500), 3), lambda p: cs.coffers(p, 100, 5, (0, 0, 100, 100), 10),
])
def test_impossible_ceilings_are_explained(draw) -> None:
    with pytest.raises(cs.CaissonError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}层", "value": v} for i, v in enumerate(values, 1)]


def test_nest_names_every_square_in_its_order() -> None:
    words = list(ET.fromstring(_render(material="nest", unit="件", items=_items(48, 24, 3))).iter("text"))
    assert [w.text for w in words] == ["48 件", "第1层", "24 件", "第2层", "3 件", "第3层"]
    assert min(float(w.get("x")) for w in words) > 40 + 620


def test_materials_hand_on_their_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = []
    monkeypatch.setattr(cs, "coffers", lambda p, count, done, box, columns, *, fallen=False: seen.append((count, done, fallen)))
    monkeypatch.setattr(cs, "bloom", lambda p, count, done, *a: seen.append((count, done)))
    _render(material="coffers", count=30, done=12, fallen=True)
    _render(material="coffers", count=7)
    _render(material="petals", count=8, done=3)
    assert seen == [(30, 12, True), (7, 7, False), (8, 3)]


@pytest.mark.parametrize("raw", [
    {"material": "nest"}, {"material": "nest", "items": _items(3)}, {"material": "nest", "items": _items(3, 5)}, {"material": "nest", "items": _items(9, 0)}, {"material": "nest", "items": _items(9, 3), "box": [0, 0, 300, 300]}, {"material": "nest", "items": _items(9, 8, 7, 6, 5, 4, 3)},
    {"material": "coffers"}, {"material": "coffers", "count": 0}, {"material": "coffers", "count": 101}, {"material": "coffers", "count": True}, {"material": "coffers", "count": 5, "done": 6}, {"material": "coffers", "count": 100, "box": [0, 0, 200, 200]},
    {"material": "petals"}, {"material": "petals", "count": 2}, {"material": "petals", "count": 25}, {"material": "petals", "count": 8, "done": 9}, {"material": "petals", "count": 8, "box": [0, 0, 150, 300]},
])
def test_impossible_materials_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


# ---------------------------------------------------------------- exemplars and the case


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_only_the_named_pigments_are_used(page: Path) -> None:
    pigments = {cs.WALL, cs.CREAM, cs.EARTH, cs.FADED, cs.INK, *cs.FIELDS, cs.GREEN, cs.ROSE}
    assert set(re.findall(r'fill="(#[0-9A-Fa-f]{6})"', page.read_text("utf-8"))) <= pigments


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
    board = {"deck": "caisson", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["晒足一下午", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help"])
def test_cover_titles_are_whole_and_clear_of_the_ceiling(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_caisson_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 520 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_wall_and_pigment() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors["bg"]) >= 4.5 for c in ("text", "muted", "accent"))
    assert contrast(colors["text"], colors["surface"]) >= 7 and all(contrast(cs.CREAM, field) >= 4.5 for field in cs.FIELDS)


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["年度战略聚焦：只做一件", "石窟壁画的修复手记", "从四十八件到三件的取舍", "一处古建的彩画"])
def test_recommended_for_what_closes_in(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "caisson"


def test_does_not_push_others_aside() -> None:
    assert style_registry.flagships()[41] == "caisson"
    for topic, first in (("一座标本馆的一年", "cyanotype"), ("一窑青花瓷", "porcelain"), ("一栋老楼的用电账本", "cutaway"), ("九个人的分工与协作", "tenon"), ("一家皮影剧团的头三年", "puppet"), ("森林与湿地的一年", "qinglv")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "caisson" not in _rank(**facts)[:5]
