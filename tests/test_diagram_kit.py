"""M13 PR J: diagrams and type art — nothing touches, text stays editable, clean lint."""

from __future__ import annotations

import itertools
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from pptx import Presentation

import chart_kit
import deck_lint
import diagram_kit
import engine
import motion_compile
import page_visuals
import type_kit
from diagram_kit import DiagramError

PRESETS = {name: json.loads((chart_kit.PRESET_DIR / f"{name}.json").read_text("utf-8")) for name in chart_kit.FLAGSHIPS}
SWISS = PRESETS["swiss-data"]
CASES = list(itertools.product(chart_kit.FLAGSHIPS, diagram_kit.DIAGRAMS))
TYPE_CASES = list(itertools.product(chart_kit.FLAGSHIPS, type_kit.SPECIMENS))
BOX = [64, 192, 1152, 392]


def _data(kind: str, **extra) -> dict:
    return {**diagram_kit.SPECIMENS[kind][1], "type": kind, "id": "x-diagram", "box": BOX, **extra}


def _nodes(count: int, note: str = "一句说明文字") -> list[dict]:
    spots = [(0.15, 0.8), (0.8, 0.85), (0.2, 0.2), (0.75, 0.25), (0.35, 0.62), (0.62, 0.65)]
    return [{"name": f"节点{'甲乙丙丁戊己'[i]}", "note": note, "before": "原来的做法", "after": "现在的做法",
             "x": spots[i][0], "y": spots[i][1]} for i in range(count)]


def _root(svg: str) -> ET.Element:
    return ET.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">{svg}</svg>')


# ---------------------------------------------------------------- diagrams: geometry


@pytest.mark.parametrize("preset,kind", CASES)
@pytest.mark.parametrize("count", [3, 4, 5, 6])
def test_every_node_count_draws_without_touching(preset, kind, count):
    diagram = diagram_kit.render(
        {"type": kind, "box": BOX, "nodes": _nodes(count, "" if kind == "hierarchy" and count == 6 else "一句说明文字"), "focus": "节点乙", "center": "中心", "root": "总目标", "flow": "out",
         "x_axis": ["低", "高"], "y_axis": ["小", "大"], "before": "以前", "after": "现在"}, PRESETS[preset])
    diagram.sheet.check()
    text = "".join(_root(diagram.svg).itertext())
    assert all(f"节点{c}" in text for c in "甲乙丙丁戊己"[:count])
    sizes = [float(e.get("font-size")) for e in _root(diagram.svg).iter() if e.tag.endswith("text")]
    assert min(sizes) >= 18


@pytest.mark.parametrize("kind,links", [("process", 3), ("cycle", 4), ("hub", 5), ("before-after", 3)])
def test_connectors_and_arrowheads(kind, links):
    root = _root(diagram_kit.render(_data(kind), SWISS).svg)
    ends = [e.get("marker-end") for e in root.iter() if e.get("marker-end")]
    markers = {f"url(#{e.get('id')})" for e in root.iter() if e.tag.endswith("marker")}
    assert len(ends) == links and set(ends) == markers


def test_cycle_nodes_sit_on_one_ring_in_clockwise_order():
    sheet = diagram_kit.render(_data("cycle"), SWISS).sheet
    centers = [((b[0] + b[2]) / 2 - 640, (b[1] + b[3]) / 2 - 388) for b, _ in sheet.solids]
    radii = [math.hypot(*c) for c in centers]
    assert max(radii) - min(radii) < 0.01
    angles = [math.atan2(y, x) for x, y in centers]
    steps = [(b - a) % (2 * math.pi) for a, b in zip(angles, angles[1:] + angles[:1])]
    assert all(s == pytest.approx(math.pi / 2) for s in steps)


def test_hub_flow_decides_the_arrow_direction():
    def ends(flow):
        return diagram_kit.render(_data("hub", flow=flow), SWISS).sheet.links
    center = (640, 388)
    assert all(math.dist(a, center) > math.dist(b, center) for a, b in ends("in"))
    assert all(math.dist(a, center) < math.dist(b, center) for a, b in ends("out"))
    assert "marker" not in diagram_kit.render(_data("hub", flow=""), SWISS).svg


def test_hierarchy_marks_the_whole_path_to_the_focus():
    svg = diagram_kit.render(_data("hierarchy"), SWISS).svg
    assert len(re.findall(r'<path [^>]*stroke="#D92B2B"', svg)) == 2  # root -> stage -> cause


def test_quadrant_points_follow_their_scores():
    sheet = diagram_kit.render(_data("quadrant"), SWISS).sheet
    at = {name: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for b, name in sheet.solids}
    for node in sheet.nodes:
        x, y = at[node.name]
        assert (x > 640) == (node.raw["x"] > 0.5) and (y < 388) == (node.raw["y"] > 0.5)


