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
    """Copy a sample deck keeping only its photo slots; cutout tests add their own."""
    deck = tmp_path / "deck"
    deck.mkdir(parents=True, exist_ok=True)
    for name in ("brief.json", "style.json"):
        (deck / name).write_text(
            (sample_dir / name).read_text(encoding="utf-8"),
            encoding="utf-8",
        )
    board = json.loads((sample_dir / "storyboard.json").read_text(encoding="utf-8"))
    for slide in board["slides"]:
        slide["images"] = [
            image for image in slide.get("images") or [] if image.get("kind") != "cutout"
        ]
    (deck / "storyboard.json").write_text(
        json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8"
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
    assert item.target_size == (1080, 1440)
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
    assert image_pipeline.normalize_aspect(None) == ("16:9", (1920, 1080))
    assert image_pipeline.normalize_aspect("16x9") == ("16:9", (1920, 1080))
    assert image_pipeline.normalize_aspect("3/4") == ("3:4", (1080, 1440))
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
        assert out.size == (1920, 1080)
        left_lum = ImageStat.Stat(out.crop((0, 0, 120, 1080)).convert("L")).mean[0]
        interior_right_lum = ImageStat.Stat(
            out.crop((1350, 150, 1740, 930)).convert("L")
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
        w, h = faded.size
        # Outer 4px border of edge-faded image melts into bg_hex (#0B0F17 -> lum ~16).
        faded_border_lum = ImageStat.Stat(
            faded.crop((w - 4, 200, w, h - 200)).convert("L")
        ).mean[0]
        sharp_border_lum = ImageStat.Stat(
            sharp.crop((w - 4, 200, w, h - 200)).convert("L")
        ).mean[0]
        # Interior of sharp image reflects gentle 6% palette harmony blend (<245).
        sharp_center = sharp.getpixel((w // 2, h // 2))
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
    out_img = deck / "images" / "desk-notebook.jpg"
    assert out_img.is_file()
    with Image.open(out_img) as img:
        assert img.size == (1080, 1440)

    updated_sb = json.loads((deck / "storyboard.json").read_text(encoding="utf-8"))
    assert updated_sb["slides"][1]["images"][0]["path"] == "images/desk-notebook.jpg"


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
    assert (deck / "images" / "edge-chip.jpg").is_file()


# ---------------------------------------------------------------------------
# M8: transparent decorative cutouts
# ---------------------------------------------------------------------------

from PIL import ImageDraw  # noqa: E402


def _orb_rgba(size: int = 512, radius: int = 150) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    c = size // 2
    draw.ellipse((c - radius, c - radius, c + radius, c + radius), fill=(56, 189, 248, 255))
    draw.ellipse((c - radius - 12, c - radius - 12, c + radius + 12, c + radius + 12), outline=(56, 189, 248, 120), width=6)
    return image


def _checkerboard_rgb(size: int = 512, cell: int = 16) -> Image.Image:
    image = Image.new("RGB", (size, size), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    for y in range(0, size, cell):
        for x in range(0, size, cell):
            if (x // cell + y // cell) % 2:
                draw.rectangle((x, y, x + cell - 1, y + cell - 1), fill=(204, 204, 204))
    c = size // 2
    draw.ellipse((c - 150, c - 150, c + 150, c + 150), fill=(56, 189, 248))
    return image


def _magenta_plate(size: int = 512) -> Image.Image:
    image = Image.new("RGB", (size, size), (255, 0, 255))
    draw = ImageDraw.Draw(image)
    c = size // 2
    draw.ellipse((c - 150, c - 150, c + 150, c + 150), fill=(56, 189, 248))
    return image


def _add_cutout_slot(deck: Path, *, slide_index: int = 1, image_id: str = "glass-orb") -> None:
    path = deck / "storyboard.json"
    board = json.loads(path.read_text(encoding="utf-8"))
    board["slides"][slide_index].setdefault("images", []).append(
        {
            "id": image_id,
            "role": "decor-object",
            "kind": "cutout",
            "prompt": "Frosted glass orb with a soft inner glow",
        }
    )
    path.write_text(json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")


def test_cutout_plan_appends_transparency_clause_and_palette(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path, SAMPLE_PDF)
    _add_cutout_slot(deck)
    items = {item.image_id: item for item in image_pipeline.build_image_plan(deck)}
    cutout = items["glass-orb"]
    assert cutout.kind == "cutout"
    assert cutout.aspect == "1:1"
    assert cutout.safe_zone == ""
    assert cutout.art_directed_prompt.rstrip(".").endswith(image_pipeline.TRANSPARENCY_CLAUSE)
    assert "#38BDF8" in cutout.art_directed_prompt
    assert "checkerboard" in cutout.art_directed_prompt
    assert items["edge-chip"].kind == "photo"
    assert image_pipeline.TRANSPARENCY_CLAUSE not in items["edge-chip"].art_directed_prompt


def test_cutout_model_defaults_and_env_override(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("DECK_CUTOUT_MODEL", raising=False)
    monkeypatch.setattr(image_pipeline, "REPO_ROOT", tmp_path)
    cfg = image_pipeline.resolve_gateway_config(tmp_path)
    assert cfg["cutout_model"] == "gpt-image-2.6"
    monkeypatch.setenv("DECK_CUTOUT_MODEL", "gpt-image-2.6-flare")
    assert image_pipeline.resolve_gateway_config(tmp_path)["cutout_model"] == "gpt-image-2.6-flare"
    assert (
        image_pipeline.resolve_gateway_config(tmp_path, cutout_model="gpt-image-2")["cutout_model"]
        == "gpt-image-2"
    )


def test_check_transparency_accepts_real_alpha_and_rejects_fakes(tmp_path: Path) -> None:
    good = tmp_path / "good.png"
    _orb_rgba().save(good)
    report = image_pipeline.check_transparency(good)
    assert report.ok, report.reason
    assert report.transparent_ratio > 0.5

    fake = tmp_path / "fake.png"
    _checkerboard_rgb().save(fake)
    report = image_pipeline.check_transparency(fake)
    assert not report.ok
    assert report.checkerboard is True
    assert "checkerboard" in report.reason

    opaque_rgba = tmp_path / "opaque.png"
    _checkerboard_rgb().convert("RGBA").save(opaque_rgba)
    report = image_pipeline.check_transparency(opaque_rgba)
    assert not report.ok and report.checkerboard

    plain_rgb = tmp_path / "plain.png"
    Image.new("RGB", (256, 256), (30, 60, 90)).save(plain_rgb)
    report = image_pipeline.check_transparency(plain_rgb)
    assert not report.ok and not report.checkerboard
    assert "no alpha" in report.reason

    edge = tmp_path / "edge.png"
    touching = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    ImageDraw.Draw(touching).rectangle((0, 0, 255, 140), fill=(200, 80, 40, 255))
    touching.save(edge)
    report = image_pipeline.check_transparency(edge)
    assert not report.ok
    assert "border" in report.reason


def test_generate_cutout_passes_transparent_background_and_cutout_model(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path, SAMPLE_PDF)
    _add_cutout_slot(deck)
    calls: list[dict] = []

    def runner(*, prompt, aspect, output_dir, filename_stem, gateway, background=None) -> Path:
        calls.append({"stem": filename_stem, "background": background, "model": gateway["model"], "prompt": prompt})
        out = Path(output_dir) / f"{filename_stem}.png"
        if filename_stem.startswith("glass-orb"):
            _orb_rgba().save(out)
        else:
            Image.new("RGB", (1536, 1024), (20, 40, 60)).save(out)
        return out

    result = image_pipeline.generate_candidates(
        deck, candidates=1, model="gpt-image-2", cutout_model="gpt-image-2.6", image_gen_runner=runner
    )
    assert result.ok, result.errors
    by_stem = {call["stem"]: call for call in calls}
    assert by_stem["edge-chip_c1"]["background"] is None
    assert by_stem["edge-chip_c1"]["model"] == "gpt-image-2"
    assert by_stem["glass-orb_c1"]["background"] == "transparent"
    assert by_stem["glass-orb_c1"]["model"] == "gpt-image-2.6"
    assert image_pipeline.TRANSPARENCY_CLAUSE in by_stem["glass-orb_c1"]["prompt"]

    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    slot = manifest["slots"]["glass-orb"]
    assert slot["kind"] == "cutout"
    assert slot["model"] == "gpt-image-2.6"
    assert slot["checks"][0]["attempts"][0]["ok"] is True
    picker = result.picker_html.read_text(encoding="utf-8")
    assert 'class="cand cutout"' in picker

    # Cached on rerun.
    again = image_pipeline.generate_candidates(
        deck, candidates=1, model="gpt-image-2", cutout_model="gpt-image-2.6", image_gen_runner=runner
    )
    assert again.ok and all(item.cached for item in again.items)
    assert len(calls) == 2


def test_generate_cutout_retries_then_chroma_keys(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path, SAMPLE_WEB)
    board_path = deck / "storyboard.json"
    board = json.loads(board_path.read_text(encoding="utf-8"))
    for slide in board["slides"]:
        slide["images"] = []
    board_path.write_text(json.dumps(board), encoding="utf-8")
    _add_cutout_slot(deck, slide_index=0)

    calls: list[dict] = []

    def runner(*, prompt, aspect, output_dir, filename_stem, gateway, background=None) -> Path:
        calls.append({"stem": filename_stem, "background": background, "prompt": prompt})
        out = Path(output_dir) / f"{filename_stem}.png"
        if background == "transparent":
            _checkerboard_rgb().save(out)  # model ignores the request twice
        else:
            _magenta_plate().save(out)
        return out

    result = image_pipeline.generate_candidates(deck, candidates=1, image_gen_runner=runner)
    assert result.ok, result.errors
    assert [call["background"] for call in calls] == ["transparent", "transparent", None]
    assert image_pipeline.TRANSPARENCY_RETRY_CLAUSE in calls[1]["prompt"]
    assert image_pipeline.CHROMA_CLAUSE in calls[2]["prompt"]
    assert image_pipeline.TRANSPARENCY_CLAUSE not in calls[2]["prompt"]

    attempts = result.items[0].checks[0]["attempts"]
    assert [a["method"] for a in attempts] == ["native-alpha", "native-alpha", "chroma-key"]
    assert attempts[-1]["ok"] is True
    candidates_dir = deck / "images" / "candidates"
    assert (candidates_dir / "glass-orb_rejected1_a1.png").is_file()
    keyed = Image.open(result.items[0].candidates[0])
    assert keyed.mode == "RGBA"
    assert keyed.getpixel((5, 5))[3] == 0
    center = keyed.getpixel((256, 256))
    assert center[3] == 255 and center[:3] == (56, 189, 248)


def test_generate_cutout_reports_error_when_every_attempt_fails(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path, SAMPLE_PDF)
    _add_cutout_slot(deck)

    def runner(*, prompt, aspect, output_dir, filename_stem, gateway, background=None) -> Path:
        out = Path(output_dir) / f"{filename_stem}.png"
        Image.new("RGB", (512, 512), (30, 30, 30)).save(out)
        return out

    result = image_pipeline.generate_candidates(deck, candidates=1, image_gen_runner=runner)
    assert not result.ok
    assert any("glass-orb candidate #1: not transparent after 3 attempts" in e for e in result.errors)
    cutout = next(item for item in result.items if item.image_id == "glass-orb")
    assert cutout.candidates == []


def test_select_cutout_trims_keeps_alpha_and_reports_size(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path, SAMPLE_PDF)
    _add_cutout_slot(deck)

    def runner(*, prompt, aspect, output_dir, filename_stem, gateway, background=None) -> Path:
        out = Path(output_dir) / f"{filename_stem}.png"
        if background == "transparent":
            canvas = Image.new("RGBA", (1254, 1254), (0, 0, 0, 0))
            orb = _orb_rgba(600, 200)
            canvas.alpha_composite(orb, (100, 300))
            # faint haze that should be cleaned away
            haze = Image.new("RGBA", (1254, 1254), (255, 255, 255, 4))
            canvas = Image.alpha_composite(haze, canvas)
            canvas.save(out)
        else:
            Image.new("RGB", (1536, 1024), (20, 40, 60)).save(out)
        return out

    gen = image_pipeline.generate_candidates(deck, candidates=1, image_gen_runner=runner)
    assert gen.ok, gen.errors
    sel = image_pipeline.select_candidates(deck, auto_first=True, update_storyboard=True)
    assert sel.ok, sel.errors
    out = deck / "images" / "glass-orb.png"
    with Image.open(out) as image:
        assert image.mode == "RGBA"
        assert image.size == sel.sizes["glass-orb"]
        width, height = image.size
        assert abs(width - height) <= 2
        assert width < 600  # trimmed to the orb plus padding, not the 1254 canvas
        assert image.getpixel((0, 0))[3] == 0
    with Image.open(deck / "images" / "edge-chip.jpg") as photo:
        assert photo.mode == "RGB" and photo.size == (1920, 1080)
    board = json.loads((deck / "storyboard.json").read_text(encoding="utf-8"))
    paths = {img["id"]: img.get("path") for s in board["slides"] for img in s.get("images", [])}
    assert paths["glass-orb"] == "images/glass-orb.png"
    assert paths["edge-chip"] == "images/edge-chip.jpg"


def test_select_rejects_non_transparent_cutout_candidate(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path, SAMPLE_PDF)
    _add_cutout_slot(deck)
    candidates = deck / "images" / "candidates"
    candidates.mkdir(parents=True)
    _checkerboard_rgb().save(candidates / "glass-orb_c1.png")
    Image.new("RGB", (1536, 1024), (20, 40, 60)).save(candidates / "edge-chip_c1.png")
    sel = image_pipeline.select_candidates(deck, auto_first=True)
    assert not sel.ok
    assert any("not transparent" in e for e in sel.errors)
    assert "edge-chip" in sel.selected


# ---------------------------------------------------------------------------
# M9-T9: configurable edge_fade, prompt dedup/cutout isolation, 2x JPEG, safe_zone enum
# ---------------------------------------------------------------------------

PRESETS_DIR = Path(__file__).resolve().parents[1] / "skill" / "deck-designer" / "references" / "style-presets"


def _make_custom_deck(tmp_path: Path, preset_name: str, images: list[dict]) -> Path:
    deck = tmp_path / f"deck-{preset_name}"
    deck.mkdir(parents=True, exist_ok=True)
    style = json.loads((PRESETS_DIR / f"{preset_name}.json").read_text(encoding="utf-8"))
    (deck / "style.json").write_text(json.dumps(style, ensure_ascii=False, indent=2), encoding="utf-8")
    board = {
        "deck": f"test-{preset_name}",
        "canvas": "ppt169",
        "language": "zh-CN",
        "motion_language": style["motion_language"],
        "slides": [
            {
                "id": "01_cover",
                "role": "cover",
                "archetype": "cover-hero",
                "message": "测试封面页",
                "content": {"headline": "测试封面"},
                "hierarchy": ["headline"],
                "density": "anchor",
                "images": images,
                "motion": {
                    "units": [{"id": "headline", "role": "hero"}],
                    "transition": "default",
                },
            }
        ],
    }
    (deck / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")
    return deck


def test_edge_fade_config_precedence_style_storyboard_safe_zone_and_cli(tmp_path: Path) -> None:
    # 1. editorial-magazine defaults image_edge_fade=False even with safe_zone='left'
    deck_ed = _make_custom_deck(
        tmp_path / "ed",
        "editorial-magazine",
        [
            {"id": "ed-sharp", "role": "split-photo", "aspect": "4:3", "safe_zone": "left", "prompt": "Wooden desk with tea cup"},
            {"id": "ed-forced", "role": "split-photo", "aspect": "4:3", "safe_zone": "left", "edge_fade": True, "prompt": "Ceramic vase"},
        ],
    )
    cand_dir = deck_ed / "images" / "candidates"
    cand_dir.mkdir(parents=True)
    Image.new("RGB", (1448, 1086), (30, 30, 30)).save(cand_dir / "ed-sharp_c1.png")
    Image.new("RGB", (1448, 1086), (30, 30, 30)).save(cand_dir / "ed-forced_c1.png")

    plan_ed = {item.image_id: item for item in image_pipeline.build_image_plan(deck_ed)}
    assert plan_ed["ed-sharp"].edge_fade is False
    assert plan_ed["ed-forced"].edge_fade is True

    sel = image_pipeline.select_candidates(deck_ed, auto_first=True, update_storyboard=True)
    assert sel.ok, sel.errors
    assert sel.sizes["ed-sharp"] == (1440, 1080)
    with Image.open(deck_ed / "images" / "ed-sharp.jpg") as img:
        assert img.format == "JPEG"
        assert img.size == (1440, 1080)
        # Right edge should remain dark (not faded toward cream #F5F0E6)
        right_lum = ImageStat.Stat(img.crop((1434, 300, 1440, 780)).convert("L")).mean[0]
        assert right_lum < 80
    with Image.open(deck_ed / "images" / "ed-forced.jpg") as img:
        # Right edge faded into cream #F5F0E6 (~240 lum)
        right_lum = ImageStat.Stat(img.crop((1434, 300, 1440, 780)).convert("L")).mean[0]
        assert right_lum > 180

    # CLI --no-edge-fade overrides per-image edge_fade=True
    rc = image_pipeline.main(["select", str(deck_ed), "--auto-first", "--no-edge-fade"])
    assert rc == 0
    with Image.open(deck_ed / "images" / "ed-forced.jpg") as img:
        right_lum = ImageStat.Stat(img.crop((1434, 300, 1440, 780)).convert("L")).mean[0]
        assert right_lum < 80

    # 2. cn-launch-stage defaults True when safe_zone set, False for full-bleed or safe_zone='none'
    deck_cn = _make_custom_deck(
        tmp_path / "cn",
        "cn-launch-stage",
        [
            {"id": "stage-soft", "role": "hero-visual", "aspect": "16:9", "safe_zone": "top", "prompt": "Dark titanium chassis"},
            {"id": "stage-none", "role": "hero-visual", "aspect": "16:9", "safe_zone": "none", "prompt": "Dark lens"},
            {"id": "stage-bleed", "role": "full-bleed-backdrop", "aspect": "16:9", "safe_zone": "top", "prompt": "Dark horizon"},
        ],
    )
    plan_cn = {item.image_id: item for item in image_pipeline.build_image_plan(deck_cn)}
    assert plan_cn["stage-soft"].edge_fade is True
    assert plan_cn["stage-none"].edge_fade is False
    assert plan_cn["stage-bleed"].edge_fade is False


def test_prompt_assembly_dedup_none_safe_zone_and_cutout_isolation(tmp_path: Path) -> None:
    cn_style = json.loads((PRESETS_DIR / "cn-launch-stage.json").read_text(encoding="utf-8"))
    direction = cn_style["image_direction"]
    deck = _make_custom_deck(
        tmp_path,
        "cn-launch-stage",
        [
            {
                "id": "p-dedup",
                "role": "hero-visual",
                "aspect": "16:9",
                "safe_zone": "none",
                "prompt": f"Sculpted processor core. {direction}",
            },
            {
                "id": "c-core",
                "role": "hero-cutout",
                "kind": "cutout",
                "aspect": "1:1",
                "prompt": "Floating dark anodized chip module with translucent cyan edge",
            },
        ],
    )
    plan = {item.image_id: item for item in image_pipeline.build_image_plan(deck)}

    # Deduplication & safe_zone='none' skipped
    photo_prompt = plan["p-dedup"].art_directed_prompt
    assert photo_prompt.lower().count("dramatic flagship hardware keynote stage photography") == 1
    assert "smoothly dissolve" not in photo_prompt
    assert "Composition negative space" not in photo_prompt
    assert plan["p-dedup"].safe_zone == ""

    # Cutout does NOT inherit photographic backdrop/haze direction
    cutout_prompt = plan["c-core"].art_directed_prompt
    assert "obsidian dark studio backdrop" not in cutout_prompt.lower()
    assert "horizon haze" not in cutout_prompt.lower()
    assert "Material & lighting:" in cutout_prompt
    assert "#22D3EE" in cutout_prompt
    assert cutout_prompt.rstrip(".").endswith(image_pipeline.TRANSPARENCY_CLAUSE)


def test_storyboard_schema_validates_safe_zone_enum_and_edge_fade() -> None:
    import validate

    base_sb = {
        "deck": "sz-test",
        "canvas": "ppt169",
        "motion_language": "claude",
        "slides": [
            {
                "id": "01_cover",
                "role": "cover",
                "archetype": "cover-hero",
                "message": "test",
                "content": {},
                "hierarchy": ["headline"],
                "density": "anchor",
                "images": [
                    {
                        "id": "hero",
                        "role": "hero-visual",
                        "safe_zone": "top-left",
                        "edge_fade": False,
                    }
                ],
                "motion": {"units": [{"id": "headline", "role": "hero"}], "transition": "default"},
            }
        ],
    }
    assert validate.validate_data("storyboard", base_sb).ok is True

    bad_sb = json.loads(json.dumps(base_sb))
    bad_sb["slides"][0]["images"][0]["safe_zone"] = "center"
    bad_res = validate.validate_data("storyboard", bad_sb)
    assert bad_res.ok is False
    assert any("safe_zone" in err for err in bad_res.errors)
