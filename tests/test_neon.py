"""M25: the neon style: a tube is lit as far as its number goes; what is missing is grey glass."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import neon_shapes as ns
import numpy as np
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from page_visuals import text_width
from PIL import Image
from surge_shapes import mix

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/neon"
CASE = ROOT / "evals/m14/neon/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/neon.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
CORE = {color: mix(color, "#FFFFFF", 0.82) for color in ns.EDGES}  # the white middle of a lit tube


def _covered(shapes, scale: int = 8) -> float:
    """How much paper the shapes cover together; where two lie on each other it counts once."""
    points = np.array([p for q in shapes for p in q]) * scale
    low, high = np.floor(points.min(0)).astype(int) - 1, np.ceil(points.max(0)).astype(int) + 2
    x, y = np.arange(low[0], high[0]) + 0.5, np.arange(low[1], high[1]) + 0.5
    seen = np.zeros((len(y), len(x)), bool)
    for q in shapes:
        inside = np.zeros_like(seen)
        for (a, b), (c, d) in zip(np.array(q) * scale, np.array([*q[1:], q[0]]) * scale):
            if b != d:
                rows = (y >= min(b, d)) & (y < max(b, d))
                inside[rows] ^= x[None, :] < (a + (y[rows] - b) * (c - a) / (d - b))[:, None]
        seen |= inside
    return float(seen.sum()) / scale**2


def _shapes(page: Path, color: str) -> list[list[tuple[float, float]]]:
    out = []
    for e in ET.parse(page).getroot().iter(f"{SVG}path"):
        if e.get("fill") == color and e.get("fill-opacity") is None:
            out += [[tuple(map(float, p.split())) for p in q.rstrip("Z").split("L")] for q in e.get("d").split("M")[1:]]
    return out


def _glass(shapes, wide: float) -> float:
    """The length of a tube, measured back from what was painted."""
    return (_covered(shapes) - math.pi * wide**2 / 4) / wide


def _drawn(sign: ns.Sign) -> ns.Lit:
    paper = ns.Lit()
    sign.hang(paper)
    return paper


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("name", [*ns.SHAPES, "fish"])
def test_a_bent_tube_is_as_long_as_its_line(name: str) -> None:
    line = [(x * 200, y * 200) for x, y in ns.fish()] if name == "fish" else ns.shape(name)
    assert _glass(ns.strips(line, 4), 4) == pytest.approx(ns.length(line), rel=0.015)
    wide = ns.strips(line, 40)  # a glow turns the same way everywhere, so it never gets darker where it overlaps
    assert all(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]])) > 0 for q in wide)


def test_cutting_is_exact() -> None:
    line = ns.bend([(0, 0), (300, 0), (300, 200), (50, 200)], 60)
    whole = ns.length(line)
    assert ns.length(ns.cut(line, 0, whole * 0.3)) == pytest.approx(whole * 0.3)
    assert ns.length(ns.cut(line, whole * 0.3, whole)) == pytest.approx(whole * 0.7)
    assert ns.along([(0, 0), (100, 0)], 40)[0] == pytest.approx((40, 0))


@pytest.mark.parametrize("value", [0, 1, 180, 240, 340, 460, 500])
def test_the_light_goes_as_far_as_the_number(value: float) -> None:
    sign = ns.Sign()
    spot = ns.gauge(sign, (100, 560), (100, 60), value, 500, ns.MINT)
    assert spot == pytest.approx((100, 560 - value))
    assert sum(ns.length(q) for q, *_ in sign.tubes) == pytest.approx(value if value > 0.5 else 0)
    if value < 490:
        (grey, wide), = sign.grey
        assert grey[-1] == pytest.approx((100, 60)) and grey[0][1] == pytest.approx(560 - value - (wide / 2 if value else 0))


@pytest.mark.parametrize("hours", [(1, 1, 3, 2, 1), (2, 5), (4, 4, 4), (12, 30, 7)])
def test_equal_glass_is_equal_time(hours: tuple[float, ...]) -> None:
    sign, names = ns.Sign(), ["hill"] * 3 if max(hours) > 9 else list(ns.SHAPES)
    unit, starts = ns.nightline(sign, [(h, names[i], ns.RED) for i, h in enumerate(hours)], 60, 400, 1160, 300)
    assert [ns.length(q) + 2 * ns.SEAM for q, *_ in sign.tubes] == pytest.approx([h * unit for h in hours])
    assert starts == sorted(starts) and starts[0] >= 60 - 1e-6 and starts[-1] <= 1220 + 1e-6
    assert min(y for q, *_ in sign.tubes for _, y in q) >= 100 - 1e-6


@pytest.mark.parametrize(("count", "done", "columns"), [(48, 36, 8), (5, 0, 5), (12, 12, 4), (60, 1, 10)])
def test_one_sign_is_one(count: int, done: int, columns: int) -> None:
    sign = ns.Sign()
    spots = ns.signs(sign, count, done, (0, 0, 600, 600), columns)
    assert len({(round(a), round(b)) for a, b in spots}) == count
    assert (len(sign.tubes), len(sign.grey)) == (done, count - done)


@pytest.mark.parametrize("share", [0, 0.25, 0.5, 0.75, 1])
def test_the_frame_is_four_tubes_of_one_length(share: float) -> None:
    sign = ns.Sign()
    frame = ns.noodle_sign(sign, 700, 350, share=share)
    assert [ns.length(q) for q in frame] == pytest.approx([ns.length(frame[0])] * 4, rel=1e-6)
    assert sum(q in frame for q, *_ in sign.tubes) == share * 4


def test_bricks_near_a_tube_are_brighter_and_nothing_glows_by_day() -> None:
    def shade(paper: ns.Lit, x: float, y: float) -> int:
        for color, shapes in paper.layers:
            for q in shapes:
                if min(p[0] for p in q) <= x <= max(p[0] for p in q) and min(p[1] for p in q) <= y <= max(p[1] for p in q):
                    return int(color[1:3], 16)  # how red, under a red tube
        raise AssertionError((x, y))

    sign, paper = ns.Sign(), ns.Lit()
    sign.lit([(200, 100), (200, 600)], ns.RED)
    ns.wall(paper, sign)
    assert shade(paper, 235, 350) > shade(paper, 300, 350) > shade(paper, 1100, 350)
    for color, _ in paper.layers:  # a dim red brick stays red, it does not turn purple
        red, green, blue = (int(color[i:i + 2], 16) for i in (1, 3, 5))
        assert red <= green or blue <= green
    day = ns.Sign(day=True)
    day.lit([(200, 100), (200, 600)], ns.RED)
    assert not day.tubes and not _drawn(day).veils


def test_a_reflection_lies_below_its_tube() -> None:
    sign, paper = ns.Sign(), ns.Lit()
    sign.lit([(300, 400), (500, 400)], ns.RED)
    ns.street(paper, sign, 600)
    streaks = [q for color, shapes in paper.layers[1:] if int(color[1:3], 16) > 80 for q in shapes]
    middles = [sum(p[0] for p in q) / len(q) for q in streaks]
    assert streaks and 270 < min(middles) and max(middles) < 530


@pytest.mark.parametrize("draw", [
    lambda s: ns.gauge(s, (0, 0), (9, 0), 6, 5, ns.RED), lambda s: ns.gauge(s, (0, 0), (9, 0), -1, 5, ns.RED), lambda s: ns.gauge(s, (0, 0), (9, 0), 0, 0, ns.RED),
    lambda s: ns.nightline(s, [(1, "cat", None)], 0, 300, 900, 200), lambda s: ns.nightline(s, [(1, "cat", None), (0, "pot", None)], 0, 300, 900, 200), lambda s: ns.nightline(s, [(1, "cat", None), (90, "pot", None)], 0, 300, 900, 200),
    lambda s: ns.signs(s, 5, 6, (0, 0, 500, 500), 3), lambda s: ns.signs(s, 60, 5, (0, 0, 100, 100), 10),
    lambda s: ns.shape("dragon"), lambda s: s.lit([(0, 0), (9, 9)], "#FF00FF"), lambda s: ns.noodle_sign(s, 0, 0, share=0.6), lambda s: ns.wall(ns.Lit(), s, kind="glass"), lambda s: ns.strips([(1, 1)], 5),
])
def test_impossible_signs_are_explained(draw) -> None:
    with pytest.raises(ns.NeonError, match=r"[\u4e00-\u9fff]"):
        draw(ns.Sign())


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _items(*values: float, **more) -> list[dict]:
    return [{"name": f"第{i}段", "value": v, **more} for i, v in enumerate(values, 1)]


def test_materials_write_every_number_and_mark_one() -> None:
    words = list(ET.fromstring(_render(material="tubes", unit="人", focus=2, items=_items(180, 1200, goal=1500))).iter("text"))
    assert [w.text for w in words] == ["第1段", "180 人", "第2段", "1,200 人"]
    assert [w.get("fill") for w in words[1::2]] == [STYLE["palette"][c] for c in ("text", "accent")]
    words = list(ET.fromstring(_render(material="nightline", unit="小时", focus=1, items=_items(3, 2))).iter("text"))
    assert [w.text for w in words] == ["3 小时", "第1段", "2 小时", "第2段"]


def test_materials_hand_on_their_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    seen, gauge, nightline = [], ns.gauge, ns.nightline
    monkeypatch.setattr(ns, "signs", lambda s, count, done, *a: seen.append((count, done)))
    monkeypatch.setattr(ns, "gauge", lambda s, a, b, value, cap, *r: seen.append((round(b[0] - a[0]), value, cap)) or gauge(s, a, b, value, cap, *r))
    monkeypatch.setattr(ns, "nightline", lambda s, spells, *a: seen.append(tuple(q[0] for q in spells)) or nightline(s, spells, *a))
    _render(material="signs", count=30, done=12)
    _render(material="signs", count=7)
    _render(material="nightline", items=_items(1, 3))
    _render(material="tubes", items=[{"name": "一", "value": 50, "goal": 200}, {"name": "二", "value": 120, "goal": 100}])
    assert seen[:3] == [(30, 12), (7, 7), (1, 3)]
    (long, *first), (short, *second) = seen[3:]
    assert first == [50, 200] and second == [120, 120]  # more than the goal: the whole tube is lit, and it is longer
    assert short / long == pytest.approx(120 / 200, abs=0.002)


@pytest.mark.parametrize("raw", [
    {"material": "tubes"}, {"material": "tubes", "items": _items(3)}, {"material": "tubes", "items": _items(3, -1)}, {"material": "tubes", "items": _items(3, 5, goal=0)}, {"material": "tubes", "items": _items(1, 900)}, {"material": "tubes", "items": _items(1, 2, 3, 4, 5, 6, 7)}, {"material": "tubes", "items": _items(3, 5), "focus": 3}, {"material": "tubes", "items": _items(3, 5), "focus": True}, {"material": "tubes", "items": _items(3, 5, 6), "box": [0, 0, 900, 120]}, {"material": "tubes", "items": [{"name": "很长很长很长很长很长的名字", "value": 5}] * 2, "box": [0, 0, 500, 400]},
    {"material": "nightline"}, {"material": "nightline", "items": _items(3)}, {"material": "nightline", "items": _items(3, 0)}, {"material": "nightline", "items": _items(1, 80)}, {"material": "nightline", "items": _items(3, 5, shape="dragon")}, {"material": "nightline", "items": _items(3, 5), "focus": 3}, {"material": "nightline", "items": _items(3, 5), "box": [0, 0, 900, 160]}, {"material": "nightline", "items": [{"name": "很长很长很长很长很长很长的名字", "value": 1}] * 5},
    {"material": "signs"}, {"material": "signs", "count": 0}, {"material": "signs", "count": 61}, {"material": "signs", "count": True}, {"material": "signs", "count": 5, "done": 6}, {"material": "signs", "count": 60, "box": [0, 0, 200, 200]},
])
def test_impossible_materials_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


@pytest.mark.parametrize("name", ["tubes", "nightline", "signs"])
def test_materials_stay_light(name: str) -> None:
    drawing = _render(material=name, **texture_kit.SPECIMENS[name][1])
    assert len(re.findall("<(?:path|text)", drawing)) <= 60 and len(drawing) <= 460_000


# ---------------------------------------------------------------- numbers on the finished pages


def test_exemplar_pages_show_the_numbers_they_name() -> None:
    data = PAGES / "data-spotlight.svg"
    lit = []
    for color in (ns.MINT, ns.YELLOW):  # the counting tubes are the only upright strips of this width
        for q in _shapes(data, CORE[color]):
            x, y = [p[0] for p in q], [p[1] for p in q]
            if abs(max(x) - min(x) - 14 * 0.36) < 0.3 and max(y) - min(y) > 60:
                lit.append((min(x), (max(y) - min(y)) / 362 * 500))
    assert [v for _, v in sorted(lit)] == pytest.approx([240, 460, 340, 180], abs=0.6)
    fish = _shapes(PAGES / "two-column-compare.svg", CORE[ns.RED])
    left, right = ([q for q in fish if (q[0][0] < 640) == side] for side in (True, False))
    last, this = _glass(left, 12 * 0.36) + 8, _glass(right, 12 * 0.36) + 16  # what the joints hide
    assert last / this == pytest.approx(3 / 7, abs=0.004)
    assert min(p[0] for q in right for p in q) - min(p[0] for q in left for p in q) == pytest.approx(640, abs=0.3)
    grey = _shapes(PAGES / "two-column-compare.svg", ns.GLASS_IN)
    assert _glass(grey, 12 - 2.6) + 8 == pytest.approx(this * 4 / 7, rel=0.01)


def test_case_pages_show_the_numbers_they_name() -> None:
    drop = CASE / "02_drop.svg"
    lit, grey = _glass(_shapes(drop, CORE[ns.RED]), 16 * 0.36), _glass(_shapes(drop, ns.CLEAR_IN), 16 - 2.6) + 8
    assert grey / (lit + grey) == pytest.approx(0.09, abs=0.001)
    cause = CASE / "03_cause.svg"
    long, short = (_glass(_shapes(cause, CORE[c]), 16 * 0.36) for c in (ns.RED, ns.YELLOW))
    assert short / long == pytest.approx(5400 / 11000, abs=0.006)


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
    assert not any(e.tag.removeprefix(SVG) in {"filter", "image", "clipPath", "mask", "radialGradient", "linearGradient"} for e in root.iter())
    assert all(float(t.get("font-size")) >= 22 for t in root.iter(f"{SVG}text"))


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_glow_has_four_colours_and_yellow_words_are_few(page: Path) -> None:
    root = ET.parse(page).getroot()
    assert {e.get("fill") for e in root.iter(f"{SVG}path") if e.get("fill-opacity")} <= set(ns.EDGES)
    assert sum(t.get("fill") == STYLE["palette"]["accent"] for t in root.iter(f"{SVG}text")) <= 2


def test_most_pages_have_no_wall() -> None:
    walls = [name for name in ORDER if (PAGES / f"{name}.svg").read_text("utf-8").count("#141E20") or name == "closing-cta"]
    assert len(walls) <= 5
    statement = ET.parse(PAGES / "statement.svg").getroot()
    assert sum(e.tag == f"{SVG}path" for e in statement.iter()) <= 20  # one tube and its cable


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
    board = {"deck": "neon", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["灯还亮着", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Notwithstanding Telecommunications Infrastructure Misunderstandings"])
def test_cover_titles_are_whole_and_clear_of_the_sign(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_neon_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 600 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_at_night_and_by_day() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], ground) >= 4.5 for c in ("text", "muted", "accent") for ground in (colors["bg"], colors["surface"]))
    assert all(contrast(ns.DAY_INK, brick) >= 7 for brick in (ns.DAWN, "#CDD5D1", "#C3CCC8", "#BAC4C0"))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一条夜宵街的第二年", "夜间经济示范街区", "新店开店三个月", "一家小酒馆的驻唱日历", "老街的招牌设计与店招更新"])
def test_recommended_for_the_street_at_night(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "neon"


def test_does_not_push_others_aside() -> None:
    assert "neon" in style_registry.flagships()
    for topic, first in (("一碗面，一家餐饮品牌", "colossus"), ("给深夜读书的人留一盏灯", "paperlight"), ("年会颁奖晚宴", "art-deco"), ("一座园子改了参观路线", "garden"), ("森林与湿地的一年", "qinglv"), ("募资与预算构成", "glass")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "neon" not in _rank(**facts)[:5]
