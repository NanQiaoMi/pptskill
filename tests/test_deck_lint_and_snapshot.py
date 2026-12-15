from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageStat

import deck_lint
import snapshot

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "skill" / "deck-designer" / "scripts"
LINT_SCRIPT = SCRIPTS / "deck_lint.py"
SNAPSHOT_SCRIPT = SCRIPTS / "snapshot.py"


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


def capsule(
    slide_id: str,
    role: str,
    archetype: str,
    message: str,
    content: dict,
    units: list[dict],
    density: str,
) -> dict:
    return {
        "id": slide_id,
        "role": role,
        "archetype": archetype,
        "message": message,
        "content": content,
        "hierarchy": [unit["id"] for unit in units],
        "density": density,
        "images": [],
        "motion": {"units": units, "transition": "default"},
        "notes": f"{message} 的讲者备注。",
    }


STORYBOARD = {
    "deck": "lint-snapshot-fixture",
    "canvas": "ppt169",
    "language": "zh-CN",
    "motion_language": "apple",
    "slides": [
        capsule(
            "01_cover",
            "cover",
            "cover-hero",
            "让会议回到决策",
            {"headline": "让会议回到决策", "subtitle": "一套更清晰的团队协作方式"},
            [
                {"id": "title", "role": "hero"},
                {"id": "subtitle", "role": "secondary"},
            ],
            "anchor",
        ),
        capsule(
            "02_problem",
            "content",
            "statement",
            "每天浪费 90 分钟",
            {
                "headline": "每天浪费 90 分钟",
                "support": "在七个工具之间反复切换，注意力被切碎。",
            },
            [
                {"id": "headline", "role": "hero"},
                {"id": "support", "role": "secondary"},
            ],
            "breathing",
        ),
        capsule(
            "03_three",
            "content",
            "three-pillar",
            "清晰来自三个动作",
            {
                "headline": "清晰来自三个动作",
                "p1": "统一入口",
                "p2": "减少切换",
                "p3": "沉淀决策",
            },
            [
                {"id": "headline", "role": "secondary"},
                {"id": "p1", "role": "supporting"},
                {"id": "p2", "role": "supporting"},
                {"id": "p3", "role": "supporting"},
            ],
            "dense",
        ),
        capsule(
            "04_close",
            "ending",
            "closing-cta",
            "从下一次会议开始",
            {"headline": "从下一次会议开始", "cta": "把决策写下来"},
            [
                {"id": "headline", "role": "hero"},
                {"id": "cta", "role": "supporting"},
            ],
            "anchor",
        ),
    ],
}


def animations_for(storyboard: dict) -> dict:
    slides = {}
    for slide in storyboard["slides"]:
        groups = {}
        for unit in slide["motion"]["units"]:
            effect = (
                "entrance_faded_zoom"
                if unit["role"] == "hero"
                else "entrance_fade"
            )
            groups[unit["id"]] = {
                "effects": [
                    {
                        "effect": effect,
                        "duration": 0.6 if unit["role"] == "hero" else 0.4,
                        "accelerate": 0.0,
                        "decelerate": 0.8,
                        "trigger": "after-previous",
                        "delay": 0.0,
                        "order": 1,
                    }
                ]
            }
        slides[slide["id"]] = {
            "transition": {"effect": "fade", "duration": 0.5},
            "groups": groups,
        }
    return {
        "version": 1,
        "defaults": {
            "transition": {"effect": "fade", "duration": 0.5},
            "animation": {"effect": "none", "trigger": "after-previous"},
        },
        "slides": slides,
    }


SVG_HEADER = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" '
    'lang="zh-CN" data-pptx-page-role="{role}" '
    'font-family="Segoe UI, Microsoft YaHei">'
)


SVG_01 = SVG_HEADER.format(role="cover") + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="title" data-pptx-bounds="80 150 1120 120">
    <text x="80" y="240" font-size="64" font-weight="bold" fill="#111111">让会议回到决策</text>
  </g>
  <g id="subtitle" data-pptx-bounds="80 330 900 70">
    <text x="80" y="380" font-size="28" fill="#6B6B6B">一套更清晰的团队协作方式</text>
  </g>
