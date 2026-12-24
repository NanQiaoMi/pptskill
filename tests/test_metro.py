"""M15: the metro style: a line is as long as the time it took, a station is a step, a transfer is a hand-over."""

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
PAGES = ROOT / "skill/deck-designer/references/exemplars/metro"
STYLE = style_registry.read_preset("metro")
PRESET = json.loads((ROOT / "skill/deck-designer/references/style-presets/metro.json").read_text("utf-8"))
INK, RED, REST = "#1A1C20", "#D62A2A", "#B9BBB8"
LINES = [RED, *PRESET["kit"]["chart"]["context_ramp"]]
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
DAYS = [{"name": n, "value": v, "line": i} for i, (n, v) in enumerate((("工商", 3), ("消防", 5), ("卫生", 4), ("街道", 6), ("税务", 5)), 1)]


def _points(d: str) -> list[tuple[float, float]]:
    return [(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", d)]


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render(raw, STYLE))


def _page(name: str) -> ET.Element:
    return ET.parse(PAGES / f"{name}.svg").getroot()


def _group(root: ET.Element, name: str) -> ET.Element:
    return next(g for g in root.iter(f"{SVG}g") if g.get("id") == name)


def _angles_are_right(d: str) -> bool:
    """Every straight run goes across, down or at 45 degrees."""
    at, ok = None, True
    for kind, numbers in re.findall(r"([MLQ])([^MLQ]+)", d):
        points = _points(numbers)
        if kind == "L":
            dx, dy = abs(points[-1][0] - at[0]), abs(points[-1][1] - at[1])
            ok = ok and (dx < 0.3 or dy < 0.3 or abs(dx - dy) < 0.3)
        at = points[-1]
    return ok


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
        assert {t.get("fill") for t in root.iter(f"{SVG}text")} <= {INK, "#FFFFFF"}, name  # a line's colour is never a text colour


def test_lines_run_across_down_or_at_45_degrees() -> None:
    for name in ORDER:
        for path in _page(name).iter(f"{SVG}path"):
            if path.get("stroke") in LINES:
                assert _angles_are_right(path.get("d")), (name, path.get("d"))


def test_both_trips_use_one_ruler() -> None:
    page = _page("data-spotlight")
    length = {}
    for name in ("before-diagram", "after-diagram"):
        xs = [x for p in _group(page, name).iter(f"{SVG}path") if p.get("stroke") in LINES for x, _ in _points(p.get("d"))]
        length[name] = max(xs) - min(xs)
    assert length["after-diagram"] / length["before-diagram"] == pytest.approx(4 / 23, abs=0.001)


def test_the_comparison_draws_one_loop_for_each_trip() -> None:
    page = _page("two-column-compare")
    for name, trips in (("before-diagram", 5), ("after-diagram", 1)):
        red = [p.get("d") for p in _group(page, name).iter(f"{SVG}path") if p.get("stroke") == RED]
        assert sum(d.count("M") for d in red) == trips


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
    board = {"deck": "metro", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- track and merge


@pytest.mark.parametrize("values", [[3, 5, 4, 6, 5], [4], [2.5, 7, 3.1], [120, 85]])
def test_a_stretch_is_as_long_as_its_value(values: list[float]) -> None:
    group = _render(material="track", box=[64, 200, 1152, 210], items=[{"value": v} for v in values])
    runs = [_points(p.get("d")) for p in group.iter("path") if p.get("stroke") == RED]
    unit = (1152 - 49) / sum(values)
    assert len(runs) == len(values)
    for run, value in zip(runs, values):
        assert run[-1][0] - run[0][0] == pytest.approx(value * unit, abs=0.2)
    assert len(list(group.iter("circle"))) == len(values) + 1


def test_one_white_dot_is_one_unit_and_every_line_is_named() -> None:
    group = _render(material="track", box=[64, 200, 1152, 210], unit="天", ticks=True, items=DAYS)
    white = next(p.get("d") for p in group.iter("path") if p.get("fill") == "#FFFFFF")
    assert white.count("M") == 23 - 5  # the days between stations; the stations stand for the rest
    assert [p.get("stroke") for p in group.iter("path") if p.get("stroke")] == LINES
    assert [t.text for t in group.iter("text")] == ["工商 3 天", "消防 5 天", "卫生 4 天", "街道 6 天", "税务 5 天"]


def test_the_part_not_travelled_is_dashed_and_to_scale() -> None:
    group = _render(material="track", box=[64, 460, 1152, 64], scale=23, rest=19, items=[{"value": 4}])
    ride, rest = ([p for p in group.iter("path") if p.get("stroke") == c][0] for c in (RED, REST))
    long = [abs(_points(p.get("d"))[-1][0] - _points(p.get("d"))[0][0]) for p in (ride, rest)]
    assert rest.get("stroke-dasharray")
    assert long[1] / long[0] == pytest.approx(19 / 4, abs=0.01)


@pytest.mark.parametrize("count", [2, 4, 7])
def test_every_line_ends_up_on_the_main_one(count: int) -> None:
    names = [f"线{i}" for i in range(count)]
    group = _render(material="merge", box=[64, 160, 1152, 330], main="线1", stops=[0, 1], items=[{"name": n, "line": 1 + (i + 1) % 5 if i != 1 else 1} for i, n in enumerate(names)])
    runs = [_points(p.get("d")) for p in group.iter("path")]
    assert len(runs) == count and len({round(r[-1][1], 1) for r in runs}) == 1
    assert len({round(r[0][1], 1) for r in runs}) == count
    assert all(_angles_are_right(p.get("d")) for p in group.iter("path"))
    assert [p.get("stroke") for p in group.iter("path")][-1] == RED  # the main line lies on top
    assert sorted(t.text for t in group.iter("text")) == names


@pytest.mark.parametrize("raw", [
    {"material": "track", "items": []}, {"material": "track", "items": [{"value": 1}] * 8}, {"material": "track", "items": [{"value": 0}]},
    {"material": "track", "items": [{"value": True}]}, {"material": "track", "items": [{"value": 5}], "scale": 4}, {"material": "track", "items": [{"value": 5, "line": 6}]},
    {"material": "track", "items": [{"value": 2.5}], "ticks": True}, {"material": "track", "items": [{"value": 400}], "ticks": True},
    {"material": "track", "items": [{"value": 1}, {"value": 90}]}, {"material": "track", "items": [{"value": 5}, {"value": 5}], "box": [0, 0, 1200, 80]},
    {"material": "track", "items": [{"name": "这个部门的名字实在是太长了放不下", "value": 3}, {"value": 9}]},
    {"material": "merge", "items": [{"name": "一"}]}, {"material": "merge", "main": "无", "items": [{"name": "一"}, {"name": "二"}]},
    {"material": "merge", "stops": [1, 0], "items": [{"name": "一"}, {"name": "二"}]}, {"material": "merge", "box": [0, 0, 1100, 120], "items": [{"name": str(i)} for i in range(5)]},
    {"material": "merge", "box": [0, 0, 300, 280], "items": [{"name": "一"}, {"name": "二"}]}])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError) as error:
        _render(**{"box": [64, 200, 1152, 210], **raw})
    assert re.search(r"[\u4e00-\u9fff]", str(error.value))


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["开一家店换几次车", "声屿 Aria", "跨部门协作怎样把一次开店的二十三天缩短到四天", "How One Counter Replaced Five and Saved Nineteen Days"])
def test_cover_titles_are_whole_and_clear_of_the_map(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_metro_cover(STYLE, sample))
    lines = list(_group(root, "headline").iter(f"{SVG}text"))
    assert 1 <= len(lines) <= 4
    assert "".join("".join(t.itertext()) for t in lines).replace(" ", "") == title.replace(" ", "")  # nothing cut off
    x, y, w, h = map(float, _group(root, "subtitle").get("data-pptx-bounds").split())
    assert x + w <= 580 and y + h <= 450  # left of the blue line, above the red one


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


