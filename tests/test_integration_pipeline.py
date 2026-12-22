from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from pptx import Presentation

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "skill" / "deck-designer" / "scripts"
ENGINE = SCRIPTS / "engine.py"
VALIDATE = SCRIPTS / "validate.py"
STYLE_SAMPLES = SCRIPTS / "style_samples.py"
MOTION_COMPILE = SCRIPTS / "motion_compile.py"
PREVIEW_MOTION = SCRIPTS / "preview_motion.py"
DECK_LINT = SCRIPTS / "deck_lint.py"
SNAPSHOT = SCRIPTS / "snapshot.py"

SAMPLE_DIR = REPO_ROOT / "samples" / "product-launch"
VENDOR = REPO_ROOT / "vendor" / "ppt-master"
ATTRIBUTION_GUARD = VENDOR / "scripts" / "attribution_guard.py"

SLIDE_IDS = (
    "01_cover",
    "02_problem",
    "03_impact",
    "04_pillars",
    "05_workflow",
    "06_closing",
)
ARCHETYPES = (
    "cover-hero",
    "statement",
    "big-kpi",
    "three-pillar",
    "process-flow",
    "closing-cta",
)
DENSITIES = ("anchor", "breathing", "anchor", "breathing", "dense", "anchor")
PAIR_KEY = "focus-hours"