@pytest.mark.parametrize("preset,kind", CASES)
def test_only_the_focus_uses_the_accent(preset, kind):
    accent = PRESETS[preset]["palette"]["accent"].upper()
    lit = diagram_kit.render(_data(kind), PRESETS[preset]).svg
    plain = diagram_kit.render(_data(kind, focus=""), PRESETS[preset])
    assert accent not in plain.svg and plain.warnings
    if chart_kit.build_theme(PRESETS[preset]).accent == accent:
        assert accent in lit
    else:  # the style focuses in ink and keeps its accent for something else
        assert accent not in lit and lit != plain.svg


@pytest.mark.parametrize("kind,extra,message", [
    ("process", {"nodes": _nodes(2)}, "3–6"),
    ("process", {"nodes": [*_nodes(3), _nodes(1)[0]]}, "重名"),
    ("process", {"focus": "没有这个"}, "focus"),
    ("process", {"nodes": _nodes(6, "这是一段非常非常长的说明，" * 6), "focus": ""}, "太长"),
    ("hub", {"center": ""}, "center"),
    ("hub", {"flow": "both"}, "flow"),
    ("hierarchy", {"root": ""}, "root"),
    ("hierarchy", {"focus": "", "nodes": [{"name": "甲"}, {"name": "乙"}, {"name": "丙", "parent": "丁"}]}, "不存在"),
    ("hierarchy", {"focus": "", "nodes": [{"name": "甲"}, {"name": "乙", "parent": "丙"}, {"name": "丙", "parent": "乙"}]}, "3 层"),
    ("quadrant", {"x_axis": ["低"]}, "x_axis"),
    ("quadrant", {"focus": "", "nodes": [*_nodes(3), {"name": "中间", "x": 0.5, "y": 0.9}]}, "分界线"),
    ("quadrant", {"focus": "", "nodes": [{"name": n, "x": 0.2, "y": 0.8} for n in "甲乙丙"]}, "挤在一起"),
    ("before-after", {"after": ""}, "栏名"),
    ("process", {"id": "steps"}, "-diagram"),
    ("process", {"box": [64, 192, 300, 392]}, "box"),
    ("tree", {}, "unknown"),
])
def test_bad_data_is_refused_with_a_reason(kind, extra, message):
    base = _data(kind) if kind in diagram_kit.DIAGRAMS else {"type": kind}
    with pytest.raises(DiagramError, match=re.escape(message)):
        diagram_kit.render({**base, **extra}, SWISS)


# ---------------------------------------------------------------- type art


@pytest.mark.parametrize("preset,name", TYPE_CASES)
def test_type_art_is_live_text_and_the_largest_thing(preset, name):
    root = _root(type_kit.render(type_kit.SPECIMENS[name], PRESETS[preset]).svg)
    assert "type-art" in page_visuals.detect_visuals(root)
    texts = [e for e in root.iter() if e.tag.endswith("text")]
    sizes = sorted((float(e.get("font-size")) for e in texts), reverse=True)
    assert sizes[0] >= (72 if name == "vertical" else 200)
    smaller = [s for s in sizes if s != sizes[0]]
    assert sizes[0] >= 2.5 * smaller[0]
    # nothing leaves the page as the engine measures it: it refuses to export text that does
    for e in texts:
        assert float(e.get("y")) + type_kit.DESCENT * float(e.get("font-size")) <= 720


def test_crop_hides_only_the_feet_of_the_word():
    root = _root(type_kit.render(type_kit.SPECIMENS["crop-wide"], SWISS).svg)
    word = next(e for e in root.iter() if e.tag.endswith("text") and e.text == "再出发")
    ground = next(e for e in root.iter() if e.tag.endswith("rect"))
    hidden = (float(word.get("y")) + 0.08 * float(word.get("font-size")) - float(ground.get("y"))) / float(word.get("font-size"))
    assert hidden == pytest.approx(type_kit.CROP, abs=0.01)
    order = [e.tag.rsplit("}")[-1] for e in root[0]]
    assert order.index("rect") > order.index("text")


def test_vertical_columns_run_right_to_left_without_punctuation():
    root = _root(type_kit.render(type_kit.SPECIMENS["vertical"], PRESETS["editorial-magazine"]).svg)
    columns = [e for e in root.iter() if e.tag.endswith("text") and float(e.get("font-size")) >= 72]
    assert ["".join(c.itertext()) for c in columns] == ["一张竹纸", "七十二道手"]
    assert float(columns[0].get("x")) > float(columns[1].get("x"))
    assert type_kit.render(type_kit.SPECIMENS["vertical"], SWISS).warnings