</svg>
"""


SVG_02 = SVG_HEADER.format(role="content") + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 120 1120 100">
    <text x="80" y="190" font-size="44" font-weight="bold" fill="#111111">每天浪费 90 分钟</text>
  </g>
  <g id="support" data-pptx-bounds="80 300 1120 160">
    <text x="80" y="370" font-size="24" fill="#6B6B6B">在七个工具之间反复切换，注意力被切碎。</text>
  </g>
</svg>
"""


SVG_03 = SVG_HEADER.format(role="content") + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 110 1120 80">
    <text x="80" y="168" font-size="40" font-weight="bold" fill="#111111">清晰来自三个动作</text>
  </g>
  <g id="p1" data-pptx-bounds="80 260 340 160">
    <text x="80" y="300" font-size="28" fill="#111111">统一入口</text>
    <text x="80" y="360" font-size="24" fill="#6B6B6B">把信息收进一个工作台。</text>
    <text x="80" y="400" font-size="24" fill="#6B6B6B">统一检索与权限。</text>
  </g>
  <g id="p2" data-pptx-bounds="450 260 340 160">
    <text x="450" y="300" font-size="28" fill="#111111">减少切换</text>
    <text x="450" y="360" font-size="24" fill="#6B6B6B">让上下文留在原地。</text>
    <text x="450" y="400" font-size="24" fill="#6B6B6B">切换次数减半。</text>
  </g>
  <g id="p3" data-pptx-bounds="820 260 340 160">
    <text x="820" y="300" font-size="28" fill="#111111">沉淀决策</text>
    <text x="820" y="360" font-size="24" fill="#6B6B6B">会议结束即形成记录。</text>
    <text x="820" y="400" font-size="24" fill="#6B6B6B">结论可被追溯。</text>
  </g>
  <g id="takeaway" data-pptx-bounds="80 470 1120 80">
    <text x="80" y="520" font-size="28" font-weight="bold" fill="#111111">三件事做到，会议就能少一半。</text>
  </g>
</svg>
"""


SVG_04 = SVG_HEADER.format(role="ending") + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 170 1120 120">
    <text x="80" y="260" font-size="56" font-weight="bold" fill="#111111">从下一次会议开始</text>
  </g>
  <g id="cta" data-pptx-bounds="80 360 700 80">
    <text x="80" y="410" font-size="24" fill="#111111">把决策写下来</text>
  </g>
</svg>
"""


SVGS = {
    "01_cover.svg": SVG_01,
    "02_problem.svg": SVG_02,
    "03_three.svg": SVG_03,
    "04_close.svg": SVG_04,
}


def write_json(path: Path, data) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def write_deck(
    root: Path,
    *,
    storyboard: dict | None = None,
    animations: dict | None = None,
    svgs: dict[str, str] | None = None,
) -> Path:
    deck = root / "deck"
    (deck / "svg_output").mkdir(parents=True, exist_ok=True)
    write_json(deck / "style.json", STYLE)
    board = storyboard or STORYBOARD
    write_json(deck / "storyboard.json", board)
    write_json(
        deck / "animations.json",
        animations if animations is not None else animations_for(board),
    )
    for name, text in (svgs or SVGS).items():
        (deck / "svg_output" / name).write_text(text, encoding="utf-8")
    return deck


@pytest.fixture()
def clean_deck(tmp_path: Path) -> Path:
    return write_deck(tmp_path)


def clone_deck(source: Path, target: Path) -> Path:
    shutil.copytree(source, target)
    return target


def finding_keys(report: deck_lint.LintReport) -> set[tuple[str, str, str]]:
    return {
        (finding.code, finding.severity, finding.owning_layer)
        for finding in report.findings
    }


def test_clean_deck_passes_lint_with_zero_errors(clean_deck: Path):
    report = deck_lint.lint_deck(clean_deck)
    assert report.ok, [finding.to_dict() for finding in report.findings]
    assert report.summary["errors"] == 0
    assert report.findings == []


def test_consecutive_archetypes_are_flagged(clean_deck: Path, tmp_path: Path):
    deck = clone_deck(clean_deck, tmp_path / "consecutive")
    board = json.loads((deck / "storyboard.json").read_text(encoding="utf-8"))
    board["slides"][2]["archetype"] = "statement"
    board["slides"][3]["archetype"] = "statement"
    write_json(deck / "storyboard.json", board)

    report = deck_lint.lint_deck(deck)
    matches = [
        finding
        for finding in report.findings
        if finding.code == "CONSECUTIVE_ARCHETYPE"
    ]
    assert matches
    assert all(finding.owning_layer == "storyboard" for finding in matches)
    assert all(finding.severity == "error" for finding in matches)
    assert "03_three" in matches[0].details["slides"]
    assert not report.ok


