"""`engine.py export --native-charts`: charts whose data can be edited in PowerPoint (M13 PR I)."""

from __future__ import annotations

import io
import json
import re
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill" / "deck-designer" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import chart_kit  # noqa: E402
import chart_native  # noqa: E402
import engine  # noqa: E402
import fonts  # noqa: E402
import motion_plan  # noqa: E402

EMU = 9525
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
CONVERTIBLE = {"bar", "column", "line", "slope", "stacked", "small-multiples"}


def shapes(items):
    for shape in items:
        if shape.shape_type == 6:
            yield from shapes(shape.shapes)
        else:
            yield shape


@pytest.fixture(scope="module")
def deck(tmp_path_factory):
    out = tmp_path_factory.mktemp("specimens")
    chart_kit.write_specimens(out)
    return out / "swiss-data"


@pytest.fixture(scope="module")
def exported(deck):
    before = {p.name: p.read_bytes() for p in (deck / "svg_output").iterdir()}
    report = engine.export_deck(deck, native_charts=True, embed_fonts=False, return_report=True)
    assert {p.name: p.read_bytes() for p in (deck / "svg_output").iterdir()} == before, "the deck's own pages changed"
    return report


@pytest.fixture(scope="module")
def charts(exported):
    from pptx import Presentation

    found = {}
    for slide in Presentation(exported["pptx"]).slides:
        for shape in shapes(slide.shapes):
            if shape.has_chart:
                found[shape.name.split(" ", 1)[1]] = shape
    return found


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("6,350", "#,##0"), ("41.0", "0.0"), ("27%", '0"%"'), ("+31.5%", '+0.0"%";-0.0"%"'), ("-6.8%", '0.0"%"'),
        ("¥1,200.5", '"¥"#,##0.0;"¥"-#,##0.0'), ("−3", '0;"−"0'), ("40 小时", '0" 小时"'),
    ],
)
def test_number_format_keeps_the_written_form(text, code):
    assert chart_native.number_format(chart_kit.parse_value(text)) == code


def test_report_names_every_chart(exported):
    report = exported["native_charts"]
    assert Path(exported["pptx"]).name == "swiss-data_native_charts.pptx"
    assert {row["type"] for row in report["converted"]} == CONVERTIBLE
    assert {row["chart"] for row in report["kept"]} == {"dumbbell-chart", "waterfall-chart"}
    assert all(row["reason"] for row in report["kept"])
    bar = next(row for row in report["converted"] if row["type"] == "bar")
    assert "+31.5%" in bar["manual"]


def test_chart_and_workbook_hold_the_source_numbers(charts):
    from openpyxl import load_workbook

    for kind in CONVERTIBLE - {"small-multiples"}:
        raw = chart_kit.SPECIMENS[kind][1]
        chart = charts[f"{kind}-chart"].chart
        want = {s["name"]: [chart_kit.parse_value(v).number for v in s["values"]] for s in raw["series"]}
        assert list(chart.plots[0].categories) == raw["categories"]
        assert {s.name: list(s.values) for s in chart.plots[0].series} == want
        sheet = load_workbook(io.BytesIO(chart.part.chart_workbook.xlsx_part.blob)).active
        rows = list(sheet.iter_rows(values_only=True))
        assert [row[0] for row in rows[1:]] == raw["categories"]
        assert {name: [row[i] for row in rows[1:]] for i, name in enumerate(rows[0]) if i} == want
    panels = [name for name in charts if name.startswith("small-multiples-chart-p")]
    assert len(panels) == len(chart_kit.SPECIMENS["small-multiples"][1]["series"])


def test_plot_area_sits_where_the_shape_version_draws(deck, charts):
    """Static parts (note column, reference line) only line up when the plot area is exact."""
    style = json.loads((deck / "style.json").read_text())
    for kind in CONVERTIBLE:
        for native in chart_kit.render(chart_kit.specimen_data(kind, style), style).natives:
            shape = charts[native["id"]]
            layout = shape.chart._chartSpace.find(f".//{C}plotArea/{C}layout/{C}manualLayout")
            x, y, w, h = (float(layout.find(f"{C}{key}").get("val")) for key in "xywh")
            got = (shape.left + x * shape.width, shape.top + y * shape.height, w * shape.width, h * shape.height)
            assert [round(v / EMU, 1) for v in got] == pytest.approx([round(v, 1) for v in native["plot"]], abs=0.3), native["id"]


