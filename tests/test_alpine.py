"""M26: the alpine style: a peak is as high as its number, a cable car hangs as far as things have come, one tree is one."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import alpine_shapes as al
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
PAGES = REFERENCES / "exemplars/alpine"
CASE = ROOT / "evals/m14/alpine/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/alpine.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values", [(1200, 2900, 4100, 5380), (3, 1), (7,), (10, 60, 35, 20, 48, 9)])
def test_a_peak_is_exactly_as_high_as_its_number(values: tuple[float, ...]) -> None:
    paper = Print()
    tops = al.summits(paper, values, (60, 200, 1160, 400), focus=1, pennant=False)
    assert [(600 - y) / 400 * max(values) for _, y in tops] == pytest.approx(list(values))
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert y0 == pytest.approx(200, abs=0.01) and y1 <= 600.01 and x0 >= 20 and x1 <= 1260


def test_nothing_of_a_mountain_rises_above_its_peak() -> None:
    for seed in range(12):
        paper = Print()
        outline = al.massif(paper, (640, 120), 300, 1000, 640, seed=seed)
        assert min(outline, key=lambda p: p[1]) == (640, 120)
        assert _bounds(_shapes(paper))[1] == pytest.approx(120, abs=0.01)
        assert al.massif(Print(), (640, 120), 300, 1000, 640, seed=seed) == outline


@pytest.mark.parametrize("share", [0, 0.25, 0.65, 1])
def test_the_car_hangs_after_exactly_that_share_of_the_cable(share: float) -> None:
    line = al.cable((80, 560), (1000, 120))
    spot = al.along(line, share)
    assert al.ropeway(Print(), (80, 560), (1000, 120), share, sag=0.10) == pytest.approx(spot)
    long = lambda points: sum(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a, b in zip(points, points[1:]))  # noqa: E731
    walked = long([*(p for p in line if p[0] < spot[0]), spot]) if share else 0
    assert walked / long(line) == pytest.approx(share, abs=1e-6)


@pytest.mark.parametrize(("count", "standing", "columns"), [(100, 91, 20), (7, 0, 7), (12, 12, 5), (120, 1, 24)])
def test_one_tree_is_one(count: int, standing: int, columns: int) -> None:
    paper, box = Print(), (40, 60, 1200, 600)
    spots = al.pinewood(paper, count, standing, box, columns)
    assert len({(round(x), round(y)) for x, y in spots}) == count
    assert len(_shapes(paper, al.WOODS[1][1])) == standing and len(_shapes(paper, "#B98A58")) == count - standing
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 40 and y0 >= 60 and x1 <= 1240 and y1 <= 668


def test_things_stand_where_they_are_put() -> None:
    for draw in (al.tent, al.climber, al.flag, al.hut):
        paper = Print()
        draw(paper, 500, 400, 1.4)
        x0, _, x1, y1 = _bounds(_shapes(paper))
        assert x0 < 500 < x1 and y1 == pytest.approx(400, abs=2)


@pytest.mark.parametrize("draw", [
    lambda p: al.summits(p, (), (0, 0, 900, 400)), lambda p: al.summits(p, (1,) * 7, (0, 0, 1200, 400)), lambda p: al.summits(p, (0, 3), (0, 0, 900, 400)), lambda p: al.summits(p, (1, 90), (0, 0, 900, 400)), lambda p: al.summits(p, (1, 2, 3), (0, 0, 200, 400)), lambda p: al.summits(p, (1, 2), (0, 0, 900, 80)),
    lambda p: al.massif(p, (100, 100), 200, 400, 500), lambda p: al.massif(p, (300, 490), 200, 400, 500), lambda p: al.pinewood(p, 5, 6, (0, 0, 500, 300), 3), lambda p: al.pinewood(p, 121, 6, (0, 0, 500, 300), 20), lambda p: al.pinewood(p, 100, 6, (0, 0, 100, 100), 20),
    lambda p: al.along([(0, 0), (10, 0)], 1.2), lambda p: al.sky(p, ("#FFFFFF",), (100,)),
])
def test_impossible_mountains_are_explained(draw) -> None:
    with pytest.raises(al.AlpineError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_materials_name_every_number_and_mark_one() -> None:
    words = list(ET.fromstring(_render(material="summits", unit="米", focus=2, items=_items(1200, 5380))).iter("text"))
    assert [w.text for w in words] == ["第1个", "1,200 米", "第2个", "5,380 米"]
    assert [w.get("fill") for w in words[1::2]] == [STYLE["palette"][c] for c in ("text", "accent")]
    words = list(ET.fromstring(_render(material="ropeway", unit="家", total=40, done=26, stops=[{"name": "夏", "value": 18}])).iter("text"))
    assert [w.text for w in words] == ["夏", "26 家"]


def test_materials_hand_on_their_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    seen, ropeway = [], al.ropeway
    monkeypatch.setattr(al, "pinewood", lambda p, count, standing, *a, **k: seen.append((count, standing)))
    monkeypatch.setattr(al, "ropeway", lambda p, a, b, share, **k: seen.append(share) or ropeway(p, a, b, share, **k))
    _render(material="pinewood", count=30, standing=12)
    _render(material="pinewood", count=7)
    _render(material="ropeway", total=40, done=26)
    assert seen == [(30, 12), (7, 7), 0.65]


@pytest.mark.parametrize("raw", [
    {"material": "summits"}, {"material": "summits", "items": _items(3)}, {"material": "summits", "items": _items(1, 2, 3, 4, 5, 6, 7)}, {"material": "summits", "items": _items(1, 90)}, {"material": "summits", "items": _items(2, 3), "focus": 3}, {"material": "summits", "items": _items(2, 3), "box": [0, 0, 900, 200]}, {"material": "summits", "items": [{"name": "很长很长很长很长很长的名字", "value": v} for v in (3, 5, 4)], "box": [0, 0, 700, 500]},
    {"material": "ropeway"}, {"material": "ropeway", "total": 10, "done": 11}, {"material": "ropeway", "total": 10, "done": True}, {"material": "ropeway", "total": 10, "done": 5, "stops": _items(1, 2, 3, 4, 5)}, {"material": "ropeway", "total": 10, "done": 5, "stops": _items(11)}, {"material": "ropeway", "total": 100, "done": 5, "stops": _items(50, 51)}, {"material": "ropeway", "total": 10, "done": 5, "box": [0, 0, 500, 300]},
    {"material": "pinewood"}, {"material": "pinewood", "count": 0}, {"material": "pinewood", "count": 121}, {"material": "pinewood", "count": True}, {"material": "pinewood", "count": 5, "standing": 6}, {"material": "pinewood", "count": 90, "box": [0, 0, 230, 120]},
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
        if e.get("fill") in {al.RED, al.WINE}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.014 * 1280 * 720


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
    board = {"deck": "alpine", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["切一块给你", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_alpine_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 560 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(al.CREAM, al.DEEP) >= 7 and contrast(al.CREAM, al.SKY) >= 4.5 and contrast(al.CREAM, al.WOODS[1][0]) >= 4.5
    assert contrast(al.LAMP, al.NIGHT) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一支业余登山队的三年", "今年的年度目标冲刺", "雪季开板前的准备", "徒步爱好者的高原之行", "Our annual goal and the summit push"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "alpine"


def test_does_not_push_others_aside() -> None:
    assert "alpine" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "alpine" not in _rank(**facts)[:5]