def test_text_density_exceeded_on_anchor_slide(clean_deck: Path, tmp_path: Path):
    deck = clone_deck(clean_deck, tmp_path / "density")
    overlong = "这是一段明显超过锚点页预算的正文。" * 8
    svg_path = deck / "svg_output" / "02_problem.svg"
    svg_path.write_text(
        SVG_02.replace(
            "在七个工具之间反复切换，注意力被切碎。",
            overlong,
        ),
        encoding="utf-8",
    )
    board = json.loads((deck / "storyboard.json").read_text(encoding="utf-8"))
    board["slides"][1]["density"] = "anchor"
    write_json(deck / "storyboard.json", board)

    report = deck_lint.lint_deck(deck)
    matches = [
        finding
        for finding in report.findings
        if finding.code == "TEXT_DENSITY_EXCEEDED"
        and finding.slide_id == "02_problem"
    ]
    assert matches
    assert any(finding.severity == "error" for finding in matches)
    assert all(finding.owning_layer in {"svg", "outline"} for finding in matches)
    assert any(
        finding.details.get("measured", 0) > finding.details.get("budget", 0)
        for finding in matches
        if "measured" in finding.details
    )


def test_five_font_sizes_are_flagged_on_content_slide(
    clean_deck: Path,
    tmp_path: Path,
):
    deck = clone_deck(clean_deck, tmp_path / "fonts")
    five_sizes = SVG_HEADER.format(role="content") + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 120 1120 90">
    <text x="80" y="190" font-size="44" font-weight="bold" fill="#111111">每天浪费 90 分钟</text>
  </g>
  <g id="support" data-pptx-bounds="80 280 1120 260">
    <text x="80" y="330" font-size="32" fill="#111111">要点一</text>
    <text x="80" y="380" font-size="28" fill="#111111">要点二</text>
    <text x="80" y="430" font-size="24" fill="#111111">要点三</text>
    <text x="80" y="480" font-size="20" fill="#111111">要点四</text>
  </g>
</svg>
"""
    (deck / "svg_output" / "02_problem.svg").write_text(
        five_sizes,
        encoding="utf-8",
    )

    report = deck_lint.lint_deck(deck)
    matches = [
        finding
        for finding in report.findings
        if finding.code == "FONT_HIERARCHY_TOO_MANY_SIZES"
    ]
    assert matches
    assert matches[0].owning_layer == "svg"
    assert matches[0].severity == "error"
    assert matches[0].details["distinct_sizes"] == 5


def test_contrast_checks_page_and_card_backgrounds(
    clean_deck: Path,
    tmp_path: Path,
):
    deck = clone_deck(clean_deck, tmp_path / "contrast")
    contrast_svg = SVG_HEADER.format(role="content") + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <rect id="dark-card" x="620" y="300" width="500" height="180" fill="#111111"/>
  <rect id="light-card" x="80" y="440" width="500" height="160" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 120 1120 100">
    <text x="80" y="190" font-size="44" font-weight="bold" fill="#111111">每天浪费 90 分钟</text>
  </g>
  <g id="support" data-pptx-bounds="80 300 1120 340">
    <text x="80" y="380" font-size="24" fill="#CCCCCC">浅灰正文直接压在页面背景上</text>
    <text x="640" y="380" font-size="24" fill="#FFFFFF">深色卡片上的白字</text>
    <text x="100" y="520" font-size="24" fill="#EEEEEE">浅色卡片上的浅字</text>
  </g>
</svg>
"""
    (deck / "svg_output" / "02_problem.svg").write_text(
        contrast_svg,
        encoding="utf-8",
    )

    report = deck_lint.lint_deck(deck)
    matches = [
        finding
        for finding in report.findings
        if finding.code == "LOW_CONTRAST"
        and finding.owning_layer == "svg"
    ]
    assert matches
    foregrounds = {
        finding.details.get("foreground")
        for finding in matches
    }
    assert "#CCCCCC" in foregrounds
    assert "#EEEEEE" in foregrounds
    assert "#FFFFFF" not in foregrounds
    assert all(finding.severity == "error" for finding in matches)


