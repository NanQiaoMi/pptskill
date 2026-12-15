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
