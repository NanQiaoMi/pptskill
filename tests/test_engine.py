from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest
from pptx import Presentation

import engine

REPO_ROOT = Path(__file__).resolve().parents[1]
ENGINE_SCRIPT = REPO_ROOT / "skill" / "deck-designer" / "scripts" / "engine.py"
VENDOR = REPO_ROOT / "vendor" / "ppt-master"


STYLE = {
    "preset": "swiss-minimal",
    "engine": {"visual_style": "swiss-minimal", "mode": "pyramid"},
    "palette": {
        "bg": "#FAFAF7",
        "text": "#111111",
        "muted": "#6B6B6B",
        "accent": "#E4572E",
    },
    "type": {
        "latin": "Segoe UI",
        "cjk": "Microsoft YaHei",
        "scale": 1.333,
        "body_px": 24,
    },
    "shape_language": "直角、细线、无阴影",
    "image_direction": "高对比黑白摄影，留出左侧文字区",
    "motion_language": "apple",
    "reference_images": [],
}

BRIEF = {
    "purpose": "product-launch",
    "audience": "外部客户，非技术",
    "duration_min": 15,
    "slide_count": {"min": 2, "max": 2},
    "tone": "沉稳、有信心",
    "must_keep": ["90 分钟"],
    "brand": {"colors": ["#0A0A0A"], "fonts": [], "logo": None},
    "delivery": {"mode": "presenter", "software": "PowerPoint 365"},
    "language": "zh-CN",
}

STORYBOARD = {
    "deck": "engine-wave1",
    "canvas": "ppt169",
    "language": "zh-CN",
    "motion_language": "apple",
    "slides": [
        {
            "id": "01_cover",
            "role": "cover",
            "archetype": "cover-hero",
            "message": "让会议回到决策",
            "content": {
                "headline": "让会议回到决策",
                "subtitle": "一套更清晰的团队协作方式",
            },
            "hierarchy": ["headline", "subtitle"],
            "density": "anchor",
            "images": [],
            "motion": {
                "units": [
                    {"id": "title", "role": "hero"},
                    {"id": "subtitle", "role": "secondary"},
                ],
                "transition": "default",
            },
            "morph_to_next": {"title": "hero-number"},
            "notes": "让观众先感受问题，停顿一秒。",
        },
        {
            "id": "02_metric",
            "role": "content",
            "archetype": "big-kpi",
            "message": "用户每天浪费 90 分钟",
            "content": {
                "headline": "90 分钟",
                "support": "每天浪费在工具切换上的时间",
            },
            "hierarchy": ["headline", "support"],
            "density": "breathing",
            "images": [],
            "motion": {
                "units": [
                    {"id": "hero-number", "role": "hero"},
                    {"id": "support", "role": "secondary"},
                ],
                "transition": "continuity",
            },
            "notes": "停两秒，让数字落地。",
        },
    ],
}

ANIMATIONS = {
    "version": 1,
    "defaults": {
        "transition": {"effect": "fade", "duration": 0.5},
        "animation": {"effect": "none", "trigger": "after-previous"},
    },
    "slides": {
        "02_metric": {
            "transition": {"effect": "morph", "duration": 0.8},
            "morph": {
                "from": "01_cover",
                "pairs": {
                    "hero-number": {
                        "from": "title",
                        "to": "hero-number",
                    }
                },
            },
            "groups": {
                "hero-number": {
                    "effects": [
                        {
                            "effect": "entrance_faded_zoom",
                            "duration": 0.6,
                            "accelerate": 0.0,
                            "decelerate": 0.9,
                            "trigger": "after-previous",
                            "delay": 0.0,
                            "order": 1,
                        }
                    ]
                },
                "support": {
                    "effects": [
                        {
                            "effect": "entrance_fade",
                            "duration": 0.5,
                            "accelerate": 0.0,
                            "decelerate": 0.8,
                            "trigger": "with-previous",
                            "delay": 0.09,
                            "order": 2,
                        }
                    ]
                },
            },
        }
    },
}

SVG_01 = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" lang="zh-CN" data-pptx-page-role="cover" font-family="Segoe UI, Microsoft YaHei">
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="title" data-pptx-bounds="72 100 1100 180">
    <text x="72" y="220" font-size="64" font-weight="bold" fill="#111111">让会议回到决策</text>
  </g>
  <g id="subtitle" data-pptx-bounds="72 320 900 100">
    <text x="72" y="380" font-size="28" fill="#6B6B6B">一套更清晰的团队协作方式</text>
  </g>
