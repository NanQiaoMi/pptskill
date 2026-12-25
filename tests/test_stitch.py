"""M16: the cross-stitch style: one cross is one, and a hole is mended by exactly its share."""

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
PAGES = ROOT / "skill/deck-designer/references/exemplars/stitch"
NOTES = ROOT / "evals/m14/stitch/meeting-notes/svg_output"
STYLE = style_registry.read_preset("stitch")
LINEN, NAVY, BRICK, CREAM = "#EADFC8", "#1E2E55", "#B23A1C", "#F7F0E0"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
Points = list[tuple[float, float]]


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render(raw, STYLE))


def _page(path: Path) -> ET.Element:
    return ET.parse(path).getroot()


def _group(root: ET.Element, group: str) -> ET.Element:
    return next(g for g in root.iter(f"{SVG}g") if g.get("id") == group)


def _numbers(d: str) -> Points:
    return [(float(a), float(b)) for a, b in re.findall(r"(-?\d+\.?\d*) (-?\d+\.?\d*)", d)]


def _crosses(root: ET.Element, color: str) -> int:
    """Two single strokes whose middles meet are one cross."""
    count = 0
    for e in root.iter():
        if e.tag.removeprefix(SVG) != "path" or e.get("stroke") != color:
            continue
        strokes = [_numbers(part) for part in e.get("d").split("M")[1:]]
        if len(strokes) % 2 or any(len(s) != 2 for s in strokes):
            continue
        width = float(e.get("stroke-width"))
        middles = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in strokes]
        if all(abs(p[0] - q[0]) < width and abs(p[1] - q[1]) < width for p, q in zip(middles[::2], middles[1::2])):
            count += len(strokes) // 2
    return count


def _area(points: Points) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))) / 2


