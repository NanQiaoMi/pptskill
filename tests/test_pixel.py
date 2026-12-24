"""M15: the pixel style: a pit as many tiles wide as its number, and one brick for one."""

from __future__ import annotations

import json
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
PAGES = ROOT / "skill/deck-designer/references/exemplars/pixel"
STYLE = style_registry.read_preset("pixel")
NIGHT, CREAM, RED, GRASS, SOIL = "#191A3D", "#FFF4D6", "#FF4D5E", "#4FC36B", "#A8603A"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render(raw, STYLE))


def _page(name: str) -> ET.Element:
    return ET.parse(PAGES / f"{name}.svg").getroot()


def _group(name: str, group: str) -> ET.Element:
    return next(g for g in _page(name).iter(f"{SVG}g") if g.get("id") == group)


def _paths(root: ET.Element, color: str) -> list[str]:
    return [e.get("d") for e in root.iter() if e.tag.removeprefix(SVG) == "path" and e.get("fill") == color]


def _bricks(root: ET.Element, color: str) -> int:
    """Bricks are the squares written with relative steps; ground and figures use absolute ones."""
    return sum(len(re.findall(r"M[-\d.]+ [-\d.]+h([\d.]+)v\1h-\1Z", d)) for d in _paths(root, color))


def _land(root: ET.Element) -> list[tuple[float, float]]:
    return [(float(a), float(b)) for d in _paths(root, SOIL) for a, b in re.findall(r"M([-\d.]+) [-\d.]+H([-\d.]+)", d)]