def test_columns_reach_the_reference_line_only_when_they_should(deck, charts):
    """With a drawn target line the axis is fixed, so 33.6 passes the line at 30 and 24.1 does not."""
    axis = charts["column-chart"].chart.value_axis
    style = json.loads((deck / "style.json").read_text())
    rendered = chart_kit.render(chart_kit.specimen_data("column", style), style)
    _x, y, _w, h = rendered.natives[0]["plot"]
    line = next(float(m) for part in rendered.chrome if (m := (re.search(r'y1="([\d.]+)"', part) or [None, None])[1]))
    assert (y + h - line) / h * axis.maximum_scale == pytest.approx(30, abs=0.1)


def test_axes_of_lengths_start_at_zero(charts):
    for name in ("bar-chart", "column-chart"):
        assert charts[name].chart.value_axis.minimum_scale == 0


def test_axis_without_static_parts_can_grow_with_new_data(charts):
    assert charts["bar-chart"].chart.value_axis.maximum_scale is None


def test_panels_share_one_scale(charts):
    scales = {(s.chart.value_axis.minimum_scale, s.chart.value_axis.maximum_scale)
              for name, s in charts.items() if name.startswith("small-multiples")}
    assert len(scales) == 1


def test_line_labels_get_their_side_and_series_name(charts):
    space = charts["line-chart"].chart._chartSpace
    label = next(l for l in space.iter(f"{C}dLbl") if l.find(f"{C}separator") is not None)
    assert label.find(f"{C}dLblPos").get("val") == "r"
    assert label.find(f"{C}showSerName").get("val") == "1"
    assert label[-1].tag == f"{C}separator"
    sides = {l.find(f"{C}dLblPos").get("val") for l in charts["slope-chart"].chart._chartSpace.iter(f"{C}dLbl")
             if l.find(f"{C}dLblPos") is not None}
    assert sides == {"l", "r"}


def test_focus_keeps_the_accent(deck, charts):
    accent = json.loads((deck / "style.json").read_text())["palette"]["accent"].lstrip("#").upper()
    raw = chart_kit.SPECIMENS["bar"][1]
    points = charts["bar-chart"].chart._chartSpace.findall(f".//{C}dPt")
    colored = [int(p.find(f"{C}idx").get("val")) for p in points if accent in {e.get("val") for e in p.iter()}]
    assert colored == [raw["categories"].index(raw["focus"])]


@pytest.fixture
def small(tmp_path, deck):
    """One page with a bar chart, free to be broken."""
    target = tmp_path / "small"
    for part in ("svg_output", "charts"):
        (target / part).mkdir(parents=True)
        source = next((deck / part).glob("01_*"))
        (target / part / source.name).write_bytes(source.read_bytes())
    (target / "style.json").write_bytes((deck / "style.json").read_bytes())
    return target


def test_changed_data_is_not_exported_over_an_old_drawing(small):
    path = next((small / "charts").iterdir())
    path.write_text(path.read_text().replace("8,120", "9,999"))
    report = chart_native.convert_deck(small)
    assert not report.converted and "不一致" in report.kept[0]["reason"]


def test_hand_drawn_chart_is_kept_with_a_reason(small):
    next((small / "charts").iterdir()).unlink()
    report = chart_native.convert_deck(small)
    assert not report.converted and "没有数据文件" in report.kept[0]["reason"]


def test_broken_data_file_is_reported(small):
    path = next((small / "charts").iterdir())
    raw = json.loads(path.read_text())
    raw["series"][0]["values"].pop()
    path.write_text(json.dumps(raw))
    assert "画不出来" in chart_native.convert_deck(small).kept[0]["reason"]


def test_chart_text_is_in_the_font_subset_and_rewritten(exported):
    text = fonts.extract_pptx_text(Path(exported["pptx"]))
    assert "企业团购" in text and "合作渠道" in text and "−" in text
    with zipfile.ZipFile(exported["pptx"]) as package:
        part = next(n for n in package.namelist() if re.fullmatch(r"ppt/charts/chart\d+\.xml", n))
        updated, count = fonts._rewrite_slide_fonts(package.read(part), {"segoe ui": "Inter", "arial": "Inter"}, {"microsoft yahei": "Noto Sans SC"})
    assert b'xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"' in updated
    assert count == 0 or b"Segoe UI" not in updated


def test_motion_check_ignores_the_editable_copy(tmp_path):
    (tmp_path / "exports").mkdir()
    (tmp_path / "exports" / "deck_native_charts.pptx").write_bytes(b"")
    (tmp_path / "animations.json").write_text("{}")
    (tmp_path / "storyboard.json").write_text("{}")
    with pytest.raises(ValueError, match="no PPTX"):
        motion_plan.verify(tmp_path)
