"""M14 PR N8: the bauhaus style: circles, squares and triangles that each mean one thing."""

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
PAGES = ROOT / "skill/deck-designer/references/exemplars/bauhaus"
STYLE = style_registry.read_preset("bauhaus")
RED, BLUE, YELLOW, INK, PAPER = "#D8321F", "#1F4E9E", "#F2B81B", "#16161A", "#F0ECE2"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _rings(d: str) -> list[list[tuple[float, float]]]:
    return [[(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", part)] for part in d.split("M")[1:]]


def _area(ring: list[tuple[float, float]]) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))) / 2


def _paths(**raw) -> dict[str, list[list[tuple[float, float]]]]:
    group = ET.fromstring(texture_kit.render(raw, STYLE))
    cells: dict[str, list[list[tuple[float, float]]]] = {}
    for path in group.iter("path"):
        cells.setdefault(path.get("fill"), []).extend(_rings(path.get("d")))
    return cells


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
        assert len([e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle"}]) <= 20, name
        assert {e.get("fill") for e in root.iter() if e.get("fill")} <= {RED, BLUE, YELLOW, INK, PAPER}, name
        assert not any(e.get("stroke") or e.get("filter") or e.get("opacity") or e.get("rx") for e in root.iter()), name
        assert not {t.get("fill") for t in root.iter(f"{SVG}text")} & {RED, BLUE}, name


def test_each_shape_keeps_its_one_meaning() -> None:
    for name in ORDER:
        for e in _page(name).iter(f"{SVG}circle"):
            assert e.get("fill") == RED, name
        for e in _page(name).iter(f"{SVG}rect"):
            assert e.get("fill") in {BLUE, INK, PAPER}, name


def test_the_ball_really_touches_slope_and_block() -> None:
    root = _page("cover-hero")
    ball, block = next(root.iter(f"{SVG}circle")), next(e for e in root.iter(f"{SVG}rect") if e.get("fill") == BLUE)
    x, y, r = (float(ball.get(k)) for k in ("cx", "cy", "r"))
    assert x + r == pytest.approx(float(block.get("x")), abs=0.2)
    slope = 380 / 960
    assert (120 + slope * x - y) / math.hypot(1, slope) == pytest.approx(r, abs=0.2)


def test_the_two_ramps_are_the_block_cut_in_half() -> None:
    root = _page("process-flow")
    block = next(e for e in root.iter(f"{SVG}rect") if e.get("fill") == BLUE)
    whole = float(block.get("width")) * float(block.get("height"))
    for step in ("step2-diagram", "step3-diagram"):
        group = next(g for g in root.iter(f"{SVG}g") if g.get("id") == step)
        assert sum(_area(r) for p in group.iter(f"{SVG}path") for r in _rings(p.get("d"))) == pytest.approx(whole, rel=0.001)


def test_blocks_are_compared_by_area() -> None:
    blocks = [float(e.get("width")) * float(e.get("height")) for e in _page("two-column-compare").iter(f"{SVG}rect") if e.get("fill") == BLUE]
    assert max(blocks) / min(blocks) == pytest.approx(36 / 9)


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
    board = {"deck": "bauhaus", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- heap and gauge


@pytest.mark.parametrize("count", [3, 4, 50, 90, 91, 92, 300])
def test_columns_climb_to_the_wall_and_add_up(count: int) -> None:
    columns = texture_kit.heap_columns(count)
    assert sum(columns) == count
    assert columns == sorted(columns) and columns[-1] == max(columns)


@pytest.mark.parametrize(("count", "passed"), [(91, 9), (100, 0), (9, 100), (57, 13)])
def test_one_ball_for_one(count: int, passed: int) -> None:
    cells = _paths(material="heap", box=[64, 148, 724, 492], count=count, passed=passed, wall="border")
    assert len(cells[RED]) == count + passed and len(cells[BLUE]) == 1
    wall = [p[0] for p in cells[BLUE][0]]
    centres = [sum(p[0] for p in ring) / len(ring) for ring in cells[RED]]
    assert sum(c < min(wall) for c in centres) == count and sum(c > max(wall) for c in centres) == passed
    assert all(63 <= x <= 789 and 147 <= y <= 641 for rings in cells.values() for ring in rings for x, y in ring)


@pytest.mark.parametrize("share", [0.03, 0.5, 11 / 14, 0.97])
def test_gauge_is_cut_at_the_share(share: float) -> None:
    cells = _paths(material="gauge", box=[64, 196, 848, 424], share=share, color="border", rest="surface")
    part, rest = _area(cells[BLUE][0]), _area(cells[YELLOW][0])
    assert part / (part + rest) == pytest.approx(share, abs=0.002)


@pytest.mark.parametrize("raw", [
    {"material": "heap", "count": 2}, {"material": "heap", "count": 301}, {"material": "heap", "count": True},
    {"material": "heap", "count": 300, "box": [10, 10, 120, 60]}, {"material": "heap", "count": 9, "passed": 101},
    {"material": "gauge", "share": 0}, {"material": "gauge", "share": 1.2}, {"material": "heap", "count": 9, "wall": "pink"}])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError):
        _paths(**{"box": [64, 148, 724, 492], **raw})


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize(("title", "tilted"), [("挪开那块木头", True), ("声屿 Aria", True), ("设计团队怎样把一百个想法变成九件做出来的东西", False), ("How a Design Team Gets Ideas Past the Review", False)])
def test_only_short_titles_roll_down_the_slope(title: str, tilted: bool) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    svg = style_samples._flagship_bauhaus_cover(STYLE, sample)
    assert ("rotate(" in svg) is tilted
    head = next(g for g in ET.fromstring(svg).iter(f"{SVG}g") if g.get("id") == "headline")
    assert 1 <= len(list(head.iter(f"{SVG}text"))) <= 2


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


def test_recommended_for_design_and_method() -> None:
    assert _rank(purpose="training", topic="设计思维工作坊", tone_text="有张力")[0] == "bauhaus"
    assert "bauhaus" in _rank(purpose="keynote", topic="建筑事务所的方法论", tone_text="有张力")[:2]


def test_not_recommended_for_boards_or_memoirs() -> None:
    assert "bauhaus" not in _rank(purpose="exec-report", topic="董事会季度复盘", data_density=80)[:5]
    assert "bauhaus" not in _rank(purpose="keynote", topic="老渔民口述历史", tone_text="安静")[:5]
