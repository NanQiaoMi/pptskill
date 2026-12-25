"""PR N1: hand-made materials stay deterministic, inside their box, and never change a value."""

from __future__ import annotations

import dataclasses
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skill" / "deck-designer"
sys.path.insert(0, str(SKILL / "scripts"))

import chart_kit  # noqa: E402
import fonts  # noqa: E402
import glyph_shapes  # noqa: E402
import style_registry  # noqa: E402
import texture_kit as tk  # noqa: E402

STYLES = {name: style_registry.read_preset(name) for name in style_registry.flagships()}
STYLE = STYLES["editorial-magazine"]
_DOT = re.compile(r"M([-\d.]+) ([-\d.]+)a([\d.]+) ")


def _extent(d: str) -> tuple[float, float, float, float]:
    """Outer box of a path: dots exactly, everything else by its absolute points."""
    if spots := _DOT.findall(d):
        boxes = [(float(x), float(y) - float(r), float(x) + 2 * float(r), float(y) + float(r)) for x, y, r in spots]
        return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)
    points = [(float(x), float(y)) for x, y in re.findall(r"(-?[\d.]+) (-?[\d.]+)", d)]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


def _render(material: str, style: dict = STYLE, **extra) -> ET.Element:
    return ET.fromstring(tk.render({"material": material, **tk.SPECIMENS[material][1], **extra}, style))


NEEDS_FONTS = pytest.mark.skipif(not (fonts.default_fonts_dir() / glyph_shapes.FONT).is_file(), reason="open fonts not fetched")


@pytest.mark.parametrize("material", [pytest.param(m, marks=NEEDS_FONTS) if m.startswith("glyph_") else m for m in tk.MATERIALS])
def test_material_is_repeatable_and_stays_in_its_box(material: str) -> None:
    raw = {"material": material, **tk.SPECIMENS[material][1]}
    for style in STYLES.values():
        svg = tk.render(raw, style)
        assert svg == tk.render(raw, style)
        assert not re.search(r"<(mask|filter|image)|style=|class=|mix-blend", svg)
        x, y, w, h = raw["box"]
        root = ET.fromstring(svg)
        assert len(list(root.iter())) <= 60
        for path in root.iter("path"):
            left, top, right, bottom = _extent(path.get("d"))
            assert x - 1.5 <= left and right <= x + w + 1.5, material
            assert y - 1.5 <= top and bottom <= y + h + 1.5, material


def test_seed_changes_the_hand_not_the_size() -> None:
    first, second = _render("carve"), _render("carve", seed=2)
    assert ET.tostring(first) != ET.tostring(second)
    assert first.get("data-pptx-bounds") == second.get("data-pptx-bounds")


@pytest.mark.parametrize("share", [0.05, 0.341, 0.9])
def test_brush_share_is_exact(share: float) -> None:
    x, _y, w, _h = tk.SPECIMENS["brush"][1]["box"]
    accent = STYLE["palette"]["accent"]
    stroke = next(p for p in _render("brush", share=share).iter("path") if p.get("fill") == accent)
    left, _top, right, _bottom = _extent(stroke.get("d"))
    assert left == pytest.approx(x, abs=1) and right == pytest.approx(x + w * share, abs=2.1)  # half of the 4px gap


def test_rays_are_counted() -> None:
    rest, lit = _render("rays", count=100, lit=34).iter("path")
    assert (rest.get("d").count("M"), lit.get("d").count("M")) == (66, 34)


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"material": "halftone", "box": [0, 0, 1280, 720], "cell": 8}, "网点超过"),
        ({"material": "halftone", "box": [0, 0, 200, 200], "fade": "sideways"}, "fade"),
        ({"material": "brush", "box": [100, 100, 200, 100]}, "3 倍"),
        ({"material": "brush", "box": [100, 100, 900, 60], "share": 34.1}, "share"),
        ({"material": "isometric", "box": [0, 0, 300, 200], "layers": [{"name": "一"}, {"name": "二"}]}, "放不下"),
        ({"material": "isometric", "box": [0, 0, 800, 500], "focus": "三", "layers": [{"name": "一"}, {"name": "二"}]}, "不在"),
        ({"material": "rays", "box": [0, 0, 400, 200], "count": 10, "lit": 11}, "count"),
        ({"material": "wash", "box": [0, 0, 400, 200], "color": "#FF0000"}, "color"),
        ({"material": "wash", "box": [900, 0, 400, 200]}, "页面内"),
        ({"material": "velvet", "box": [0, 0, 400, 200]}, "unknown material"),
    ],
)
def test_impossible_requests_are_explained(raw: dict, message: str) -> None:
    with pytest.raises(tk.TextureError, match=message):
        tk.render(raw, STYLE)


