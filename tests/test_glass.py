"""M16: the glass style: the glass you can see is exactly the share, and one pane is one."""

from __future__ import annotations

import json
import re
import shutil
from collections import defaultdict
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
PAGES = ROOT / "skill/deck-designer/references/exemplars/glass"
STYLE = style_registry.read_preset("glass")
LEAD, OPAL, AMBER, TEAL, WINE, INDIGO = "#17161C", "#F1E9D2", "#FFAE1A", "#0E6E66", "#8A1F45", "#2B3A8C"
GREY = texture_kit.UNLIT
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


def _panes(root: ET.Element) -> dict[str, list[list[tuple[float, float]]]]:
    """Every closed outline as drawn, by colour. The band of light lies on top in its own, lighter colours."""
    out = defaultdict(list)
    for e in root.iter():
        if e.tag.removeprefix(SVG) == "path":
            for d in re.findall(r"M([^MZ]+)Z", e.get("d")):
                out[e.get("fill")].append([tuple(map(float, p)) for p in re.findall(r"(-?[\d.]+) (-?[\d.]+)", d)])
    return out


def _areas(root: ET.Element) -> dict[str, float]:
    return {color: sum(texture_kit.area(p) for p in panes) for color, panes in _panes(root).items()}


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = _page(name)
        assert len([e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle"}]) <= 60, name
        assert not any(e.get("filter") or e.get("opacity") or e.get("rx") for e in root.iter()), name
        assert not list(root.iter(f"{SVG}linearGradient")), name
        assert {t.get("fill") for t in root.iter(f"{SVG}text")} <= {LEAD, OPAL}, name


def test_exemplar_glass_matches_the_numbers() -> None:
    money = _areas(_group("data-spotlight", "money-diagram"))
    whole = sum(money[c] for c in (AMBER, TEAL, WINE, GREY))
    for color, share in ((AMBER, 46), (TEAL, 27), (WINE, 15), (GREY, 12)):
        assert money[color] / whole * 100 == pytest.approx(share, rel=0.005)
    old, new = _areas(_group("two-column-compare", "whole-diagram"))[WINE], _areas(_group("two-column-compare", "patch-diagram"))[AMBER]
    assert old / new == pytest.approx(9600 / 3200, rel=0.005)


def test_exemplar_panes_can_be_counted() -> None:
    window = _panes(_group("big-kpi", "window-diagram"))
    assert [len(window[c]) for c in (TEAL, AMBER, WINE, GREY)] == [7, 11, 3, 3]
    window = _panes(_group("process-flow", "window-diagram"))
    assert [len(window[c]) for c in (GREY, TEAL, WINE, AMBER)] == [6 + 3, 3 + 3, 2 + 2, 5]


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
    board = {"deck": "glass", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- shares


@pytest.mark.parametrize("values", [[58, 42], [46, 27, 15, 12], [5, 90, 5], [30, 25, 20, 13, 8, 4], [1, 1, 1], [0.65, 0.35]])
@pytest.mark.parametrize("box", [[64, 136, 1152, 512], [600, 150, 560, 500]])
@pytest.mark.parametrize("seed", [1, 5])
def test_the_glass_you_see_is_the_share(values: list[float], box: list[float], seed: int) -> None:
    items = [{"name": "", "label": "", "value": v, "pieces": 1 + i % 4} for i, v in enumerate(values)]
    items[0]["name"] = "甲" if values[0] / sum(values) > 0.2 else ""
    if len(values) > 2:
        items[-1]["todo"] = True
    if len(values) == 6:
        items[0]["color"] = 1
    group = _render(material="panes", box=box, seed=seed, items=items)
    ordinary = iter((TEAL, WINE, INDIGO, OPAL))
    colors = [GREY if i.get("todo") else AMBER if i.get("color") == 1 else next(ordinary) for i in items]
    areas = _areas(group)
    whole = sum(areas[c] for c in colors)
    for value, color in zip(values, colors):
        assert areas[color] / whole == pytest.approx(value / sum(values), rel=0.005)
    x, y, w, h = box
    assert all(x - 0.1 <= px <= x + w + 0.1 and y - 0.1 <= py <= y + h + 0.1 for c in colors for pane in _panes(group)[c] for px, py in pane)


def test_panes_do_not_overlap_and_words_stay_on_their_own_glass() -> None:
    group = _render(material="panes", box=[64, 136, 1152, 512], focus="住户", items=[
        {"name": "街道", "value": 27, "pieces": 3}, {"name": "工厂", "value": 15}, {"name": "没着落", "value": 12, "todo": True}, {"name": "住户", "value": 46, "pieces": 4}])
    drawn = _panes(group)
    glass = [(c, p) for c in (AMBER, TEAL, WINE, GREY) for p in drawn[c]]
    for i, (_, a) in enumerate(glass):
        assert all(texture_kit.area(texture_kit.overlap(a, b)) < 1 for _, b in glass[i + 1:])
    home = {"46%": AMBER, "住户": AMBER, "27%": TEAL, "街道": TEAL, "15%": WINE, "工厂": WINE, "12%": GREY, "没着落": GREY}
    texts = {t.text: t for t in group.iter("text")}
    assert set(texts) == set(home)
    for word, t in texts.items():
        x, y, size = float(t.get("x")), float(t.get("y")), float(t.get("font-size"))
        spot = [(x, y - 0.7 * size), (x + size, y - 0.7 * size), (x + size, y), (x, y)]
        on = sum(texture_kit.area(texture_kit.overlap(spot, p)) for p in drawn[home[word]])
        assert on == pytest.approx(texture_kit.area(spot), rel=0.01), word


# ---------------------------------------------------------------- one window in stages


@pytest.mark.parametrize("panes,lit", [(24, 21), (72, 72), (40, 11), (1, 0), (120, 60)])
def test_one_pane_is_one(panes: int, lit: int) -> None:
    drawn = _panes(_render(material="window", box=[40, 100, 1200, 560], items=[{"panes": panes, "lit": lit}]))
    assert (len(drawn[TEAL]), len(drawn[GREY])) == (lit, panes - lit)
    sizes = [texture_kit.area(p) for p in drawn[TEAL] + drawn[GREY]]
    assert max(sizes) / min(sizes) < 1.02


def test_stages_share_one_window_and_loose_pieces_stay_in_the_hole() -> None:
    group = _render(material="window", box=[0, 140, 1280, 350], seed=3, items=[
        {"panes": 6, "loose": True}, {"panes": 8, "lit": [{"color": 2, "count": 3}, {"color": 3, "count": 2}]}, {"panes": 10, "lit": [{"color": 1, "count": 10}]}])
    drawn = _panes(group)
    assert [len(drawn[c]) for c in (GREY, TEAL, WINE, AMBER)] == [6 + 3, 3, 2, 10]
    (hole,) = drawn[INDIGO]
    loose = [p for p in drawn[GREY] if texture_kit.area(texture_kit.overlap(p, hole)) > 1]
    assert len(loose) == 6
    assert all(texture_kit.area(texture_kit.overlap(p, hole)) == pytest.approx(texture_kit.area(p), rel=0.001) for p in loose)
    assert max(max(x for x, _ in p) for p in drawn[GREY] + drawn[TEAL]) < max(x for p in drawn[AMBER] for x, _ in p)


def test_filling_from_one_side_keeps_the_grey_at_the_other() -> None:
    def middle(panes):
        return [sum(x for x, _ in p) / len(p) for p in panes]

    drawn = _panes(_render(material="window", fill="left", box=[40, 100, 1200, 500], items=[{"panes": 20, "lit": 12}]))
    assert max(middle(drawn[TEAL])) < min(middle(drawn[GREY]))


@pytest.mark.parametrize("raw", [
    {"material": "panes", "items": []}, {"material": "panes", "items": [{"value": 1}]}, {"material": "panes", "items": [{"value": 1}] * 7},
    {"material": "panes", "items": [{"value": 0}, {"value": 2}]}, {"material": "panes", "items": [{"value": True}, {"value": 2}]}, {"material": "panes", "items": [{"value": "3"}, {"value": 2}]},
    {"material": "panes", "items": [{"value": 1}, {"value": 99}]}, {"material": "panes", "items": [{"value": 5, "pieces": 9}, {"value": 5}]},
    {"material": "panes", "focus": "无", "items": [{"name": "有", "value": 5}, {"value": 5}]}, {"material": "panes", "focus": "有", "items": [{"name": "有", "value": 5, "todo": True}, {"value": 5}]},
    {"material": "panes", "items": [{"value": 5, "color": 6}, {"value": 5}]}, {"material": "panes", "items": [{"value": 5}] * 5},
    {"material": "panes", "items": [{"name": "一个长得怎么也写不进这么小一块玻璃里的名字，再加上后面这半句也一样", "value": 4}, {"value": 96}]},
    {"material": "window", "items": []}, {"material": "window", "items": [{"panes": 4}] * 6}, {"material": "window", "items": [{"panes": 0}]}, {"material": "window", "items": [{"panes": 2.5}]},
    {"material": "window", "items": [{"panes": 121}]}, {"material": "window", "items": [{"panes": 5, "lit": 6}]}, {"material": "window", "items": [{"panes": 5, "lit": [{"color": 1, "count": 3}, {"color": 2, "count": 3}]}]},
    {"material": "window", "items": [{"panes": 5, "loose": True, "lit": 1}]}, {"material": "window", "items": [{"panes": 5, "lit": 1, "color": 9}]}, {"material": "window", "fill": "up", "items": [{"panes": 5}]},
    {"material": "window", "box": [0, 0, 200, 150], "items": [{"panes": 60}]}])
def test_impossible_windows_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match="[一-鿿]"):
        _render(**{"box": [40, 150, 1200, 450], **raw})


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["那扇窗，又亮了", "声屿 Aria", "老城小学的图书馆还差多少钱，大家一起把它补齐", "How the Neighbours Mended Every Window Together"])
def test_cover_titles_are_whole_and_stay_on_the_milk_glass(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_glass_cover(STYLE, sample))
    head = next(g for g in root.iter(f"{SVG}g") if g.get("id") == "headline")
    lines = list(head.iter(f"{SVG}text"))
    assert 1 <= len(lines) <= 4
    assert "".join("".join(t.itertext()) for t in lines).replace(" ", "") == title.replace(" ", "")
    assert max(float(t.get("y")) for t in lines) < 450


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "case-study", "topic": "社区花园的预算构成"}, {"purpose": "keynote", "topic": "乡村图书馆募资"}, {"purpose": "pitch", "topic": "邻里共建项目"},
    {"purpose": "case-study", "topic": "老楼修缮完成度"}, {"purpose": "keynote", "topic": "Library fundraising"}])
def test_recommended_for_shares_and_building_together(facts: dict) -> None:
    assert "glass" in _rank(**facts)[:2]


@pytest.mark.parametrize("facts", [
    {"purpose": "exec-report", "topic": "董事会季度复盘", "data_density": 80}, {"purpose": "exec-report", "topic": "年度预算 董事会", "data_density": 80},
    {"purpose": "training", "topic": "合规培训"}, {"purpose": "keynote", "topic": "非遗手艺文化", "tone_text": "安静 留白"}])
def test_not_recommended_for_boards_compliance_or_culture(facts: dict) -> None:
    assert "glass" not in _rank(**facts)[:5]