def _pits(root: ET.Element) -> list[float]:
    land = _land(root)
    return [round(b[0] - a[1], 2) for a, b in zip(land, land[1:])]


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = _page(name)
        assert len([e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle"}]) <= 60, name
        assert not any(e.get("filter") or e.get("opacity") or e.get("stroke") or e.get("rx") for e in root.iter()), name
        assert not list(root.iter(f"{SVG}linearGradient")), name
        assert {t.get("fill") for t in root.iter(f"{SVG}text")} <= {CREAM, RED}, name


def test_exemplar_pits_and_bricks_match_their_numbers() -> None:
    assert _pits(_group("statement", "jump-diagram")) == [10 * 64]
    assert _bricks(_group("big-kpi", "pit-diagram"), RED) == 62
    data = _group("data-spotlight", "levels-diagram")
    assert (_bricks(data, RED), _bricks(data, GRASS)) == (29, 100 + 91 + 24)
    assert _pits(_group("two-column-compare", "before-diagram")) == [10 * 40]
    assert _pits(_group("two-column-compare", "after-diagram")) == [6 * 40]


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
    board = {"deck": "pixel", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- figures, bricks and levels


@pytest.mark.parametrize("name", sorted(texture_kit.SPRITES))
def test_a_figure_is_whole_and_drawn_once_per_colour(name: str) -> None:
    rows = texture_kit.SPRITES[name]
    assert len({len(r) for r in rows}) == 1
    from chart_kit import build_theme

    drawn = texture_kit.sprite(name, 80, 160, 8, build_theme(STYLE))
    assert len({color for _, color in drawn}) == len(drawn) <= 5
    area = 0.0
    for d, _ in drawn:
        for x1, y1, x2, y2 in re.findall(r"M([\d.]+) ([\d.]+)H([\d.]+)V([\d.]+)", d):
            x1, y1, x2, y2 = map(float, (x1, y1, x2, y2))
            assert x1 % 8 == y1 % 8 == x2 % 8 == y2 % 8 == 0
            area += (x2 - x1) * (y2 - y1)
    assert area == 64 * sum(cell != "." for row in rows for cell in row)


@pytest.mark.parametrize("values,lit", [([47], 21), ([29, 18], 21), ([100, 91, 29, 24], 0), ([1, 400], 1)])
def test_one_brick_is_one(values: list[int], lit: int) -> None:
    group = _render(material="bricks", box=[40, 100, 1200, 560], columns=20, items=[{"value": v, "lit": min(lit, v)} for v in values])
    red = sum(min(lit, v) for v in values)
    assert (_bricks(group, RED), _bricks(group, GRASS)) == (red, sum(values) - red)


def test_focus_colours_a_whole_stack_and_the_hero_stands_inside_the_box() -> None:
    items = [{"name": "旧", "value": 30, "label": "30"}, {"name": "新", "value": 12, "label": "12"}]
    group = _render(material="bricks", box=[40, 100, 900, 500], focus="新", hero="新", items=items)
    assert (_bricks(group, RED), _bricks(group, GRASS)) == (12, 30)
    assert [t.text for t in group.iter("text")] == ["30", "旧", "12", "新"]
    ys = [float(y) for d in _paths(group, texture_kit.HOOD) for y in re.findall(r"M[\d.]+ ([\d.]+)H", d)]
    assert ys and min(ys) >= 100


@pytest.mark.parametrize("pit", [1, 4, 6, 10, 17])
@pytest.mark.parametrize("tile", [24, 40])
def test_a_pit_is_as_wide_as_its_number(pit: int, tile: int) -> None:
    group = _render(material="level", box=[0, 200, 1280, 400], tile=tile, depth=4, items=[{"land": 5}, {"pit": pit}, {"land": 3}])
    assert _pits(group) == [pit * tile]
    assert _land(group)[-1][1] == 1280  # the last stretch of land reaches the edge


def test_the_jump_ends_exactly_as_far_as_it_says() -> None:
    group = _render(material="level", box=[0, 200, 1280, 460], tile=48, depth=4, items=[{"land": 5}, {"pit": 10, "jump": 8}, {"land": 5}])
    dots = [(float(x), float(y)) for d in _paths(group, CREAM) for x, y in re.findall(r"M([\d.]+) ([\d.]+)h8v8", d)]
    top = 660 - 4 * 48
    assert dots[-1] == (pytest.approx((5 + 8) * 48 - 4, abs=0.1), top - 8)
    assert max(y for _, y in dots) <= top


def test_bricks_and_stepping_stones_in_a_pit_are_counted() -> None:
    group = _render(material="level", box=[0, 200, 1280, 400], tile=40, depth=5, items=[{"land": 4}, {"pit": 10, "bricks": 23}, {"land": 4}, {"pit": 6, "pad": 2}, {"land": 4}])
    assert (_bricks(group, RED), _bricks(group, texture_kit.SUN)) == (23, 2)


@pytest.mark.parametrize("raw", [
    {"material": "bricks", "items": []}, {"material": "bricks", "items": [{"value": 1}] * 9}, {"material": "bricks", "items": [{"value": 0}]},
    {"material": "bricks", "items": [{"value": 2.5}]}, {"material": "bricks", "items": [{"value": True}]}, {"material": "bricks", "items": [{"value": 401}]},
    {"material": "bricks", "items": [{"value": 300}] * 3}, {"material": "bricks", "items": [{"value": 5, "lit": 6}]}, {"material": "bricks", "columns": 0, "items": [{"value": 5}]},
    {"material": "bricks", "focus": "无", "items": [{"name": "有", "value": 5}]}, {"material": "bricks", "columns": 1, "items": [{"value": 200}]},
    {"material": "level", "items": []}, {"material": "level", "items": [{"land": 3, "pit": 2}]}, {"material": "level", "items": [{"pit": 0}]}, {"material": "level", "items": [{"land": 2.5}]},
    {"material": "level", "items": [{"land": 60}]}, {"material": "level", "depth": 20, "items": [{"land": 4}]}, {"material": "level", "items": [{"land": 4, "hero": "fly"}]},
    {"material": "level", "items": [{"pit": 4, "bricks": 99}]}, {"material": "level", "items": [{"pit": 2, "pad": 1}]}])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match="[一-鿿]"):
        _render(**{"box": [40, 150, 1200, 450], **raw})


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["第三关，没人跳得过去", "声屿 Aria", "新用户为什么总在第三关放弃，以及我们打算怎么把他们留下来", "Why New Players Give Up on Level Three"])
def test_cover_titles_are_whole_and_stay_above_the_ground(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_pixel_cover(STYLE, sample))
    head = next(g for g in root.iter(f"{SVG}g") if g.get("id") == "headline")
    lines = list(head.iter(f"{SVG}text"))
    assert 1 <= len(lines) <= 3
    assert "".join("".join(t.itertext()) for t in lines).replace(" ", "") == title.replace(" ", "")
    assert max(float(t.get("y")) for t in lines) < 400


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "training", "topic": "新手引导设计"}, {"purpose": "case-study", "topic": "玩家流失复盘"},
    {"purpose": "keynote", "topic": "用户增长与留存"}, {"purpose": "product-launch", "topic": "一款独立游戏上线"}])
def test_recommended_for_games_and_growth(facts: dict) -> None:
    assert "pixel" in _rank(**facts)[:2]


@pytest.mark.parametrize("facts", [
    {"purpose": "exec-report", "topic": "董事会季度复盘", "data_density": 80}, {"purpose": "exec-report", "topic": "用户增长 董事会季度复盘", "data_density": 80},
    {"purpose": "training", "topic": "合规培训"}, {"purpose": "keynote", "topic": "非遗手艺文化", "tone_text": "安静 留白"}])
def test_not_recommended_for_boards_compliance_or_culture(facts: dict) -> None:
    assert "pixel" not in _rank(**facts)[:5]
