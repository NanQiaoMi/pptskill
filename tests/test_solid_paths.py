"""PowerPoint empties the overlaps inside one path; the export joins them first."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from zipfile import ZipFile

import engine
import pytest
import solid_paths

ROOT = Path(__file__).resolve().parents[1]
EXEMPLARS = ROOT / "skill" / "deck-designer" / "references" / "exemplars"
NS = 'xmlns="http://www.w3.org/2000/svg"'
TWO = "M0 0H100V100H0ZM50 50H150V150H50Z"  # share a 50 x 50 corner


def _lost(d: str) -> float:
    """Area PowerPoint would leave empty."""
    import pathops
    from fontTools.svgLib.path import parse_path

    path = pathops.Path(fillType=pathops.FillType.WINDING)
    parse_path(d, path.getPen(glyphSet=None))
    edges = solid_paths._edges(path)
    return solid_paths._mismatch(edges, edges)


def _page(body: str) -> str:
    return f'<svg {NS} viewBox="0 0 1280 720">{body}</svg>'


def test_overlap_is_measured_and_joined() -> None:
    assert _lost(TWO) == pytest.approx(2500, rel=0.03)
    joined = solid_paths.solid(TWO)
    assert joined.count("M") == 1 and _lost(joined) < 1


@pytest.mark.parametrize("d", ["M0 0H10V10H0Z", "M0 0H10V10H0ZM20 0H30V10H20Z", "M0 0H100V100H0ZM20 20V80H80V20Z"])
def test_path_without_overlap_is_left_alone(d: str) -> None:
    """The last one is a frame: its inner outline runs the other way, so both programs leave a hole."""
    assert solid_paths.solid(d) is None


def test_wanted_holes_stay() -> None:
    for body in (
        f'<path fill-rule="evenodd" d="{TWO}"/>',
        f'<g fill-rule="evenodd"><path d="{TWO}"/></g>',
        f'<path style="fill-rule: evenodd" d="{TWO}"/>',
        f'<path fill="none" stroke="#111" d="{TWO}"/>',
        f'<g fill="none"><path d="{TWO}"/></g>',
    ):
        assert solid_paths.solid_page(_page(body))[1] == 0, body


def test_outline_is_kept_over_the_joined_fill() -> None:
    page, changed, problems = solid_paths.solid_page(
        _page(f'<g id="art"><path id="a" fill="#ABC" stroke="#123" stroke-width="3" d="{TWO}"/><rect id="b" width="5" height="5"/></g>')
    )
    assert (changed, problems) == (1, [])
    fill, outline = re.findall(r"<path[^>]*>", page)
    assert 'id="a"' in fill and 'stroke="none"' in fill and TWO not in fill
    assert "id=" not in outline and 'fill="none"' in outline and 'stroke-width="3"' in outline and TWO in outline
    assert page.index('fill="none"') < page.index('id="b"')


@pytest.mark.parametrize("name", ["tangram/data-spotlight", "ink-space/two-column-compare", "zipper/process-flow"])
def test_the_library_is_not_trusted_blindly(name: str) -> None:
    """On the first page one pass of the library fills a whole colour in; on the second it loses strokes."""
    page = (EXEMPLARS / f"{name}.svg").read_text(encoding="utf-8")
    done, changed, problems = solid_paths.solid_page(page)
    assert changed and not problems
    assert solid_paths.solid_page(done)[1] == 0
    plain = [d for d in re.findall(r"<path[^>]*>", done) if "evenodd" not in d and 'fill="none"' not in d]
    assert max(_lost(re.search(r'\bd="([^"]*)"', p).group(1)) for p in plain) <= solid_paths.MIN_LOST_AREA


def test_export_joins_shapes_and_keeps_title_font_without_touching_the_deck(tmp_path: Path) -> None:
    deck = tmp_path / "ex"
    (deck / "svg_output").mkdir(parents=True)
    source = EXEMPLARS / "zipper" / "process-flow.svg"
    shutil.copy2(source, deck / "svg_output" / "01_process-flow.svg")
    preset = json.loads((EXEMPLARS.parent / "style-presets" / "zipper.json").read_text(encoding="utf-8"))
    (deck / "style.json").write_text(json.dumps(preset, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(engine.EngineCommandError, match="quality report"):
        engine.export_deck(deck, notes=False)  # joining shapes must not get unchecked pages through
    assert engine.quality_check(deck)["ok"]
    report = engine.export_deck(deck, notes=False, return_report=True)

    assert report["joined_paths"]["01_process-flow"] > 0 and report["path_warnings"] == []
    assert Path(report["pptx"]).parent == deck / "exports" and Path(report["latest_pptx"]).is_file()
    kept = [deck / "svg_output" / "01_process-flow.svg", *deck.glob("backup/*/svg_output/*.svg")]
    assert len(kept) == 2 and all(p.read_bytes() == source.read_bytes() for p in kept)
    if report["font_embed"]["status"] != "embedded":
        pytest.skip("local fonts are not installed")
    with ZipFile(report["pptx"]) as package:
        theme = package.read("ppt/theme/theme1.xml").decode("utf-8")
        slide = package.read("ppt/slides/slide1.xml").decode("utf-8")
    title = re.search(r'<a:rPr[^>]*>(?:(?!</a:rPr>).)*</a:rPr>\s*<a:t>合一条做法', slide, re.S).group(0)
    face = re.search(r'<a:ea typeface="([^"]+)"', title).group(1)
    slot = {"+mj-ea": "majorFont", "+mn-ea": "minorFont"}.get(face)
    if slot:
        face = re.search(rf'<a:{slot}>.*?<a:ea typeface="([^"]+)"', theme, re.S).group(1)
    assert face == "Noto Serif SC"
