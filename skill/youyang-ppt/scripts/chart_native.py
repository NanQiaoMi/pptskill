#!/usr/bin/env python3
"""Turn chart_kit charts into charts PowerPoint can edit ("Edit Data"), for one export.

The pages in ``svg_output/`` are never touched: ``engine.py export --native-charts`` works on a
temporary copy of the deck. A chart is converted only when the page still shows exactly what its
``charts/*.json`` draws, so the numbers in the workbook are the numbers on the page. What a
PowerPoint chart cannot hold (title, note column, reference line, callout) stays beside it as
ordinary text and shapes, and the report says so.
"""

from __future__ import annotations

import json
import posixpath
import re
import shutil
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

import chart_kit

SUFFIX = "_native_charts"
_SKIP = shutil.ignore_patterns("exports", "backup", "snapshots", "preview", "validation", "live_preview", ".*")
_UNSUPPORTED = {
    "dumbbell": "PowerPoint 没有哑铃图",
    "waterfall": "PowerPoint 的瀑布图不能把数值标签绑定到数据，改数据后图和标签会对不上",
}
_SIDES = {"left": "l", "right": "r", "above": "t", "below": "b"}  # the engine only writes "above" for lines
_C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


@dataclass
class Report:
    converted: list[dict[str, Any]] = field(default_factory=list)  # slide, chart, type, frames, manual, lost
    kept: list[dict[str, str]] = field(default_factory=list)  # slide, chart, reason
    # native object name -> {(series, point): (side, show the series name)}
    label_fixes: dict[str, dict[tuple[int, int], tuple[str, bool]]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"converted": self.converted, "kept": self.kept}


def number_format(value: chart_kit.Value) -> str:
    """The Excel format that shows this number as the source wrote it: `+31.5%` -> `+0.0"%";-0.0"%"`."""
    match = chart_kit._VALUE_RE.search(value.label)
    assert match is not None
    digits = match.group(0).replace(" ", "")
    decimals = len(digits.partition(".")[2])
    core = ("#,##0" if "," in digits else "0") + ("." + "0" * decimals if decimals else "")

    def literal(text: str) -> str:
        return '"' + text.replace('"', "”") + '"' if text else ""

    before, after = literal(value.label[: match.start()]), literal(value.label[match.end():])
    minus = '"−"' if "−" in digits else "-"
    if digits.startswith("+"):
        return f"{before}+{core}{after};{before}{minus}{core}{after}"
    if before or minus != "-":  # a bare format would put the sign in front of the prefix
        return f"{before}{core}{after};{before}{minus}{core}{after}"
    return core + after


def _box(values: tuple[float, ...]) -> dict[str, float]:
    return {key: round(value, 2) for key, value in zip(("x", "y", "width", "height"), values)}


def _labels(series: dict[str, Any], theme: chart_kit.Theme) -> dict[str, Any] | None:
    points = []
    for index, label in sorted(series["labels"].items()):
        point: dict[str, Any] = {
            "idx": index, "number_format": number_format(label["value"]), "font_size": label["size"],
            "font_family": theme.number_font, "bold": label["bold"], "color": label["color"], "show_value": True,
        }
        if label.get("series_name"):
            point["show_series"] = True
        # Sides the engine has no word for are written by fix_labels() after the export.
        point["position"] = "above" if label["position"] in _SIDES else label["position"]
        points.append(point)
    if not points:
        return None
    shown = {point["idx"] for point in points}
    points += [{"idx": i, "delete": True} for i in range(len(series["values"])) if i not in shown]
    first = points[0]
    # The series-wide format also covers rows the user adds later in the data sheet.
    return {**{k: v for k, v in first.items() if k not in {"idx", "show_series"}}, "points": sorted(points, key=lambda p: p["idx"])}


