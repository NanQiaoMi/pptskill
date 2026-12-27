"""M25: the bamboo style: one strip is one, one round is one, and no strip ever lies on the wrong side of another."""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import basket_shapes as bs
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
PAGES = REFERENCES / "exemplars/bamboo"
CASE = ROOT / "evals/m14/bamboo/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/bamboo.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _bounds(shapes) -> tuple[float, float, float, float]:
    points = [p for q in shapes for p in q]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


def _at(layers: bs.Layers, rank: float) -> list:
    return [q for (r, _), shapes in layers.found.items() if abs(r - rank) < 1e-9 for q in shapes]


def _inside(x: float, y: float, q) -> bool:
    hit = False
    for (a, b), (c, d) in zip(q, [*q[1:], q[0]]):
        if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a:
            hit = not hit
    return hit


# ---------------------------------------------------------------- weaves


@pytest.mark.parametrize(("weave", "run"), [("plain", 1), ("twill", 2)])
def test_every_strip_goes_over_and_under_by_turns(weave: str, run: int) -> None:
    for fixed in range(8):
        for line in ([bs.over(fixed, j, weave) for j in range(24)], [bs.over(i, fixed, weave) for i in range(24)]):
            assert all(line[k] != line[k + run] for k in range(24 - run))
            assert sum(line) == 12


@pytest.mark.parametrize("count", range(8, 121))
def test_a_tray_is_woven_right_from_its_bottom_to_its_edge(count: int) -> None:
    p, q, ends = bs.tray_plan(count)
    assert len(ends) == count and 2 * (p + q) - count in {0, 1}
    for n, (i, j, upright) in enumerate(ends):  # along each strip, from the last crossing of the bottom outwards
        line = [bs.over(i, j) != upright, *(not bs.tray_over(n, k) for k in range(6))]
        assert all(a != b for a, b in zip(line, line[1:]))
    for k in range(6):  # along each round; an odd number runs on into the next round
        assert all(bs.tray_over(n, k) != bs.tray_over(n + 1, k) for n in range(count - 1))
        assert bs.tray_over(count - 1, k) != bs.tray_over(0, k + count % 2)


# ---------------------------------------------------------------- numbers


@pytest.mark.parametrize("count", [8, 18, 34, 37, 96, 120])
def test_a_tray_has_as_many_ends_as_its_number(count: int) -> None:
    layers = bs.Layers()
    bs.tray(layers, 0, 0, count, 2.0)
    tabs = _at(layers, 0.02)
    turns = sorted(math.atan2(sum(y for _, y in q), sum(x for x, _ in q)) for q in tabs)
    assert len(tabs) == count
    assert max(b - a for a, b in zip(turns, turns[1:])) == pytest.approx(2 * math.pi / count, rel=0.01)
    dark = {bs.tone("dark", 0.36)}
    assert sum(len(shapes) for (r, color), shapes in layers.found.items() if abs(r - 0.02) < 1e-9 and color in dark) == count // 10
    x0, _, x1, _ = _bounds(_at(layers, 0))
    assert (x1 - x0) / 2 == pytest.approx(2.0 * count * 0.985, rel=0.002)


def test_broken_ends_are_missing() -> None:
    layers = bs.Layers()
    bs.tray(layers, 0, 0, 100, 2.0, gone=range(28, 37))
    assert len(_at(layers, 0.02)) == 91


@pytest.mark.parametrize("rounds", [1, 4, 14, 24])
def test_a_basket_has_one_round_for_each(rounds: int) -> None:
    basket, layers = bs.Basket(0, 0, 90, 114, 12, rounds, 32, full=24, fresh=range(rounds)), bs.Layers()
    basket.wall(layers, False)
    column = [q for rank in (0.2, 0.5) for q in _at(layers, rank) if _bounds([q])[0] < 1 < _bounds([q])[2]]
    assert len({round(sum(y for _, y in q) / len(q)) for q in column}) == rounds == len(column)
    assert basket.top == 12 * rounds
    marks, _ = basket.marks(0, rounds - 1)
    assert len(marks) == rounds + 2  # one space for each round, and the line that joins them


@pytest.mark.parametrize(("strips", "fresh", "torn"), [(24, (), (2, 5, 9, 12, 15, 19, 22)), (24, (2, 5, 9), ()), (46, (), ()), (3, (0,), (0,))])
def test_a_flat_piece_is_as_wide_as_its_strips(strips: int, fresh: tuple[int, ...], torn: tuple[int, ...]) -> None:
    layers = bs.Layers()
    bs.mat(layers, 100, 50, strips, 10, 6, height=30, fresh=fresh, torn=torn)
    x0, y0, x1, y1 = _bounds(_at(layers, 0))
    assert (x1 - x0, y1 - y0) == (10 * strips, 180)
    holes = _at(layers, 1.0)
    assert sorted(int((_bounds([q])[0] - 100) / 10 + 0.5) for q in holes) == sorted(torn)  # each is broken in one place only
    green = {bs.tone("fresh", k / 100) for k in range(-10, 110)}
    columns = {int((_bounds([q])[0] - 100) / 10) for (r, color), shapes in layers.found.items() if abs(r - 0.7) < 1e-9 and color in green for q in shapes}
    assert columns == set(fresh)


@pytest.mark.parametrize("rings", [1, 2, 4, 6])
def test_a_sieve_has_open_holes_to_count(rings: int) -> None:
    layers = bs.Layers()
    spots = bs.sieve(layers, 0, 0, rings, 70)
    assert len({(round(x), round(y)) for x, y in spots}) == len(spots) == bs.holes(rings)
    shapes = [q for (r, _), found in layers.found.items() for q in found]
    for x, y in spots:
        assert not any(_inside(x, y, q) for q in shapes)
    assert [bs.holes(k) for k in (1, 2, 3, 4)] == [7, 19, 37, 61]