def _run_script(
    script: Path,
    *args: Any,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONUTF8", "1")
    command = [sys.executable, "-B", str(script), *(str(arg) for arg in args)]
    result = subprocess.run(
        command,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )
    if check and result.returncode != 0:
        pytest.fail(
            f"command failed ({result.returncode}): {' '.join(command)}\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )
    return result


def _run_json(
    script: Path,
    *args: Any,
    check: bool = True,
) -> dict[str, Any]:
    result = _run_script(script, *args, check=check)
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        pytest.fail(
            f"command did not emit JSON: {' '.join(map(str, args))}\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}\n"
            f"error: {exc}"
        )
    assert isinstance(payload, dict)
    return payload


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _validate(kind: str, path: Path) -> dict[str, Any]:
    payload = _run_json(VALIDATE, kind, path, "--json")
    assert payload["ok"] is True, payload
    assert payload["kind"] == kind
    assert payload["errors"] == []
    assert payload["warnings"] == []
    return payload


def _init_deck_with_sources(tmp_path: Path) -> Path:
    """Run Stage 0, Stage 1, and the brief half of Stage 2/G1."""

    deck = tmp_path / "work" / "flowos-launch"
    _run_script(ENGINE, "init", deck, "--format", "ppt169")
    for directory in (
        "sources",
        "svg_output",
        "notes",
        "exports",
        "validation",
        "preview",
    ):
        assert (deck / directory).is_dir()

    ingest = _run_json(
        ENGINE,
        "ingest",
        deck,
        SAMPLE_DIR / "input-doc.md",
        "--no-images",
        "--json",
    )
    assert ingest["ok"] is True
    assert len(ingest["markdown"]) == 1
    source_path = deck / "sources" / "input-doc.md"
    assert Path(ingest["markdown"][0]).resolve() == source_path.resolve()
    assert source_path.is_file()
    source_text = source_path.read_text(encoding="utf-8")
    assert "FlowOS" in source_text
    assert "11.4 小时" in source_text
    assert "三个架构支柱" in source_text

    shutil.copy2(SAMPLE_DIR / "brief.json", deck / "brief.json")
    shutil.copy2(SAMPLE_DIR / "outline.md", deck / "outline.md")
    _validate("brief", deck / "brief.json")
    return deck


def _run_g2_and_storyboard_stages(deck: Path, presets: str) -> dict[str, Any]:
    """Run Stage 4/G2, Stage 5, calibration, and authoring-brief."""

    style_result = _run_json(
        STYLE_SAMPLES,
        deck,
        "--presets",
        presets,
        "--select",
        "swiss-minimal",
        "--json",
    )
    assert style_result["ok"] is True
    assert style_result["selection"]["slug"] == "swiss-minimal"
    _validate("style", deck / "style.json")

    shutil.copy2(SAMPLE_DIR / "storyboard.json", deck / "storyboard.json")
    _validate("storyboard", deck / "storyboard.json")

    _run_script(ENGINE, "calibrate", deck)
    _run_script(ENGINE, "authoring-brief", deck)
    return style_result


def _cutout_ids(storyboard_path: Path) -> list[str]:
    board = _read_json(storyboard_path)
    return [
        str(image["id"])
        for slide in board["slides"]
        for image in slide.get("images") or []
        if image.get("kind") == "cutout"
    ]


def _assert_cutouts_transparent_in_pptx(package: zipfile.ZipFile, expected: int) -> None:
    """M8: decorative cutouts must survive export as PNGs with real transparent pixels."""
    import io

    transparent_media = 0
    for name in package.namelist():
        if not name.startswith("ppt/media/") or not name.lower().endswith(".png"):
            continue
        with Image.open(io.BytesIO(package.read(name))) as media:
            if "A" not in media.getbands():
                continue
            low, _high = media.getchannel("A").getextrema()
            if low == 0:
                transparent_media += 1
    assert transparent_media >= expected, (transparent_media, expected)


def _copy_canonical_svgs(deck: Path) -> None:
    shutil.copytree(SAMPLE_DIR / "images", deck / "images", dirs_exist_ok=True)
    for slide_id in SLIDE_IDS:
        shutil.copy2(
            SAMPLE_DIR / "svg_output" / f"{slide_id}.svg",
            deck / "svg_output" / f"{slide_id}.svg",
        )
    assert sorted(path.stem for path in (deck / "svg_output").glob("*.svg")) == list(
        SLIDE_IDS
    )


def _svg_hashes(deck: Path) -> dict[str, str]:
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted((deck / "svg_output").glob("*.svg"))
    }


def _pptx_slide_xml(package: zipfile.ZipFile, number: int) -> str:
    return package.read(f"ppt/slides/slide{number}.xml").decode("utf-8")


def _assert_valid_pptx(
    path: Path,
    *,
    expected_notes: list[str] | None = None,
) -> Presentation:
    assert path.is_file()
    assert path.stat().st_size > 0
    presentation = Presentation(str(path))
    assert len(presentation.slides) == len(SLIDE_IDS)
    for index, slide in enumerate(presentation.slides):
        assert slide.has_notes_slide
        notes = slide.notes_slide.notes_text_frame.text.strip()
        assert notes
        if expected_notes is not None:
            assert expected_notes[index].strip()[:12] in notes
    return presentation


def _assert_quality_report_is_clean(report_path: Path) -> dict[str, Any]:
    report = _read_json(report_path)
    summary = report["summary"]
    assert summary["total"] == 6
    assert summary["passed"] == 6
    assert summary["errors"] == 0
    assert summary["warnings"] == 0
    assert report["categories"]["blocking"]["count"] == 0
    assert report["categories"]["introduced"]["count"] == 0
    assert len(report["files"]) == 6
    for entry in report["files"]:
        assert entry["passed"] is True
        assert entry["errors"] == []
        assert entry["warnings"] == []
    return report


def test_full_m0_to_m6_pipeline_end_to_end(tmp_path: Path) -> None:
    deck = _init_deck_with_sources(tmp_path)
    brief = _read_json(deck / "brief.json")
    assert brief["purpose"] == "product-launch"
    assert brief["slide_count"] == {"min": 6, "max": 8}
    assert brief["delivery"] == {
        "mode": "presenter",
        "software": "PowerPoint 365",
    }
    assert brief["language"] == "zh-CN"

    # Gate G1: the approved outline is six pages and within the brief.
    outline = (deck / "outline.md").read_text(encoding="utf-8")
    assert "G1 自检" in outline
    assert outline.count("- [x]") >= 6
    assert len(re.findall(r"(?m)^## \d{2} ", outline)) == 6
    for slide_id in ("01", "02", "03", "04", "05", "06"):
        assert f"## {slide_id} " in outline
    assert "FlowOS 2027" in outline
    assert "11.4 小时" in outline
    assert "12 人试点" in outline
    assert brief["slide_count"]["min"] <= 6 <= brief["slide_count"]["max"]

    # Stage 4 / Gate G2: three distinct candidates, Swiss selected.
    style_result = _run_g2_and_storyboard_stages(
        deck,
        "swiss-minimal,warm-editorial,dark-tech",
    )
    assert [entry["slug"] for entry in style_result["candidates"]] == [
        "swiss-minimal",
        "warm-editorial",
        "dark-tech",
    ]
    sample_board = deck / "style_samples" / "index.html"
    assert sample_board.is_file()
    board_html = sample_board.read_text(encoding="utf-8")
    for slug in ("swiss-minimal", "warm-editorial", "dark-tech"):
        assert slug in board_html
    assert len(list((deck / "style_samples").glob("*/svg_output/01_cover.svg"))) == 3
    assert len(list((deck / "style_samples").glob("*/svg_output/02_content.svg"))) == 3

    style = _read_json(deck / "style.json")
    assert style["preset"] == "swiss-minimal"
    assert style["engine"] == {"visual_style": "swiss-minimal", "mode": "pyramid"}
    assert style["palette"] == {
        "bg": "#FAFAF7",
        "text": "#111111",
        "muted": "#575753",
        "accent": "#E4572E",
        "surface": "#FFFFFF",
        "border": "#E2E2DC",
    }
    assert style["motion_language"] == "apple"

    # Stage 5: the storyboard encodes the G1 narrative and Morph contract.
    storyboard = _read_json(deck / "storyboard.json")
    assert storyboard["deck"] == "flowos-launch-2027"
    assert storyboard["canvas"] == "ppt169"
    assert storyboard["language"] == "zh-CN"
    assert storyboard["motion_language"] == "apple"
    assert tuple(slide["id"] for slide in storyboard["slides"]) == SLIDE_IDS
    assert tuple(slide["archetype"] for slide in storyboard["slides"]) == ARCHETYPES
    assert tuple(slide["density"] for slide in storyboard["slides"]) == DENSITIES
    for slide in storyboard["slides"]:
        heroes = [
            unit for unit in slide["motion"]["units"] if unit["role"] == "hero"
        ]
        assert len(heroes) == 1
        assert heroes[0]["id"] in slide["hierarchy"]
        assert slide["notes"].strip()
    assert storyboard["slides"][1]["morph_to_next"] == {
        "headline": {"key": PAIR_KEY, "to": "hero-metric"}
    }
    assert "morph_to_next" not in storyboard["slides"][-1]

    calibration = deck / "validation" / "typography_calibration.txt"
    assert calibration.is_file()
    calibration_text = calibration.read_text(encoding="utf-8")
    assert "body | Microsoft YaHei | 24" in calibration_text
    assert "hero | Microsoft YaHei | 57" in calibration_text

    authoring = deck / "authoring-prompt.md"
    assert authoring.is_file()
    authoring_text = authoring.read_text(encoding="utf-8")
    assert "Segoe UI, Microsoft YaHei" in authoring_text
    for slide_id in SLIDE_IDS:
        assert slide_id in authoring_text
    assert "hero-metric" in authoring_text
    assert PAIR_KEY in authoring_text

    # Stage 6: canonical SVGs, alignment, technical quality, speaker notes.
    _copy_canonical_svgs(deck)
    alignment = _run_json(ENGINE, "verify-alignment", deck, "--json")
    assert alignment["ok"] is True
    assert alignment["errors"] == []
    assert alignment["warnings"] == []
    assert len(alignment["slides"]) == 6
    assert len(alignment["svg_files"]) == 6

    _run_script(ENGINE, "quality-check", deck, "--stage", "final")
    quality_report_path = deck / "validation" / "svg_quality_report.json"
    assert quality_report_path.is_file()
    _assert_quality_report_is_clean(quality_report_path)

    _run_script(ENGINE, "sync-notes", deck)
    for slide_id in SLIDE_IDS:
        notes_path = deck / "notes" / f"{slide_id}.md"
        assert notes_path.is_file()
        assert notes_path.read_text(encoding="utf-8").strip()
    total_notes = (deck / "notes" / "total.md").read_text(encoding="utf-8")
    assert total_notes.count("# Slide ") == 6

    # Stage 6b / Gate G3: compile, validate, and preview the motion.
    motion_result = _run_json(
        MOTION_COMPILE,
        deck,
        "--brief",
        deck / "brief.json",
        "--style",
        deck / "style.json",
        "--json",
    )
    assert motion_result["ok"] is True
    assert motion_result["motion"] == "apple"
    assert motion_result["warnings"] == []
    assert Path(motion_result["output"]).resolve() == (
        deck / "animations.json"
    ).resolve()

    animations = _read_json(deck / "animations.json")
    assert len(animations["slides"]) == 6
    assert set(animations["slides"]) == set(SLIDE_IDS)
    for slide_id in SLIDE_IDS:
        slide_config = animations["slides"][slide_id]
        assert slide_config["groups"]
        first_group = next(iter(slide_config["groups"].values()))["effects"][0]
        assert first_group["trigger"] == "after-previous"
        assert first_group["delay"] == 0.0
        assert first_group["order"] == 1
    impact = animations["slides"]["03_impact"]
    assert impact["transition"]["effect"] == "morph"
    assert impact["morph"] == {
        "from": "02_problem",
        "pairs": {PAIR_KEY: {"from": "headline", "to": "hero-metric"}},
    }

    engine_validation = _run_script(ENGINE, "validate-animations", deck)
    assert "validated successfully" in engine_validation.stdout.lower()

    _run_script(
        PREVIEW_MOTION,
        deck,
        "-o",
        deck / "preview" / "index.html",
    )
    preview_html = (deck / "preview" / "index.html").read_text(encoding="utf-8")
    for slide_id in SLIDE_IDS:
        assert f'id="slide-card-{slide_id}"' in preview_html
    assert preview_html.count("Timeline") >= 6
    assert 'class="tl-row"' in preview_html
    assert f'data-pair-key="{PAIR_KEY}"' in preview_html
    assert f"!!{PAIR_KEY}: 02_problem#headline → 03_impact#hero-metric" in preview_html

    # Stage 7: native PPTX with notes, timing, and forced Morph pairing.
    exported = deck / "exports" / "flowos-launch.pptx"
    _run_script(ENGINE, "export", deck, "--with-notes", "-o", exported)
    storyboard_notes = [slide["notes"] for slide in storyboard["slides"]]
    presentation = _assert_valid_pptx(exported, expected_notes=storyboard_notes)
    assert len(presentation.slides) == 6

    with zipfile.ZipFile(exported) as package:
        _assert_cutouts_transparent_in_pptx(package, len(_cutout_ids(deck / "storyboard.json")))
        slide_xml = {
            slide_id: _pptx_slide_xml(package, number)
            for number, slide_id in enumerate(SLIDE_IDS, start=1)
        }
    animated_slides = {
        slide_id
        for slide_id, slide_config in animations["slides"].items()
        if slide_config.get("groups")
    }
    for slide_id in animated_slides:
        assert "<p:timing>" in slide_xml[slide_id]
    assert f'name="!!{PAIR_KEY}"' in slide_xml["02_problem"]
    assert f'name="!!{PAIR_KEY}"' in slide_xml["03_impact"]
    assert re.search(r"<p159:morph\b", slide_xml["03_impact"])
    assert "<p:transition" in slide_xml["03_impact"]

    # Stage 7b / Gate G4: lint, QA report, exact-size snapshots, contact sheet.
    _run_script(DECK_LINT, deck, "--md", "qa-report.md")
    lint_path = deck / "validation" / "deck_lint.json"
    assert lint_path.is_file()
    lint_report = _read_json(lint_path)
    assert lint_report["ok"] is True
    assert lint_report["summary"]["errors"] == 0

    qa_report = deck / "qa-report.md"
    assert qa_report.is_file()
    qa_text = qa_report.read_text(encoding="utf-8")
    assert "Gate G4" in qa_text
    assert "Errors: 0" in qa_text

    snapshot_result = _run_json(SNAPSHOT, deck, "--contact-sheet", "--json")
    assert snapshot_result["ok"] is True
    assert snapshot_result["errors"] == []
    assert len(snapshot_result["images"]) == 6
    for slide_id in SLIDE_IDS:
        image_path = deck / "snapshots" / f"{slide_id}.png"
        assert image_path.is_file()
        with Image.open(image_path) as image:
            assert image.format == "PNG"
            assert image.size == (1280, 720)
    contact_sheet = deck / "snapshots" / "contact_sheet.png"
    assert contact_sheet.is_file()
    with Image.open(contact_sheet) as sheet:
        assert sheet.format == "PNG"
        assert sheet.width > 1280
        assert sheet.height > 0

    _run_script(ATTRIBUTION_GUARD)


def test_recompiling_motion_languages_and_software_downgrade_without_editing_svg(
    tmp_path: Path,
) -> None:
    deck = _init_deck_with_sources(tmp_path)
    _run_g2_and_storyboard_stages(deck, "swiss-minimal")
    _copy_canonical_svgs(deck)

    alignment = _run_json(ENGINE, "verify-alignment", deck, "--json")
    assert alignment["ok"] is True
    _run_script(ENGINE, "quality-check", deck, "--stage", "final")
    _assert_quality_report_is_clean(
        deck / "validation" / "svg_quality_report.json"
    )
    _run_script(ENGINE, "sync-notes", deck)
    svg_hashes_before = _svg_hashes(deck)
    assert len(svg_hashes_before) == 6

    style = _read_json(deck / "style.json")
    storyboard = _read_json(deck / "storyboard.json")
    brief = _read_json(deck / "brief.json")

    # Material: a real section break must compile to a rightward push.
    style["motion_language"] = "material"
    storyboard["motion_language"] = "material"
    storyboard["slides"][3]["motion"]["transition"] = "section"
    _write_json(deck / "style.json", style)
    _write_json(deck / "storyboard.json", storyboard)
    _validate("style", deck / "style.json")
    _validate("storyboard", deck / "storyboard.json")

    material_result = _run_json(
        MOTION_COMPILE,
        deck,
        "--brief",
        deck / "brief.json",
        "--style",
        deck / "style.json",
        "--json",
    )
    assert material_result["ok"] is True
    assert material_result["motion"] == "material"
    assert material_result["warnings"] == []
    material_animations = _read_json(deck / "animations.json")
    assert material_animations["slides"]["03_impact"]["transition"] == {
        "effect": "morph",
        "duration": 0.65,
    }
    push_transition = material_animations["slides"]["04_pillars"]["transition"]
    assert push_transition["effect"] == "push"
    assert push_transition["effect_options"] == {"direction": "up"}
    material_hero = material_animations["slides"]["01_cover"]["groups"]["headline"][
        "effects"
    ][0]
    assert material_hero["effect"] == "entrance_rise_up"

    _run_script(ENGINE, "validate-animations", deck)
    material_pptx = deck / "exports" / "material-recompile.pptx"
    _run_script(ENGINE, "export", deck, "--with-notes", "-o", material_pptx)
    _assert_valid_pptx(material_pptx)
    with zipfile.ZipFile(material_pptx) as package:
        assert f'name="!!{PAIR_KEY}"' in _pptx_slide_xml(package, 3)
        assert "<p159:morph" in _pptx_slide_xml(package, 3)
        assert '<p:push dir="u"/>' in _pptx_slide_xml(package, 4)

    # Claude: the same pages compile with editorial pacing, no SVG edits.
    style["motion_language"] = "claude"
    storyboard["motion_language"] = "claude"
    _write_json(deck / "style.json", style)
    _write_json(deck / "storyboard.json", storyboard)
    _validate("style", deck / "style.json")
    _validate("storyboard", deck / "storyboard.json")

    claude_result = _run_json(
        MOTION_COMPILE,
        deck,
        "--brief",
        deck / "brief.json",
        "--style",
        deck / "style.json",
        "--json",
    )
    assert claude_result["ok"] is True
    assert claude_result["motion"] == "claude"
    assert claude_result["warnings"] == []
    claude_animations = _read_json(deck / "animations.json")
    assert claude_animations["slides"]["03_impact"]["transition"] == {
        "effect": "morph",
        "duration": 0.9,
    }
    claude_section = claude_animations["slides"]["04_pillars"]["transition"]
    assert claude_section["effect"] == "wipe"
    assert claude_section["duration"] == 1.0
    claude_hero = claude_animations["slides"]["01_cover"]["groups"]["headline"][
        "effects"
    ][0]
    assert claude_hero["effect"] == "entrance_fade"

    _run_script(ENGINE, "validate-animations", deck)
    claude_pptx = deck / "exports" / "claude-recompile.pptx"
    _run_script(ENGINE, "export", deck, "--with-notes", "-o", claude_pptx)
    _assert_valid_pptx(claude_pptx)
    with zipfile.ZipFile(claude_pptx) as package:
        assert f'name="!!{PAIR_KEY}"' in _pptx_slide_xml(package, 3)
        assert "<p159:morph" in _pptx_slide_xml(package, 3)
        assert "<p:push" not in _pptx_slide_xml(package, 4)

    # Keynote: Morph is downgraded to the selected language's fade.
    brief["delivery"]["software"] = "Keynote"
    _write_json(deck / "brief.json", brief)
    _validate("brief", deck / "brief.json")

    keynote_result = _run_json(
        MOTION_COMPILE,
        deck,
        "--brief",
        deck / "brief.json",
        "--style",
        deck / "style.json",
        "--json",
    )
    assert keynote_result["ok"] is True
    assert keynote_result["motion"] == "claude"
    assert any(
        "Morph downgraded" in warning for warning in keynote_result["warnings"]
    )
    keynote_animations = _read_json(deck / "animations.json")
    assert all(
        slide_config["transition"]["effect"] == "fade"
        for slide_id, slide_config in keynote_animations["slides"].items()
        if slide_id != "04_pillars"
    )
    # The chapter transition stays, with a note that Keynote playback is unverified.
    assert keynote_animations["slides"]["04_pillars"]["transition"]["effect"] == "wipe"
    assert any("real device" in warning for warning in keynote_result["warnings"])
    assert not any(
        "morph" in slide_config for slide_config in keynote_animations["slides"].values()
    )

    _run_script(ENGINE, "validate-animations", deck)
    keynote_pptx = deck / "exports" / "keynote-downgrade.pptx"
    _run_script(ENGINE, "export", deck, "--with-notes", "-o", keynote_pptx)
    _assert_valid_pptx(keynote_pptx)
    with zipfile.ZipFile(keynote_pptx) as package:
        for number in range(1, 7):
            slide_xml = _pptx_slide_xml(package, number)
            assert "<p159:morph" not in slide_xml
            assert f"!!{PAIR_KEY}" not in slide_xml
        assert "<p:push" not in _pptx_slide_xml(package, 4)

    # The architectural promise: motion and delivery changes never touch SVG.
    assert _svg_hashes(deck) == svg_hashes_before


def _run_image_sample_pipeline(
    tmp_path: Path,
    *,
    sample_name: str,
    input_filename: str,
    ingest_args: tuple[str, ...],
    expected_motion: str,
    expected_slide_ids: tuple[str, ...],
    morph_key: str,
    pic_slide_number: int,
    expected_source_token: str,
) -> None:
    sample_dir = REPO_ROOT / "samples" / sample_name
    deck = tmp_path / "work" / sample_name
    _run_script(ENGINE, "init", deck, "--format", "ppt169")

    ingest = _run_json(
        ENGINE,
        "ingest",
        deck,
        sample_dir / input_filename,
        *ingest_args,
        "--json",
    )
    assert ingest["ok"] is True
    assert ingest["markdown"]
    source_text = Path(ingest["markdown"][0]).read_text(encoding="utf-8")
    assert expected_source_token in source_text

    for name in ("brief.json", "outline.md", "style.json", "storyboard.json"):
        shutil.copy2(sample_dir / name, deck / name)
    _validate("brief", deck / "brief.json")
    _validate("style", deck / "style.json")
    _validate("storyboard", deck / "storyboard.json")

    shutil.copytree(sample_dir / "images", deck / "images", dirs_exist_ok=True)
    for slide_id in expected_slide_ids:
        shutil.copy2(
            sample_dir / "svg_output" / f"{slide_id}.svg",
            deck / "svg_output" / f"{slide_id}.svg",
        )

    alignment = _run_json(ENGINE, "verify-alignment", deck, "--json")
    assert alignment["ok"] is True, alignment
    quality = _run_json(ENGINE, "quality-check", deck, "--stage", "final", "--json")
    assert quality["ok"] is True, quality
    report = _read_json(deck / "validation" / "svg_quality_report.json")
    assert report["summary"]["errors"] == 0
    assert report["summary"]["warnings"] == 0

    _run_script(ENGINE, "sync-notes", deck)
    compiled = _run_json(
        MOTION_COMPILE,
        deck,
        "--brief",
        deck / "brief.json",
        "--style",
        deck / "style.json",
        "--json",
    )
    assert compiled["ok"] is True, compiled
    assert compiled["motion"] == expected_motion
    assert compiled["warnings"] == []
    _run_script(ENGINE, "validate-animations", deck)

    _run_script(PREVIEW_MOTION, deck)
    assert (deck / "preview" / "index.html").is_file()

    lint = _run_json(
        DECK_LINT,
        deck,
        "--json",
        "-o",
        deck / "validation" / "deck_lint.json",
        "--md",
        deck / "qa-report.md",
    )
    assert lint["ok"] is True, lint
    assert lint["summary"]["errors"] == 0

    snap = _run_json(SNAPSHOT, deck, "--contact-sheet", "--json")
    assert snap["ok"] is True, snap
    assert len(snap["images"]) == len(expected_slide_ids)
    for image_path in snap["images"]:
        with Image.open(image_path) as image:
            assert image.size == (1280, 720)
    assert Path(snap["contact_sheet"]).is_file()

    pptx_out = deck / "exports" / f"{sample_name}.pptx"
    _run_script(ENGINE, "export", deck, "--with-notes", "-o", pptx_out)
    assert pptx_out.is_file()
    presentation = Presentation(str(pptx_out))
    assert len(presentation.slides) == len(expected_slide_ids)
    for slide in presentation.slides:
        assert slide.has_notes_slide
        assert slide.notes_slide.notes_text_frame.text.strip()

    with zipfile.ZipFile(pptx_out) as package:
        media_files = [
            name for name in package.namelist() if name.startswith("ppt/media/")
        ]
        assert media_files
        assert "<p:pic" in _pptx_slide_xml(package, pic_slide_number)
        cutouts = _cutout_ids(deck / "storyboard.json")
        assert len(cutouts) >= 2
        _assert_cutouts_transparent_in_pptx(package, len(cutouts))
        for slide_no in range(1, len(expected_slide_ids) + 1):
            assert "<p:timing" in _pptx_slide_xml(package, slide_no)
        slide_3 = _pptx_slide_xml(package, 3)
        assert f'name="!!{morph_key}"' in slide_3
        assert "<p159:morph" in slide_3


def test_web_article_sample_with_images_and_claude_motion(tmp_path: Path) -> None:
    _run_image_sample_pipeline(
        tmp_path,
        sample_name="web-article",
        input_filename="input-article.html",
        ingest_args=(),
        expected_motion="claude",
        expected_slide_ids=("01_cover", "02_thesis", "03_shift", "04_closing"),
        morph_key="focus-stat",
        pic_slide_number=2,
        expected_source_token="68%",
    )


def test_pdf_report_sample_with_images_and_material_motion(tmp_path: Path) -> None:
    _run_image_sample_pipeline(
        tmp_path,
        sample_name="pdf-report",
        input_filename="input-report.pdf",
        ingest_args=("--no-images",),
        expected_motion="material",
        expected_slide_ids=("01_cover", "02_benchmark", "03_architecture", "04_roadmap"),
        morph_key="latency-metric",
        pic_slide_number=1,
        expected_source_token="18 ms",
    )


def test_flagship_editorial_end_to_end_with_dna_exemplars_fonts_and_g4(
    tmp_path: Path,
) -> None:
    """M9 T6 integration: flagship G2 -> DNA+exemplar brief -> font-embedded export -> G4."""

    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    import test_fonts  # type: ignore

    deck = tmp_path / "work" / "editorial-flagship"
    _run_script(ENGINE, "init", deck, "--format", "ppt169")

    brief = {
        "purpose": "case-study",
        "audience": "行业读者与决策者",
        "duration_min": 10,
        "slide_count": {"min": 2, "max": 3},
        "tone": "克制、杂志编辑感",
        "must_keep": ["68%"],
        "brand": {"colors": ["#A63D2F"], "fonts": [], "logo": None},
        "delivery": {"mode": "presenter", "software": "PowerPoint 365"},
        "language": "zh-CN",
    }
    _write_json(deck / "brief.json", brief)
    _validate("brief", deck / "brief.json")

    # G2 defaults to the flagship presets (3 sample pages each); select editorial-magazine
    g2 = _run_json(
        STYLE_SAMPLES,
        deck,
        "--select",
        "editorial-magazine",
        "--json",
    )
    assert g2["ok"] is True
    assert g2["selection"]["slug"] == "editorial-magazine"
    _validate("style", deck / "style.json")
    style = _read_json(deck / "style.json")
    assert style["tier"] == "flagship"
    assert style["dna_doc"] == "references/styles/editorial-magazine.md"

    storyboard = {
        "deck": "editorial-integration",
        "canvas": "ppt169",
        "language": "zh-CN",
        "motion_language": "claude",
        "slides": [
            {
                "id": "01_cover",
                "role": "cover",
                "archetype": "cover-hero",
                "message": "异步文档让团队回到深度工作",
                "content": {
                    "headline": "异步文档回归深度工作",
                    "subtitle": "2026 编辑部方法论观察",
                },
                "hierarchy": ["headline", "subtitle"],
                "density": "anchor",
                "images": [],
                "motion": {
                    "units": [
                        {"id": "headline", "role": "hero"},
                        {"id": "subtitle", "role": "secondary"},
                    ],
                    "transition": "default",
                },
                "notes": "开场定调。",
            },
            {
                "id": "02_kpi",
                "role": "content",
                "archetype": "big-kpi",
                "message": "68% 的例会可以通过一份短文档替代",
                "content": {
                    "metric": "68%",
                    "label": "同步例会可被一页决策文档替代",
                },
                "hierarchy": ["metric", "label"],
                "density": "anchor",
                "images": [],
                "motion": {
                    "units": [
                        {"id": "metric", "role": "hero"},
                        {"id": "label", "role": "secondary"},
                    ],
                    "transition": "default",
                },
                "notes": "用单一巨数字锚定结论。",
            },
        ],
    }
    _write_json(deck / "storyboard.json", storyboard)
    _validate("storyboard", deck / "storyboard.json")

    # Fixture exemplar for editorial-magazine/cover-hero
    exemplars_dir = tmp_path / "exemplars"
    ex_style_dir = exemplars_dir / "editorial-magazine"
    ex_style_dir.mkdir(parents=True)
    (ex_style_dir / "cover-hero.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><rect id="bg" width="1280" height="720" fill="#F5F0E6"/></svg>\n',
        encoding="utf-8",
    )
    Image.new("RGB", (1280, 720), (245, 240, 230)).save(ex_style_dir / "cover-hero.png")
    (ex_style_dir / "cover-hero.md").write_text(
        "Editorial cover rationale: masthead rule + asymmetric 8+4 grid.\n",
        encoding="utf-8",
    )

    _run_script(ENGINE, "calibrate", deck)
    _run_script(ENGINE, "authoring-brief", deck, "--exemplars", exemplars_dir)
    brief_text = (deck / "authoring-prompt.md").read_text(encoding="utf-8")
    assert "editorial-magazine.md" in brief_text
    assert "'Source Serif 4', 'Source Han Serif SC'" in brief_text
    assert "Editorial cover rationale" in brief_text

    body_ff = "'Source Han Sans SC', 'Inter', 'Microsoft YaHei', 'Segoe UI', sans-serif"
    display_ff = "'Source Serif 4', 'Source Han Serif SC', 'Georgia', 'SimSun', serif"
    numeric_ff = "'Source Serif 4', 'Georgia', 'Cambria', serif"

    (deck / "svg_output" / "01_cover.svg").write_text(
        f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" lang="zh-CN" data-pptx-page-role="cover" font-family="{body_ff}">
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#F5F0E6"/>
  <g id="headline" data-pptx-bounds="84 152 1080 180">
    <text x="84" y="248" font-family="{display_ff}" font-size="76" font-weight="600" fill="#1B1917">异步文档回归深度工作</text>
  </g>
  <g id="subtitle" data-pptx-bounds="84 392 640 80">
    <text x="84" y="440" font-size="24" font-weight="400" fill="#5F584F">2026 编辑部方法论观察</text>
  </g>
</svg>
""",
        encoding="utf-8",
    )
    (deck / "svg_output" / "02_kpi.svg").write_text(
        f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" lang="zh-CN" data-pptx-page-role="content" font-family="{body_ff}">
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#F5F0E6"/>
  <g id="metric" data-pptx-bounds="84 280 520 160">
    <text x="84" y="400" font-family="{numeric_ff}" font-size="108" font-weight="600" fill="#A63D2F">68%</text>
  </g>
  <g id="label" data-pptx-bounds="84 472 680 80">
    <text x="84" y="520" font-size="26" font-weight="400" fill="#1B1917">同步例会可被一页决策文档替代</text>
  </g>
</svg>
""",
        encoding="utf-8",
    )

    _run_script(ENGINE, "sync-notes", deck)
    _run_json(
        MOTION_COMPILE,
        deck,
        "--brief",
        deck / "brief.json",
        "--style",
        deck / "style.json",
        "--json",
    )
    _run_script(ENGINE, "quality-check", deck, "--stage", "final")

    # Export with fixture fonts + --bundle-fonts
    fixture_fonts = test_fonts.create_fixture_fonts_dir(tmp_path)
    pptx_path = deck / "exports" / "editorial-integration.pptx"
    export_payload = _run_json(
        ENGINE,
        "export",
        deck,
        "--with-notes",
        "-o",
        pptx_path,
        "--bundle-fonts",
        "--fonts-dir",
        fixture_fonts,
        "--json",
    )
    assert export_payload["ok"] is True
    assert export_payload["font_embed"]["status"] == "embedded"
    assert export_payload["font_embed"]["vendor_contract_ok"] is True
    assert (deck / "exports" / "fonts" / "OFL.txt").is_file()
    with zipfile.ZipFile(pptx_path) as pkg:
        assert any(
            n.startswith("ppt/fonts/") and n.endswith(".fntdata")
            for n in pkg.namelist()
        )

    # Gate G4 prepare -> visual_review record -> g4-verify
    prep = _run_json(
        ENGINE,
        "g4-prepare",
        deck,
        "--exemplars",
        exemplars_dir,
        "--fonts-dir",
        fixture_fonts,
        "--json",
    )
    assert prep["ok"] is True, prep
    assert (deck / "validation" / "review_packet" / "01_cover.png").is_file()

    vr_script = SCRIPTS / "visual_review.py"
    dims = (
        "focal_hierarchy",
        "whitespace_breathing",
        "grid_alignment",
        "typography_craft",
        "color_restraint",
        "image_integration",
        "style_consistency",
        "distance_legibility",
    )
    scores_doc = {
        "reviewer": "integration-agent",
        "slides": {
            sid: {
                "scores": {
                    dim: {
                        "score": 5 if dim in {"whitespace_breathing", "style_consistency"} else 4,
                        "observation": f"{sid} {dim}: warm paper canvas #F5F0E6 with crisp serif display and clean alignment.",
                    }
                    for dim in dims
                },
                "overall_note": "Restrained editorial composition with strong negative space.",
                "rework": [],
            }
            for sid in ("01_cover", "02_kpi")
        },
    }
    scores_path = deck / "validation" / "review_packet" / "scores.json"
    _write_json(scores_path, scores_doc)
    _run_script(vr_script, "record", deck, "--input", scores_path)

    verified = _run_json(
        ENGINE,
        "g4-verify",
        deck,
        "--md",
        deck / "validation" / "visual_review.md",
        "--json",
    )
    assert verified["ok"] is True, verified
    assert verified["visual_review"]["passed"] is True
    assert (deck / "validation" / "visual_review.md").is_file()


def test_vendor_integrity_unchanged_after_full_suite() -> None:
    assert ATTRIBUTION_GUARD.is_file()
    result = subprocess.run(
        [sys.executable, "-B", str(ATTRIBUTION_GUARD)],
        cwd=str(VENDOR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert result.returncode == 0, result.stderr or result.stdout