def test_style_palette_contrast_is_attributed_to_style(
    clean_deck: Path,
    tmp_path: Path,
):
    deck = clone_deck(clean_deck, tmp_path / "style-contrast")
    style = json.loads((deck / "style.json").read_text(encoding="utf-8"))
    style["palette"]["text"] = "#CCCCCC"
    write_json(deck / "style.json", style)

    report = deck_lint.lint_deck(deck)
    matches = [
        finding
        for finding in report.findings
        if finding.code == "LOW_CONTRAST"
        and finding.owning_layer == "style"
    ]
    assert matches
    assert all(finding.severity == "error" for finding in matches)
    assert any(finding.details.get("foreground") == "#CCCCCC" for finding in matches)


def test_contrast_falls_back_to_white_without_background_or_palette(
    clean_deck: Path,
    tmp_path: Path,
):
    deck = clone_deck(clean_deck, tmp_path / "white-fallback")
    (deck / "style.json").unlink()
    fallback_svg = SVG_HEADER.format(role="content") + """
  <g id="headline" data-pptx-bounds="80 120 1120 100">
    <text x="80" y="190" font-size="44" font-weight="bold" fill="#111111">每天浪费 90 分钟</text>
  </g>
  <g id="support" data-pptx-bounds="80 300 1120 160">
    <text x="80" y="370" font-size="24" fill="#CCCCCC">没有背景矩形时按白色页面检查对比度</text>
  </g>
</svg>
"""
    (deck / "svg_output" / "02_problem.svg").write_text(
        fallback_svg,
        encoding="utf-8",
    )

    report = deck_lint.lint_deck(deck)
    matches = [
        finding
        for finding in report.findings
        if finding.code == "LOW_CONTRAST"
        and finding.slide_id == "02_problem"
    ]
    assert matches
    assert any(
        finding.details.get("background") == "#FFFFFF"
        for finding in matches
    )


def test_forbidden_effect_from_motion_reference_is_flagged(
    clean_deck: Path,
    tmp_path: Path,
):
    deck = clone_deck(clean_deck, tmp_path / "motion-reference")
    animations = json.loads(
        (deck / "animations.json").read_text(encoding="utf-8")
    )
    animations["slides"]["02_problem"]["groups"]["support"]["effects"][0][
        "effect"
    ] = "entrance_fly"
    write_json(deck / "animations.json", animations)

    report = deck_lint.lint_deck(deck)
    matches = [
        finding
        for finding in report.findings
        if finding.code == "MOTION_DISCIPLINE"
        and "entrance_fly" in finding.message
    ]
    assert matches
    assert all(finding.owning_layer == "motion" for finding in matches)
    assert all(finding.severity == "error" for finding in matches)


def test_motion_group_and_bounds_defects_are_attributed(
    clean_deck: Path,
    tmp_path: Path,
):
    deck = clone_deck(clean_deck, tmp_path / "motion")
    board = json.loads((deck / "storyboard.json").read_text(encoding="utf-8"))
    board["slides"][1]["motion"]["units"][1]["role"] = "hero"
    write_json(deck / "storyboard.json", board)

    animations = json.loads(
        (deck / "animations.json").read_text(encoding="utf-8")
    )
    animations["slides"]["02_problem"]["groups"]["support"]["effects"][0][
        "effect"
    ] = "entrance_bounce"
    write_json(deck / "animations.json", animations)

    broken_svg = (
        SVG_02.replace('id="support"', 'id="support-renamed"')
        .replace('data-pptx-bounds="80 300 1120 160"', 'data-pptx-bounds="80 160 1120 240"')
    )
    (deck / "svg_output" / "02_problem.svg").write_text(
        broken_svg,
        encoding="utf-8",
    )

    report = deck_lint.lint_deck(deck)
    keys = finding_keys(report)
    assert ("MOTION_DISCIPLINE", "error", "motion") in keys
    assert ("GROUP_ID_MISMATCH", "error", "svg") in keys
    assert ("BOUNDS_OVERLAP", "error", "svg") in keys
    assert any(
        finding.code == "MOTION_DISCIPLINE"
        and "entrance_bounce" in finding.message
        for finding in report.findings
    )
    assert any(
        finding.code == "MOTION_DISCIPLINE"
        and "hero units" in finding.message
        for finding in report.findings
    )
    assert not report.ok