@pytest.mark.parametrize("draw", [
    lambda s: bs.over(0, 0, "satin"), lambda s: bs.Basket(0, 0, 90, 110, 10, 5, 31), lambda s: bs.Basket(0, 0, 90, 110, 10, 0), lambda s: bs.Basket(0, 0, 90, 110, 10, 61), lambda s: bs.Basket(0, 0, 0, 110, 10, 5),
    lambda s: bs.tray(s, 0, 0, 7, 3), lambda s: bs.tray(s, 0, 0, 121, 3), lambda s: bs.tray(s, 0, 0, 20, 0.3), lambda s: bs.mat(s, 0, 0, 1, 10, 5), lambda s: bs.mat(s, 0, 0, 10, 10, 5, torn=(10,)), lambda s: bs.mat(s, 0, 0, 10, 10, 1),
    lambda s: bs.sieve(s, 0, 0, 0, 50), lambda s: bs.sieve(s, 0, 0, 7, 50), lambda s: bs.sieve(s, 0, 0, 2, 50, width=0.6), lambda s: bs.unfinished(Print(), 900, 590, people=6),
])
def test_what_cannot_be_woven_is_explained(draw) -> None:
    with pytest.raises(bs.BasketError, match=r"[\u4e00-\u9fff]"):
        draw(bs.Layers())


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}组", "value": v} for i, v in enumerate(values, 1)]


@pytest.mark.parametrize(("material", "values"), [("trays", (18, 33, 96)), ("baskets", (4, 14, 6)), ("mats", (9, 30, 21))])
def test_materials_name_each_thing_and_mark_one(material: str, values: tuple[int, ...]) -> None:
    root = ET.fromstring(_render(material=material, unit="人", focus=2, items=_items(*values)))
    words = list(root.iter("text"))
    assert [w.text for w in words] == [t for i, v in enumerate(values, 1) for t in (f"{v} 人", f"第{i}组")]
    assert [w.get("fill") for w in words[::2]] == [STYLE["palette"][c] for c in ("text", "accent", "text")]
    assert sum(1 for _ in root.iter()) <= 60


def test_materials_hand_on_their_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    seen, tray, mat, made = [], bs.tray, bs.mat, bs.Basket
    monkeypatch.setattr(bs, "tray", lambda s, x, y, count, *a, **k: seen.append(count) or tray(s, x, y, count, *a, **k))
    monkeypatch.setattr(bs, "mat", lambda s, x, y, strips, *a, **k: seen.append(strips) or mat(s, x, y, strips, *a, **k))
    monkeypatch.setattr(bs, "Basket", lambda x, y, foot, mouth, pitch, rounds, *a, **k: seen.append(rounds) or made(x, y, foot, mouth, pitch, rounds, *a, **k))
    _render(material="trays", items=_items(18, 51))
    _render(material="mats", items=_items(7, 40))
    _render(material="baskets", items=_items(3, 12))
    assert seen == [18, 51, 7, 40, 3, 12]


@pytest.mark.parametrize("raw", [
    {"material": "trays"}, {"material": "trays", "items": _items(30)}, {"material": "trays", "items": _items(30, 7)}, {"material": "trays", "items": _items(30, 121)}, {"material": "trays", "items": _items(30, 20.5)}, {"material": "trays", "items": _items(9, 9, 9, 9, 9, 9)}, {"material": "trays", "items": _items(30, 20), "focus": 3}, {"material": "trays", "items": _items(30, 20), "focus": True}, {"material": "trays", "items": _items(30, 20), "box": [0, 0, 400, 160]}, {"material": "trays", "items": [{"name": "很长很长很长很长很长的名字", "value": v} for v in (30, 50, 40)], "box": [0, 0, 700, 400]},
    {"material": "baskets"}, {"material": "baskets", "items": _items(3, 41)}, {"material": "baskets", "items": _items(3, 0)}, {"material": "baskets", "items": _items(1, 2, 3, 4, 5)}, {"material": "baskets", "items": _items(3, 40), "box": [0, 0, 500, 260]},
    {"material": "mats"}, {"material": "mats", "items": _items(3, 1)}, {"material": "mats", "items": _items(3, 81)}, {"material": "mats", "items": _items(70, 80), "box": [0, 0, 600, 400]}, {"material": "mats", "items": _items(7, 8), "box": [0, 0, 600, 180]},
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
def test_the_accent_is_kept_for_what_matters_most(page: Path) -> None:
    root = ET.parse(page).getroot()
    assert sum(t.get("fill") == STYLE["palette"]["accent"] for t in root.iter(f"{SVG}text")) <= 2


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
    board = {"deck": "bamboo", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一人一根篾", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Interoperability Responsibilities Characterization Standardization Telecommunications"])
def test_cover_titles_are_whole_and_clear_of_the_basket(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_bamboo_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 610 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_all_three_grounds() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors["bg"]) >= 4.5 for c in ("text", "muted", "accent"))
    assert contrast(bs.CREAM, bs.NIGHT) >= 7 and contrast(bs.SPROUT, bs.NIGHT) >= 7 and contrast(colors["text"], bs.MEADOW) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一家竹编合作社的第一年", "大家认领，一起凑成一座桥", "社区志愿队：搭把手的一年", "一门竹艺，三位篾匠"])
def test_recommended_when_many_hands_make_one_thing(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "bamboo"


def test_does_not_push_others_aside() -> None:
    assert "bamboo" in style_registry.flagships()
    for topic, first in (("一座园子改了参观路线", "garden"), ("一座标本馆的一年", "cyanotype"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("一窑青花瓷", "porcelain"), ("榫卯：一个组怎样分工", "tenon")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "bamboo" not in _rank(**facts)[:5]
