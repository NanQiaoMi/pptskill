"""M22: the marble style: a colour covers as much paper as its number, and a comb never changes that."""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import marble_shapes as mb
import numpy as np
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from house_shapes import area
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/marble"
CASE = ROOT / "evals/m14/marble/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/marble.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
BOX = (0.0, 0.0, 300.0, 240.0)


def _covered(line: np.ndarray) -> float:
    return abs(area([(float(x), float(y)) for x, y in line]))


def _inside(p: tuple[float, float], line: np.ndarray) -> bool:
    q = np.roll(line, -1, 0)
    cut = (line[:, 1] > p[1]) != (q[:, 1] > p[1])
    a, b = line[cut], q[cut]
    return int((a[:, 0] + (p[1] - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1]) > p[0]).sum()) % 2 == 1


# ---------------------------------------------------------------- shapes


def test_a_drop_pushes_the_others_aside_and_keeps_its_size() -> None:
    bath = mb.Bath()
    for i, (x, y, r) in enumerate(((100, 100, 40), (130, 110, 30), (100, 100, 20))):
        bath.drop(x, y, r, mb.INK if i else mb.RED)
    # both later drops fall into the first and beside each other, so the first now goes round all three
    assert [_covered(line) for line in bath.edges()] == pytest.approx([math.pi * (40**2 + 30**2 + 20**2), math.pi * 30**2, math.pi * 20**2], rel=0.01)
    assert bath.depth() == [0, 1, 1]


@pytest.mark.parametrize("step", [
    lambda b: b.comb(60, 70, 20, back=True), lambda b: b.comb(40, 50, 12, along="x"), lambda b: b.sway(30, 200),
    lambda b: b.twist(120, 90, 80, 3.0), lambda b: b.needle([(40, 100), (220, 110)], 16),
])
def test_moving_the_water_changes_no_area(step) -> None:
    bath = mb.Bath()
    bath.drop(100, 100, 50, mb.INK)
    step(bath)
    moved = bath.edges(step=1.0)[0]
    assert _covered(moved) == pytest.approx(math.pi * 50**2, rel=0.01)
    assert np.hypot(*(moved - (100, 100)).T).std() > 0.5  # it did move


@pytest.mark.parametrize("values", [(46, 27, 18, 9), (5, 5), (8120, 6350, 3410, 720), (60, 20, 10, 6, 4)])
def test_a_flower_covers_exactly_its_shares(values: tuple[float, ...]) -> None:
    colors = (mb.INK, mb.TEAL, mb.OCHRE, mb.RED, mb.SKY)
    outside = [_covered(line) for line in mb.bloom(500, 300, 200, list(zip(values, colors))).edges(step=1.2)]
    shares = [a - b for a, b in zip(outside, [*outside[1:], 0])]
    assert [s / outside[0] for s in shares] == pytest.approx([v / sum(values) for v in values], abs=0.006)


def test_a_flower_is_sized_and_not_traced_again() -> None:
    parts = [(3, mb.INK), (1, mb.RED)]
    small, big = mb.flower(0, 0, 130, parts), mb.flower(50, 20, 260, parts)
    assert small.keys() == big.keys()
    for key in small:
        assert np.array(big[key][0]) == pytest.approx(np.array(small[key][0]) * 2 + (50, 20))
    assert small[(1, mb.RED)][0] and abs(area(small[(1, mb.RED)][0])) / abs(area(small[(0, mb.INK)][0])) == pytest.approx(0.25, abs=0.006)


def test_the_comb_leaves_alone_what_it_has_not_reached() -> None:
    def right_of(edge: float, until: float | None) -> list:
        bath = mb.Bath()
        mb.stones(bath, BOX, 60, seed=3, rounds=2)
        if until is not None:
            bath.comb(30, 40, 9, until=until)
            bath.comb(30, 40, 9, along="x", back=True, until=until)
        return [np.round(line[line[:, 0] > edge], 3).tolist() for line in bath.edges(step=1e9)]

    assert right_of(150, 60) == right_of(150, None)


def test_colours_first_then_the_comb() -> None:
    bath = mb.Bath()
    bath.drop(0, 0, 10, mb.INK)
    bath.comb(10, 10, 5)
    with pytest.raises(mb.MarbleError, match="先把颜色都滴完"):
        bath.drop(0, 0, 10, mb.INK)


@pytest.mark.parametrize("pattern", mb.PATTERNS)
def test_a_sheet_stays_in_its_box_and_is_the_same_every_time(pattern: str) -> None:
    layers = mb.sheet(BOX, pattern, scale=0.4, rounds=2)
    points = [p for shapes in layers.values() for shape in shapes for p in shape]
    assert all(-1e-6 <= x <= 300 + 1e-6 and -1e-6 <= y <= 240 + 1e-6 for x, y in points)
    assert layers == mb.sheet(BOX, pattern, scale=0.4, rounds=2)
    assert len(mb.stack(layers)) <= 30


def test_drops_of_one_depth_never_lie_on_each_other() -> None:
    bath = mb.Bath()
    mb.stones(bath, BOX, 70, seed=5, rounds=3)
    depth, lines = bath.depth(), bath.edges(step=1.5)
    middles = [(x, y) for x, y, _, _ in bath.drops]
    assert depth[0] == 0 and max(depth) >= 1
    last = len(middles) - 1  # nothing moved the last drop, so its middle is still where it fell
    holders = [i for i in range(last) if _inside(middles[last], lines[i])]
    assert len(holders) == depth[last] and len({depth[i] for i in holders}) == len(holders)