@pytest.mark.parametrize("raw,message", [
    ({"recipe": "crop", "word": "五个汉字了", "text": "x"}, "1–4"),
    ({"recipe": "crop", "word": "快"}, "text"),
    ({"recipe": "contrast", "word": "这个词实在是太长太长了放不下", "text": "一句话"}, "拉不开"),
    ({"recipe": "contrast", "word": "少", "focus": "多", "text": "一句话"}, "focus"),
    ({"recipe": "vertical", "word": "2026年", "text": "一句话"}, "汉字"),
    ({"recipe": "vertical", "word": "甲，乙，丙，丁", "text": "一句话"}, "3 列"),
    ({"recipe": "glyph", "word": "@", "text": "一句话"}, "glyph"),
    ({"recipe": "poster", "word": "快"}, "unknown"),
    ({"recipe": "glyph", "word": "?", "id": "big", "text": "一句话"}, "-type"),
])
def test_type_art_refuses_what_it_cannot_set(raw, message):
    with pytest.raises(DiagramError, match=re.escape(message)):
        type_kit.render(raw, SWISS)


def _codes(body: str) -> list[str]:
    findings: list = []
    deck_lint._check_svg_contrast(_root('<rect width="1280" height="720" fill="#FFFFFF"/>' + body), "01", None, findings)
    return [f.code for f in findings]


def test_contrast_is_read_against_what_is_painted_under_the_text():
    word = '<text x="300" y="310" font-size="40" fill="#FFFFFF">3</text>'
    assert _codes('<circle cx="310" cy="300" r="50" fill="#111111"/>' + word) == []
    assert _codes('<circle cx="310" cy="300" r="50" fill="#EEEEEE"/>' + word) == ["LOW_CONTRAST"]
    assert _codes(word + '<circle cx="310" cy="300" r="50" fill="#111111"/>') == ["LOW_CONTRAST"]  # painted over it


def test_only_small_numbered_squares_are_exempt_from_the_card_count():
    def cards(text: str, side: int) -> int:
        body = f'<rect x="100" y="200" width="{side}" height="{side}" fill="#111111"/><text x="120" y="250" font-size="24">{text}</text>'
        layouts, rects, _size = deck_lint._collect_slide_geometry(_root(body))
        return len(deck_lint._classify_rects(rects, layouts, deck_lint.DEFAULT_LINT_CONFIG)[0])
    assert (cards("03", 80), cards("要点", 80), cards("03", 200)) == (0, 1, 1)


# ---------------------------------------------------------------- whole page: lint, engine, motion, CLI


def _deck(tmp_path: Path, preset: str, svg: str, unit: str, visual: str, headline: str, archetype: str) -> Path:
    deck, style = tmp_path / "deck", PRESETS[preset]
    (deck / "svg_output").mkdir(parents=True)
    units = [{"id": unit, "role": "hero"}]
    if 'id="headline"' in svg:
        units.insert(0, {"id": "headline", "role": "secondary"})
    slide = {
        "id": "01_page", "role": "content", "archetype": archetype, "message": headline, "content": {"headline": headline},
        "hierarchy": [u["id"] for u in units], "density": "breathing", "images": [],
        "visual": {"carrier": visual, "job": headline}, "motion": {"transition": "default", "units": units},
    }
    (deck / "style.json").write_text(json.dumps(style), "utf-8")
    (deck / "storyboard.json").write_text(json.dumps({
        "deck": "x", "canvas": "ppt169", "language": "zh-CN", "motion_language": style["motion_language"], "slides": [slide],
    }), "utf-8")
    (deck / "svg_output" / "01_page.svg").write_text(svg, "utf-8")
    return deck


@pytest.mark.parametrize("preset,kind", CASES)
def test_diagram_pages_pass_lint(tmp_path, preset, kind):
    page = diagram_kit.specimen_page(kind, PRESETS[preset])
    deck = _deck(tmp_path, preset, page, f"{kind}-diagram", "diagram", diagram_kit.SPECIMENS[kind][0], "diagram-topology")
    assert [(f.code, f.message) for f in deck_lint.lint_deck(deck).findings] == []


@pytest.mark.parametrize("preset,name", TYPE_CASES)
def test_type_art_pages_pass_lint(tmp_path, preset, name):
    page, spec = type_kit.specimen_page(name, PRESETS[preset]), type_kit.SPECIMENS[name]
    deck = _deck(tmp_path, preset, page, "type-art", "type-art", spec["text"], "statement")
    assert [(f.code, f.message) for f in deck_lint.lint_deck(deck).findings] == []


