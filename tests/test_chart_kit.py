"""M13 PR H: chart toolkit — honest geometry, legible labels, clean lint."""

from __future__ import annotations

import itertools
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import chart_kit
import deck_lint
import engine
import page_visuals
from chart_kit import ChartError

PRESETS = {name: json.loads((chart_kit.PRESET_DIR / f"{name}.json").read_text("utf-8")) for name in chart_kit.FLAGSHIPS}
SWISS = PRESETS["swiss-data"]
CASES = list(itertools.product(chart_kit.FLAGSHIPS, chart_kit.CHARTS))


def _data(kind: str, **extra) -> dict:
    return {**chart_kit.SPECIMENS[kind][1], "type": kind, "box": [64, 176, 1152, 400], **extra}


def _simple(kind: str, values, categories=None, **extra) -> dict:
    categories = categories or [f"项{i}" for i in range(len(values))]
    return {"type": kind, "categories": categories, "series": [{"name": "值", "values": values}],
            "focus": categories[-1], **extra}


def _root(svg: str) -> ET.Element:
    return ET.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">{svg}</svg>')


# ---------------------------------------------------------------- geometry is proportional to value


@pytest.mark.parametrize("preset", chart_kit.FLAGSHIPS)
@pytest.mark.parametrize("kind,side", [("bar", "width"), ("column", "height"), ("waterfall", "height"), ("stacked", "width")])
def test_lengths_are_proportional_to_values(preset, kind, side):
    marks = chart_kit.render(_data(kind), PRESETS[preset]).marks
    ratios = [getattr(m, side) / abs(m.value) for m in marks]
    assert max(ratios) == pytest.approx(min(ratios), rel=1e-6)
    # and the rounding in the written SVG stays below a tenth of a pixel
    rects = [e for e in _root(chart_kit.render(_data(kind), PRESETS[preset]).svg).iter() if e.tag.endswith("rect")]
    assert len(rects) == len(marks)
    for element, mark in zip(rects, marks):
        assert float(element.get(side)) == pytest.approx(getattr(mark, side), abs=0.051)


@pytest.mark.parametrize("kind,axis", [("line", "y"), ("slope", "y"), ("dumbbell", "x")])
def test_positions_are_linear_in_value(kind, axis):
    marks = chart_kit.render(_data(kind), SWISS).marks
    low, high = min(marks, key=lambda m: m.value), max(marks, key=lambda m: m.value)
    slope = (getattr(high, axis) - getattr(low, axis)) / (high.value - low.value)
    for mark in marks:
        assert getattr(mark, axis) == pytest.approx(getattr(low, axis) + slope * (mark.value - low.value), abs=1e-6)


@pytest.mark.parametrize("kind,side", [("bar", "width"), ("column", "height")])
def test_negative_values_grow_the_other_way_at_the_same_scale(kind, side):
    marks = chart_kit.render(_simple(kind, ["40", "-20", "10"]), SWISS).marks
    assert [round(getattr(m, side) / getattr(marks[2], side), 3) for m in marks] == [4, 2, 1]
    if kind == "bar":
        assert marks[1].x + marks[1].width == pytest.approx(marks[0].x)
    else:
        assert marks[1].y == pytest.approx(marks[0].y + marks[0].height)


def test_length_charts_refuse_a_cut_axis_and_position_charts_say_so():
    for kind in ("bar", "column", "waterfall", "stacked"):
        with pytest.raises(ChartError, match="start at 0"):
            chart_kit.render(_data(kind, axis_min="10"), SWISS)
    assert "纵轴从 30 起" in chart_kit.render(_data("slope"), SWISS).svg
    assert "横轴从 3 起" in chart_kit.render(_data("dumbbell", axis_min="3"), SWISS).svg
    with pytest.raises(ChartError, match="hides values"):
        chart_kit.render(_data("slope", axis_min="60"), SWISS)
    with pytest.raises(ChartError, match="area"):
        chart_kit.render(_data("line", axis_min="10"), SWISS)


# ---------------------------------------------------------------- labels


@pytest.mark.parametrize("preset,kind", CASES)
def test_labels_stay_in_the_box_and_do_not_overlap(preset, kind):
    x, y, w, h = _data(kind)["box"]
    lines = page_visuals.text_lines(_root(chart_kit.render(_data(kind), PRESETS[preset]).svg))
    assert lines
    for line in lines:
        assert x - 1 <= line.left and line.right <= x + w + 1, line
        assert y - 1 <= line.top and line.bottom <= y + h + 1, line
    for a, b in itertools.combinations(lines, 2):
        overlap_x = min(a.right, b.right) - max(a.left, b.left)
        overlap_y = min(a.bottom, b.bottom) - max(a.top, b.top)
        assert overlap_x <= 1 or overlap_y <= 0.25 * min(a.size, b.size), (a, b)