def payload(native: dict[str, Any], theme: chart_kit.Theme, name: str) -> dict[str, Any]:
    kind = native["kind"]
    series = []
    for index, item in enumerate(native["series"]):
        row: dict[str, Any] = {
            "name": item["name"] or ("数值" if len(native["series"]) == 1 else f"系列 {index + 1}"),
            "values": [None if value is None else value.number for value in item["values"]],
        }
        if item.get("point_colors"):
            row["point_colors"] = item["point_colors"]
        if item.get("line_width"):
            row |= {"line_width": item["line_width"], "marker_size": 10}
        labels = _labels(item, theme)
        if labels:
            row["data_labels"] = labels
        series.append(row)
    value_axis: dict[str, Any] = {"visible": False, "label_position": "none", "major_gridlines": bool(native.get("major_unit"))}
    for key in ("minimum", "maximum", "major_unit"):
        if native.get(key) is not None:
            value_axis[key] = round(native[key], 6)
    if kind == "line":
        value_axis["cross_between"] = "mid_category"
    category_axis: dict[str, Any] = {
        "label_position": "none" if native.get("hide_categories") else "next_to" if native.get("categories_on_top") else "low",
        "font_size": chart_kit.LABEL, "font_family": theme.body_font, "color": theme.muted,
    }
    if native.get("categories_on_top"):
        category_axis["position"] = "top"
    result: dict[str, Any] = {
        "name": name, "type": {"stacked": "bar"}.get(kind, kind), "lang": "zh-CN",
        **_box(native["frame"]), "plot_area": _box(native["plot"]),
        "categories": native["categories"], "series": series, "show_value_axis_labels": False,
        "axes": {"category": category_axis, "value": value_axis},
        "style": {
            "colors": [item["color"] for item in native["series"]], "font_family": theme.body_font, "font_size": chart_kit.LABEL,
            "text_color": theme.text, "axis_color": native["axis_color"], "grid_color": theme.rule,
        },
    }
    if kind == "stacked":
        result["grouping"] = "percentStacked"
    if kind == "line":
        result["line_style"] = "line"
    if native.get("gap") is not None:
        result["gap_width"] = max(0, min(500, round(100 * native["gap"])))
    return result


def _group(group_id: str, box: tuple[float, ...], body: str, attributes: str = "") -> str:
    bounds = " ".join(chart_kit._n(v) for v in box)
    return f'<g id="{group_id}" data-pptx-bounds="{bounds}"{attributes}>\n    {body}\n  </g>'


def convert(raw: dict[str, Any], chart: chart_kit.Chart, theme: chart_kit.Theme, slide: str, report: Report) -> str:
    """The SVG that replaces ``chart.svg`` in the temporary copy."""
    chart_id = str(raw.get("id") or "chart")
    groups = []
    for native in chart.natives:
        name = f"{slide} {native['id']}"
        data = escape(json.dumps(payload(native, theme, name), ensure_ascii=False))
        # Shown only if the engine ever skips the replacement; the JSON is the source here.
        x, y, w, h = native["plot"]
        preview = f'<rect x="{chart_kit._n(x)}" y="{chart_kit._n(y)}" width="{chart_kit._n(w)}" height="{chart_kit._n(h)}" fill="{theme.context}"/>'
        groups.append(_group(
            native["id"] if native["id"] != chart_id else f"{chart_id}-data", native["frame"], f'<metadata type="application/json">{data}</metadata>\n    {preview}',
            ' data-pptx-replace-with="chart" data-pptx-native-authority="json"',
        ))
        fixes = {
            (row, index): (_SIDES[label["position"]], bool(label.get("series_name")))
            for row, item in enumerate(native["series"])
            for index, label in item["labels"].items()
            if label["position"] in _SIDES
        }
        if fixes:
            report.label_fixes[name] = fixes
    title = str(raw.get("title") or "")
    report.converted.append({
        "slide": slide, "chart": chart_id, "type": raw["type"], "frames": len(chart.natives),
        "manual": [text for text in dict.fromkeys(chart.chrome_texts) if text != title and re.search(r"\d", text)]
        + (["参考线的位置"] if raw.get("target") or raw.get("average") else []),
        "lost": sorted({text for native in chart.natives for text in native.get("lost", [])}),
    })
    # One group under the chart's own id: the storyboard animates that id, and the text beside the
    # chart must arrive with it.
    box = tuple(float(v) for v in raw.get("box") or [64, 176, 1152, 400])
    return _group(chart_id, box, "\n    ".join([*groups, *chart.chrome]))