@pytest.mark.parametrize("preset", chart_kit.FLAGSHIPS)
def test_pages_pass_the_engine_and_export_as_editable_text(tmp_path, preset):
    deck, style = tmp_path / "d", PRESETS[preset]
    (deck / "svg_output").mkdir(parents=True)
    (deck / "style.json").write_text(json.dumps(style), "utf-8")
    pages = [diagram_kit.specimen_page(k, style) for k in diagram_kit.DIAGRAMS] + [type_kit.specimen_page(n, style) for n in type_kit.SPECIMENS]
    for i, page in enumerate(pages, 1):
        (deck / "svg_output" / f"{i:02d}_p.svg").write_text(page, "utf-8")
    assert engine.main(["quality-check", str(deck), "--stage", "final"]) == 0
    assert engine.main(["export", str(deck)]) == 0

    def leaves(shapes):
        for shape in shapes:
            yield from leaves(shape.shapes) if shape.shape_type == 6 else [shape]

    slides = Presentation(str(next((deck / "exports").glob("d.pptx")))).slides
    for page, slide in zip(pages, slides):
        wanted = "".join("".join(e.itertext()) for e in ET.fromstring(page).iter() if e.tag.endswith("text"))
        found = "".join(s.text_frame.text for s in leaves(slide.shapes) if s.has_text_frame)
        assert sorted(re.sub(r"\s", "", found)) == sorted(re.sub(r"\s", "", wanted))


@pytest.mark.parametrize("kind,parts", [("process", ["n1", "n2", "n3-focus", "n4"]), ("before-after", ["r1", "r3", "r2-focus"]), ("hub", [])])
def test_parts_enter_in_reading_order(tmp_path, kind, parts):
    unit = f"{kind}-diagram"
    page = diagram_kit.specimen_page(kind, SWISS)
    deck = _deck(tmp_path, "swiss-data", page, unit, "diagram", "标题", "diagram-topology")
    board = json.loads((deck / "storyboard.json").read_text("utf-8"))
    plan = {"slides": {"01_page": {"groups": {unit: {"effects": [
        {"effect": "entrance_fade", "duration": 0.6, "delay": 0.0, "trigger": "after-previous", "order": 1}]}}}}}
    assert board["slides"][0]["motion"]["units"][-1]["id"] == unit
    motion = json.loads((chart_kit.SCRIPT_DIR.parent / "references" / "motion" / "apple.json").read_text("utf-8"))
    motion_compile._expand_charts(plan, motion, deck / "svg_output")
    groups = plan["slides"]["01_page"]["groups"]
    assert groups[unit]["effects"][0]["effect"] == "entrance_fade"
    order = sorted((g for g in groups if g != unit), key=lambda g: groups[g]["effects"][0]["delay"])
    assert order == [f"{unit}-{p}" for p in parts]


def test_cli_renders_into_a_page_and_replaces_on_rerun(tmp_path, capsys):
    (tmp_path / "style.json").write_text(json.dumps(SWISS), "utf-8")
    page, data = tmp_path / "p.svg", tmp_path / "d.json"
    page.write_text(diagram_kit.specimen_page("process", SWISS), "utf-8")
    spec = _data("process", id="process-diagram", nodes=_nodes(3), focus="节点乙")
    data.write_text(json.dumps(spec), "utf-8")
    run = ["render", str(data), "--style", str(tmp_path / "style.json"), "--into", str(page)]
    assert diagram_kit.main(run) == 0
    once = page.read_text("utf-8")
    assert diagram_kit.main(run) == 0 and page.read_text("utf-8") == once
    ids = [g.get("id") for g in ET.fromstring(once)]
    assert ids.count("process-diagram") == 1 and len([i for i in ids if i.startswith("process-diagram-n")]) == 3
    assert "门店试点" not in once
    data.write_text(json.dumps({**spec, "nodes": []}), "utf-8")
    assert diagram_kit.main(run) == 2 and "3–6" in capsys.readouterr().err


def test_type_cli_stays_above_the_footer(tmp_path):
    (tmp_path / "style.json").write_text(json.dumps(SWISS), "utf-8")
    page, data = tmp_path / "p.svg", tmp_path / "d.json"
    page.write_text(chart_kit.sample_page("x", "", SWISS, "页脚"), "utf-8")
    data.write_text(json.dumps({**type_kit.SPECIMENS["glyph-question"], "id": "ask-type"}), "utf-8")
    run = ["render", str(data), "--style", str(tmp_path / "style.json"), "--into", str(page)]
    assert type_kit.main(run) == 0 and type_kit.main(run) == 0
    groups = [g for g in ET.fromstring(page.read_text("utf-8")) if g.get("id") == "ask-type"]
    assert len(groups) == 1
    _x, y, _w, h = map(float, groups[0].get("data-pptx-bounds").split())
    assert y + h <= 624


def test_authoring_brief_points_to_the_toolkits():
    def brief(carrier):
        return "\n".join(engine._copy_spec_lines({"id": "03_x", "visual": {"carrier": carrier, "job": "x"}}))
    assert "diagram_kit.py" in brief("diagram") and "diagrams/03_x.json" in brief("diagram")
    assert "type_kit.py" in brief("type-art") and "_kit" not in brief("table")