@pytest.mark.parametrize("kind", chart_kit.CHARTS)
def test_source_spelling_is_kept(kind):
    data = _data(kind)
    texts = "|".join(e.text or "" for e in _root(chart_kit.render(data, SWISS).svg).iter() if e.tag.endswith("text"))
    if kind == "line":  # every point is drawn, only start / peak / end / callout are labelled
        expected = ["24%", "31%", "41%", "19%"]
    elif kind == "small-multiples":
        expected = [str(s["values"][-1]) for s in data["series"]]
    else:
        expected = [str(v) for s in data["series"] for v in s["values"]]
    for value in expected:
        assert value in texts


def test_close_line_ends_are_moved_apart():
    data = {"type": "line", "focus": "甲", "categories": ["1 月", "2 月", "3 月"],
            "series": [{"name": n, "values": [v, v, 50 + i * 0.2]} for i, (n, v) in enumerate([("甲", 10), ("乙", 20), ("丙", 30), ("丁", 40)])]}
    lines = [t for t in page_visuals.text_lines(_root(chart_kit.render(data, SWISS).svg)) if t.text[0] in "甲乙丙丁"]
    centers = sorted((t.top + t.bottom) / 2 for t in lines)
    assert len(centers) == 4 and min(b - a for a, b in zip(centers, centers[1:])) >= 22


def test_spread_moves_little_and_keeps_order():
    assert chart_kit.spread([10, 100], [20, 20], 0, 200) == [10, 100]
    placed = chart_kit.spread([50, 52, 51], [20, 20, 20], 0, 200, gap=5)
    assert placed[0] < placed[2] < placed[1] and placed[2] == pytest.approx(51)
    assert min(chart_kit.spread([0, 0], [20, 20], 0, 200)) == 10
    with pytest.raises(ChartError):
        chart_kit.spread([0, 0, 0], [50, 50, 50], 0, 100)


def test_label_of_a_thin_part_moves_below_the_bar():
    parts = [("会议", "52%"), ("写作", "40%"), ("评审", "5%"), ("其他", "3%")]
    data = {"type": "stacked", "focus": "会议", "categories": ["本周"], "title": "时间去向", "box": [64, 192, 1152, 392],
            "series": [{"name": n, "values": [v]} for n, v in parts]}
    chart = chart_kit.render(data, SWISS)
    lines = {t.text: t for t in page_visuals.text_lines(_root(chart.svg))}
    bar = chart.marks[0]
    assert lines["3%"].top >= bar.y + bar.height
    assert bar.y < lines["5%"].top < bar.y + bar.height


def test_missing_value_breaks_the_line():
    svg = chart_kit.render(_simple("line", [1, 2, None, 4, 5], focus="值"), SWISS).svg
    assert svg.count('fill="none"') == 2
    with pytest.raises(ChartError, match="missing value"):
        chart_kit.render(_simple("bar", [1, None]), SWISS)


# ---------------------------------------------------------------- one focus, style rules


@pytest.mark.parametrize("preset,kind", CASES)
def test_svg_follows_the_authoring_rules(preset, kind):
    style = PRESETS[preset]
    svg = chart_kit.render(_data(kind), style).svg
    root = _root(svg)
    for banned in ("<style", "class=", "mask", "data-pptx-role", "font-variant", "rgba(", "filter"):
        assert banned not in svg
    assert ("Gradient" in svg) == (preset == "cn-launch-stage" and kind in {"bar", "column", "waterfall"})
    for element in root.iter():
        if element.tag.endswith("text"):
            assert float(element.get("font-size")) >= 18
        for name in ("fill", "stroke"):
            value = element.get(name)
            assert value is None or value == "none" or value.startswith("url(#") or value == value.upper()
        if preset in {"editorial-magazine", "swiss-data"}:
            assert element.get("rx") is None


@pytest.mark.parametrize("preset,kind", CASES)
def test_only_the_focus_uses_the_accent(preset, kind):
    theme = chart_kit.build_theme(PRESETS[preset])
    data = _data(kind)
    names = {data["focus"], *(f"{data['focus']}/{s['name']}" for s in data["series"]),
             *(f"{c}/{data['focus']}" for c in data["categories"])}
    chart = chart_kit.render(data, PRESETS[preset])
    drawn = [e for e in _root(chart.svg).iter() if e.tag.rsplit("}")[-1] in {"rect", "circle"}]
    accented = {m.name for m, e in zip(chart.marks, drawn) if e.get("fill") in {theme.accent, theme.accent_line, "url(#chart-accent)"}}
    assert accented and accented <= names