def test_repair_returns_clean_and_writes_qa_report(
    clean_deck: Path,
    tmp_path: Path,
):
    deck = clone_deck(clean_deck, tmp_path / "repair")
    board = json.loads((deck / "storyboard.json").read_text(encoding="utf-8"))
    board["slides"][1]["motion"]["units"][1]["role"] = "hero"
    write_json(deck / "storyboard.json", board)
    animations = json.loads(
        (deck / "animations.json").read_text(encoding="utf-8")
    )
    animations["slides"]["02_problem"]["groups"]["support"]["effects"][0][
        "effect"
    ] = "entrance_bounce"
    write_json(deck / "animations.json", animations)
    (deck / "svg_output" / "02_problem.svg").write_text(
        SVG_02.replace('id="support"', 'id="support-renamed"')
        .replace(
            'data-pptx-bounds="80 300 1120 160"',
            'data-pptx-bounds="80 160 1120 240"',
        ),
        encoding="utf-8",
    )
    assert not deck_lint.lint_deck(deck).ok

    board["slides"][1]["motion"]["units"][1]["role"] = "secondary"
    write_json(deck / "storyboard.json", board)
    animations["slides"]["02_problem"]["groups"]["support"]["effects"][0][
        "effect"
    ] = "entrance_fade"
    write_json(deck / "animations.json", animations)
    (deck / "svg_output" / "02_problem.svg").write_text(SVG_02, encoding="utf-8")

    repaired = deck_lint.lint_deck(deck)
    assert repaired.ok, [finding.to_dict() for finding in repaired.findings]
    assert repaired.summary["errors"] == 0

    qa_path = deck / "qa-report.md"
    completed = subprocess.run(
        [
            sys.executable,
            "-B",
            str(LINT_SCRIPT),
            str(deck),
            "--md",
            str(qa_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert completed.returncode == 0, completed.stderr + completed.stdout
    assert qa_path.is_file()
    report_text = qa_path.read_text(encoding="utf-8")
    assert "Gate G4" in report_text
    assert "Errors: 0" in report_text
    assert "PASS" in report_text
    assert (deck / "validation" / "deck_lint.json").is_file()


def test_relative_report_paths_resolve_inside_deck(
    clean_deck: Path,
):
    completed = subprocess.run(
        [
            sys.executable,
            "-B",
            str(LINT_SCRIPT),
            str(clean_deck),
            "-o",
            "reports/lint.json",
            "--md",
            "qa-report.md",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert completed.returncode == 0, completed.stderr + completed.stdout
    assert (clean_deck / "reports" / "lint.json").is_file()
    assert (clean_deck / "qa-report.md").is_file()


def test_cwd_prefixed_relative_output_paths_do_not_double_nest(
    clean_deck: Path,
):
    deck_rel = clean_deck.name
    completed = subprocess.run(
        [
            sys.executable,
            "-B",
            str(LINT_SCRIPT),
            deck_rel,
            "-o",
            f"{deck_rel}/validation/deck_lint.json",
            "--md",
            f"{deck_rel}/qa-report.md",
        ],
        cwd=clean_deck.parent,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert completed.returncode == 0, completed.stderr + completed.stdout
    assert (clean_deck / "validation" / "deck_lint.json").is_file()
    assert (clean_deck / "qa-report.md").is_file()
    assert not (clean_deck / deck_rel).exists()

    snap_completed = subprocess.run(
        [
            sys.executable,
            "-B",
            str(SNAPSHOT_SCRIPT),
            deck_rel,
            "-o",
            f"{deck_rel}/snapshots",
            "--json",
        ],
        cwd=clean_deck.parent,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert snap_completed.returncode == 0, snap_completed.stderr + snap_completed.stdout
    payload = json.loads(snap_completed.stdout)
    assert payload["ok"] is True
    assert payload["images"]
    assert Path(payload["images"][0]).resolve().parent == (clean_deck / "snapshots").resolve()
    assert not (clean_deck / deck_rel).exists()


def test_snapshot_renders_exact_size_pngs_and_contact_sheet(tmp_path: Path):
    deck = tmp_path / "snapshot-deck"
    (deck / "svg_output").mkdir(parents=True)
    (deck / "svg_output" / "01_cover.svg").write_text(SVG_01, encoding="utf-8")
    (deck / "svg_output" / "02_problem.svg").write_text(SVG_02, encoding="utf-8")

    result = snapshot.render_snapshots(deck, contact_sheet=True)
    assert result.ok, result.errors
    assert result.backend == "chrome"
    assert len(result.images) == 2
    assert result.contact_sheet is not None
    assert result.contact_sheet.is_file()
    assert result.contact_sheet.name == "contact_sheet.png"

    for image_path in result.images:
        assert image_path.is_file()
        with Image.open(image_path) as image:
            assert image.size == (1280, 720)
            assert ImageStat.Stat(image.convert("L")).var[0] > 10

    with Image.open(result.contact_sheet) as sheet:
        assert sheet.width > 800
        assert sheet.height > 360


def test_snapshot_relative_output_and_pptx_paths_resolve_inside_deck(
    tmp_path: Path,
):
    deck = tmp_path / "snapshot-relative"
    (deck / "svg_output").mkdir(parents=True)
    (deck / "svg_output" / "01_cover.svg").write_text(SVG_01, encoding="utf-8")
    fake_pptx = deck / "exports" / "fake.pptx"
    fake_pptx.parent.mkdir(parents=True)
    fake_pptx.write_bytes(b"not a real pptx")

    result = snapshot.render_snapshots(
        deck,
        output_dir="previews",
        pptx_path="exports/fake.pptx",
    )
    assert result.ok, result.errors
    assert result.images
    assert result.images[0].parent == (deck / "previews").resolve()
    if not snapshot._find_soffice():
        assert any(
            "LibreOffice not installed; skipped PPTX fallback rendering" in warning
            for warning in result.warnings
        )


def test_snapshot_pptx_fallback_warns_without_libreoffice(tmp_path: Path):
    if snapshot._find_soffice():
        pytest.skip("LibreOffice is installed; the missing-backend warning does not apply")

    deck = tmp_path / "snapshot-fallback"
    (deck / "svg_output").mkdir(parents=True)
    (deck / "svg_output" / "01_cover.svg").write_text(SVG_01, encoding="utf-8")
    fake_pptx = deck / "exports" / "fake.pptx"
    fake_pptx.parent.mkdir(parents=True)
    fake_pptx.write_bytes(b"not a real pptx")

    result = snapshot.render_snapshots(
        deck,
        output_dir=deck / "snapshots",
        pptx_path=fake_pptx,
    )
    assert result.ok, result.errors
    assert any(
        "LibreOffice not installed; skipped PPTX fallback rendering" in warning
        for warning in result.warnings
    )


def test_snapshot_cli_json(tmp_path: Path):
    deck = tmp_path / "snapshot-cli"
    (deck / "svg_output").mkdir(parents=True)
    (deck / "svg_output" / "01_cover.svg").write_text(SVG_01, encoding="utf-8")

    completed = subprocess.run(
        [
            sys.executable,
            "-B",
            str(SNAPSHOT_SCRIPT),
            str(deck),
            "--contact-sheet",
            "--json",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert completed.returncode == 0, completed.stderr + completed.stdout
    payload = json.loads(completed.stdout)
    assert payload["ok"] is True
    assert payload["backend"] == "chrome"
    assert payload["contact_sheet"]


def test_snapshot_local_fonts_flag_and_wrapper(tmp_path: Path):
    deck = tmp_path / "snapshot-local-fonts"
    (deck / "svg_output").mkdir(parents=True)
    svg_with_serif = SVG_01.replace(
        'font-family="Segoe UI, Microsoft YaHei"',
        'font-family="Source Serif 4, Noto Serif SC"',
    )
    (deck / "svg_output" / "01_cover.svg").write_text(
        svg_with_serif,
        encoding="utf-8",
    )

    # Create a tiny local font fixture dir so this test runs offline
    fonts_dir = tmp_path / "fonts"
    fonts_dir.mkdir()
    (fonts_dir / "SourceSerif4-Regular.ttf").write_bytes(b"placeholder")
    (fonts_dir / "NotoSerifSC-Regular.ttf").write_bytes(b"placeholder")

    font_css = snapshot._load_local_font_css(
        deck,
        local_fonts=True,
        fonts_dir=fonts_dir,
    )
    assert "@font-face{" in font_css
    assert "font-family:'Source Serif 4';" in font_css
    assert "font-display:block;" in font_css
    assert snapshot._load_local_font_css(
        deck,
        local_fonts=False,
        fonts_dir=fonts_dir,
    ) == ""

    wrapper = snapshot._html_wrapper(svg_with_serif, 1280, 720, font_css=font_css)
    assert "@font-face{" in wrapper
    assert "font-family=\"'Source Serif 4', 'Noto Serif SC'\"" in wrapper

    # CLI --no-local-fonts disables local font loading
    completed = subprocess.run(
        [
            sys.executable,
            "-B",
            str(SNAPSHOT_SCRIPT),
            str(deck),
            "--no-local-fonts",
            "--json",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert completed.returncode == 0, completed.stderr + completed.stdout
    payload = json.loads(completed.stdout)
    assert payload["ok"] is True
    assert payload["local_fonts_loaded"] is False


# ---------------------------------------------------------------------------
# M8: transparent cutout placement rules
# ---------------------------------------------------------------------------


def _cutout_deck(tmp_path: Path, svg_02: str, *, cutouts: int = 1, rgba: bool = True) -> Path:
    board = json.loads(json.dumps(STORYBOARD))
    board["slides"][1]["images"] = [
        {
            "id": f"orb{idx}",
            "role": "decor-object",
            "kind": "cutout",
            "prompt": "glass orb",
            "path": f"images/orb{idx}.png",
        }
        for idx in range(1, cutouts + 1)
    ]
    deck = write_deck(tmp_path, storyboard=board, svgs={**SVGS, "02_problem.svg": svg_02})
    (deck / "images").mkdir()
    for idx in range(1, cutouts + 1):
        if rgba:
            Image.new("RGBA", (400, 300), (0, 0, 0, 0)).save(deck / "images" / f"orb{idx}.png")
        else:
            Image.new("RGB", (400, 300), (255, 255, 255)).save(deck / "images" / f"orb{idx}.png")
    return deck


def _svg_02_with(decor: str) -> str:
    return SVG_02.replace("</svg>", decor + "\n</svg>")


def _codes(report: deck_lint.LintReport) -> set[str]:
    return {finding.code for finding in report.findings}


def test_well_placed_cutout_passes_lint(tmp_path: Path):
    svg = _svg_02_with(
        '<g id="decor-orb" data-pptx-role="decoration" data-pptx-bounds="960 420 240 180">'
        '<image href="../images/orb1.png" x="960" y="420" width="240" height="180" '
        'preserveAspectRatio="xMidYMid meet"/></g>'
    )
    report = deck_lint.lint_deck(_cutout_deck(tmp_path, svg))
    assert not any(code.startswith("CUTOUT_") for code in _codes(report)), [
        f.to_dict() for f in report.findings
    ]


def test_faint_cutout_behind_text_is_allowed(tmp_path: Path):
    svg = _svg_02_with(
        '<g id="decor-glow" data-pptx-role="decoration">'
        '<image href="../images/orb1.png" x="40" y="100" width="640" height="480" opacity="0.3"/></g>'
    )
    report = deck_lint.lint_deck(_cutout_deck(tmp_path, svg))
    assert "CUTOUT_OVER_TEXT" not in _codes(report)


def test_cutout_rule_violations_are_attributed(tmp_path: Path):
    svg = _svg_02_with(
        '<g id="orb-loose">'
        '<image href="../images/orb1.png" x="40" y="100" width="400" height="400"/></g>'
    )
    report = deck_lint.lint_deck(_cutout_deck(tmp_path, svg, cutouts=3, rgba=False))
    keys = finding_keys(report)
    assert ("CUTOUT_NOT_DECORATION", "error", "svg") in keys
    assert ("CUTOUT_NOT_TRANSPARENT", "error", "storyboard") in keys
    assert ("CUTOUT_ASPECT_MISMATCH", "error", "svg") in keys
    assert ("CUTOUT_OVER_TEXT", "warning", "svg") in keys
    assert ("CUTOUT_BUDGET", "warning", "storyboard") in keys
    assert not report.ok
