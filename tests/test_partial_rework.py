"""Unit and integration tests for M10 partial rework (--slides) support."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = (
    Path(__file__).resolve().parents[1] / "skill" / "deck-designer" / "scripts"
)
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from PIL import Image  # noqa: E402

import deck_lint  # noqa: E402
import slide_selector  # noqa: E402
import snapshot  # noqa: E402

SAMPLE_PRODUCT = Path(__file__).resolve().parents[1] / "samples" / "product-launch"
SLIDES = ["01_cover", "02_problem", "03_impact", "04_pillars", "05_closing"]


def _copy_sample_deck(tmp_path: Path, sample_dir: Path = SAMPLE_PRODUCT) -> Path:
    import shutil

    deck = tmp_path / "deck"
    shutil.copytree(sample_dir, deck)
    return deck


def test_resolve_slide_ids_supports_numbers_prefixes_ids_and_ranges() -> None:
    assert slide_selector.resolve_slide_ids(SLIDES, None) == SLIDES
    assert slide_selector.resolve_slide_ids(SLIDES, "3") == ["03_impact"]
    assert slide_selector.resolve_slide_ids(SLIDES, "03") == ["03_impact"]
    assert slide_selector.resolve_slide_ids(SLIDES, "03_impact.svg") == ["03_impact"]
    assert slide_selector.resolve_slide_ids(SLIDES, "04_pil") == ["04_pillars"]
    # Preserves deck order and deduplicates overlapping selectors
    assert slide_selector.resolve_slide_ids(
        SLIDES, "05_closing, 2-4, 03"
    ) == ["02_problem", "03_impact", "04_pillars", "05_closing"]
    assert slide_selector.resolve_slide_ids(
        SLIDES, ["4", "02_problem"]
    ) == ["02_problem", "04_pillars"]
    assert slide_selector.format_slide_scope(["03_impact"], 5) == "1/5 (03_impact)"


def test_resolve_slide_ids_rejects_invalid_and_ambiguous_selectors() -> None:
    with pytest.raises(ValueError, match="empty"):
        slide_selector.resolve_slide_ids(SLIDES, " , ")
    with pytest.raises(ValueError, match="out of bounds"):
        slide_selector.resolve_slide_ids(SLIDES, "6")
    with pytest.raises(ValueError, match="out of bounds"):
        slide_selector.resolve_slide_ids(SLIDES, "4-2")
    with pytest.raises(ValueError, match="unknown slide selector"):
        slide_selector.resolve_slide_ids(SLIDES, "nonexistent")
    with pytest.raises(ValueError, match="ambiguous"):
        slide_selector.resolve_slide_ids(["01_a", "01_b"], "01")


def test_snapshot_slides_only_renders_target_and_reuses_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    deck = _copy_sample_deck(tmp_path)
    snapshots_dir = deck / "snapshots"
    snapshots_dir.mkdir(parents=True, exist_ok=True)
    # Pre-seed cached PNGs for all 6 pages
    svg_stems = sorted(p.stem for p in (deck / "svg_output").glob("*.svg"))
    assert len(svg_stems) == 6
    for stem in svg_stems:
        Image.new("RGB", (1280, 720), (15, 20, 30)).save(
            snapshots_dir / f"{stem}.png", format="PNG"
        )

    chrome_calls: list[str] = []

    def fake_render(
        chrome,
        svg_path: Path,
        output_path: Path,
        width: int,
        height: int,
        profile_dir: Path,
        warnings: list[str],
        errors: list[str],
        *,
        font_css: str = "",
    ) -> Path:
        chrome_calls.append(svg_path.stem)
        Image.new("RGB", (width, height), (255, 80, 40)).save(
            output_path, format="PNG"
        )
        return output_path

    monkeypatch.setattr(snapshot, "_find_chrome", lambda: "/fake/chrome")
    monkeypatch.setattr(snapshot, "_render_svg_with_chrome", fake_render)

    # Single slide without contact sheet -> only 1 Chrome call
    res_single = snapshot.render_snapshots(deck, slides="03")
    assert res_single.ok is True, res_single.errors
    assert chrome_calls == ["03_impact"]
    assert res_single.rendered_slides == ["03_impact"]
    assert len(res_single.reused_slides) == 5
    assert [p.stem for p in res_single.images] == ["03_impact"]

    # Partial re-render + contact sheet -> still only 1 Chrome call, reuses 5 cached PNGs
    chrome_calls.clear()
    res_sheet = snapshot.render_snapshots(deck, slides="04", contact_sheet=True)
    assert res_sheet.ok is True, res_sheet.errors
    assert chrome_calls == ["04_pillars"]
    assert res_sheet.rendered_slides == ["04_pillars"]
    assert len(res_sheet.reused_slides) == 5
    assert len(res_sheet.images) == 6
    assert res_sheet.contact_sheet is not None and res_sheet.contact_sheet.is_file()


def test_snapshot_slides_backfills_missing_cache_for_contact_sheet_and_rejects_bad_selector(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    deck = _copy_sample_deck(tmp_path)
    snapshots_dir = deck / "snapshots"
    snapshots_dir.mkdir(parents=True, exist_ok=True)
    # Seed 4 of 6; leave 01_cover and 02_problem missing
    for stem in ["03_impact", "04_pillars", "05_workflow", "06_closing"]:
        Image.new("RGB", (1280, 720), (15, 20, 30)).save(
            snapshots_dir / f"{stem}.png", format="PNG"
        )

    chrome_calls: list[str] = []

    def fake_render(
        chrome,
        svg_path: Path,
        output_path: Path,
        width: int,
        height: int,
        profile_dir: Path,
        warnings: list[str],
        errors: list[str],
        *,
        font_css: str = "",
    ) -> Path:
        chrome_calls.append(svg_path.stem)
        Image.new("RGB", (width, height), (20, 40, 80)).save(
            output_path, format="PNG"
        )
        return output_path

    monkeypatch.setattr(snapshot, "_find_chrome", lambda: "/fake/chrome")
    monkeypatch.setattr(snapshot, "_render_svg_with_chrome", fake_render)

    res = snapshot.render_snapshots(deck, slides="03", contact_sheet=True)
    assert res.ok is True, res.errors
    assert chrome_calls == ["01_cover", "02_problem", "03_impact"]
    assert any("missing cached snapshot" in w for w in res.warnings)
    assert len(res.images) == 6

    bad = snapshot.render_snapshots(deck, slides="99")
    assert bad.ok is False
    assert any("out of bounds" in e for e in bad.errors)


def test_deck_lint_slides_filters_findings_and_handles_invalid_selector(
    tmp_path: Path,
) -> None:
    deck = _copy_sample_deck(tmp_path)
    # Break slide 02 and slide 04 with tiny 8px font sizes
    for slide_name in ("02_problem.svg", "04_pillars.svg"):
        svg_path = deck / "svg_output" / slide_name
        text = svg_path.read_text(encoding="utf-8")
        text = text.replace('</svg>', '<text x="80" y="680" font-size="8" fill="#111111">tiny</text></svg>')
        svg_path.write_text(text, encoding="utf-8")

    partial = deck_lint.lint_deck(deck, slides="02", include_deck_rules=False)
    assert partial.summary["scope"] == "partial"
    assert partial.summary["selected_slides"] == ["02_problem"]
    assert all(f.slide_id == "02_problem" for f in partial.findings)
    assert any(f.code == "MIN_FONT_SIZE" for f in partial.findings)

    md = deck_lint.render_markdown_report(partial, deck)
    assert "Scope: **partial** (`02_problem`)" in md

    bad = deck_lint.lint_deck(deck, slides="does-not-exist")
    assert bad.ok is False
    assert any(f.code == "INVALID_SLIDE_SELECTOR" for f in bad.findings)
