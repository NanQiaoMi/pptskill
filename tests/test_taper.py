"""M19: the taper style: one wide river, its width is the value."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import pytest
import stream_shapes as ss
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/taper"
CASE = ROOT / "evals/m14/taper/ops-review/svg_output"
STYLE = style_registry.read_preset("taper")
RIVER, GONE = "#F6EBD2", "#FF7D5C"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _svg(*shapes: tuple[str, str]) -> str:
    return '<svg xmlns="http://www.w3.org/2000/svg">' + "".join(f'<path d="{d}" fill="{f}"/>' for d, f in shapes) + "</svg>"


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("turn", ["left", "right"])
def test_a_lane_keeps_its_width_round_a_bend(turn: str) -> None:
    d, end = ss.flow((400, 300, 0), 90, [("go", 100), (turn, 40, 90), ("go", 80)])
    assert end[2] == (-90 if turn == "left" else 90)
    centre = (500, 260) if turn == "left" else (500, 430)
    for degrees in (10, 45, 80):
        import math
        a = math.radians(90 - degrees if turn == "left" else degrees - 90)
        far = (centre[0] + 200 * math.cos(a), centre[1] + 200 * math.sin(a))
        assert ss.measure(_svg((d, "#111111")), centre, far)["#111111"] == pytest.approx(90, abs=0.2)


def test_a_gate_shares_the_width_out() -> None:
    a, b = ss.split((100, 100, 0), (30, 70))
    assert a == (100, 100, 0) and b == pytest.approx((100, 130, 0))


@pytest.mark.parametrize("width, moves", [(0, [("go", 5)]), (10, [("left", -1, 90)]), (10, [("right", 5, 0)]), (10, [("edge", "x", -50)]), (10, [("jump", 3)])])
def test_impossible_lanes_are_explained(width: float, moves: list) -> None:
    with pytest.raises(ss.StreamError):
        ss.flow((0, 0, 0), width, moves)


def test_a_river_that_does_not_add_up_is_refused() -> None:
    ss.check(100, [34, 30, 21], 15)
    with pytest.raises(ss.StreamError, match="不要补"):
        ss.check(100, [34, 30], 15)
    with pytest.raises(ss.StreamError):
        ss.check(100, [0, 50], 50)


@pytest.mark.parametrize("leave", [[34, 30, 21], [50], [5, 5, 5, 5, 5], [90, 5]])
def test_the_winding_river_stays_in_its_box(leave: list[float]) -> None:
    unit, parts, end = ss.snake(100, leave, (40, 60, 1200, 600), strip=60)
    points = [p for part in parts for ring in ss.outline(part.d) for p in ring]
    assert unit > 0 and end[0] == pytest.approx(1240)
    assert all(39 <= x <= 1241 and 59 <= y <= 661 for x, y in points)


def test_measure_from_the_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    page = tmp_path / "p.svg"
    page.write_text(_svg(("M0 100L300 100L300 180L0 180Z", RIVER)), "utf-8")
    assert ss.main(["measure", str(page), "50", "0", "50", "720"]) == 0 and "80.00px" in capsys.readouterr().out
    assert ss.main(["measure", str(page), "5", "5", "5", "5"]) == 2


# ---------------------------------------------------------------- materials


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render({"box": [40, 150, 1200, 550], **raw}, STYLE))


STREAM = {"material": "stream", "total": 100, "name": "报名费", "unit": "元", "rest": {"name": "跑步", "value": 15}, "lost": [{"name": "广告", "value": 34}, {"name": "抽成", "value": 30}, {"name": "奖牌", "value": 21}]}


def test_the_river_is_as_wide_as_its_values() -> None:
    group = _render(**STREAM)
    scale = float(next(e for e in group.iter("path") if e.get("data-scale")).get("data-scale") or 0)
    page = _svg(*((e.get("d") or "", e.get("fill") or "") for e in group.iter("path")))
    source, exit_ = ss.measure(page, (0, 170), (300 * scale * 0 + 40 + 100 * scale + 5, 170)), ss.measure(page, (1200, 150), (1200, 700))
    assert source[RIVER] == pytest.approx(100 * scale, abs=0.5) and exit_[RIVER] == pytest.approx(15 * scale, abs=0.5)
    assert ss.measure(page, (0, 699), (1240, 699))[GONE] == pytest.approx((34 + 21) * scale, abs=0.5)
    texts = {"".join(t.itertext()) for t in group.iter("text")}
    assert {"100 元", "34 元", "30 元", "21 元", "15 元", "广告", "抽成", "奖牌", "跑步"} <= texts


def test_streams_lie_side_by_side() -> None:
    group = _render(material="confluence", items=[{"name": "甲", "value": 8120}, {"name": "乙", "value": 3410}, {"name": "丙", "value": 720}], focus="甲")
    scale = float(next(e for e in group.iter("path") if e.get("data-scale")).get("data-scale") or 0)
    out = ss.measure(_svg(*((e.get("d") or "", e.get("fill") or "") for e in group.iter("path"))), (0, 699), (1280, 699))
    assert out[GONE] == pytest.approx(8120 * scale, abs=0.5) and out[RIVER] == pytest.approx(4130 * scale, abs=0.5)


@pytest.mark.parametrize("raw", [
    {**STREAM, "lost": []}, {**STREAM, "lost": "x"}, {**STREAM, "total": 120}, {**STREAM, "rest": {"name": "跑步"}}, {**STREAM, "total": "100"},
    {**STREAM, "name": "一个比这条河还要宽得多得多的名字放在源头上"}, {**STREAM, "box": [0, 0, 160, 120]},
    {"material": "confluence", "items": [{"name": "甲", "value": 1}]}, {"material": "confluence", "items": [{"name": "甲", "value": 1}, {"name": "乙", "value": -2}]},
    {"material": "confluence", "items": [{"name": "甲", "value": 1}, {"name": "乙", "value": 2}], "focus": "丙"},
])
def test_impossible_rivers_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError) as error:
        _render(**raw)
    assert re.search(r"[\u4e00-\u9fff]", str(error.value))


# ---------------------------------------------------------------- exemplars and the review


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = ET.fromstring((PAGES / f"{name}.svg").read_text("utf-8"))
        assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 60
        assert not any(e.get("filter") or e.get("opacity") or e.get("stroke") for e in root.iter()), name
        for text in root.iter(f"{SVG}text"):
            assert float(text.get("font-size")) >= 28 or text.get("font-size") == "22", name


@pytest.mark.parametrize("name, line, river, gone", [
    ("cover-hero", ((100, 0), (100, 720)), 500, 0), ("cover-hero", ((1200, 460), (1200, 560)), 15.5, 0),
    ("data-spotlight", ((0, 300), (440, 300)), 380, 0), ("data-spotlight", ((1200, 500), (1200, 700)), 57, 0),
    ("big-kpi", ((0, 700), (1280, 700)), 31 * 1.28, 969 * 1.28),
    ("two-column-compare", ((0, 60), (1280, 60)), 760, 0), ("two-column-compare", ((0, 700), (1280, 700)), 271 * 0.38, 0),
    ("statement", ((100, 0), (100, 720)), 190, 190), ("process-flow", ((0, 715), (1280, 715)), 200, 0), ("closing-cta", ((1270, 0), (1270, 720)), 500, 0),
])
def test_exemplars_are_as_wide_as_they_say(name: str, line: tuple, river: float, gone: float) -> None:
    found = ss.measure((PAGES / f"{name}.svg").read_text("utf-8"), *line)
    assert found.get(RIVER, 0) == pytest.approx(river, abs=0.6) and found.get(GONE, 0) == pytest.approx(gone, abs=0.6)


@pytest.mark.parametrize("page, line, river, gone", [
    ("01_cover", ((100, 0), (100, 720)), 520, 0), ("01_cover", ((1100, 0), (1100, 720)), 520 * 0.932, 0),
    ("02_revenue", ((0, 300), (1280, 300)), 1280 * 1.86 / 2.05, 0), ("03_channels", ((0, 700), (1280, 700)), 18600 * 0.0212, 0),
    ("04_stores", ((0, 700), (1280, 700)), 69 * 3.7, 0), ("05_members", ((100, 440), (100, 620)), 29 * 3.5, 0),
    ("07_action", ((1200, 0), (1200, 720)), 17 * 10.4, 0), ("08_two", ((0, 700), (1280, 700)), 33 * 9.6, 15 * 9.6),
])
def test_the_review_is_as_wide_as_it_says(page: str, line: tuple, river: float, gone: float) -> None:
    found = ss.measure((CASE / f"{page}.svg").read_text("utf-8"), *line)
    assert found.get(RIVER, 0) == pytest.approx(river, abs=0.6) and found.get(GONE, 0) == pytest.approx(gone, abs=0.6)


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
    board = {"deck": "taper", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


def test_the_contrast_check_sees_round_shapes() -> None:
    d, _ = ss.flow((0, 100, 0), 200, [("go", 300), ("right", 50, 90)])
    rings = deck_lint._straight_outlines(d)
    assert rings and deck_lint._inside(rings[0], 100, 200) and not deck_lint._inside(rings[0], 100, 400)
    assert deck_lint._straight_outlines("M0 0A5 9 0 0 1 9 9Z") == []  # an ellipse is not measured
    assert deck_lint._straight_outlines("M0 0C1 1 2 2 3 3Z") == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["慢一点的工具", "声屿 Aria", "急诊分诊", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help Early"])
def test_cover_titles_are_whole_and_in_the_river(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_taper_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()) != "副题")
    assert "".join(line.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", "")
    size, y = float(line.get("font-size")), float(line.get("y"))
    assert y - size * 0.8 > 150 and y + sum(float(t.get("dy") or 0) for t in line) < 630
    assert all(56 + text_width(part, size, bold=True) < 940 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_water_and_shore() -> None:
    palette = STYLE["palette"]
    assert contrast(palette["bg"], palette["text"]) >= 4.5 and contrast(palette["surface"], palette["accent"]) >= 4.5
    for color in chart_kit.build_theme(STYLE).context_ramp:
        assert max(contrast(palette[k], color) for k in ("text", "bg")) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["从报名到付款的转化漏斗", "一百元运费，钱花在哪了", "仓库损耗复盘", "招聘漏斗：从投递到入职"])
def test_recommended_for_what_gets_lost(topic: str) -> None:
    assert _rank(purpose="exec-report", topic=topic)[0] == "taper"


def test_not_pushed_where_it_does_not_belong() -> None:
    for facts in ({"purpose": "training", "topic": "安装操作指南"}, {"purpose": "keynote", "topic": "非遗手艺"}, {"purpose": "product-launch", "topic": "新品发布"}):
        assert "taper" not in _rank(**facts)[:5]
    ranking = [s.preset for s in style_recommend.recommend_for_deck(ROOT / "evals/m14/stitch/meeting-notes")]
    assert ranking[0] == "swiss-data" and "taper" not in ranking[:3]