@pytest.mark.parametrize("draw", [
    lambda: mb.sheet(BOX, "plaid"), lambda: mb.sheet((0, 0, 1280, 720), scale=0.1), lambda: mb.bloom(0, 0, 100, []),
    lambda: mb.bloom(0, 0, 100, [(1, mb.INK), (0, mb.RED)]), lambda: mb.bloom(0, 0, 100, [(1, mb.INK)], petals=3), lambda: mb.tulip(0, 0, 50, [mb.INK]),
])
def test_impossible_papers_are_explained(draw) -> None:
    with pytest.raises(mb.MarbleError, match=r"[\u4e00-\u9fff]"):
        draw()


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _words(svg: str) -> list[ET.Element]:
    return list(ET.fromstring(svg).iter("text"))


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}份", "value": v} for i, v in enumerate(values, 1)]


def test_bloom_gives_every_share_to_the_flower(monkeypatch: pytest.MonkeyPatch) -> None:
    seen, draw = [], mb.flower
    monkeypatch.setattr(mb, "flower", lambda x, y, r, parts: (seen.append((x, y, r, parts)), draw(x, y, r, parts))[1])
    words = _words(_render(material="bloom", unit="%", items=_items(46, 27, 18, 9)))
    (x, y, r, parts), = seen
    assert [v for v, _ in parts] == [46, 27, 18, 9] and len({c for _, c in parts}) == 4
    assert [w.text for w in words] == ["第1份 46%", "第2份 27%", "第3份 18%", "第4份 9%"]
    assert x + r * 1.17 < min(float(w.get("x")) for w in words) and 40 <= y - r * 1.17 and y + r * 1.17 <= 660
    assert all(float(w.get("x")) + text_width(w.text, 28, bold=True) <= 1240 for w in words)
    assert not _words(_render(material="bloom", legend="none", items=_items(3, 2)))


def test_combed_goes_as_far_as_its_number(monkeypatch: pytest.MonkeyPatch) -> None:
    seen, draw = [], mb.sheet
    monkeypatch.setattr(mb, "sheet", lambda box, pattern, **k: (seen.append((box, pattern, k["until"], k["seed"])), draw(box, pattern, **k))[1])
    words = _words(_render(material="combed", items=_items(0, 35, 100)))
    assert [(p, u) for _, p, u, _ in seen] == [("stones", 40), ("comb", 40 + 1200 * 0.35), ("comb", None)]
    assert len({(box[2], box[3], seed) for box, _, _, seed in seen}) == 1
    assert [w.text for w in words] == ["第1份", "0%", "第2份", "35%", "第3份", "100%"]


@pytest.mark.parametrize(("count", "done"), [(1, 1), (12, 9), (12, 0), (31, 6)])
def test_as_many_papers_as_asked(count: int, done: int, monkeypatch: pytest.MonkeyPatch) -> None:
    seen, draw = [], mb.sheet
    monkeypatch.setattr(mb, "sheet", lambda box, pattern, **k: (seen.append((box, pattern, k["colors"])), draw(box, pattern, **k))[1])
    svg = _render(material="papers", count=count, done=done)
    assert len(seen) == done
    assert all(40 <= x and x + w <= 1240 and 40 <= y and y + h <= 660 for (x, y, w, h), _, _ in seen)
    assert len({box[:2] for box, _, _ in seen}) == done
    blank = [e.get("d") for e in ET.fromstring(svg).iter("path") if e.get("fill") == STYLE["palette"]["muted"]]
    assert sum(d.count("M") for d in blank) == 4 * (count - done)


@pytest.mark.parametrize("raw", [
    {"material": "bloom"}, {"material": "bloom", "items": _items(3)}, {"material": "bloom", "items": _items(3, 0)}, {"material": "bloom", "items": _items(99, 1)}, {"material": "bloom", "items": _items(1, 1, 1, 1, 1, 1)},
    {"material": "bloom", "items": _items(3, 2), "legend": "left"}, {"material": "bloom", "items": _items(3, 2), "box": [0, 0, 260, 200]},
    {"material": "combed"}, {"material": "combed", "items": _items(101)}, {"material": "combed", "items": _items(1, 2, 3, 4)}, {"material": "combed", "items": _items(5), "box": [0, 0, 200, 300]}, {"material": "combed", "items": _items(5), "box": [0, 0, 1200, 130]},
    {"material": "papers"}, {"material": "papers", "count": 0}, {"material": "papers", "count": 41}, {"material": "papers", "count": True}, {"material": "papers", "count": 5, "done": 6}, {"material": "papers", "count": 40, "box": [0, 0, 200, 120]},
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
    board = {"deck": "marble", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一池颜色", "声屿 Aria", "急诊分诊", "散会以后，把话梳整齐", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help"])
def test_cover_titles_are_whole_and_stay_on_the_label(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_marble_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size = float(line.get("font-size"))
    assert all(text_width(part, size, bold=True) <= 700 - 2 * 28 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_paper_and_leather() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], ground) >= 4.5 for c in ("text", "muted", "accent") for ground in (colors["bg"], colors["surface"]))
    assert all(contrast(mb.CREAM, ground) >= 7 for ground in (mb.INK, mb.LEATHER))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["旧书装帧铺的一年", "一家出版社的配色手册", "扎染工坊的春天", "把散乱的需求理出头绪"])
def test_recommended_for_books_and_for_putting_things_in_order(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "marble"


def test_does_not_push_others_aside() -> None:
    assert style_registry.flagships()[37] == "marble"
    for topic, first in (("一船货的出海记账", "surge"), ("一窑青花瓷", "porcelain"), ("森林与湿地的一年", "qinglv"), ("一栋老楼的用电账本", "cutaway"), ("珠宝工坊的一年", "nacre"), ("预算构成与募资进度", "glass")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "marble" not in _rank(**facts)[:5]
