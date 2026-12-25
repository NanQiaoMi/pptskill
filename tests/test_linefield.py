"""M17: the line field: a hump is as high as its value, a swing as wide, and no line ever crosses words."""

from __future__ import annotations

import itertools
import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import field_shapes as fs
import page_visuals
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/linefield"
STYLE = style_registry.read_preset("linefield")
INK, PAPER, HOT = "#2A1A5E", "#E6E2F0", "#B82B00"
SVG = "{http://www.w3.org/2000/svg}"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
Points = list[tuple[float, float]]


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render(raw, STYLE))


def _page(name: str) -> ET.Element:
    return ET.parse(PAGES / f"{name}.svg").getroot()


def _lines(root: ET.Element, color: str | None = None) -> list[Points]:
    """Every ribbon as its closed outline."""
    return [
        [tuple(map(float, p.split())) for p in run.rstrip("Z").split("L")]
        for e in root.iter(f"{SVG}path") if e.get("d") and "a" not in e.get("d") and (color is None or e.get("fill") == color)
        for run in e.get("d").split("M")[1:]
    ] or [
        [tuple(map(float, p.split())) for p in run.rstrip("Z").split("L")]
        for e in root.iter("path") if color is None or e.get("fill") == color
        for run in e.get("d").split("M")[1:]
    ]


def _hits(shape: Points, box: tuple[float, float, float, float]) -> bool:
    """Does a ribbon touch the box? Every edge of its outline is clipped against it."""
    x, y, w, h = box
    for (ax, ay), (bx, by) in zip(shape, shape[1:] + shape[:1]):
        low, high = 0.0, 1.0
        for start, step, a, b in ((ax, bx - ax, x, x + w), (ay, by - ay, y, y + h)):
            if abs(step) < 1e-9:
                if not a < start < b:
                    low, high = 1.0, 0.0
                continue
            p, q = sorted(((a - start) / step, (b - start) / step))
            low, high = max(low, p), min(high, q)
        if low < high:
            return True
    return False


# ---------------------------------------------------------------- lines around words


@pytest.mark.parametrize("box", [(500, 300, 300, 120), (60, 60, 400, 100), (900, 560, 340, 120), (300, 200, 700, 300)])
@pytest.mark.parametrize("bend", [lambda x, y: 0.0, lambda x, y: 55 * fs.wave(x, y / 16), lambda x, y: -200 * fs.swell(x, 200, 60)])
def test_no_line_enters_the_words_and_none_is_lost(box, bend) -> None:
    field = fs.Field(fs.rows(44, -30, 750), bend, lambda x, y: 4.0, [fs.Gap(*box, pad=26)])
    field.check()
    shapes = [[(x, t) for x, t, _b in run] + [(x, b) for x, _t, b in reversed(run)] for runs in field.ribbons() for run in runs]
    assert shapes and not any(_hits(shape, box) for shape in shapes)
    # the lines part and close again: far from the words they are where they were
    for y in field.lines:
        for x in (0.0, 1280.0):
            if not box[0] - 400 < x < box[0] + box[2] + 400:
                assert field.height(x, y) == pytest.approx(y + bend(x, y))


def test_parting_lines_keep_their_order() -> None:
    field = fs.Field(fs.rows(50, -20, 740), gaps=[fs.Gap(400, 260, 460, 180)])
    for x in range(0, 1281, 20):
        heights = [field.height(x, y) for y in field.lines]
        assert all(b > a for a, b in zip(heights, heights[1:]))


def test_two_blocks_that_leave_no_room_are_reported() -> None:
    with pytest.raises(fs.FieldError, match="字"):
        fs.Field(fs.rows(40, 0, 720), gaps=[fs.Gap(300, 200, 400, 150, reach=(60, 60))]).ribbons()
    crossed = fs.Field(fs.rows(40, 0, 720), gaps=[fs.Gap(300, 200, 400, 120), fs.Gap(300, 330, 400, 120)])
    with pytest.raises(fs.FieldError, match="有线穿过"):
        crossed.check()


def test_a_cut_opens_a_line_for_a_small_label() -> None:
    box = (200, 340, 120, 40)
    field = fs.Field(fs.rows(37, 0, 720), cuts=[box])
    broken = [runs for runs in field.ribbons() if len(runs) == 2]
    assert len(broken) in (1, 2, 3)
    assert all(run[-1][0] <= 200 or run[0][0] >= 320 for runs in broken for run in runs)


