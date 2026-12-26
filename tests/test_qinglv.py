"""M15: the qinglv style: mountains as high as their value, and a river as wide as its value."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/qinglv"
STYLE = style_registry.read_preset("qinglv")
SILK, DEEP, AZURITE, OCHRE, MUD = "#E9D8B0", "#12333F", "#1E5C8C", "#C9A565", "#8A6B3C"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _points(d: str) -> list[tuple[float, float]]:
    return [(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", d)]


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render(raw, STYLE))


def _page(name: str) -> ET.Element:
    return ET.parse(PAGES / f"{name}.svg").getroot()


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = _page(name)
        assert len([e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle"}]) <= 60, name
        assert not any(e.get("filter") or e.get("opacity") for e in root.iter()), name
        assert not list(root.iter(f"{SVG}linearGradient")), name
        assert {t.get("fill") for t in root.iter(f"{SVG}text")} <= {DEEP, "#F5ECD3"}, name


def test_only_one_mountain_a_page_has_the_gold_ridge() -> None:
    for name in ORDER:
        gold = [e for e in _page(name).iter(f"{SVG}path") if e.get("fill") in {"#AF831F", "#B0843D"}]
        assert len(gold) <= 1, name


def test_the_gap_to_the_target_line_is_drawn_to_scale() -> None:
    group = next(g for g in _page("big-kpi").iter(f"{SVG}g") if g.get("id") == "year-diagram")
    line = float(next(group.iter(f"{SVG}rect")).get("y"))
    foot = _points(next(e for e in group.iter(f"{SVG}path") if e.get("fill") == OCHRE).get("d"))
    base, top = max(y for _, y in foot), min(y for _, y in foot)
    assert (base - top) / (base - line) == pytest.approx(286 / 365, abs=0.003)


def test_both_sides_of_the_comparison_count_the_same_birds() -> None:
    counts, widths = [], []
    for side in ("before-diagram", "after-diagram"):
        group = next(g for g in _page("two-column-compare").iter(f"{SVG}g") if g.get("id") == side)
        birds = [_points(run) for run in next(group.iter(f"{SVG}path")).get("d").split("M")[1:]]
        counts.append(len(birds))
        widths += [math.dist(min(b), max(b)) for b in birds]
    assert counts == [9, 54]
    assert max(widths) < 1.35 * min(widths)  # one bird is one kind, so no bird may weigh more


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
    board = {"deck": "qinglv", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- peaks and river


@pytest.mark.parametrize("values", [[41, 58, 286], [5, 4, 3, 2, 1], [8120, 6350, 3410, 720], [7]])
@pytest.mark.parametrize("seed", [1, 2, 9])
def test_a_mountain_is_as_high_as_its_value(values: list[int], seed: int) -> None:
    group = _render(material="peaks", box=[40, 150, 1200, 506], seed=seed, items=[{"value": v} for v in values])
    feet = [_points(e.get("d")) for e in group.iter("path") if e.get("fill") == OCHRE]
    heights = [656 - min(y for _, y in ring) for ring in feet]
    assert len(heights) == len(values)
    for height, value in zip(heights, values):
        assert height == pytest.approx(506 * value / max(values), abs=0.3)
    assert all(39 <= x <= 1241 and 149 <= y <= 657 for ring in feet for x, y in ring)


def test_focus_is_azurite_with_gold_and_bare_stays_ochre() -> None:
    items = [{"name": "旧", "value": 3, "bare": True}, {"name": "中", "value": 5}, {"name": "新", "value": 9, "label": "9"}]
    group = _render(material="peaks", box=[40, 150, 1200, 450], focus="新", items=items)
    fills = [e.get("fill") for e in group.iter("path")]
    assert fills.count(AZURITE) == 1
    assert [t.text for t in group.iter("text")] == ["旧", "中", "9", "新"]
    assert all(t.get("fill") == DEEP for t in group.iter("text"))


@pytest.mark.parametrize("values", [[20, 45, 90], [100, 34], [6, 1, 3, 2, 5, 4], [3]])
def test_the_river_is_as_wide_as_its_value(values: list[int]) -> None:
    sway = 14
    group = _render(material="river", box=[0, 250, 1280, 228], items=[{"value": v} for v in values], sway=sway)
    rings = [_points(e.get("d")) for e in group.iter("path")]
    for ring, value in zip(rings, values):
        half = len(ring) // 2
        top, bottom = ring[:half], ring[half:][::-1]
        middle = half // 2
        assert top[middle][0] == bottom[middle][0]
        assert bottom[middle][1] - top[middle][1] == pytest.approx(200 * value / max(values), abs=0.3)
        assert all(249.9 <= y <= 478.1 for _, y in ring)
    for a, b in zip(rings, rings[1:]):  # the banks meet where two stretches join
        assert a[len(a) // 2 - 1] == pytest.approx(b[0], abs=0.2)


def test_muddy_water_is_not_the_accent() -> None:
    group = _render(material="river", box=[0, 250, 1280, 100], items=[{"value": 1, "color": "mud"}, {"value": 2}])
    assert [e.get("fill") for e in group.iter("path")] == [MUD, AZURITE]


@pytest.mark.parametrize("raw", [
    {"material": "peaks", "items": []}, {"material": "peaks", "items": [{"value": 1}] * 11}, {"material": "peaks", "items": [{"value": 0}]},
    {"material": "peaks", "items": [{"value": -3}]}, {"material": "peaks", "items": [{"value": True}]}, {"material": "peaks", "focus": "无", "items": [{"name": "有", "value": 1}]},
    {"material": "river", "items": []}, {"material": "river", "items": [{"value": 1}] * 7}, {"material": "river", "items": [{"value": 0}]},
    {"material": "river", "items": [{"value": 1, "color": "pink"}]}, {"material": "river", "box": [0, 0, 400, 40], "sway": 20, "items": [{"value": 1}]}])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError):
        _render(**{"box": [40, 150, 1200, 450], **raw})


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一条河的十年", "声屿 Aria", "这座老工业城市怎样用十年时间把一条发臭的河变清", "How One City Brought Its River Back to Life"])
def test_cover_titles_stay_above_the_hills(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_qinglv_cover(STYLE, sample))
    head = next(g for g in root.iter(f"{SVG}g") if g.get("id") == "headline")
    lines = list(head.iter(f"{SVG}text"))
    assert 1 <= len(lines) <= 3
    assert "".join("".join(t.itertext()) for t in lines).replace(" ", "") == title.replace(" ", "")  # nothing cut off
    assert max(float(t.get("y")) for t in lines) < 270


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


def test_recommended_for_places_and_rivers() -> None:
    assert _rank(purpose="keynote", topic="古镇文旅规划", tone_text="温暖")[0] == "qinglv"
    assert "qinglv" in _rank(purpose="case-study", topic="河道环境治理十年", tone_text="克制")[:2]


def test_not_recommended_for_boards_or_manuals() -> None:
    assert "qinglv" not in _rank(purpose="exec-report", topic="董事会季度复盘", data_density=80)[:5]
    assert "qinglv" not in _rank(purpose="training", topic="设备安装操作指南", tone_text="步骤清楚")[:5]
