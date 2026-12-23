"""M14 PR N3: the riso-duotone style: two inks, and the colour they make where they overlap."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import pytest
import style_recommend
import style_registry
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/riso-duotone"
STYLE = style_registry.read_preset("riso-duotone")
PAPER, BLUE, CORAL = (STYLE["palette"][k] for k in ("bg", "text", "accent"))
DARK = chart_kit.overprint(BLUE, CORAL, PAPER)
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = ET.parse(PAGES / f"{name}.svg").getroot()
        shapes = [e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle", "line", "polygon"}]
        assert len(shapes) <= 60, name


def test_two_inks_and_coral_is_never_text() -> None:
    allowed = {PAPER, BLUE, CORAL, DARK, STYLE["palette"]["surface"]}
    for page in PAGES.glob("*.svg"):
        root = ET.parse(page).getroot()
        colors = {e.get(k).upper() for e in root.iter() for k in ("fill", "stroke") if e.get(k, "none") != "none"}
        assert colors <= allowed, page.stem
        assert CORAL not in {e.get("fill") for tag in ("text", "tspan") for e in root.iter(SVG + tag)}, page.stem


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        root = ET.parse(PAGES / f"{name}.svg").getroot()
        ids = [g.get("id") for g in root.findall(f"{SVG}g") if g.get("data-pptx-role") != "footer"]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "riso", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- overprint


def _area(points: list[tuple[float, float]]) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))) / 2


def test_overprint_colour_darkens_on_paper_and_lightens_on_a_stage() -> None:
    assert DARK == "#2A193F"
    assert chart_kit.contrast(DARK, PAPER) > chart_kit.contrast(BLUE, PAPER) > 4.5
    assert chart_kit.overprint("#2A3FC4", "#FF6452", "#000000") == "#FF8AD7"


def test_overlap_is_exact_whatever_the_drawing_direction() -> None:
    square, shifted = [(0, 0), (10, 0), (10, 10), (0, 10)], [(4, 6), (20, 6), (20, 30), (4, 30)]
    for window in (shifted, shifted[::-1]):
        assert _area(texture_kit.overlap(square, window)) == pytest.approx(24)
    assert texture_kit.overlap(square, [(20, 0), (30, 0), (30, 9)]) == []


@pytest.mark.parametrize("share", [0.05, 0.34, 0.82, 0.95])
def test_overlap_of_two_circles_stands_for_the_share(share: float) -> None:
    apart = texture_kit.lens_distance(share)
    lens = texture_kit.overlap(texture_kit.circle(0, 0, 100, 720), texture_kit.circle(100 * apart, 0, 100, 720))
    assert _area(lens) / (math.pi * 100**2) == pytest.approx(share, abs=0.002)


def test_bars_overlap_by_the_smaller_value() -> None:
    items = [{"name": "小说", "a": 180, "b": 170}, {"name": "漫画", "a": 90, "b": 150}, {"name": "诗集", "a": 60, "b": 60}, {"name": "地图", "a": 0, "b": 30}]
    group = ET.fromstring(texture_kit.render({"material": "overprint", "box": [84, 200, 800, 380], "items": items, "left": "剩", "right": "缺"}, STYLE))
    bars = [(float(r.get("width")), r.get("fill")) for r in group.iter("rect")]
    assert [c for _, c in bars] == [DARK, BLUE, DARK, CORAL, DARK, CORAL]
    unit = bars[0][0] / 170
    assert [w / unit for w, _ in bars] == pytest.approx([170, 10, 90, 60, 60, 30], abs=0.1)
    assert [t.text for t in group.iter("text")] == ["小说", "170", "剩 10", "漫画", "90", "缺 60", "诗集", "60", "地图", "缺 30"]
    right = max(float(r.get("x")) + float(r.get("width")) for r in group.iter("rect"))
    assert right <= 884


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"share": 1.2}, "0.05–0.95"),
        ({"items": [{"name": "一", "a": 1, "b": 2}]}, "2–6 个"),
        ({"items": [{"name": "一", "a": 1, "b": 2}, {"name": "二", "a": 0, "b": 0}]}, "都是 0"),
        ({"items": [{"name": "一", "a": -1, "b": 2}, {"name": "二", "a": 1, "b": 2}]}, "不小于 0"),
        ({"items": [{"name": "名字太长放不下的一项" * 4, "a": 1, "b": 2}, {"name": "二", "a": 1, "b": 2}]}, "放不下"),
    ],
)
def test_impossible_overprints_are_explained(raw: dict, message: str) -> None:
    with pytest.raises(texture_kit.TextureError, match=message):
        texture_kit.render({"material": "overprint", "box": [84, 200, 700, 380], **raw}, STYLE)


@pytest.mark.parametrize("preset", style_registry.flagships())
def test_the_overlap_can_be_told_apart_in_every_style(preset: str) -> None:
    style = style_registry.read_preset(preset)
    group = ET.fromstring(texture_kit.render({"material": "overprint", "box": [200, 190, 880, 400]}, style))
    first, second, both = (p.get("fill") for p in group.iter("path"))
    assert min(chart_kit.contrast(first, both), chart_kit.contrast(second, both)) >= 1.35


def test_charts_print_the_focus_in_both_inks() -> None:
    theme = chart_kit.build_theme(STYLE)
    assert (theme.accent, theme.context, theme.texture) == (DARK, CORAL, "halftone")
    svg = chart_kit.render(chart_kit.specimen_data("column", STYLE), STYLE).svg
    assert not re.search(rf'<text[^>]*fill="{CORAL}"', svg)


# ---------------------------------------------------------------- recommendation


def test_recommended_for_communities_but_never_for_the_board() -> None:
    def rank(**facts) -> list[str]:
        return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]

    assert rank(purpose="keynote", topic="青禾里社区换书节志愿者招募", tone_text="温暖")[0] == "riso-duotone"
    assert "riso-duotone" not in rank(purpose="exec-report", topic="董事会：社区业务财务复盘", tone_text="克制", data_density=70)[:3]
