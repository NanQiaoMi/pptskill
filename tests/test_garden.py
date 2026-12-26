"""M24: the garden style: a gate opens as wide as its number is large, and a door looks as small as it is far."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import garden_shapes as gs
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
PAGES = REFERENCES / "exemplars/garden"
CASE = ROOT / "evals/m14/garden/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/garden.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _signed(points) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, [*points[1:], points[0]])) / 2


def _bounds(shapes) -> tuple[float, float, float, float]:
    points = [p for q in shapes for p in q]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


def _holes(paper: Print, wall: str) -> list[float]:
    return [-_signed(q) for color, shapes in paper.layers if color == wall for q in shapes if _signed(q) < 0]


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("values", [(180, 380, 640, 1200), (5400, 11000), (3, 3, 3), (7,), (10, 20, 30, 40, 50)])
def test_an_opening_covers_as_much_as_its_number(values: tuple[float, ...]) -> None:
    paper, sizes = Print(), gs.radii(values, 1160, 380)
    for i, r in enumerate(sizes):
        gs.gate(paper, 400 * i, 600, r, "grove")
    holes = _holes(paper, gs.WALL)
    assert [a / holes[0] for a in holes] == pytest.approx([v / values[0] for v in values], rel=1e-6)
    assert sum(2 * r + 2 * (9 + 0.055 * r) for r in sizes) + 36 * (len(sizes) - 1) <= 1160 + 1e-6
    assert max(2 * r + 9 + 0.055 * r for r in sizes) <= 380 + 1e-6


@pytest.mark.parametrize("distances", [(0, 2, 4, 7), (0, 30), (5, 6, 7.4, 9.2), (0, 1, 2.3, 4, 6)])
def test_a_door_looks_as_small_as_it_is_far(distances: tuple[float, ...]) -> None:
    paper = Print()
    doors = gs.passage(paper, distances, 640, 360, 290)
    eye = 0.57 * (distances[-1] - distances[0])
    assert [r / 290 for *_, r in doors] == pytest.approx([eye / (eye + d - distances[0]) for d in distances])
    for (_, a, b, r), (_, c, d, small) in zip(doors, doors[1:]):
        assert math.hypot(a - c, b - d) + small < r
    feet = {round((b + r - 390) / r, 6) for _, _, b, r in doors}  # all stand on one floor that runs to one point
    assert len(feet) == 1
    x0, y0, x1, y1 = _bounds([q for _, shapes in paper.layers for q in shapes])
    assert x0 >= 325 and x1 <= 955 and y0 >= 45 and y1 <= 675


@pytest.mark.parametrize("kind", gs.KINDS)
def test_openings_are_as_high_as_asked_and_frames_stay_outside(kind: str) -> None:
    assert _bounds([gs.opening(kind, 300, 200, 100)]) == pytest.approx((200, 100, 400, 300), abs=0.6)
    paper = Print()
    gs.frame(paper, kind, 300, 200, 100, 14)
    inner = min(abs(_signed(q)) for _, shapes in paper.layers for q in shapes if _signed(q) < 0)
    assert inner == pytest.approx(abs(_signed(gs.opening(kind, 300, 200, 100))), rel=0.02)


@pytest.mark.parametrize(("count", "done", "columns"), [(24, 17, 6), (100, 91, 10), (5, 0, 5), (12, 12, 4)])
def test_one_window_is_one(count: int, done: int, columns: int) -> None:
    paper = Print()
    spots = gs.windows(paper, count, done, (0, 0, 600, 600), columns)
    assert len({(round(a), round(b)) for a, b in spots}) == count
    drawn = {color: len(shapes) for color, shapes in paper.layers}
    assert drawn.get(gs.GRASS, 0) == done and drawn.get("#E2E8DE", 0) == count - done
    x0, y0, x1, y1 = _bounds([q for _, shapes in paper.layers for q in shapes])
    assert x0 >= 0 and y0 >= 0 and x1 <= 600 and y1 <= 600


@pytest.mark.parametrize("name", gs.THINGS)
def test_everything_stands_on_its_feet_and_can_be_cut_off(name: str) -> None:
    paper = Print()
    gs.put(paper, name, 500, 500, 1.0, (0, 0, 1000, 1000))
    assert _bounds([q for _, shapes in paper.layers for q in shapes])[3] <= 525
    paper = Print()
    gs.put(paper, name, 500, 500, 1.0, (480, 420, 60, 60))
    x0, y0, x1, y1 = _bounds([q for _, shapes in paper.layers for q in shapes])
    assert x0 >= 480 - 1e-6 and y0 >= 420 - 1e-6 and x1 <= 540 + 1e-6 and y1 <= 480 + 1e-6


def test_tidying_does_not_change_the_picture() -> None:
    from PIL import ImageDraw

    def painted(paper: Print) -> Image.Image:
        image = Image.new("RGB", (640, 640), "white")
        for color, shapes in paper.layers:
            mask = Image.new("L", image.size, 0)
            pen = ImageDraw.Draw(mask)
            for q in shapes:  # an outline first, then its holes
                pen.polygon(q, fill=255 if _signed(q) >= 0 else 0)
            image.paste(Image.new("RGB", image.size, color), mask=mask)
        return image

    paper = Print()
    gs.passage(paper, (0, 2, 4, 7), 320, 320, 280)
    before, count = painted(paper), len(paper.layers)
    gs.tidy(paper)
    assert len(paper.layers) < count
    assert painted(paper).tobytes() == before.tobytes()


@pytest.mark.parametrize("draw", [
    lambda p: gs.radii((), 1000, 400), lambda p: gs.radii((1, 0), 1000, 400), lambda p: gs.radii((1, 2, 3, 4, 5, 6), 1000, 400), lambda p: gs.radii((1, 1000), 1000, 400),
    lambda p: gs.passage(p, (0,), 0, 0, 200), lambda p: gs.passage(p, (3, 0), 0, 0, 200), lambda p: gs.passage(p, (0, 0.1, 9), 0, 0, 200), lambda p: gs.passage(p, (0, 1, 2, 3, 4, 5), 0, 0, 200),
    lambda p: gs.windows(p, 5, 6, (0, 0, 500, 500), 3), lambda p: gs.windows(p, 100, 5, (0, 0, 100, 100), 10),
    lambda p: gs.opening("star", 0, 0, 50), lambda p: gs.scene(p, "sea", 0, 0, 50), lambda p: gs.put(p, "dragon", 0, 0, 1, (0, 0, 9, 9)),
])
def test_impossible_gardens_are_explained(draw) -> None:
    with pytest.raises(gs.GardenError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}道", "value": v} for i, v in enumerate(values, 1)]


def test_materials_name_every_opening_and_mark_one() -> None:
    words = list(ET.fromstring(_render(material="gates", unit="人", focus=2, items=_items(180, 640, 1200))).iter("text"))
    assert [w.text for w in words] == ["180 人", "第1道", "640 人", "第2道", "1,200 人", "第3道"]
    assert [w.get("fill") for w in words[::2]] == [STYLE["palette"][c] for c in ("text", "accent", "text")]
    words = list(ET.fromstring(_render(material="passage", unit="分", items=_items(0, 2, 7))).iter("text"))
    assert [w.text for w in words] == ["0 分", "第1道", "2 分", "第2道", "7 分", "第3道"]


def test_materials_hand_on_their_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    seen, passage = [], gs.passage
    monkeypatch.setattr(gs, "windows", lambda p, count, done, box, columns: seen.append((count, done)))
    monkeypatch.setattr(gs, "passage", lambda p, distances, *a, **k: seen.append(tuple(distances)) or passage(p, distances, *a, **k))
    _render(material="windows", count=30, done=12)
    _render(material="windows", count=7)
    _render(material="passage", items=_items(0, 3, 9))
    assert seen == [(30, 12), (7, 7), (0, 3, 9)]


@pytest.mark.parametrize("raw", [
    {"material": "gates"}, {"material": "gates", "items": _items(3)}, {"material": "gates", "items": _items(3, 0)}, {"material": "gates", "items": _items(1, 900)}, {"material": "gates", "items": _items(1, 2, 3, 4, 5, 6)}, {"material": "gates", "items": _items(3, 5), "focus": 3}, {"material": "gates", "items": _items(3, 5), "focus": True}, {"material": "gates", "items": _items(3, 5), "box": [0, 0, 900, 150]}, {"material": "gates", "items": [{"name": "很长很长很长很长很长的名字", "value": v} for v in (3, 5, 4)], "box": [0, 0, 700, 400]},
    {"material": "passage"}, {"material": "passage", "items": _items(3)}, {"material": "passage", "items": _items(5, 3)}, {"material": "passage", "items": _items(0, 0.1, 9)}, {"material": "passage", "items": _items(0, 3), "box": [0, 0, 300, 300]},
    {"material": "windows"}, {"material": "windows", "count": 0}, {"material": "windows", "count": 61}, {"material": "windows", "count": True}, {"material": "windows", "count": 5, "done": 6}, {"material": "windows", "count": 60, "box": [0, 0, 200, 200]},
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
def test_at_most_one_red_umbrella(page: Path) -> None:
    root = ET.parse(page).getroot()
    assert sum(len(re.findall("M", e.get("d"))) for e in root.iter(f"{SVG}path") if e.get("fill") == gs.WINE) in {0, 4}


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
    board = {"deck": "garden", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["换个门进去", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help"])
def test_cover_titles_are_whole_and_clear_of_the_gate(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_garden_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 620 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_wall_paving_and_night() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors["bg"]) >= 4.5 for c in ("text", "muted", "accent"))
    assert contrast(colors["text"], gs.PAVING) >= 4.5
    assert contrast(gs.WALL, gs.NIGHT) >= 7 and contrast(gs.LAMP, gs.NIGHT) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一座园子改了参观路线", "博物馆新展的参观动线", "景区入口改造与访客体验", "一座公园的导览设计"])
def test_recommended_for_the_way_in(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "garden"


def test_does_not_push_others_aside() -> None:
    assert style_registry.flagships()[42] == "garden"
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座标本馆的一年", "cyanotype"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("一窑青花瓷", "porcelain")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "garden" not in _rank(**facts)[:5]