def test_recoloured_style_keeps_no_preset_hue():
    style = json.loads(json.dumps(PRESETS["cn-launch-stage"]))
    style["palette"]["accent"] = "#FF8800"
    svg = chart_kit.render(_data("bar"), style).svg
    assert "#FF8800" in svg and "#22D3EE" not in svg and "Gradient" not in svg


def test_warnings_for_missing_focus_and_too_many_items():
    data = _data("bar")
    data.pop("focus")
    assert any("focus" in w for w in chart_kit.render(data, SWISS).warnings)
    assert any("at most 4" in w for w in chart_kit.render(_simple("bar", [5, 4, 3, 2, 1]), PRESETS["cn-launch-stage"]).warnings)


# ---------------------------------------------------------------- dishonest or unreadable data is refused


@pytest.mark.parametrize("raw,message", [
    (_simple("pie", [1, 2]), "unknown chart type"),
    (_simple("bar", [1, 2], id="sales"), "-chart"),
    (_simple("bar", [1, 2], focus="没有"), "neither"),
    (_simple("bar", ["很多", 2]), "no number"),
    (_simple("bar", list(range(1, 13))), "up to 10"),
    (_simple("line", [1, 2]), "at least 3"),
    (_data("waterfall", series=[{"name": "毛利", "values": ["620", "+180", "+95", "-210", "-45", "700"]}]), "add up to 640"),
    (_data("stacked", categories=["a"], focus="x", series=[{"name": "x", "values": ["40%"]}, {"name": "y", "values": ["40%"]}]), "not 100%"),
    (_data("column", categories=["特别特别长的季度名称一二三四五六", "Q2", "Q3", "Q4"], focus="Q4"), "do not fit"),
])
def test_bad_data_is_refused_with_a_reason(raw, message):
    with pytest.raises(ChartError, match=message):
        chart_kit.render(raw, SWISS)


# ---------------------------------------------------------------- suggest


def _series(*rows):
    return [{"name": f"s{i}", "values": row} for i, row in enumerate(rows)]


@pytest.mark.parametrize("raw,expected", [
    (_data("waterfall"), "waterfall"),
    ({"categories": ["去年", "今年"], "series": _series([1, 2], [3, 4])}, "slope"),
    ({"categories": ["1 月", "2 月", "3 月"], "series": _series([1, 2, 3])}, "line"),
    ({"categories": ["2023", "2024", "2025"], "series": _series(*[[1, 2, 3]] * 5)}, "small-multiples"),
    ({"categories": ["甲", "乙"], "series": _series(["60%", "30%"], ["40%", "70%"])}, "stacked"),
    ({"categories": ["甲", "乙", "丙"], "series": _series([1, 2, 3], [2, 3, 4])}, "dumbbell"),
    ({"categories": ["小程序自提订单", "堂食"], "series": _series([1, 2])}, "bar"),
    ({"categories": ["甲", "乙"], "series": _series([1, 2])}, "column"),
])
def test_suggest(raw, expected):
    ranked = chart_kit.suggest(raw)
    assert len(ranked) == 2 and ranked[0][0] == expected
    assert all(kind in chart_kit.CHARTS and reason for kind, reason in ranked)


# ---------------------------------------------------------------- whole page: lint, engine, CLI


def _deck(tmp_path: Path, preset: str, kind: str) -> Path:
    deck = tmp_path / "deck"
    (deck / "svg_output").mkdir(parents=True)
    style = PRESETS[preset]
    headline = chart_kit.SPECIMENS[kind][0]
    chart_id = f"{kind}-chart"
    slide = {
        "id": "01_chart", "role": "content", "archetype": "data-spotlight", "message": headline,
        "content": {"headline": headline}, "hierarchy": ["headline", chart_id], "density": "breathing", "images": [],
        "visual": {"carrier": "chart", "job": headline},
        "motion": {"transition": "default", "units": [{"id": "headline", "role": "secondary"}, {"id": chart_id, "role": "hero"}]},
    }
    (deck / "style.json").write_text(json.dumps(style), "utf-8")
    (deck / "storyboard.json").write_text(json.dumps({
        "deck": "chart", "canvas": "ppt169", "language": "zh-CN", "motion_language": style["motion_language"], "slides": [slide],
    }), "utf-8")
    (deck / "svg_output" / "01_chart.svg").write_text(chart_kit.specimen_page(kind, style), "utf-8")
    return deck