def test_front_lines_hide_the_ones_behind() -> None:
    field = fs.Field([300, 400], lambda x, y: -200 * fs.swell(x, 640, 100) if y == 400 else 0.0, hide=True)
    behind, front = field.ribbons()
    assert len(front) == 1 and len(behind) == 2  # the middle of the back line is gone, both ends are left
    assert behind[0][-1][0] < 640 < behind[1][0][0]


def test_outlines_reach_their_height_and_run_left_to_right() -> None:
    assert len(fs.SKYLINES) >= 6
    for name, knots in fs.SKYLINES.items():
        assert all(b[0] > a[0] for a, b in zip(knots, knots[1:])), name
        shape = fs.skyline(name, 100, 1000, 300)
        heights = [shape(x) for x in range(100, 1101)]
        assert 270 < max(heights) <= 301 and min(heights) >= -1, name
    with pytest.raises(fs.FieldError, match="轮廓"):
        fs.skyline("sofa")


def test_standing_lines_swap_the_axes() -> None:
    flat = fs.Field([100, 200], span=(0, 720), limits=(0, 1280)).path()
    turned = fs.Field([100, 200], span=(0, 720), limits=(0, 1280), turn=True).path()
    pairs = lambda d: [tuple(p.split()) for p in re.findall(r"[-\d.]+ [-\d.]+", d)]  # noqa: E731
    assert pairs(flat) == [(b, a) for a, b in pairs(turned)]


# ---------------------------------------------------------------- materials


@pytest.mark.parametrize("values", [[48, 52, 45, 60, 55, 20, 50], [1, 10], [0, 3, 6], [1.2, 0.1]])
def test_a_hump_is_as_high_as_its_value(values: list[float]) -> None:
    root_items = [{"value": v, "at": 0.15 + 0.7 * i / (len(values) - 1)} for i, v in enumerate(values)]
    root = _render(material="ridges", box=[0, 0, 1280, 720], lines=4, wide=24, reach=150, items=root_items)
    runs = _lines(root)
    at_left = sorted((max(y for x, y in run if x == 0) + min(y for x, y in run if x == 0)) / 2 for run in runs if any(x == 0 for x, _y in run))
    assert len(at_left) == 4 * len(values)
    tall = []
    for i in range(len(values)):
        rest, at = at_left[4 * i], 1280 * (0.15 + 0.7 * i / (len(values) - 1))
        run = next(r for r in runs if r[0][0] == 0 and abs((max(y for x, y in r if x == 0) + min(y for x, y in r if x == 0)) / 2 - rest) < 0.06)
        middle = [y for x, y in run if abs(x - at) <= 4]
        tall.append(rest - min(middle, default=rest) if middle else 0.0)
    assert tall == pytest.approx([v / max(values) * 150 for v in values], abs=2.6)


def test_swings_are_in_proportion() -> None:
    """The largest move of any line in the middle of a stretch, measured on lines without words."""
    values = [52, 27, 8]
    root = _render(material="calm", box=[0, 100, 1280, 520], swing=52, pitch=20, items=[{"value": v, "label": ""} for v in values])
    runs = [r for r in _lines(root) if len(r) > 10]
    rest = fs.rows(len(runs), 100 + 55, 620 - 55)
    runs.sort(key=lambda r: r[-1][1] + r[0][1])
    size = []
    for a, b in ((0, 340), (512, 768), (940, 1280)):
        most = 0.0
        for run in runs:
            half = len(run) // 2
            middle = [(x, (y + z) / 2) for (x, y), (_x, z) in zip(run[:half], run[half:][::-1]) if a <= x <= b]
            if middle:
                spread = max(y for _x, y in middle) - min(y for _x, y in middle)
                most = max(most, spread / 2)
        size.append(most)
    assert len(rest) == len(runs)
    assert [v / size[0] for v in size] == pytest.approx([v / values[0] for v in values], rel=0.12)


def test_the_swing_of_each_stretch_is_exact() -> None:
    step = fs.plateaus([(0, 400, 52), (560, 860, 27), (1010, 1280, 8)])
    assert [step(200), step(700), step(1200)] == [52, 27, 8]
    assert all(8 <= step(x) <= 52 for x in range(1281))


