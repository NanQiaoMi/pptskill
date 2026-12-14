"""Offline unit tests for skill/deck-designer/scripts/image_pipeline.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageStat

SCRIPTS_DIR = (
    Path(__file__).resolve().parents[1] / "skill" / "deck-designer" / "scripts"
)
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import image_pipeline  # noqa: E402

SAMPLE_WEB = Path(__file__).resolve().parents[1] / "samples" / "web-article"
SAMPLE_PDF = Path(__file__).resolve().parents[1] / "samples" / "pdf-report"


def _make_deck(tmp_path: Path, sample_dir: Path) -> Path:
    deck = tmp_path / "deck"
    deck.mkdir(parents=True, exist_ok=True)
    for name in ("brief.json", "style.json", "storyboard.json"):
        (deck / name).write_text(
            (sample_dir / name).read_text(encoding="utf-8"),
            encoding="utf-8",
        )
    return deck


def test_build_image_plan_composes_art_direction_and_safe_zone(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path, SAMPLE_WEB)
    plan = image_pipeline.build_image_plan(deck)
    assert len(plan) == 1
    item = plan[0]
    assert item.slide_id == "02_thesis"
    assert item.image_id == "desk-notebook"
    assert item.aspect == "3:4"
    assert item.target_size == (540, 720)
    assert item.safe_zone == "left"
    assert "Art direction:" in item.art_directed_prompt
    assert "Soft diffused natural daylight" in item.art_directed_prompt
    assert "smoothly dissolve the left edge" in item.art_directed_prompt
    assert "#F6F1EA" in item.art_directed_prompt
    assert "#B84A27" in item.art_directed_prompt
    assert "No embedded text" in item.art_directed_prompt


def test_build_image_plan_uses_dark_lighting_cues_for_dark_palette(
    tmp_path: Path,
) -> None:
    deck = _make_deck(tmp_path, SAMPLE_PDF)
    plan = image_pipeline.build_image_plan(deck)
    assert len(plan) == 1
    assert "Moody studio rim lighting" in plan[0].art_directed_prompt
    assert "#0B0F17" in plan[0].art_directed_prompt
    assert "#38BDF8" in plan[0].art_directed_prompt


def test_normalize_aspect_variants_and_rejects_unknown() -> None:
    assert image_pipeline.normalize_aspect(None) == ("16:9", (1280, 720))
    assert image_pipeline.normalize_aspect("16x9") == ("16:9", (1280, 720))
    assert image_pipeline.normalize_aspect("3/4") == ("3:4", (540, 720))
    with pytest.raises(ValueError, match="Unsupported image aspect"):
        image_pipeline.normalize_aspect("21:9")


def test_resolve_gateway_config_reads_dotenv_without_overriding_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    deck = tmp_path / "deck"
    deck.mkdir()
    (deck / ".env").write_text(
        "IMAGE_BACKEND=openai\n"
        "OPENAI_BASE_URL=http://127.0.0.1:9001/v1\n"
        "OPENAI_MODEL=gpt-image-2.5\n"
        "DECK_IMAGE_CANDIDATES=3\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("OPENAI_MODEL", "gpt-image-2")
    cfg = image_pipeline.resolve_gateway_config(deck)
    assert cfg["backend"] == "openai"
    assert cfg["base_url"] == "http://127.0.0.1:9001/v1"
    assert cfg["model"] == "gpt-image-2"
    assert cfg["candidates"] == 3


def test_generate_candidates_caches_and_writes_picker(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path, SAMPLE_PDF)
    calls: list[str] = []

    def fake_runner(*, prompt, aspect, output_dir, filename_stem, gateway) -> Path:
        calls.append(filename_stem)
        out = Path(output_dir) / f"{filename_stem}.png"
        color = (28, 74, 120) if filename_stem.endswith("_c1") else (42, 110, 160)
        Image.new("RGB", (1536, 1024), color).save(out, format="PNG")
        return out

    first = image_pipeline.generate_candidates(
        deck, candidates=2, image_gen_runner=fake_runner
    )
    assert first.ok, first.errors
    assert len(calls) == 2
    assert len(first.items) == 1
    assert first.items[0].cached is False
    assert len(first.items[0].candidates) == 2
    assert first.manifest_path and first.manifest_path.is_file()
    assert first.picker_html and first.picker_html.is_file()
    picker_html = first.picker_html.read_text(encoding="utf-8")
    assert "edge-chip_c1.png" in picker_html
    assert "--choice edge-chip=2" in picker_html

    # Second run reuses cached candidates without invoking runner again.
    second = image_pipeline.generate_candidates(
        deck, candidates=2, image_gen_runner=fake_runner
    )
    assert second.ok
    assert len(calls) == 2
    assert second.items[0].cached is True

    # --force regenerates.
    third = image_pipeline.generate_candidates(
        deck, candidates=2, force=True, image_gen_runner=fake_runner
    )
    assert third.ok
    assert len(calls) == 4
    assert third.items[0].cached is False


def test_postprocess_image_applies_aspect_fit_and_safe_zone_scrim(
    tmp_path: Path,
) -> None:
    src = tmp_path / "raw.png"
    dst = tmp_path / "out.png"
    # Bright white source image; dark left scrim should visibly darken the left edge.
    Image.new("RGB", (1600, 1000), (240, 240, 240)).save(src, format="PNG")

    result_path = image_pipeline.postprocess_image(
        src,
        dst,
        aspect="16:9",
        safe_zone="left",
        bg_hex="#0B0F17",
    )
    assert result_path == dst
    with Image.open(dst) as out:
        assert out.size == (1280, 720)
        left_lum = ImageStat.Stat(out.crop((0, 0, 80, 720)).convert("L")).mean[0]
        interior_right_lum = ImageStat.Stat(
            out.crop((900, 100, 1160, 620)).convert("L")
        ).mean[0]
        assert left_lum < 120
        assert interior_right_lum > 215


def test_postprocess_image_edge_fade_and_palette_harmony(tmp_path: Path) -> None:
    src = tmp_path / "raw.png"
    faded_dst = tmp_path / "faded.png"
    sharp_dst = tmp_path / "sharp.png"
    Image.new("RGB", (1600, 1000), (245, 245, 245)).save(src, format="PNG")

    image_pipeline.postprocess_image(
        src,
        faded_dst,
        aspect="16:9",
        safe_zone="",
        bg_hex="#0B0F17",
        edge_fade=True,
    )
    image_pipeline.postprocess_image(
        src,
        sharp_dst,
        aspect="16:9",
        safe_zone="",
        bg_hex="#0B0F17",
        edge_fade=False,
    )
    with Image.open(faded_dst) as faded, Image.open(sharp_dst) as sharp:
        # Outer 1px border of edge-faded image melts into bg_hex (#0B0F17 -> lum ~16).
        faded_border_lum = ImageStat.Stat(
            faded.crop((1276, 200, 1280, 520)).convert("L")
        ).mean[0]
        sharp_border_lum = ImageStat.Stat(
            sharp.crop((1276, 200, 1280, 520)).convert("L")
        ).mean[0]
        # Interior of sharp image reflects gentle 6% palette harmony blend (<245).
        sharp_center = sharp.getpixel((640, 360))
        assert faded_border_lum < 40
        assert sharp_border_lum > 215
        assert sharp_center[0] < 240


def test_select_candidates_postprocesses_and_updates_storyboard(
    tmp_path: Path,
) -> None:
    deck = _make_deck(tmp_path, SAMPLE_WEB)

    def fake_runner(*, prompt, aspect, output_dir, filename_stem, gateway) -> Path:
        out = Path(output_dir) / f"{filename_stem}.png"
        color = (200, 160, 120) if filename_stem.endswith("_c1") else (40, 90, 50)
        Image.new("RGB", (1024, 1536), color).save(out, format="PNG")
        return out

    gen = image_pipeline.generate_candidates(
        deck, candidates=2, image_gen_runner=fake_runner
    )
    assert gen.ok

    sel = image_pipeline.select_candidates(
        deck,
        choices={"desk-notebook": 2},
        update_storyboard=True,
    )
    assert sel.ok, sel.errors
    assert sel.storyboard_updated is True
    out_img = deck / "images" / "desk-notebook.png"
    assert out_img.is_file()
    with Image.open(out_img) as img:
        assert img.size == (540, 720)

    updated_sb = json.loads((deck / "storyboard.json").read_text(encoding="utf-8"))
    assert updated_sb["slides"][1]["images"][0]["path"] == "images/desk-notebook.png"


def test_cli_plan_and_select_roundtrip(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path, SAMPLE_PDF)
    cand_dir = deck / "images" / "candidates"
    cand_dir.mkdir(parents=True)
    Image.new("RGB", (1536, 1024), (20, 30, 50)).save(
        cand_dir / "edge-chip_c1.png", format="PNG"
    )
    Image.new("RGB", (1536, 1024), (50, 80, 110)).save(
        cand_dir / "edge-chip_c2.png", format="PNG"
    )

    plan_cmd = subprocess.run(
        [
            sys.executable,
            "-B",
            str(SCRIPTS_DIR / "image_pipeline.py"),
            "plan",
            str(deck),
            "--json",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert plan_cmd.returncode == 0, plan_cmd.stderr
    plan_data = json.loads(plan_cmd.stdout)
    assert plan_data[0]["image_id"] == "edge-chip"

    sel_cmd = subprocess.run(
        [
            sys.executable,
            "-B",
            str(SCRIPTS_DIR / "image_pipeline.py"),
            "select",
            str(deck),
            "--choice",
            "edge-chip=2",
            "--update-storyboard",
            "--json",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert sel_cmd.returncode == 0, sel_cmd.stderr
    sel_data = json.loads(sel_cmd.stdout)
    assert sel_data["ok"] is True
    assert sel_data["storyboard_updated"] is True
    assert (deck / "images" / "edge-chip.png").is_file()
