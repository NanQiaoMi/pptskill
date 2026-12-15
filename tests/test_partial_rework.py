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
import engine  # noqa: E402
import slide_selector  # noqa: E402
import snapshot  # noqa: E402
import visual_review  # noqa: E402

SAMPLE_PRODUCT = Path(__file__).resolve().parents[1] / "samples" / "product-launch"
SAMPLE_WEB = Path(__file__).resolve().parents[1] / "samples" / "web-article"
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


def _slide_review_entry(score: int, *, note: str = "结构清晰，图文留白与对比度均衡。") -> dict:
    return {
        "scores": {
            spec.key: {
                "score": score,
                "observation": f"观察到 {spec.zh_name} 表现稳定，标题与版心对齐一致。",
            }
            for spec in visual_review.DIMENSIONS
        },
        "overall_note": note,
        "rework": [],
    }


def test_visual_review_packet_slides_and_merge_previous(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    deck = _copy_sample_deck(tmp_path, SAMPLE_WEB)
    snaps = deck / "snapshots"
    snaps.mkdir(parents=True, exist_ok=True)
    for stem in ["01_cover", "02_thesis", "03_shift", "04_closing"]:
        Image.new("RGB", (640, 360), (245, 240, 232)).save(
            snaps / f"{stem}.png", format="PNG"
        )

    full_pkt = visual_review.build_review_packet(deck)
    assert full_pkt.ok is True, full_pkt.errors
    assert len(full_pkt.rebuilt_slides) == 4
    assert full_pkt.reused_slides == []

    # Round 1: 03_shift fails (score=2), others pass (score=4)
    r1_path = deck / "r1_scores.json"
    r1_path.write_text(
        json.dumps(
            {
                "reviewer": "qa-agent",
                "slides": {
                    "01_cover": _slide_review_entry(4),
                    "02_thesis": _slide_review_entry(5),
                    "03_shift": _slide_review_entry(2, note="左列字号偏小且对比度不足。"),
                    "04_closing": _slide_review_entry(4),
                },
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    r1 = visual_review.record_review(deck, r1_path)
    assert r1.ok is True, r1.errors
    assert r1.evaluation is not None and r1.evaluation["passed"] is False

    # Partial packet rebuild only composes 03_shift
    composed: list[str] = []
    orig_compose = visual_review._compose_slide_review_image

    def spy_compose(*args, **kwargs):
        composed.append(kwargs.get("slide_id") or "")
        return orig_compose(*args, **kwargs)

    monkeypatch.setattr(visual_review, "_compose_slide_review_image", spy_compose)
    partial_pkt = visual_review.build_review_packet(deck, slides="03")
    assert partial_pkt.ok is True, partial_pkt.errors
    assert composed == ["03_shift"]
    assert partial_pkt.rebuilt_slides == ["03_shift"]
    assert partial_pkt.reused_slides == ["01_cover", "02_thesis", "04_closing"]
    assert partial_pkt.template_json is not None
    tpl = json.loads(partial_pkt.template_json.read_text(encoding="utf-8"))
    assert list(tpl["slides"].keys()) == ["03_shift"]
    assert "--merge-previous" in partial_pkt.packet_md.read_text(encoding="utf-8")

    # Round 2: submit ONLY 03_shift with --merge-previous
    r2_partial = deck / "r2_partial.json"
    r2_partial.write_text(
        json.dumps(
            {
                "slides": {
                    "03_shift": _slide_review_entry(5, note="重绘后层级分明，远看清晰。"),
                }
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    r2 = visual_review.record_review(deck, r2_partial, merge_previous=True)
    assert r2.ok is True, r2.errors
    assert r2.round_number == 2
    assert r2.evaluation is not None
    assert r2.evaluation["passed"] is True
    assert r2.evaluation["slides"]["02_thesis"]["page_avg"] == 5.0
    assert r2.evaluation["slides"]["03_shift"]["page_avg"] == 5.0
    assert r2.evaluation["slides"]["01_cover"]["page_avg"] == 4.0

    # Missing previous round fails cleanly
    fresh_deck = _copy_sample_deck(tmp_path / "fresh", SAMPLE_WEB)
    bad_merge = visual_review.record_review(fresh_deck, r2_partial, merge_previous=True)
    assert bad_merge.ok is False
    assert any("no existing visual review" in e for e in bad_merge.errors)


def test_engine_authoring_brief_and_verify_alignment_slides(tmp_path: Path) -> None:
    deck = _copy_sample_deck(tmp_path, SAMPLE_PRODUCT)
    (deck / "style.json").write_text(
        (SAMPLE_WEB / "style.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    brief_out = deck / "rework-brief.md"
    written = engine.authoring_brief(
        deck, output_path=brief_out, slides="03"
    )
    assert written == brief_out
    text = brief_out.read_text(encoding="utf-8")
    assert "Scope: **partial rework** (`1/6 (03_impact)`)" in text
    assert "### `03_impact.svg`" in text
    assert "### `01_cover.svg`" not in text
    # Adjacent morph continuity from 02_problem is preserved!
    assert "Morph continuity from the previous page" in text
    assert "02_problem.svg" in text

    # Delete an unselected SVG; verify_alignment --slides 03 still passes!
    (deck / "svg_output" / "01_cover.svg").unlink()
    partial_align = engine.verify_alignment(deck, slides="03")
    assert partial_align.ok is True, partial_align.errors
    assert [s["id"] for s in partial_align.slides] == ["03_impact"]

    full_align = engine.verify_alignment(deck)
    assert full_align.ok is False