# ---------------------------------------------------------------- charts


def _textured(monkeypatch: pytest.MonkeyPatch, texture: str | None) -> None:
    plain = chart_kit.build_theme
    monkeypatch.setattr(chart_kit, "build_theme", lambda style: dataclasses.replace(plain(style), texture=texture))


@pytest.mark.parametrize("texture", tk.BAR_TEXTURES)
@pytest.mark.parametrize("kind", ["bar", "column", "waterfall"])
def test_a_material_never_changes_a_bar(monkeypatch: pytest.MonkeyPatch, texture: str, kind: str) -> None:
    data = chart_kit.specimen_data(kind, STYLE)
    before = chart_kit.render(data, STYLE)
    with monkeypatch.context() as patch:
        _textured(patch, texture)
        after = chart_kit.render(data, STYLE)
    assert after.marks == before.marks
    size = re.compile(r"<rect [^>]*?height=\"[\d.]+\"")
    assert size.findall(after.svg) == size.findall(before.svg)
    assert after.svg.count("<path") > before.svg.count("<path")


@pytest.mark.parametrize("texture", tk.BAR_TEXTURES)
@pytest.mark.parametrize("box", [(100.0, 100.0, 400.0, 36.0), (100.0, 100.0, 90.0, 300.0)])
def test_the_end_that_carries_the_value_stays_solid(texture: str, box: tuple) -> None:
    x, y, w, h = box
    for seed in range(20):
        d = tk.bar_texture(texture, box, str(seed))
        left, top, right, bottom = _extent(d)
        assert x - 0.1 <= left and right <= x + w + 0.1 and y - 0.1 <= top and bottom <= y + h + 0.1
        if texture in ("carve", "brush"):
            ends = (left - x, x + w - right) if w > h else (top - y, y + h - bottom)
            assert min(ends) >= 1.9


def test_stacked_segments_stay_plain(monkeypatch: pytest.MonkeyPatch) -> None:
    data = chart_kit.specimen_data("stacked", STYLE)
    before = chart_kit.render(data, STYLE).svg
    _textured(monkeypatch, "carve")
    assert chart_kit.render(data, STYLE).svg == before


def test_tiny_bars_get_no_material() -> None:
    assert all(tk.bar_texture(kind, (0, 0, 6, 6), "a") == "" for kind in tk.BAR_TEXTURES)


def test_native_charts_say_the_material_is_lost(monkeypatch: pytest.MonkeyPatch) -> None:
    _textured(monkeypatch, "carve")
    chart = chart_kit.render(chart_kit.specimen_data("bar", STYLE), STYLE)
    assert any("手工纹理" in text for native in chart.natives for text in native.get("lost", []))


def test_schema_lists_the_same_materials() -> None:
    schema = json.loads((SKILL / "schemas" / "style.schema.json").read_text("utf-8"))
    chart = schema["$defs"]["kit"]["properties"]["chart"]["properties"]
    assert tuple(chart["texture"]["enum"]) == tk.BAR_TEXTURES


def test_render_into_a_page_replaces_the_old_picture(tmp_path: Path) -> None:
    page = tmp_path / "01.svg"
    page.write_text(chart_kit.sample_page("标题", "", STYLE, "注"), "utf-8")
    (tmp_path / "style.json").write_text(json.dumps(STYLE), "utf-8")
    data = tmp_path / "data.json"
    for seed in (1, 2):
        data.write_text(json.dumps({"material": "wash", "box": [100, 200, 900, 300], "seed": seed}), "utf-8")
        assert tk.main(["render", str(data), "--style", str(tmp_path / "style.json"), "--into", str(page)]) == 0
    assert page.read_text("utf-8").count('id="texture-diagram"') == 1