</svg>
"""

SVG_02 = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" lang="zh-CN" data-pptx-page-role="content" font-family="Segoe UI, Microsoft YaHei">
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="hero-number" data-pptx-bounds="72 100 1000 220">
    <text x="72" y="260" font-size="96" font-weight="bold" fill="#E4572E">90 分钟</text>
  </g>
  <g id="support" data-pptx-bounds="72 380 1000 120">
    <text x="72" y="440" font-size="32" fill="#111111">每天浪费在工具切换上的时间</text>
  </g>
</svg>
"""


def write_json(path: Path, data) -> Path:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def run_engine_cli(*arguments: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-B", str(ENGINE_SCRIPT), *arguments],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )


def build_authored_deck(base_dir: Path) -> Path:
    deck = engine.init_deck(base_dir / "authored-deck")
    source = base_dir / "sample-source.md"
    source.write_text(
        "# 产品发布\n\n这个样例来自一份 Markdown 源文件。\n",
        encoding="utf-8",
    )
    engine.ingest_sources(deck, [source], images=False)
    write_json(deck / "brief.json", BRIEF)
    write_json(deck / "style.json", STYLE)
    write_json(deck / "storyboard.json", STORYBOARD)
    engine.calibrate_typography(deck)
    engine.authoring_brief(deck)
    (deck / "svg_output" / "01_cover.svg").write_text(SVG_01, encoding="utf-8")
    (deck / "svg_output" / "02_metric.svg").write_text(SVG_02, encoding="utf-8")
    engine.sync_notes(deck)
    write_json(deck / "animations.json", ANIMATIONS)
    quality = engine.quality_check(deck, stage="final")
    assert quality["ok"], quality["stdout"] + quality["stderr"]
    return deck


@pytest.fixture(scope="module")
def authored_deck(tmp_path_factory) -> Path:
    base = tmp_path_factory.mktemp("engine-wave1")
    return build_authored_deck(base)


def test_check_env_json_reports_ready_engine():
    report = engine.check_environment()
    assert report["ok"], report["errors"]
    assert report["python"]["version_ok"] is True
    assert report["engine"]["path"] == str(VENDOR.resolve())
    assert report["engine"]["version"] == "6.11.0"
    assert report["engine"]["version_ok"] is True
    assert report["engine"]["attribution_guard_ok"] is True
    assert all(report["imports"].values())
    assert report["chrome"]["found"] is True
    assert Path(report["chrome"]["path"]).is_file()


def test_engine_cli_check_env_json():
    result = run_engine_cli("check-env", "--json")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["engine"]["version"] == "6.11.0"


def test_find_engine_dir_and_attribution_guard(monkeypatch):
    assert engine.find_engine_dir() == VENDOR.resolve()
    monkeypatch.setenv("PPT_MASTER_DIR", str(VENDOR))
    assert engine.find_engine_dir() == VENDOR.resolve()
    monkeypatch.setenv("PPT_MASTER_DIR", str(VENDOR / "does-not-exist"))
    with pytest.raises(engine.EngineIntegrityError):
        engine.find_engine_dir()

    engine.run_attribution_guard(VENDOR)
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    guard = subprocess.run(
        [sys.executable, "-B", str(VENDOR / "scripts" / "attribution_guard.py")],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert guard.returncode == 0, guard.stderr


def test_init_uses_exact_target_directory_and_creates_workspace(tmp_path):
    target = tmp_path / "Exact Deck Name"
    deck = engine.init_deck(target)
    assert deck == target.resolve()
    assert deck.name == "Exact Deck Name"
    for name in (
        "sources",
        "svg_output",
        "notes",
        "exports",
        "validation",
        "preview",
    ):
        assert (deck / name).is_dir(), name

    marker = deck / "stale.txt"
    marker.write_text("stale", encoding="utf-8")
    with pytest.raises(engine.EngineCommandError):
        engine.init_deck(target)
    deck = engine.init_deck(target, force=True)
    assert not marker.exists()
    assert (deck / "svg_output").is_dir()


def test_engine_cli_init_uses_exact_target_directory(tmp_path):
    target = tmp_path / "cli-deck"
    result = run_engine_cli("init", str(target), "--format", "ppt169")
    assert result.returncode == 0, result.stderr
    assert str(target.resolve()) in result.stdout
    assert target.is_dir()
    assert (target / "svg_output").is_dir()


def test_ingest_writes_markdown_to_sources(tmp_path):
    deck = tmp_path / "ingest-deck"
    deck.mkdir()
    source = tmp_path / "notes-source.md"
    source.write_text("# Ingest\n\nA short source document.\n", encoding="utf-8")
    result = engine.ingest_sources(deck, [source], images=False)
    assert result["ok"] is True
    markdown_paths = [Path(path) for path in result["markdown"]]
    assert markdown_paths
    markdown = markdown_paths[0]
    assert markdown.parent == (deck / "sources").resolve()
    assert "A short source document." in markdown.read_text(encoding="utf-8")


def test_calibrate_and_authoring_brief(authored_deck):
    calibration = authored_deck / "validation" / "typography_calibration.txt"
    assert calibration.is_file()
    calibration_text = calibration.read_text(encoding="utf-8")
    assert "role | family | size" in calibration_text
    for role in ("body", "subtitle", "title", "hero", "kicker", "caption"):
        assert role in calibration_text

    prompt_path = authored_deck / "authoring-prompt.md"
    assert prompt_path.is_file()
    prompt = prompt_path.read_text(encoding="utf-8")
    required_fragments = [
        'viewBox="0 0 1280 720"',
        'lang="zh-CN"',
        'data-pptx-page-role="cover"',
        'font-family="Segoe UI, Microsoft YaHei"',
        '<rect id="bg" data-pptx-role="background"',
        "data-pptx-bounds",
        "01_cover.svg",
        "02_metric.svg",
        "hero-number",
        "Morph",
        "final",
    ]
    for fragment in required_fragments:
        assert fragment in prompt, fragment


def test_verify_alignment_passes(authored_deck):
    result = engine.verify_alignment(authored_deck)
    assert result.ok, result.errors
    assert [slide["id"] for slide in result.slides] == ["01_cover", "02_metric"]
    assert result.svg_files == ["01_cover.svg", "02_metric.svg"]


def test_verify_alignment_catches_missing_direct_root_group(authored_deck, tmp_path):
    deck = tmp_path / "missing-group"
    shutil.copytree(authored_deck, deck)
    svg_path = deck / "svg_output" / "02_metric.svg"
    svg_path.write_text(
        svg_path.read_text(encoding="utf-8").replace(
            '<g id="hero-number"', '<g id="hero-number-renamed"', 1
        ),
        encoding="utf-8",
    )
    result = engine.verify_alignment(deck)
    assert not result.ok
    assert any(
        "hero-number" in error and "direct-root" in error
        for error in result.errors
    )


def test_verify_alignment_catches_overlapping_bounds(authored_deck, tmp_path):
    deck = tmp_path / "overlap"
    shutil.copytree(authored_deck, deck)
    svg_path = deck / "svg_output" / "02_metric.svg"
    svg_path.write_text(
        svg_path.read_text(encoding="utf-8").replace(
            'data-pptx-bounds="72 380 1000 120"',
            'data-pptx-bounds="72 200 1000 120"',
            1,
        ),
        encoding="utf-8",
    )
    result = engine.verify_alignment(deck)
    assert not result.ok
    assert any("overlaps" in error for error in result.errors)


def test_verify_alignment_catches_filename_and_root_metadata(tmp_path, authored_deck):
    deck = tmp_path / "metadata"
    shutil.copytree(authored_deck, deck)
    (deck / "svg_output" / "02_metric.svg").rename(
        deck / "svg_output" / "03_metric.svg"
    )
    svg_path = deck / "svg_output" / "01_cover.svg"
    svg_path.write_text(
        svg_path.read_text(encoding="utf-8").replace(
            'data-pptx-page-role="cover"', 'data-pptx-page-role="content"', 1
        ),
        encoding="utf-8",
    )
    result = engine.verify_alignment(deck)
    assert not result.ok
    assert any("unexpected SVG page" in error for error in result.errors)
    assert any("data-pptx-page-role" in error for error in result.errors)


def test_engine_cli_verify_alignment_json(authored_deck):
    result = run_engine_cli("verify-alignment", str(authored_deck), "--json")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert len(payload["slides"]) == 2


def test_sync_notes_generates_total_and_per_slide_notes(authored_deck):
    total = authored_deck / "notes" / "total.md"
    assert total.is_file()
    text = total.read_text(encoding="utf-8")
    assert "# Slide 1" in text
    assert "# Slide 2" in text
    assert "让观众先感受问题" in text
    assert "停两秒" in text
    assert (authored_deck / "notes" / "01_cover.md").is_file()
    assert (authored_deck / "notes" / "02_metric.md").is_file()


def test_sync_notes_falls_back_to_message(authored_deck, tmp_path):
    deck = tmp_path / "notes-fallback"
    shutil.copytree(authored_deck, deck)
    storyboard = json.loads((deck / "storyboard.json").read_text(encoding="utf-8"))
    storyboard["slides"][1]["notes"] = "  "
    write_json(deck / "storyboard.json", storyboard)
    engine.sync_notes(deck)
    total = (deck / "notes" / "total.md").read_text(encoding="utf-8")
    assert "用户每天浪费 90 分钟" in total


def test_quality_check_writes_final_report(authored_deck):
    result = engine.quality_check(authored_deck, stage="final")
    assert result["ok"] is True, result["stdout"] + result["stderr"]
    report_path = Path(result["report"])
    assert report_path.is_file()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["summary"]["errors"] == 0
    assert report["summary"]["total"] == 2


def test_list_groups_and_validate_animations(authored_deck):
    groups = engine.list_groups(authored_deck)
    assert groups["ok"] is True
    assert any("01_cover:" in line and "title" in line for line in groups["lines"])
    assert any("02_metric:" in line and "hero-number" in line for line in groups["lines"])

    animations = engine.validate_animations(authored_deck)
    assert animations["ok"] is True, animations["stdout"] + animations["stderr"]
    assert "validated successfully" in animations["stdout"]


def test_export_produces_valid_pptx_with_notes_and_morph(authored_deck, tmp_path):
    output = tmp_path / "wave1-export.pptx"
    exported = engine.export_deck(authored_deck, output=output, notes=True)
    assert exported == output.resolve()
    assert exported.is_file()
    assert exported.stat().st_size > 0

    presentation = Presentation(str(exported))
    assert len(presentation.slides) == 2
    assert presentation.slides[0].has_notes_slide
    notes_text = presentation.slides[0].notes_slide.notes_text_frame.text
    assert "让观众先感受问题" in notes_text

    with ZipFile(exported) as package:
        slide2_xml = package.read("ppt/slides/slide2.xml").decode("utf-8")
    assert "!!hero-number" in slide2_xml


def test_sync_icons_and_finalize_embeds_icons_into_svg_output(authored_deck, tmp_path):
    deck = tmp_path / "icons-deck"
    shutil.copytree(authored_deck, deck)
    synced = engine.sync_icons(deck, ["phosphor-duotone/stack"])
    assert synced["ok"] is True
    assert (deck / "icons" / "phosphor-duotone" / "stack.svg").is_file()

    cover_path = deck / "svg_output" / "01_cover.svg"
    cover_svg = cover_path.read_text(encoding="utf-8")
    cover_svg = cover_svg.replace(
        "</g>\n</svg>",
        '  <use data-icon="phosphor-duotone/stack" x="80" y="540" width="28" height="28" fill="#E4572E"/>\n  </g>\n</svg>',
        1,
    )
    cover_path.write_text(cover_svg, encoding="utf-8")

    finalized = engine.finalize_svgs(deck, only=["embed-icons"])
    assert finalized["ok"] is True
    assert finalized["synced_to_output"]
    updated_svg = cover_path.read_text(encoding="utf-8")
    assert "data-icon=" not in updated_svg
    assert "<path " in updated_svg

    quality = engine.quality_check(deck, stage="final")
    assert quality["ok"] is True, quality["stdout"] + quality["stderr"]


def test_vendor_tree_has_no_tracked_modifications():
    result = subprocess.run(
        [
            "git",
            "status",
            "--porcelain",
            "--untracked-files=no",
            "--",
            "vendor/ppt-master",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == ""


# ---------------------------------------------------------------------------
# M9 T6 Integration tests: flagship font quoting, DNA + exemplar authoring
# brief, default font embedding / bundling / graceful skip, and G4 gate wiring
# ---------------------------------------------------------------------------

PRESET_DIR = REPO_ROOT / "skill" / "deck-designer" / "references" / "style-presets"


def _load_preset(name: str) -> dict:
    return json.loads((PRESET_DIR / f"{name}.json").read_text(encoding="utf-8"))


def _import_test_fonts_helper():
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    import test_fonts  # type: ignore

    return test_fonts


def _build_flagship_editorial_deck(base_dir: Path) -> Path:
    """Create a valid 2-slide editorial-magazine deck for M9 integration tests."""
    deck = engine.init_deck(base_dir / "editorial-deck")
    style = _load_preset("editorial-magazine")
    brief = dict(BRIEF)
    brief["slide_count"] = {"min": 2, "max": 3}
    storyboard = {
        "deck": "editorial-m9-test",
        "canvas": "ppt169",
        "language": "zh-CN",
        "motion_language": "claude",
        "slides": [
            {
                "id": "01_cover",
                "role": "cover",
                "archetype": "cover-hero",
                "message": "把创造流接回来",
                "content": {
                    "headline": "把创造流接回来",
                    "subtitle": "编辑部季刊测试样本",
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
                "notes": "开场定调，先留白再展开观点。",
            },
            {
                "id": "02_metric",
                "role": "content",
                "archetype": "big-kpi",
                "message": "每周找回 8 小时专注时间",
                "content": {
                    "metric": "8.2h",
                    "label": "每周找回深度创作时间",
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
                "notes": "数字本身即主角。",
            },
        ],
    }
    write_json(deck / "brief.json", brief)
    write_json(deck / "style.json", style)
    write_json(deck / "storyboard.json", storyboard)

    body_stack = engine.canonical_font_stack(style, role="body")
    display_stack = engine.canonical_font_stack(style, role="display")
    numeric_stack = engine.canonical_font_stack(style, role="numeric")

    svg_cover = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" lang="zh-CN" data-pptx-page-role="cover" font-family="{body_stack}">
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#F5F0E6"/>
  <g id="headline" data-pptx-bounds="84 152 716 200">
    <text x="84" y="248" font-family="{display_stack}" font-size="76" font-weight="600" fill="#1B1917">把创造流接回来</text>
  </g>
  <g id="subtitle" data-pptx-bounds="84 392 640 80">
    <text x="84" y="440" font-family="{body_stack}" font-size="24" font-weight="400" fill="#5F584F">编辑部季刊排版与字体嵌入测试</text>
  </g>
</svg>
"""
    svg_kpi = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" lang="zh-CN" data-pptx-page-role="content" font-family="{body_stack}">
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#F5F0E6"/>
  <g id="metric" data-pptx-bounds="84 160 600 180">
    <text x="84" y="296" font-family="{numeric_stack}" font-size="108" font-weight="600" fill="#A63D2F">8.2h</text>
  </g>
  <g id="label" data-pptx-bounds="84 384 680 96">
    <text x="84" y="432" font-family="{body_stack}" font-size="26" font-weight="400" fill="#1B1917">每周找回深度创作时间</text>
  </g>
</svg>
"""
    (deck / "svg_output" / "01_cover.svg").write_text(svg_cover, encoding="utf-8")
    (deck / "svg_output" / "02_metric.svg").write_text(svg_kpi, encoding="utf-8")
    engine.sync_notes(deck)
    quality = engine.quality_check(deck, stage="final")
    assert quality["ok"], quality["stdout"] + quality["stderr"]
    return deck


def test_canonical_font_stack_flagship_quoting_and_legacy_preserved():
    for preset_name in engine.FLAGSHIP_PRESETS:
        style = _load_preset(preset_name)
        assert engine.is_flagship_style(style) is True
        body_stack = engine.canonical_font_stack(style)
        assert body_stack
        assert "'" in body_stack
        # Generic CSS families must remain unquoted
        for generic in ("sans-serif", "serif", "monospace"):
            assert f"'{generic}'" not in body_stack
        stacks = engine.role_font_stacks(style)
        assert {"display", "heading", "body", "numeric", "caption"} <= set(stacks)

    editorial = _load_preset("editorial-magazine")
    display_stack = engine.canonical_font_stack(editorial, role="display")
    assert "'Source Serif 4'" in display_stack
    assert "'Source Han Serif SC'" in display_stack
    assert "'Georgia'" in display_stack
    assert display_stack.endswith(", serif")

    body_stack = engine.canonical_font_stack(editorial, role="body")
    assert "'Source Han Sans SC'" in body_stack
    assert "'Inter'" in body_stack
    assert body_stack.endswith(", sans-serif")

    # Legacy presets must retain exact unquoted PPT-safe projection
    swiss_legacy = _load_preset("swiss-minimal")
    assert engine.is_flagship_style(swiss_legacy) is False
    assert engine.canonical_font_stack(swiss_legacy) == "Segoe UI, Microsoft YaHei"

    warm_legacy = _load_preset("warm-editorial")
    assert engine.is_flagship_style(warm_legacy) is False
    assert engine.canonical_font_stack(warm_legacy) == "Georgia, SimSun"


def test_authoring_brief_flagship_injects_dna_exemplars_fonts_and_anti_template(tmp_path):
    from PIL import Image

    deck = _build_flagship_editorial_deck(tmp_path)
    # Add a 3rd slide whose archetype has NO exemplar to test graceful fallback
    sb = json.loads((deck / "storyboard.json").read_text(encoding="utf-8"))
    sb["slides"].append(
        {
            "id": "03_thesis",
            "role": "content",
            "archetype": "statement",
            "message": "好排版先做减法",
            "content": {"headline": "好排版先做减法", "support": "删掉无意义装饰"},
            "hierarchy": ["headline", "support"],
            "density": "anchor",
            "images": [],
            "motion": {
                "units": [
                    {"id": "headline", "role": "hero"},
                    {"id": "support", "role": "secondary"},
                ],
                "transition": "default",
            },
            "notes": "收束观点。",
        }
    )
    write_json(deck / "storyboard.json", sb)

    # Create fixture exemplars: small cover-hero (<12KB), large big-kpi (>12KB), missing statement
    exemplars_root = tmp_path / "exemplars"
    ex_dir = exemplars_root / "editorial-magazine"
    ex_dir.mkdir(parents=True)

    small_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" '
        'data-pptx-page-role="cover" font-family="\'Source Han Sans SC\', \'Inter\'">\n'
        '  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#F5F0E6"/>\n'
        '  <g id="headline" data-pptx-bounds="84 152 716 200"><text x="84" y="240" font-size="76">EXEMPLAR_SMALL_MARKER</text></g>\n'
        "</svg>\n"
    )
    (ex_dir / "cover-hero.svg").write_text(small_svg, encoding="utf-8")
    Image.new("RGB", (160, 90), (245, 240, 230)).save(ex_dir / "cover-hero.png")
    (ex_dir / "cover-hero.md").write_text(
        "RATIONALE_COVER_MARKER: 8+4 asymmetric masthead with 1px rules and zero cards.\n",
        encoding="utf-8",
    )

    # Large SVG (> 12 KB) to trigger excerpt truncation
    filler = "\n".join(
        f'  <!-- padding line {idx:04d} {"x" * 60} -->' for idx in range(200)
    )
    large_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" '
        'data-pptx-page-role="content">\n'
        '  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#F5F0E6"/>\n'
        '  <g id="metric" data-pptx-bounds="84 160 600 180"><text x="84" y="280" font-size="108">92%</text></g>\n'
        f"{filler}\n"
        "  <!-- TAIL_MARKER_SHOULD_NOT_APPEAR -->\n"
        "</svg>\n"
    )
    assert len(large_svg.encode("utf-8")) > engine.EXEMPLAR_FULL_SVG_MAX_BYTES
    (ex_dir / "big-kpi.svg").write_text(large_svg, encoding="utf-8")
    (ex_dir / "big-kpi.md").write_text(
        "RATIONALE_KPI_MARKER: Single 108px serif numeral paired with restrained commentary.\n",
        encoding="utf-8",
    )

    brief_path = engine.authoring_brief(deck, exemplars_dir=exemplars_root)
    text = brief_path.read_text(encoding="utf-8")

    # (a) Style DNA injected (grid, type roles, signature moves, forbidden, image direction)
    assert "## 2. Style DNA & visual direction" in text
    assert "references/styles/editorial-magazine.md" in text
    assert "margin_x" in text
    assert "Kinfolk and Monocle" in text
    assert "禁止圆角 SaaS 卡片" in text
    assert "报眉通栏 + 8+4 不对称封面" in text

    # (b) Exemplars: small SVG embedded in full, large SVG truncated with path, missing falls back cleanly
    assert "Match this quality bar" in text
    assert "do not copy exemplar text" in text
    assert "EXEMPLAR_SMALL_MARKER" in text
    assert "RATIONALE_COVER_MARKER" in text
    assert "cover-hero.png" in text
    assert "RATIONALE_KPI_MARKER" in text
    assert "truncated" in text
    assert "TAIL_MARKER_SHOULD_NOT_APPEAR" not in text
    assert "No exemplar found for style `editorial-magazine` / archetype `statement`" in text

    # (c) Typography rules & exact quoted role stacks
    assert "## 3. Typography rules & role font-family stacks" in text
    assert "'Source Serif 4', 'Source Han Serif SC'" in text
    assert "'Inter', 'Source Han Sans SC'" in text
    assert "body >= 22px" in text
    assert "Do NOT write `font-variant-numeric`" in text
    assert 'text-anchor="end"' in text
    assert 'do NOT write `data-pptx-role="chart"`' in text

    # (d) Anti-template checklist & removal of old card/pill forcing prose
    assert "## 4. Anti-template & Style-DNA craft checklist" in text
    for code in (
        "MIN_FONT_SIZE",
        "TEXT_BLOCK_COUNT",
        "CARD_COUNT",
        "NESTED_CARD",
        "PILL_TAG_COUNT",
        "KICKER_REPETITION",
        "WHITESPACE_RATIO",
        "ARCHETYPE_DIVERSITY",
        "FONT_ROLE_MISMATCH",
        "PROGRESS_BAR_DECOR",
    ):
        assert code in text, code
    assert "raised focal cards/CTAs, pill badges" not in text
    assert "metric bar, deliverable tag" not in text

    # Verify CLI --exemplars flag works identically
    cli_out = tmp_path / "cli-brief.md"
    proc = run_engine_cli(
        "authoring-brief",
        str(deck),
        "--exemplars",
        str(exemplars_root),
        "-o",
        str(cli_out),
    )
    assert proc.returncode == 0, proc.stderr
    assert "EXEMPLAR_SMALL_MARKER" in cli_out.read_text(encoding="utf-8")


def test_export_embeds_fonts_with_fixture_fonts_bundles_and_skips_gracefully(tmp_path):
    test_fonts = _import_test_fonts_helper()
    fixture_fonts = test_fonts.create_fixture_fonts_dir(tmp_path)
    deck = _build_flagship_editorial_deck(tmp_path)

    # 1. Default export with fixture fonts + --bundle-fonts -> embeds EOT 2.2 & writes exports/fonts/
    out_embedded = deck / "exports" / "editorial-embedded.pptx"
    report = engine.export_deck(
        deck,
        output=out_embedded,
        notes=True,
        embed_fonts=True,
        bundle_fonts=True,
        fonts_dir=fixture_fonts,
        return_report=True,
    )
    assert isinstance(report, dict)
    assert report["ok"] is True
    embed = report["font_embed"]
    assert embed["status"] == "embedded", embed
    assert embed["vendor_contract_ok"] is True
    assert len(embed["parts"]) >= 2

    with ZipFile(out_embedded) as pkg:
        names = set(pkg.namelist())
        fnt_parts = [n for n in names if n.startswith("ppt/fonts/") and n.endswith(".fntdata")]
        assert fnt_parts
        pres_xml = pkg.read("ppt/presentation.xml").decode("utf-8")
        assert 'embedTrueTypeFonts="1"' in pres_xml
        assert "embeddedFontLst" in pres_xml
        theme_xml = pkg.read("ppt/theme/theme1.xml").decode("utf-8")
        assert "Source Serif 4" in theme_xml or "Inter" in theme_xml
        assert "Noto Serif SC" in theme_xml or "Noto Sans SC" in theme_xml

    bundle = embed["bundle"]
    assert bundle is not None
    bundle_dir = Path(bundle["bundle_dir"])
    assert bundle_dir.is_dir()
    assert (bundle_dir / "OFL.txt").is_file()
    assert (bundle_dir / "安装字体说明.md").is_file()
    assert list(bundle_dir.glob("*.ttf"))

    # 2. CLI --no-embed-fonts --json -> skips embedding cleanly
    out_no_embed = deck / "exports" / "editorial-no-embed.pptx"
    proc_no = run_engine_cli(
        "export",
        str(deck),
        "-o",
        str(out_no_embed),
        "--no-embed-fonts",
        "--json",
    )
    assert proc_no.returncode == 0, proc_no.stderr
    payload_no = json.loads(proc_no.stdout)
    assert payload_no["font_embed"]["status"] == "disabled"
    with ZipFile(out_no_embed) as pkg:
        assert not [n for n in pkg.namelist() if n.startswith("ppt/fonts/")]

    # 3. CLI with missing/empty fonts dir -> graceful skip (exit 0)
    empty_fonts = tmp_path / "empty-fonts"
    empty_fonts.mkdir()
    out_skip = deck / "exports" / "editorial-skip.pptx"
    proc_skip = run_engine_cli(
        "export",
        str(deck),
        "-o",
        str(out_skip),
        "--fonts-dir",
        str(empty_fonts),
        "--json",
    )
    assert proc_skip.returncode == 0, proc_skip.stderr
    payload_skip = json.loads(proc_skip.stdout)
    assert payload_skip["font_embed"]["status"] == "skipped"
    assert out_skip.is_file()


def test_g4_prepare_and_g4_verify_gate_wiring(tmp_path):
    deck = _build_flagship_editorial_deck(tmp_path)
    prep = engine.g4_prepare(deck)
    assert prep["ok"] is True, prep["errors"]
    assert prep["layer1"]["quality_check_ok"] is True
    assert prep["layer1"]["alignment_ok"] is True
    assert prep["layer2"]["ok"] is True
    assert Path(prep["layer2"]["deck_lint_json"]).is_file()
    assert Path(prep["layer2"]["qa_report_md"]).is_file()
    assert (deck / "snapshots" / "contact_sheet.png").is_file()
    packet_dir = deck / "validation" / "review_packet"
    assert (packet_dir / "thumbnail_strip_25pct.png").is_file()
    assert (packet_dir / "scores_template.json").is_file()

    # Before recording visual_review.json, g4-verify must fail cleanly
    before = engine.g4_verify(deck)
    assert before["ok"] is False

    # Record a valid passing visual review round and verify g4-verify passes
    scripts_dir = str(REPO_ROOT / "skill" / "deck-designer" / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import visual_review

    scores_payload = {
        "reviewer": "test-agent",
        "slides": {
            slide_id: {
                "scores": {
                    dim: {
                        "score": 4,
                        "observation": f"{slide_id} {dim}: verified clean spacing, strong contrast, and aligned editorial hierarchy in rendered PNG.",
                    }
                    for dim in visual_review.DIMENSION_KEYS
                },
                "overall_note": "Clean editorial layout with deliberate whitespace and crisp hierarchy.",
                "rework": [],
            }
            for slide_id in ("01_cover", "02_metric")
        },
    }
    # Boost one dimension to 5 per slide so deck_avg >= 4.2
    for slide_id in ("01_cover", "02_metric"):
        scores_payload["slides"][slide_id]["scores"]["whitespace_breathing"]["score"] = 5
        scores_payload["slides"][slide_id]["scores"]["focal_hierarchy"]["score"] = 5

    scores_file = packet_dir / "scores.json"
    write_json(scores_file, scores_payload)
    visual_review.record_review(deck, scores_file)

    after = engine.g4_verify(deck, md_path=deck / "validation" / "visual_review.md")
    assert after["ok"] is True, after["errors"]
    assert (deck / "validation" / "visual_review.md").is_file()


def test_calibrate_flagship_uses_per_role_families(tmp_path):
    deck = _build_flagship_editorial_deck(tmp_path)
    cal = engine.calibrate_typography(deck)
    assert cal["ok"] is True
    assert cal["role_families"]["body"] == "Inter, Source Han Sans SC"
    assert cal["role_families"]["subtitle"] == "Inter, Source Han Sans SC"
    assert cal["role_families"]["caption"] == "Inter, Source Han Sans SC"
    assert cal["role_families"]["kicker"] == "Inter, Source Han Sans SC"
    assert cal["role_families"]["title"] == "Source Serif 4, Source Han Serif SC"
    assert cal["role_families"]["hero"] == "Source Serif 4, Source Han Serif SC"
    text = Path(cal["path"]).read_text(encoding="utf-8")
    assert "body | Inter, Source Han Sans SC |" in text
    assert "title | Source Serif 4, Source Han Serif SC |" in text
    assert "hero | Source Serif 4, Source Han Serif SC |" in text


def test_export_writes_stable_latest_copy_in_exports(authored_deck, tmp_path):
    deck = tmp_path / "my-stable-deck"
    shutil.copytree(authored_deck, deck)
    report = engine.export_deck(deck, notes=True, embed_fonts=False, return_report=True)
    assert isinstance(report, dict)
    assert report["ok"] is True
    exported = Path(report["pptx"])
    latest = Path(report["latest_pptx"])
    assert exported.is_file()
    assert latest == (deck / "exports" / "my-stable-deck.pptx").resolve()
    assert latest.is_file()
    assert len(Presentation(str(latest)).slides) == 2


def test_g4_verify_and_visual_review_check_resolve_relative_md_same_way(tmp_path, monkeypatch):
    work_dir = tmp_path / "work"
    work_dir.mkdir()
    deck = _build_flagship_editorial_deck(work_dir)
    prep = engine.g4_prepare(deck)
    assert prep["ok"] is True, prep["errors"]

    scripts_dir = str(REPO_ROOT / "skill" / "deck-designer" / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import visual_review

    scores_payload = {
        "reviewer": "test-agent",
        "slides": {
            slide_id: {
                "scores": {
                    dim: {
                        "score": 5 if dim in ("whitespace_breathing", "focal_hierarchy") else 4,
                        "observation": f"{slide_id} {dim}: clean editorial spacing and hierarchy.",
                    }
                    for dim in visual_review.DIMENSION_KEYS
                },
                "overall_note": "Clean editorial layout with balanced whitespace.",
                "rework": [],
            }
            for slide_id in ("01_cover", "02_metric")
        },
    }
    scores_file = deck / "validation" / "review_packet" / "scores.json"
    write_json(scores_file, scores_payload)
    visual_review.record_review(deck, scores_file)

    monkeypatch.chdir(tmp_path)
    rel_deck = Path("work") / deck.name
    rel_g4_md = rel_deck / "validation" / "vr_from_g4.md"
    rel_cli_md = rel_deck / "validation" / "vr_from_cli.md"
    rel_ext_g4 = Path("reports") / "ext_g4.md"
    rel_ext_cli = Path("reports") / "ext_cli.md"

    res_g4 = engine.g4_verify(rel_deck, md_path=rel_g4_md)
    assert res_g4["ok"] is True, res_g4["errors"]
    assert (tmp_path / rel_g4_md).is_file()
    assert not (deck / "work").exists()

    rc_cli = visual_review.main(["check", str(rel_deck), "--md", str(rel_cli_md)])
    assert rc_cli == 0
    assert (tmp_path / rel_cli_md).is_file()
    assert not (deck / "work").exists()

    res_ext = engine.g4_verify(rel_deck, md_path=rel_ext_g4)
    assert res_ext["ok"] is True
    assert (tmp_path / rel_ext_g4).is_file()

    rc_ext = visual_review.main(["check", str(rel_deck), "--md", str(rel_ext_cli)])
    assert rc_ext == 0
    assert (tmp_path / rel_ext_cli).is_file()