@pytest.mark.parametrize("preset,kind", CASES)
def test_specimen_pages_pass_lint_without_warnings(tmp_path, preset, kind):
    findings = deck_lint.lint_deck(_deck(tmp_path, preset, kind)).findings
    assert [(f.code, f.message) for f in findings] == []


def test_specimens_pass_the_engine_quality_check(tmp_path):
    chart_kit.write_specimens(tmp_path)
    for preset in chart_kit.FLAGSHIPS:
        assert engine.main(["quality-check", str(tmp_path / preset), "--stage", "early"]) == 0
        report = (tmp_path / preset / "validation" / "svg_quality_early_report.json").read_text("utf-8")
        assert "data-pptx-bounds on the" not in report


def test_cards_in_a_chart_group_still_count_as_cards():
    def cards(gap: float) -> int:
        body = "".join(
            f'<rect x="{100 + i * (200 + gap)}" y="200" width="200" height="120" fill="#F4F4F5"/>'
            f'<text x="{120 + i * (200 + gap)}" y="265" font-size="22" fill="#0F0F10">内容</text>'
            for i in range(4)
        )
        layouts, rects, _size = deck_lint._collect_slide_geometry(_root(f'<g id="x-chart">{body}</g>'))
        return len(deck_lint._classify_rects(rects, layouts, deck_lint.DEFAULT_LINT_CONFIG)[0])

    assert cards(gap=16) == 4
    assert cards(gap=0) == 0


def test_cli_renders_into_a_page_and_replaces_on_rerun(tmp_path, capsys):
    deck = _deck(tmp_path, "swiss-data", "bar")
    page = deck / "svg_output" / "01_chart.svg"
    data = tmp_path / "data.json"
    data.write_text(json.dumps(_data("bar", id="bar-chart", title="换过的标题")), "utf-8")
    args = ["render", str(data), "--style", str(deck / "style.json"), "--into", str(page)]
    assert chart_kit.main(args) == 0
    once = page.read_text("utf-8")
    assert chart_kit.main(args) == 0
    assert page.read_text("utf-8") == once
    ids = [e.get("id") for e in ET.fromstring(once)]
    assert [i for i in ids if not i.startswith("bar-chart-r")] == ["bg", "headline", "bar-chart", "footer"] and "换过的标题" in once
    data.write_text(json.dumps(_data("bar", id="new-chart")), "utf-8")
    assert chart_kit.main(args) == 0
    assert [e.get("id") for e in ET.fromstring(page.read_text("utf-8"))][-1] == "footer"
    capsys.readouterr()
    assert chart_kit.main(["suggest-charts", str(data)]) == 0
    assert capsys.readouterr().out.startswith("1. ")
    data.write_text(json.dumps(_simple("pie", [1])), "utf-8")
    assert chart_kit.main(args) == 2


def test_axis_start_note_is_not_a_fact():
    slide = {"id": "01"}
    def missing(text: str) -> int:
        findings: list = []
        root = _root(f'<g id="chart"><text x="10" y="40" font-size="22">{text}</text></g>')
        deck_lint._check_fact_trace(root, slide, set(), deck_lint.DEFAULT_LINT_CONFIG, findings)
        return len(findings)
    assert missing("纵轴从 30 起") == 0
    assert missing("纵轴从 30 起，涨了 45%") == 1


def test_authoring_brief_points_chart_pages_to_the_toolkit():
    lines = "\n".join(engine._copy_spec_lines({"id": "03_x", "visual": {"carrier": "chart", "job": "看差距"}}))
    assert "chart_kit.py" in lines and "charts/03_x.json" in lines
    assert "chart_kit" not in "\n".join(engine._copy_spec_lines({"id": "03_x", "visual": {"carrier": "table", "job": "x"}}))


@pytest.mark.parametrize(
    ("values", "extra", "ok"),
    [
        (["1.1 万", "5,400"], {}, False),
        (["1.86 亿", "9,000 万"], {}, False),
        (["11,000", "5,400"], {}, True),
        (["1.1 万", "0.54 万"], {"axis_min": "0"}, True),
        (["1.1 万", "0"], {}, True),
        (["6,350", "3,410"], {"target": {"value": "1 万"}}, False),
    ],
)
def test_mixed_units_are_refused_instead_of_drawn_wrong(values, extra, ok) -> None:
    raw = {"type": "slope", "categories": ["改版前", "改版后"], "series": [{"name": "打卡", "values": values}], **extra}
    for use in (chart_kit.load_data, chart_kit.suggest):
        if ok:
            use(raw)
        else:
            with pytest.raises(chart_kit.ChartError, match="different units"):
                use(raw)
