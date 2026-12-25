"""M18: the longshadow style: small things, one sun, and shadows that are as long as their values."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import pytest
import shadow_shapes as sh
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/longshadow"
DECK = ROOT / "evals/m14/longshadow/ops-review"
STYLE = style_registry.read_preset("longshadow")
GROUND, PLUM, MINT, CREAM = "#F6A21A", "#3A1240", "#8CF0D0", "#FFF3DC"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render(raw, STYLE))


def _points(d: str) -> list[tuple[float, float]]:
    return [(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", d)]


def _suns(root: ET.Element) -> list[tuple[ET.Element, list[float]]]:
    return [(e, [float(v) for v in e.get("data-sun").split()]) for e in root.iter() if e.get("data-sun")]


def _heights(root: ET.Element) -> list[float]:
    """How far up the page each measured shadow is really drawn."""
    return [mark[1] - min(y for _, y in _points(e.get("d"))) for e, mark in _suns(root)]


# ---------------------------------------------------------------- casting


def test_a_shadow_moves_right_as_it_goes_up() -> None:
    square = [[(0, 0), (10, 0), (10, 100), (0, 100)]]
    assert sh.cast(square, (200, 600), 2)[0] == [(200, 600), (220, 600), (220 + 200 * sh.LEAN, 400), (200 + 200 * sh.LEAN, 400)]
    low = sh.cast(square, (200, 600), 2, sh.FLAT)[0]
    assert max(x for x, _ in low) == 400 and {y for _, y in low} == {600, 620}


def test_every_drawing_stands_on_the_ground() -> None:
    for name in sh.SHADOWS:
        box = sh.box_of(sh.outline(name))
        assert box[3] > 20 and box[1] < box[3] * 0.25, name
    for name in sh.THINGS:
        assert sh.height_of(name) > 0 and sh.width_of(name) > 0
        assert {tone for tone, _ in sh.stand(name, (0, 0), 1)} <= {"light", "side", "line"}, name


@pytest.mark.parametrize("call", [
    lambda: sh.outline("没有"), lambda: sh.stand("没有", (0, 0), 1), lambda: sh.tower(0, 100, 20),
    lambda: sh.band((0, 0), [1, 0], 10, 100), lambda: sh.band((0, 0), [1], 10, 100, "pencil"), lambda: sh.band((0, 0), [1], 900, 100, "cone"),
])
def test_impossible_shadows_are_explained(call) -> None:
    with pytest.raises(sh.ShadowError) as error:
        call()
    assert re.search(r"[\u4e00-\u9fff]", str(error.value))


# ---------------------------------------------------------------- values


@pytest.mark.parametrize(("values", "form"), [([1, 3, 8], "tower"), ([2, 4, 8], "tower"), ([2.5, 6], "tower"), ([146, 312], "post"), ([7], "post"), ([30, 22, 41, 18, 27, 35], "post")])
def test_shadows_are_as_long_as_their_values(values: list[float], form: str) -> None:
    root = _render(material="shadows", box=[64, 60, 1152, 590], form=form, thing="shop", items=[{"name": str(i), "value": v} for i, v in enumerate(values)])
    drawn = _heights(root)
    assert [h / max(drawn) for h in drawn] == pytest.approx([v / max(values) for v in values], abs=0.002)
    points = [p for e, _ in _suns(root) for p in _points(e.get("d"))]
    assert min(x for x, _ in points) >= 63.9 and max(x for x, _ in points) <= 1216.1 and min(y for _, y in points) >= 60


def test_a_tower_has_one_floor_for_every_unit() -> None:
    for floors in (1, 9, 17):
        assert len(sh.tower(floors, 160, 20)) == 1 + 3 * floors


@pytest.mark.parametrize("thing", sorted(sh.THINGS))
def test_things_never_cover_a_floor(thing: str) -> None:
    root = _render(material="shadows", box=[64, 60, 1152, 590], thing=thing, items=[{"name": "一", "value": 9}, {"name": "二", "value": 17}])
    shadow = _suns(root)[0]
    others = [p for e in root.iter("path") if not e.get("data-sun") for p in _points(e.get("d"))]
    lowest_window = shadow[1][1] - 0.3 * _heights(root)[0] / 9
    assert min(y for _, y in others) >= lowest_window - 1


@pytest.mark.parametrize(("values", "end"), [([2, 4, 6], "pencil"), ([720, 8120, 6350, 3410], "cup"), ([1, 1, 1], "flat"), ([5], "pencil")])
def test_a_long_shadow_is_cut_where_the_numbers_say(values: list[float], end: str) -> None:
    unit = 1000 / sum(values)
    shapes = sh.band((100, 300), values, unit, 150, end)
    edges = [(min(x for r in s[:1] for x, _ in r), max(x for r in s[:1] for x, _ in r)) for s in shapes]
    assert edges[0][0] == pytest.approx(100) and edges[-1][1] == pytest.approx(1100)
    at = 100.0
    for value, one, two in zip(values, edges, edges[1:]):
        at += value * unit
        assert (one[1] + two[0]) / 2 == pytest.approx(at)


def test_the_focus_is_the_only_mint() -> None:
    items = [{"name": n, "value": v} for n, v in (("一", 2), ("二", 4), ("三", 6))]
    for raw in ({"material": "gnomon", "box": [64, 130, 1152, 500]}, {"material": "shadows", "box": [64, 60, 1152, 590], "form": "post"}):
        fills = [p.get("fill") for p in _render(**raw, focus="三", items=items).iter("path")]
        assert fills.count(MINT) == 1
        assert MINT not in [p.get("fill") for p in _render(**raw, items=items).iter("path")]


@pytest.mark.parametrize("raw", [
    {"items": []}, {"items": [{"value": 1}] * 7}, {"items": [{"value": 0}]}, {"items": [{"value": True}]}, {"items": "三"},
    {"items": [{"name": "一", "value": 3}], "focus": "没有"}, {"items": [{"value": 25}]}, {"items": [{"value": 1}], "form": "cone"},
    {"items": [{"value": 1}, {"value": 90}], "form": "post"}, {"items": [{"value": 5}], "thing": "没有"},
    {"items": [{"value": 5}], "scale": 500}, {"items": [{"value": 5}] * 6, "box": [64, 60, 400, 590]},
    {"material": "gnomon", "items": [{"value": 90}, {"value": 1}]}, {"material": "gnomon", "items": [{"value": 5}], "thing": "没有"},
    {"material": "shade", "thing": "没有"}, {"material": "shade", "shadow": "没有"},
])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError) as error:
        _render(**{"material": "shadows", "box": [64, 60, 1152, 590], **raw})
    assert re.search(r"[\u4e00-\u9fff]", str(error.value))


@pytest.mark.parametrize("shadow", sorted(sh.SHADOWS))
def test_a_shade_stays_inside_its_box(shadow: str) -> None:
    points = [p for e in _render(material="shade", box=[100, 80, 900, 560], thing="seedling", shadow=shadow).iter("path") if e.get("data-sun") for p in _points(e.get("d"))]
    assert min(x for x, _ in points) >= 99.5 and max(x for x, _ in points) <= 1000.5
    assert min(y for _, y in points) >= 79.5 and max(y for _, y in points) <= 640.5


# ---------------------------------------------------------------- one sun


def _page(*shadows: tuple[tuple[float, float], float]) -> str:
    parts = "".join(f'<path d="{sh.path(sh.cast(sh.post(300, 80), foot, 1, lean))}" data-sun="{sh.ray(foot, 300, lean)}"/>' for foot, lean in shadows)
    return f'<svg xmlns="http://www.w3.org/2000/svg">{parts}</svg>'


def test_a_page_has_one_sun(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    good, bad = _page(((200, 600), 0.45), ((600, 600), 0.45)), _page(((200, 600), 0.45), ((600, 600), 0.7))
    assert sh.sun(good) == "" and "不同方向" in sh.sun(bad)
    assert "长度" in sh.sun(good.replace(sh.ray((200, 600), 300), sh.ray((200, 600), 260)))
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "svg_output/01.svg").write_text(good, "utf-8")
    assert sh.main(["sun", str(tmp_path)]) == 0 and "同一个光向" in capsys.readouterr().out
    (tmp_path / "svg_output/02.svg").write_text(bad, "utf-8")
    assert sh.main(["sun", str(tmp_path)]) == 1


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        text = (PAGES / f"{name}.svg").read_text("utf-8")
        root = ET.fromstring(text)
        assert "data-sun" in text and sh.sun(text) == "", name
        marks = [e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect"}]
        assert len(marks) <= 60 and not any(e.get("filter") or e.get("opacity") or e.get("stroke") for e in root.iter()), name
        assert {t.get("fill") for t in root.iter(f"{SVG}text")} <= {PLUM, CREAM, MINT}, name


def test_exemplar_values_match_their_shadows() -> None:
    drawn = _heights(ET.parse(PAGES / "data-spotlight.svg").getroot())
    assert [h / drawn[0] for h in drawn] == pytest.approx([1, 2, 4], abs=0.01)
    assert 20 * 365 * 8 == 58400 and 10 * 365 == 3650  # the numbers on the pages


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
    board = {"deck": "longshadow", "canvas": "ppt169", "language": "zh-CN", "motion_language": "apple", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["声屿 Aria", "客户为什么愿意再来第二次：一家社区门店十二年的会员经营和三次取舍", "Twelve Risks We Saw Coming and the Three We Did Not"])
def test_cover_titles_are_whole_and_inside_the_crown(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    page = style_samples._flagship_longshadow_cover(STYLE, sample)
    assert sh.sun(page) == ""
    lines = list(next(g for g in ET.fromstring(page).iter(f"{SVG}g") if g.get("id") == "headline").iter(f"{SVG}text"))
    assert 1 <= len(lines) <= 5
    assert "".join("".join(t.itertext()) for t in lines).replace(" ", "") == title.replace(" ", "")
    assert max(float(t.get("y")) for t in lines) < 330  # below this the crown gives way to the trunk


def test_words_are_readable_on_ground_and_shadow() -> None:
    assert contrast(PLUM, GROUND) >= 4.5 and contrast(CREAM, PLUM) >= 4.5 and contrast(MINT, PLUM) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "keynote", "topic": "未来十年的行业展望与预测"}, {"purpose": "exec-report", "topic": "明年的主要风险提示"}, {"purpose": "pitch", "topic": "长期投入的复利"}])
def test_recommended_for_outlooks_and_risks(facts: dict) -> None:
    assert "longshadow" in _rank(**facts)[:2]


def test_not_recommended_for_boards_or_lyrical_topics() -> None:
    assert "longshadow" not in _rank(purpose="exec-report", topic="董事会季度复盘", data_density=80)[:5]
    assert "longshadow" not in _rank(purpose="exec-report", topic="合规审计报告")[:5]
    assert "longshadow" not in _rank(purpose="keynote", topic="诗歌与古镇文化", tone_text="克制 留白")[:5]


def test_neighbours_keep_their_topics() -> None:
    assert _rank(purpose="case-study", topic="跨部门审批流程优化")[0] == "metro"
    assert _rank(purpose="training", topic="设备安装操作指南", tone_text="步骤清楚")[0] == "clear-manual"
    assert _rank(purpose="case-study", topic="官网改版前后对比")[0] == "ribbon"


# ---------------------------------------------------------------- the ops-review deck


def test_the_ops_review_shadows_follow_the_numbers() -> None:
    pages = {p.stem[:2]: p.read_text("utf-8") for p in sorted((DECK / "svg_output").glob("*.svg"))}
    assert len(pages) == 9 and all("data-sun" in p and sh.sun(p) == "" for p in pages.values())
    short, long = _heights(ET.fromstring(pages["05"]))
    assert short / long == pytest.approx(146 / 312, abs=0.003)
    floors = _heights(ET.fromstring(pages["07"]))
    assert [f / floors[0] for f in floors] == pytest.approx([1, 12 / 17, 9 / 17], abs=0.003)
    # the filled part of the cup against the whole of it
    cup = next(g for g in ET.fromstring(pages["02"]).iter(f"{SVG}g") if g.get("id") == "target-diagram")
    missing, filled = [p for p in cup.iter(f"{SVG}path") if p.get("fill") in (PLUM, MINT)][:2]
    foot = max(y for _, y in _points(filled.get("d")))
    line = min(y for _, y in _points(filled.get("d")))
    top = min(y for _, y in _points(missing.get("d")))
    assert (foot - line) / (foot - top) == pytest.approx(1.86 / 2.05, abs=0.006)
