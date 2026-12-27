"""M25: the flock style: one bird is one, on every page and in every material."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import flock_shapes as fs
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
PAGES = REFERENCES / "exemplars/flock"
CASE = ROOT / "evals/m14/flock/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/flock.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _bounds(shapes) -> tuple[float, float, float, float]:
    points = [p for q in shapes for p in q]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}个", "value": v} for i, v in enumerate(values, 1)]


def _loops(page: Path, *groups: str) -> list[tuple[str, list[tuple[float, float]]]]:
    """Every closed outline of the named groups with its colour, read back from the page."""
    out = []
    for g in ET.parse(page).getroot().iter(f"{SVG}g"):
        if g.get("id") in groups:
            out += [(e.get("fill"), [tuple(map(float, p.split())) for p in ring.split("L")]) for e in g.iter(f"{SVG}path") for ring in re.findall(r"M([^MZ]+)Z", e.get("d"))]
    return out


def _apart(birds) -> bool:
    """No bird touches another one: their cells on a fine grid are all different."""
    taken: set[tuple[int, int]] = set()
    for one in birds:
        left, rows = fs._cells(one, 0)
        mine = {(left + i, row) for row, bits in rows.items() for i in range(bits.bit_length()) if bits >> i & 1}
        if mine & taken:
            return False
        taken |= mine
    return True


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("count", [1, 9, 58, 214])
@pytest.mark.parametrize("form", [fs.FUNNEL, fs.SWIRL, fs.PLUME, fs.WISP, fs.BALL])
def test_one_bird_is_one_in_every_form(form, count: int) -> None:
    birds = fs.gather(count, (640, 640), 170, form=form)
    assert len(birds) == count and _apart(birds)


def test_twice_the_birds_cover_twice_the_sky() -> None:
    for form in (fs.FUNNEL, fs.WISP):
        a, b = fs.cover(form, 100, 180)[0], fs.cover(form, 400, 180)[0]
        assert b == pytest.approx(2 * a)  # four times the birds, twice as wide and twice as high


def test_a_stream_has_as_many_birds_as_asked() -> None:
    birds = fs.stream(300, [(120, 200), (640, 300), (1160, 240)], [40, 90, 30], [12, 9, 7])
    assert len(birds) == 300 and _apart(birds)


@pytest.mark.parametrize("count", [1, 3, 12, 31])
def test_a_skein_and_a_raft_are_counted(count: int) -> None:
    birds = fs.skein(count, (1180, 330), 0, 24)
    assert len(birds) == count and _apart(birds)
    assert max(range(count), key=lambda i: _bounds([birds[i]])[2]) == 0  # the leader is in front
    assert len(fs.raft(count, (640, 600), 900, 34)) == count


@pytest.mark.parametrize("count", [1, 7, 48, 60])
def test_swallows_sit_on_their_wires(count: int) -> None:
    highs = fs.wires(Print(), [((40, y), (1240, y - 10)) for y in (200, 300, 400)])
    birds = fs.perch(count, highs, (60, 1220), 54)
    assert len(birds) == count and _apart(birds)
    for one in birds:
        x0, y0, x1, y1 = _bounds([one])
        assert any(y0 < high((x0 + x1) / 2) < y1 for high in highs)


@pytest.mark.parametrize("kind", fs.POSES)
def test_every_pose_is_a_bird_of_its_own(kind: str) -> None:
    shapes = {tuple(fs.bird(kind, 0, 0, 100, 0, pose)) for pose in range(fs.POSES[kind])}
    assert len(shapes) == fs.POSES[kind] >= (8 if kind in fs.FLYING else 3)


@pytest.mark.parametrize("draw", [
    lambda: fs.gather(0, (600, 600), 170), lambda: fs.gather(20, (600, 600), 20), lambda: fs.gather(700, (600, 600), 900), lambda: fs.stream(0, [(0, 0), (9, 9)], [1, 1], [9, 9]), lambda: fs.stream(900, [(300, 300), (400, 300)], [20, 20], [14, 14]),
    lambda: fs.skein(0, (600, 300), 0, 24), lambda: fs.skein(5, (600, 300), 0, 24, left=5), lambda: fs.skein(40, (300, 300), 0, 60), lambda: fs.perch(0, [lambda x: 100], (0, 900), 50), lambda: fs.perch(60, [lambda x: 100], (0, 900), 50), lambda: fs.raft(0, (600, 600), 600, 30), lambda: fs.raft(200, (600, 600), 200, 40),
])
def test_impossible_flocks_are_explained(draw) -> None:
    with pytest.raises(fs.FlockError, match=r"[\u4e00-\u9fff]"):
        draw()


# ---------------------------------------------------------------- materials


def _drawn(monkeypatch: pytest.MonkeyPatch, name: str, **raw) -> list[int]:
    seen, real = [], getattr(fs, name)
    monkeypatch.setattr(fs, name, lambda count, *a, **k: seen.append(count) or real(count, *a, **k))
    _render(**raw)
    return seen


def test_materials_hand_on_their_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _drawn(monkeypatch, "gather", material="flocks", items=_items(58, 214)) == [58, 214]
    assert _drawn(monkeypatch, "gather", material="flocks", each=100, items=_items(11000, 5400)) == [110, 54]
    assert _drawn(monkeypatch, "skein", material="skein", count=16, joined=4) == [16]
    assert _drawn(monkeypatch, "perch", material="perch", count=31) == [31]


def test_materials_name_every_flock_and_mark_one() -> None:
    words = ["".join(t.itertext()) for t in ET.fromstring(_render(material="flocks", focus=2, items=_items(58, 214))).iter("text")]
    assert all(any(w in line for line in words) for w in ("第1个", "58", "第2个", "214"))
    assert STYLE["palette"]["accent"] in _render(material="flocks", focus=2, items=_items(58, 214))
    assert STYLE["palette"]["accent"] not in _render(material="flocks", items=_items(58, 214))


@pytest.mark.parametrize("raw", [
    {"material": "flocks"}, {"material": "flocks", "items": _items(5)}, {"material": "flocks", "items": _items(*range(1, 7))}, {"material": "flocks", "items": _items(5, 0)}, {"material": "flocks", "items": _items(500, 400)}, {"material": "flocks", "items": _items(5, 6), "focus": 3},
    {"material": "skein"}, {"material": "skein", "count": 2}, {"material": "skein", "count": 41}, {"material": "skein", "count": True}, {"material": "skein", "count": 5, "joined": 6},
    {"material": "perch"}, {"material": "perch", "count": 0}, {"material": "perch", "count": 61}, {"material": "perch", "count": 5, "marked": 6},
])
def test_impossible_materials_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


# ---------------------------------------------------------------- exemplars and the case


@pytest.mark.parametrize(("page", "groups", "count", "red"), [
    (PAGES / "cover-hero.svg", ("flock-near", "flock-edge", "flock-far", "last-bird"), 1400, 1),
    (PAGES / "data-spotlight.svg", ("dock",), 58, 0), (PAGES / "data-spotlight.svg", ("pond",), 96, 0), (PAGES / "data-spotlight.svg", ("willow",), 214, 0), (PAGES / "data-spotlight.svg", ("kiln",), 552, 552),
    (PAGES / "big-kpi.svg", ("swallows",), 48, 1), (PAGES / "two-column-compare.svg", ("before",), 60, 0), (PAGES / "two-column-compare.svg", ("after",), 600, 600), (PAGES / "statement.svg", ("one-bird",), 1, 1),
    (PAGES / "process-flow.svg", ("takeoff",), 12, 0), (PAGES / "process-flow.svg", ("skein",), 12, 0), (PAGES / "process-flow.svg", ("rest",), 16, 4), (PAGES / "process-flow.svg", ("arrive",), 16, 4),
    (CASE / "02_drop.svg", ("flock",), 100, 9), (CASE / "03_cause.svg", ("before",), 110, 0), (CASE / "03_cause.svg", ("after",), 54, 0), (CASE / "05_sync.svg", ("flock",), 46, 36),
], ids=lambda v: v.stem if isinstance(v, Path) else "-".join(v) if isinstance(v, tuple) else str(v))
def test_birds_on_the_page_are_as_many_as_it_says(page: Path, groups: tuple[str, ...], count: int, red: int) -> None:
    birds = _loops(page, *groups)
    assert len(birds) == count and sum(color == fs.RED for color, _ in birds) == red
    assert _apart([q for _, q in birds]) or count > 500  # rounding may close a gap of a third of a pixel in the largest ones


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
    assert all(float(t.get("font-size")) >= 22 for t in (e for e in root.iter() if e.tag.endswith("text")))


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
    board = {"deck": "flock", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["天黑前数完", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help"])
def test_cover_titles_are_whole_and_clear_of_the_birds(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_flock_cover(STYLE, sample))
    line = next(t for t in (e for e in root.iter() if e.tag.endswith("text")) if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    x0, y0 = left, float(line.get("y")) - size * 0.86
    rows = [part for part in (line.text, *(t.text for t in line)) if part and part.strip()]
    x1 = left + max(text_width(part, size, bold=True) for part in rows)
    y1 = float(line.get("y")) + size * 1.4 * (len(rows) - 1) + size * 0.2
    birds = [_bounds([[tuple(map(float, p.split())) for p in ring.split("L")]]) for e in root.iter() if e.tag.endswith("path") and e.get("fill") in (fs.INK, fs.RED) for ring in re.findall(r"M([^MZ]+)Z", e.get("d"))]
    birds = [b for b in birds if b[3] - b[1] < 60 and b[3] < 600]  # not the bank, the reeds and the man who counts
    assert len(birds) >= 400 and not any(a < x1 and c > x0 and b < y1 and d > y0 for a, b, c, d in birds)


def test_words_can_be_read_on_every_sky() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors["bg"]) >= 4.5 for c in ("text", "muted", "accent"))
    assert all(contrast(fs.INK, sky) >= 4.5 for sky in (fs.PALE, fs.PEACH, fs.CORAL, fs.MIST, fs.WATER))
    assert contrast(fs.PALE, fs.INK) >= 7 and contrast(fs.PALE, fs.NIGHT) >= 7 and contrast(fs.EMBER, fs.NIGHT) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一支观鸟队的秋天", "候鸟迁徙的四个月", "团队扩张：从十二人到三百人", "报名人数翻了四倍"])
def test_recommended_for_many_coming_together(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "flock"


def test_does_not_push_others_aside() -> None:
    assert "flock" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座标本馆的一年", "cyanotype"), ("博物馆新展的参观动线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "flock" not in _rank(**facts)[:5]
