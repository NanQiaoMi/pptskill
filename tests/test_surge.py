"""M22: the surge style: a wave is as high as its number, and a boat as deep in the water as its load."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import house_shapes as hs
import pytest
import style_recommend
import style_registry
import style_samples
import surge_shapes as su
import texture_kit
from chart_kit import contrast
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/surge"
CASE = ROOT / "evals/m14/surge/case-study/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/surge.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _back(h: float, **options) -> list[tuple[float, float]]:
    """The body of the wave is the first thing drawn."""
    sea = hs.Scene()
    su.curl(sea, 500, 600, h, **options)
    assert sea.shapes[0][0] == su.DEEP
    return sea.shapes[0][1]


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("h", [40, 156, 468])
@pytest.mark.parametrize("flip", [1, -1])
def test_a_wave_is_as_high_as_asked(h: float, flip: int) -> None:
    body = _back(h, flip=flip)
    assert 600 - min(y for _, y in body) == pytest.approx(h, rel=0.01)
    tip = min(body, key=lambda p: p[1])[0]
    assert (tip - 500) * flip > 0


def test_foam_stays_near_the_wave() -> None:
    sea = hs.Scene()
    su.curl(sea, 500, 600, 400)
    x, y, w, _ = sea.bounds()
    assert 200 - 400 * 0.165 < y < 200 and x + w < 500 + 400 * 1.76


@pytest.mark.parametrize("load", [0, 6, 15])
def test_a_boat_carries_the_crates_asked_for(load: int) -> None:
    sea = hs.Scene()
    su.boat(sea, 0, 0, 100, load=load, sail="none", crew=0)
    assert sum(color in su.CRATES for color, _ in sea.shapes) == load


@pytest.mark.parametrize("depth", [20.0, 60.0, 110.0])
def test_a_boat_lies_as_deep_as_asked(depth: float) -> None:
    sea = hs.Scene()
    bottom = su.afloat(sea, 300, 400, depth, 184)
    assert bottom == 400 + depth
    hull = [y for color, p in sea.shapes if color == su.mix(su.WOOD, su.BLUE, 0.62) for _, y in p]
    assert min(hull) == pytest.approx(400) and max(hull) == pytest.approx(bottom, abs=3)


def test_trim_leaves_nothing_over_the_sides() -> None:
    sea = hs.Scene()
    su.curl(sea, 300, 600, 400)
    su.trim(sea, 100, 500)
    assert sea.shapes and all(100 - 1e-6 <= x <= 500 + 1e-6 for _, p in sea.shapes for x, _ in p)


def test_trim_keeps_runs_of_neighbours_together() -> None:
    sea = hs.Scene()
    sea.rect(-50, 0, 20, 10, su.RED)  # goes away
    with sea.side_by_side():
        sea.rect(-50, 0, 20, 10, su.MID)  # goes away
        sea.rect(10, 0, 20, 10, su.BLUE)
        sea.rect(30, 0, 20, 10, su.MID)
    sea.rect(12, 2, 5, 5, su.MID)
    su.trim(sea, 0, 100)
    assert len(sea.shapes) == 3 and sea.flat == [(0, 2)]


def test_sky_covers_every_line_of_its_height() -> None:
    sea = hs.Scene()
    su.sky(sea, ((0, su.BLUE), (60, su.PAPER), (200, su.PAPER)))
    spans = sorted((min(y for _, y in p), max(y for _, y in p)) for _, p in sea.shapes)
    assert spans[0][0] == 0 and spans[-1][1] >= 200 and all(b[0] <= a[1] for a, b in zip(spans, spans[1:]))


@pytest.mark.parametrize("draw", [
    lambda s: su.curl(s, 0, 0, 39), lambda s: su.boat(s, 0, 0, 100, load=16), lambda s: su.boat(s, 0, 0, 100, load=-1),
    lambda s: su.afloat(s, 0, 0, 0, 100), lambda s: su.afloat(s, 0, 0, 90, 100), lambda s: su.afloat(s, 0, 0, 20, 100, load=16),
])
def test_impossible_seas_are_explained(draw) -> None:
    with pytest.raises(su.SurgeError, match=r"[\u4e00-\u9fff]"):
        draw(hs.Scene())


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _words(svg: str) -> list[ET.Element]:
    return list(ET.fromstring(svg).iter("text"))


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}道", "value": v} for i, v in enumerate(values, 1)]


@pytest.mark.parametrize("values", [(3, 5, 9), (12, 30, 18, 7), (9, 1), (5, 5, 5, 5, 5), (340, 46)])
def test_waves_share_one_scale(values: tuple[float, ...], monkeypatch: pytest.MonkeyPatch) -> None:
    seen, draw = {}, su.curl
    monkeypatch.setattr(su, "curl", lambda sea, x, y, h, **k: (seen.__setitem__(x, (h, y)), draw(sea, x, y, h, **k)))
    words = _words(_render(material="waves", unit="米", focus="第1道", items=_items(*values)))
    heights = [seen[x] for x in sorted(seen)]
    assert len({y for _, y in heights}) == 1
    assert [h / heights[0][0] for h, _ in heights] == pytest.approx([v / values[0] for v in values])
    assert [w.text for w in words] == [t for i, v in enumerate(values, 1) for t in (f"{v} 米", f"第{i}道")]
    assert [w.get("fill") for w in words].count(STYLE["palette"]["accent"]) == 1
    for w in words:
        wide = text_width(w.text, float(w.get("font-size")), bold=True) / 2
        assert 40 <= float(w.get("x")) - wide and float(w.get("x")) + wide <= 1240 and float(w.get("y")) - float(w.get("font-size")) * 0.8 >= 40


def test_draughts_share_one_scale(monkeypatch: pytest.MonkeyPatch) -> None:
    seen, draw = [], su.afloat
    monkeypatch.setattr(su, "afloat", lambda sea, x, water, depth, k, **o: (seen.append((water, depth, k)), draw(sea, x, water, depth, k, **o))[1])
    words = _words(_render(material="draught", unit="米", items=[{"name": "空船", "value": 0.6}, {"name": "装满", "value": 1.8, "load": 15}]))
    assert seen[0][0] == seen[1][0] and seen[0][2] == seen[1][2] and seen[1][1] / seen[0][1] == pytest.approx(3)
    assert [w.text for w in words] == ["空船 0.6 米", "装满 1.8 米"]


@pytest.mark.parametrize("count", [1, 7, 12, 40])
def test_as_many_crates_adrift_as_asked(count: int, monkeypatch: pytest.MonkeyPatch) -> None:
    seen, draw = [], su.crate
    monkeypatch.setattr(su, "crate", lambda sea, x, y, size, *a: (seen.append((x, y, size)), draw(sea, x, y, size, *a)))
    _render(material="adrift", count=count)
    assert len(seen) == count
    assert all(40 <= x - size and x + size <= 1240 and y <= 660 for x, y, size in seen)
    assert all(abs(a[0] - b[0]) > a[2] * 1.3 or abs(a[1] - b[1]) > a[2] for i, a in enumerate(seen) for b in seen[:i])


@pytest.mark.parametrize("raw", [
    {"material": "waves"}, {"material": "waves", "items": _items(3)}, {"material": "waves", "items": _items(3, 0)}, {"material": "waves", "items": _items(1, 90)}, {"material": "waves", "items": _items(3, 5), "focus": "谁"},
    {"material": "waves", "items": [{"name": "一个长得没有办法放下去的名字还要更长一些", "value": 1}, {"name": "另一个长得没有办法放下去的名字还要更长一些", "value": 1}], "box": [0, 0, 500, 300]},
    {"material": "draught"}, {"material": "draught", "items": _items(1, 0)}, {"material": "draught", "items": [{"name": "一", "value": 1, "load": 16}]}, {"material": "draught", "items": [{"name": "一", "value": 1, "load": 1.5}]}, {"material": "draught", "items": _items(1), "box": [0, 0, 150, 200]},
    {"material": "adrift"}, {"material": "adrift", "count": 0}, {"material": "adrift", "count": 41}, {"material": "adrift", "count": True}, {"material": "adrift", "count": 40, "box": [0, 0, 200, 120]},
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
    board = {"deck": "surge", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一船货，过三道浪", "声屿 Aria", "急诊分诊", "旺季那道浪", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help"])
def test_cover_titles_are_whole_and_clear_of_the_wave(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_surge_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) < 485 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_paper_and_water() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], ground) >= 4.5 for c in ("text", "muted", "accent") for ground in (colors["bg"], colors["surface"]))
    assert all(contrast(su.FOAM, water) >= 4.5 for water in (su.DEEP, su.BLUE, su.MID)) and contrast(su.INK, su.DAWN) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一船货的出海记账", "远洋航运的一年", "双十一大促复盘", "一次危机应对的七十二小时"])
def test_recommended_for_what_comes_in_waves(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "surge"


def test_does_not_push_others_aside() -> None:
    assert style_registry.flagships()[36] == "surge"
    for topic, first in (("一窑青花瓷", "porcelain"), ("森林与湿地的一年", "qinglv"), ("一栋老楼的用电账本", "cutaway"), ("珠宝工坊的一年", "nacre"), ("预算构成与募资进度", "glass")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "surge" not in _rank(**facts)[:5]