def test_recommended_for_processes_and_road_maps() -> None:
    assert _rank(purpose="case-study", topic="跨部门审批流程优化")[0] == "metro"
    assert "metro" in _rank(purpose="keynote", topic="客户旅程与产品路线图")[:2]
    assert "metro" in _rank(purpose="exec-report", topic="办事大厅一站式改造")[:2]


def test_not_recommended_for_boards_or_lyrical_topics() -> None:
    assert "metro" not in _rank(purpose="exec-report", topic="董事会季度复盘", data_density=80)[:5]
    assert "metro" not in _rank(purpose="exec-report", topic="合规审计报告")[:5]
    assert "metro" not in _rank(purpose="keynote", topic="诗歌与古镇文化", tone_text="克制 留白")[:5]


def test_manuals_still_go_to_the_manual_style() -> None:
    assert _rank(purpose="training", topic="设备安装操作指南", tone_text="步骤清楚")[0] == "clear-manual"


def test_colleagues_from_other_teams_are_an_audience_not_a_topic() -> None:
    assert style_recommend.recommend(style_recommend.Facts(purpose="status-briefing", topic="本周产品会 产品负责人与跨部门同事"))[0].preset != "metro"
    assert style_recommend.recommend(style_recommend.Facts(purpose="keynote", topic="跨部门协作怎么提速"))[0].preset == "metro"