# ---------------------------------------------------------------- exemplars and the measured deck


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        assert (PAGES / f"{name}.svg").stat().st_size < 120_000, name
        root = _page(PAGES / f"{name}.svg")
        assert len([e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle"}]) <= 60, name
        assert not any(e.get("filter") or e.get("opacity") for e in root.iter()), name
        assert not list(root.iter(f"{SVG}linearGradient")), name


def test_exemplar_stitches_match_their_numbers() -> None:
    assert _crosses(_group(_page(PAGES / "big-kpi.svg"), "stitches-diagram"), BRICK) == 120
    sleeve = _page(PAGES / "data-spotlight.svg")
    assert {k: _crosses(_group(sleeve, f"{k}-diagram"), BRICK) for k in ("elbow", "cuff", "hem", "collar")} == {"elbow": 64, "cuff": 28, "hem": 20, "collar": 8}
    bought = _group(_page(PAGES / "two-column-compare.svg"), "bought-diagram")
    assert "".join(p.get("d") for p in bought.iter(f"{SVG}path")).count("M") == 8


def test_measured_deck_draws_the_numbers_it_states() -> None:
    assert _crosses(_group(_page(NOTES / "02_dau.svg"), "users-diagram"), LINEN) == 100 - 9
    checkin = _page(NOTES / "03_checkin.svg")
    assert [_crosses(_group(checkin, g), NAVY) for g in ("before-diagram", "after-diagram")] == [110, 54]
    seam = [p.get("d") for p in _group(_page(NOTES / "04_paying.svg"), "seam-diagram").iter(f"{SVG}path") if p.get("stroke") == LINEN and p.get("stroke-width") == "9"]
    assert [d.count("M") for d in seam] == [18]
    sync = _page(NOTES / "06_sync.svg")
    holes = {g: [p.get("d").count("M") for p in _group(sync, g).iter(f"{SVG}path") if p.get("fill") == LINEN] for g in ("usual-diagram", "week-diagram")}
    assert holes == {"usual-diagram": [10], "week-diagram": [46]}


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        ids = [g.get("id") for g in _page(PAGES / f"{name}.svg").findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "stitch", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- counted patches


@pytest.mark.parametrize("values,each", [([8, 20, 28, 64], 1), ([1], 1), ([7, 13], 1), ([300, 300], 1), ([11000, 5400], 100), ([5, 5, 5, 5, 5, 6], 1)])
def test_one_cross_is_one(values: list[int], each: int) -> None:
    items = [{"name": f"第{i}项", "value": v} for i, v in enumerate(values)]
    root = _render(material="patches", box=[64, 150, 1152, 490], items=items, each=each, focus="第0项")
    assert _crosses(root, BRICK) == values[0] / each
    assert _crosses(root, NAVY) == sum(values[1:]) / each
    words = ["".join(t.itertext()) for t in root.iter("text")]
    assert [f"{v:,}" in words for v in values] == [True] * len(values)
    assert any("一针代表" in w for w in words) == (each > 1)


def test_what_is_not_sewn_stays_a_needle_hole() -> None:
    root = _render(material="patches", box=[64, 150, 1152, 490], items=[{"name": "打卡", "value": 11000, "done": 5400}], each=100)
    assert _crosses(root, NAVY) == 54
    holes = next(p.get("d") for p in root.iter("path") if p.get("fill") == "#4A5B7C")
    assert holes.count("M") == 56


# ---------------------------------------------------------------- the darned hole


@pytest.mark.parametrize("side", ["left", "right"])
@pytest.mark.parametrize("share", [0.05, 1 / 3, 0.5, 0.873, 1])
def test_the_woven_area_is_the_share(share: float, side: str) -> None:
    root = _render(material="darn", box=[0, 150, 1280, 340], share=share, **{"from": side})
    fills = {p.get("fill"): _numbers(p.get("d")) for p in reversed(list(root.iter("path"))) if p.get("fill") in {BRICK, LINEN}}
    woven, hole = fills[BRICK], fills[LINEN]
    assert _area(woven) / _area(hole) == pytest.approx(share, abs=0.002)
    if share < 1:
        middle = (min(x for x, _ in hole) + max(x for x, _ in hole)) / 2
        assert (sum(x for x, _ in woven) / len(woven) < middle) == (side == "left")


def test_an_untouched_hole_has_no_mending() -> None:
    root = _render(material="darn", box=[0, 150, 1280, 340], share=0)
    assert not [p for p in root.iter("path") if p.get("fill") == BRICK]


@pytest.mark.parametrize("raw", [
    {"material": "patches", "items": []}, {"material": "patches", "items": [{"value": 1}] * 7}, {"material": "patches", "items": [{"value": 0}]}, {"material": "patches", "items": [{"value": 1.5}]},
    {"material": "patches", "items": [{"value": True}]}, {"material": "patches", "items": [{"value": 3, "done": 4}]}, {"material": "patches", "items": [{"value": 601}]}, {"material": "patches", "items": [{"value": 150}], "each": 100},
    {"material": "patches", "items": [{"value": 5}], "each": 0}, {"material": "patches", "items": [{"name": "有", "value": 5}], "focus": "无"}, {"material": "patches", "items": [{"value": 5}], "columns": 0},
    {"material": "patches", "items": [{"value": 90}] * 6, "box": [0, 0, 400, 200]}, {"material": "darn", "share": 1.2}, {"material": "darn", "share": 0.5, "strung": 0.4}, {"material": "darn", "from": "top"}, {"material": "darn", "box": [0, 0, 300, 100]}])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match="[一-鿿]"):
        _render(**{"box": [40, 150, 1200, 450], **raw})


def test_the_message_says_how_many_one_cross_must_stand_for() -> None:
    with pytest.raises(texture_kit.TextureError, match="至少写 19"):
        _render(material="patches", box=[40, 150, 1200, 450], items=[{"value": 11000}])


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一件毛衣补三十年", "声屿 Aria", "老小区电梯为什么总是修了又坏：三年报修记录复盘和下一步维护计划", "Three Years of Small Repairs That Kept the Building Running"])
def test_cover_titles_are_whole_and_stay_clear_of_the_needle(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_stitch_cover(STYLE, sample))
    lines = ["".join(t.itertext()) for t in _group(root, "headline").iter(f"{SVG}text")]
    assert "".join(lines).replace(" ", "") == title.replace(" ", "")
    assert max(float(t.get("y")) for t in _group(root, "subtitle").iter(f"{SVG}text")) < 590


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "case-study", "topic": "老小区电梯维修售后复盘"}, {"purpose": "keynote", "topic": "三代人的传承"},
    {"purpose": "case-study", "topic": "邻里互助小组这一年"}, {"purpose": "case-study", "topic": "产线长期改进"}])
def test_recommended_for_mending_and_handing_down(facts: dict) -> None:
    assert "stitch" in _rank(**facts)[:2]


@pytest.mark.parametrize("facts", [
    {"purpose": "exec-report", "topic": "董事会季度复盘", "data_density": 80}, {"purpose": "exec-report", "topic": "售后业务 董事会季度复盘", "data_density": 80},
    {"purpose": "product-launch", "topic": "新耳机发布"}, {"purpose": "training", "topic": "游戏新手引导"}])
def test_not_recommended_for_boards_launches_or_games(facts: dict) -> None:
    assert "stitch" not in _rank(**facts)[:5]