@pytest.mark.parametrize("material", ["ridges", "calm"])
@pytest.mark.parametrize("night", [False, True])
def test_words_stay_on_clean_paper(material: str, night: bool) -> None:
    clear = [760, 300, 420, 180] if material == "ridges" else [700, 60, 300, 90]
    items = [{"name": "周一", "value": 30, "at": 0.3}, {"name": "周二", "value": 60, "at": 0.32}] if material == "ridges" else [{"name": "前", "value": 40}, {"name": "后", "value": 6}]
    root = _render(material=material, box=[0, 0, 1280, 720], clear=clear, night=night, focus=items[1]["name"], items=items)
    runs = [r for r in _lines(root) if len(r) > 4]
    assert len(runs) > 10 and not any(_hits(r, tuple(clear)) for r in runs)
    for text in root.iter("text"):
        size, x, y = float(text.get("font-size")), float(text.get("x")), float(text.get("y"))
        wide = sum(size if ord(c) > 0x2E80 else size * 0.5 for c in (text.text or ""))
        assert not any(_hits(r, (x + 1, y - size * 0.62, wide - 2, size * 0.6)) for r in runs), "".join(text.itertext())
    colors = {e.get("fill") for e in root.iter() if e.get("fill")}
    assert colors == ({INK, PAPER} if night else {INK, HOT})


@pytest.mark.parametrize("raw", [
    {"material": "ridges", "items": [{"value": 1}]}, {"material": "ridges", "items": [{"value": 1}] * 15}, {"material": "ridges", "items": [{"value": 0}, {"value": 0}]},
    {"material": "ridges", "items": [{"value": -1}, {"value": 1}]}, {"material": "ridges", "items": [{"value": True}, {"value": 1}]}, {"material": "ridges", "items": [{"value": 1, "at": 2}, {"value": 1}]},
    {"material": "ridges", "focus": "无", "items": [{"name": "有", "value": 1}] * 2}, {"material": "ridges", "lines": 12, "items": [{"value": 1}] * 12},
    {"material": "ridges", "items": [{"name": "压在拱上", "value": 5, "at": 0.08}, {"value": 1}]}, {"material": "ridges", "ticks": [3], "items": [{"value": 1}] * 2},
    {"material": "ridges", "clear": [1, 2], "items": [{"value": 1}] * 2}, {"material": "ridges", "clear": [900, 600, 600, 200], "items": [{"value": 1}] * 2},
    {"material": "calm", "items": [{"value": 1}]}, {"material": "calm", "items": [{"value": 1}] * 6}, {"material": "calm", "items": [{"name": "一个长得怎么也放不下的名字写在这里", "value": 1}] * 3},
    {"material": "calm", "items": [{"value": 1, "y": 3}, {"value": 1}]}, {"material": "calm", "box": [0, 300, 1280, 60], "items": [{"value": 1, "label": ""}] * 2}])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match="[一-鿿]"):
        _render(**{"box": [0, 0, 1280, 720], **raw})


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_and_flat() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = _page(name)
        assert len([e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle"}]) <= 60, name
        assert not any(e.get(k) for e in root.iter() for k in ("filter", "opacity", "stroke", "fill-opacity")), name
        assert not list(root.iter(f"{SVG}linearGradient")), name
        assert {e.get("fill") for e in root.iter()} - {None, "none"} <= {INK, PAPER, HOT}, name


def test_no_line_crosses_a_word_in_the_exemplars() -> None:
    for name in ORDER:
        root = _page(name)
        runs = _lines(root)
        assert len(runs) >= 5, name
        for text in root.iter(f"{SVG}text"):
            size, x, y = float(text.get("font-size")), float(text.get("x")), float(text.get("y"))
            wide = sum(size if ord(c) > 0x2E80 else size * 0.5 for c in (text.text or ""))
            left = x - wide if text.get("text-anchor") == "end" else x - wide / 2 if text.get("text-anchor") == "middle" else x
            assert not any(_hits(r, (left, y - size * 0.75, wide, size * 0.78)) for r in runs), (name, text.text)


def _depth(name: str, color: str) -> list[Points]:
    return _lines(next(g for g in _page(name).iter(f"{SVG}g") if (g.get("id") or "").startswith("back-")), color)


def test_exemplar_fields_match_their_numbers() -> None:
    floor, = _depth("big-kpi", HOT)
    rest = 706 - 3.5
    high = min(y for x, y in floor if abs(x - 850) < 8)
    low = min(y for x, y in floor if abs(x - 205) < 8)
    assert (rest - high) / (rest - low) == pytest.approx(60 / 8, rel=0.03)
    push, = _depth("two-column-compare", HOT)
    left = max(x for x, _y in push) - 4
    right = 1280 - min(max(x for x, y in run if abs(y - 424) < 14) for run in _depth("two-column-compare", INK)[-1:]) + 1
    assert left / right == pytest.approx(48 / 17, rel=0.03)


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        ids = [g.get("id") for g in _page(name).findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "linefield", "canvas": "ppt169", "language": "zh-CN", "motion_language": "apple", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


def test_no_two_exemplars_share_a_layout() -> None:
    config = deck_lint.DEFAULT_LINT_CONFIG
    signatures = {name: page_visuals.layout_signature(_page(name)) for name in ORDER}
    for a, b in itertools.combinations(ORDER, 2):
        assert page_visuals.layout_similarity(signatures[a], signatures[b]) < config["layout_repeat_similarity"], (a, b)


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["四十二个凌晨三点", "声屿 Aria", "一条河的二十年：水质监测站怎样从每月一次走到每分钟一次，又发现了什么", "Forty-Two Nights Awake at Three"])
def test_sample_titles_are_whole_and_clear_of_the_lines(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="一句副题，说明这份材料讲给谁听，为什么现在讲", kicker="", content_heading="三件事", points=("第一件要说的事", "第二件", "第三件"))
    root = ET.fromstring(style_samples._flagship_linefield_cover(STYLE, sample))
    head = next(g for g in root.iter(f"{SVG}g") if g.get("id") == "headline")
    assert "".join("".join(t.itertext()) for t in head.iter(f"{SVG}text")).replace(" ", "") == title.replace(" ", "")
    for page in (root, ET.fromstring(style_samples._flagship_linefield_data(STYLE, sample)), ET.fromstring(style_samples._flagship_linefield_media(STYLE, sample))):
        runs = [r for r in _lines(page) if len(r) > 4]
        for text in page.iter(f"{SVG}text"):
            size, x, y = float(text.get("font-size")), float(text.get("x")), float(text.get("y"))
            wide = sum(size if ord(c) > 0x2E80 else size * 0.5 for c in (text.text or ""))
            assert not any(_hits(r, (x, y - size * 0.75, wide, size * 0.7)) for r in runs), text.text


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "keynote", "topic": "失眠与睡眠改善"}, {"purpose": "case-study", "topic": "高血压病人的长期跟踪"},
    {"purpose": "tech-talk", "topic": "机房噪声监测"}, {"purpose": "product-launch", "topic": "a podcast about sleep"}])