def convert_deck(deck: Path) -> Report:
    """Rewrite the pages of a (temporary) deck copy; see the module docstring."""
    report = Report()
    style = json.loads((deck / "style.json").read_text(encoding="utf-8"))
    theme = chart_kit.build_theme(style)
    specs: dict[str, list[tuple[str, dict[str, Any], chart_kit.Chart | None, str]]] = {}
    for path in sorted((deck / "charts").glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            chart_id = str(raw.get("id") or "chart")
        except (json.JSONDecodeError, AttributeError):
            continue
        try:
            specs.setdefault(chart_id, []).append((path.name, raw, chart_kit.render(raw, style), ""))
        except (chart_kit.ChartError, KeyError, TypeError, ValueError) as exc:
            specs.setdefault(chart_id, []).append((path.name, raw, None, str(exc)))
    for page in sorted((deck / "svg_output").glob("*.svg")):
        text = page.read_text(encoding="utf-8")
        original = text
        for chart_id in re.findall(r'<g\b[^>]*?\bid="(chart|[a-z][a-z0-9-]*-chart)"', original):
            known = specs.get(chart_id, [])
            match = next(((raw, chart) for _, raw, chart, _ in known if chart and chart.svg in text), None)
            if match and match[1].natives:
                text = text.replace(match[1].svg, convert(match[0], match[1], theme, page.stem, report))
                continue
            if match:
                reason = _UNSUPPORTED[match[0]["type"]]
            elif not known:
                reason = "没有数据文件（不是 chart_kit 画的）"
            elif all(chart is None for _, _, chart, _ in known):
                reason = f"charts/{known[0][0]} 画不出来：{known[0][3]}"
            else:
                names = "、".join(f"charts/{name}" for name, *_ in known)
                reason = f"页面上的图和 {names} 画出来的不一致；先重跑 chart_kit.py render"
            report.kept.append({"slide": page.stem, "chart": chart_id, "reason": reason})
        if text != original:
            page.write_text(text, encoding="utf-8")
    return report


def stage(deck: Path, target: Path) -> Report:
    """Copy the deck to ``target``, convert its charts and plan the animations again for them."""
    import motion_compile  # noqa: PLC0415 - heavy

    shutil.copytree(deck, target, ignore=_SKIP)
    (target / "exports").mkdir()
    report = convert_deck(target)
    if report.converted and (target / "animations.json").is_file():
        # The parts of a chart are now one object, so it enters as a whole.
        motion_compile.compile_deck_motion(target, validate_engine=False)
    return report


def _chart_parts(entries: dict[str, bytes]) -> dict[str, str]:
    """Native chart name -> part name."""
    found = {}
    for slide in (n for n in entries if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)):
        rels = entries.get(f"ppt/slides/_rels/{posixpath.basename(slide)}.rels")
        if rels is None:
            continue
        targets = {rel.get("Id"): rel.get("Target", "") for rel in ET.fromstring(rels)}
        for frame in ET.fromstring(entries[slide]).iter(f"{{{_P}}}graphicFrame"):
            names = [e.get("name", "") for e in frame.iter(f"{{{_P}}}cNvPr")]
            for ref in frame.iter(f"{{{_C}}}chart"):
                part = posixpath.normpath(posixpath.join("ppt/slides", targets[ref.get(f"{{{_R}}}id")]))
                found[names[0]] = part
    return found


def fix_labels(pptx: Path, report: Report) -> None:
    """Put line labels left, right or below, which the engine's payload cannot say."""
    if not report.label_fixes:
        return
    with zipfile.ZipFile(pptx) as source:
        infos = source.infolist()
        entries = {info.filename: source.read(info) for info in infos}
    parts = _chart_parts(entries)
    for prefix, uri in (("c", _C), ("a", _A), ("r", _R)):
        ET.register_namespace(prefix, uri)
    for name, fixes in report.label_fixes.items():
        if name not in parts:
            raise ValueError(f"the export has no chart named {name!r}")
        root = ET.fromstring(entries[parts[name]])
        rows = list(root.iter(f"{{{_C}}}ser"))
        for (row, index), (side, series_name) in fixes.items():
            label = next(
                item for item in rows[row].iter(f"{{{_C}}}dLbl") if item.find(f"{{{_C}}}idx").get("val") == str(index)  # type: ignore[union-attr]
            )
            label.find(f"{{{_C}}}dLblPos").set("val", side)  # type: ignore[union-attr]
            if series_name:
                separator = ET.SubElement(label, f"{{{_C}}}separator")  # last allowed child before leader lines
                separator.text = " "
        entries[parts[name]] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    temporary = pptx.with_suffix(".tmp")
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as target:
        for info in infos:
            target.writestr(info.filename, entries[info.filename])
    temporary.replace(pptx)