def test_recommended_for_rhythm_and_long_change(facts: dict) -> None:
    assert "linefield" in _rank(**facts)[:2]


@pytest.mark.parametrize("facts", [
    {"purpose": "exec-report", "topic": "董事会季度复盘", "data_density": 80}, {"purpose": "exec-report", "topic": "能耗监测 财务审计", "data_density": 80}, {"purpose": "training", "topic": "合规培训"}])
def test_not_recommended_for_boards_finance_or_compliance(facts: dict) -> None:
    assert "linefield" not in _rank(**facts)[:5]


def test_the_ground_colour_is_its_own_and_words_are_readable() -> None:
    others = {style_registry.read_preset(p)["palette"]["bg"].upper() for p in style_registry.flagships() if p != "linefield"}
    assert PAPER not in others
    assert chart_kit.contrast(INK, PAPER) >= 7 and chart_kit.contrast(HOT, PAPER) >= 4.5
    assert math.isclose(fs.ease(0.5), 0.5)


@pytest.mark.parametrize("module", ["texture_kit", "style_samples", "field_shapes"])
def test_no_helper_replaces_another_of_the_same_name(module: str) -> None:
    """These files are long: a second `def` with the same name silently breaks an older material."""
    names = re.findall(r"^(?:def|class) (\w+)", (ROOT / f"skill/deck-designer/scripts/{module}.py").read_text("utf-8"), re.M)
    assert sorted(n for n in set(names) if names.count(n) > 1) == []
