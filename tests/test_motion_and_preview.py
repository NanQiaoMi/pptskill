from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from zipfile import ZipFile

import pytest
from pptx import Presentation

import engine
import motion_compile
import preview_motion
from validate import validate_file

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "skill" / "deck-designer" / "scripts"
MOTION_DIR = REPO_ROOT / "skill" / "deck-designer" / "references" / "motion"


BRIEF = {
    "purpose": "product-launch",
    "audience": "外部客户，非技术",
    "duration_min": 15,
    "slide_count": {"min": 3, "max": 3},
    "tone": "沉稳、有信心",
    "must_keep": ["90 分钟"],
    "brand": {"colors": ["#0A0A0A"], "fonts": [], "logo": None},
    "delivery": {"mode": "presenter", "software": "PowerPoint 365"},
    "language": "zh-CN",
}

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
    "image_direction": "高对比摄影，留出文字区",
    "motion_language": "apple",
    "reference_images": [],
}


def write_json(path: Path, data) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def load_motion(motion_id: str) -> dict:
    return motion_compile.load_motion_language(MOTION_DIR / f"{motion_id}.json")


def slide(
    slide_id: str,
    *,
    units: list[dict],
    hierarchy: list[str],
    transition: str = "default",
    message: str = "一个清晰的核心观点",
    archetype: str = "statement",
    role: str = "content",
    content: dict | None = None,
    **extra,
) -> dict:
    data = {
        "id": slide_id,
        "role": role,
        "archetype": archetype,
        "message": message,
        "content": content or {"headline": message},
        "hierarchy": hierarchy,
        "density": "breathing",
        "images": [],
        "motion": {"units": units, "transition": transition},
    }
    data.update(extra)
    return data


def storyboard(*, motion_language: str = "apple", slides: list[dict]) -> dict:
    return {
        "deck": "motion-test",
        "canvas": "ppt169",
        "language": "zh-CN",
        "motion_language": motion_language,
        "slides": slides,
    }


def compile_storyboard(
    data: dict,
    motion_id: str | None = None,
    **kwargs,
):
    motion = load_motion(motion_id or data["motion_language"])
    return motion_compile.compile_motion(data, motion, **kwargs)


class IdCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name == "id" and value is not None:
                self.ids.append(value)


def html_ids(page: str) -> list[str]:
    collector = IdCollector()
    collector.feed(page)
    return collector.ids


def run_script(script_name: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPTS / script_name), *arguments],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=environment,
        check=False,
    )


@pytest.mark.parametrize("motion_id", ["apple", "material", "claude"])
def test_motion_language_files_validate_cleanly(motion_id):
    path = MOTION_DIR / f"{motion_id}.json"
    result = validate_file(path, "motion")
    assert result.ok is True, result.errors
    assert result.errors == []
    assert result.warnings == []

    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["id"] == motion_id
    assert data["roles"]["decor"] == {"effect": "none"}
    assert data["trigger"] == "after-previous"
    for role in ("hero", "secondary", "supporting"):
        role_spec = data["roles"][role]
        assert role_spec["effect"].startswith("entrance_")
        accelerate = role_spec.get("accelerate", 0)
        decelerate = role_spec.get("decelerate", 0)
        assert accelerate + decelerate <= 1.0

    expected_hero = {
        "apple": ("entrance_faded_zoom", 0.6),
        "material": ("entrance_rise_up", 0.4),
        "claude": ("entrance_fade", 0.8),
    }[motion_id]
    assert (data["roles"]["hero"]["effect"], data["roles"]["hero"]["duration"]) == expected_hero


@pytest.mark.parametrize("motion_id", ["apple", "material", "claude"])
def test_compile_orders_by_hierarchy_omits_decor_and_staggers(motion_id):
    data = storyboard(
        motion_language=motion_id,
        slides=[
            slide(
                "01_cover",
                role="cover",
                archetype="cover-hero",
                message="让会议回到决策",
                units=[
                    {"id": "glow", "role": "decor"},
                    {"id": "kicker", "role": "supporting"},
                    {"id": "headline", "role": "hero"},
                    {"id": "support", "role": "secondary"},
                ],
                hierarchy=["headline", "support", "kicker"],
                content={
                    "headline": "让会议回到决策",
                    "support": "更清晰的协作方式",
                    "kicker": "产品发布",
                },
            )
        ],
    )
    result = compile_storyboard(data, motion_id)
    assert result.motion_id == motion_id
    assert result.warnings == []

    slide_config = result.animations["slides"]["01_cover"]
    groups = slide_config["groups"]
    assert list(groups) == ["headline", "support", "kicker"]
    assert "glow" not in groups

    first = groups["headline"]["effects"][0]
    second = groups["support"]["effects"][0]
    third = groups["kicker"]["effects"][0]
    assert first["trigger"] == "after-previous"
    assert first["delay"] == 0.0
    assert first["order"] == 1
    assert second["trigger"] == "with-previous"
    assert second["delay"] == pytest.approx(load_motion(motion_id)["stagger"])
    assert second["order"] == 2
    assert third["trigger"] == "with-previous"
    assert third["delay"] == pytest.approx(2 * load_motion(motion_id)["stagger"])
    assert third["order"] == 3

    motion = load_motion(motion_id)
    assert first["effect"] == motion["roles"]["hero"]["effect"]
    assert first["duration"] == motion["roles"]["hero"]["duration"]
    assert second["effect"] == motion["roles"]["secondary"]["effect"]
    assert third["effect"] == motion["roles"]["supporting"]["effect"]


def test_compile_morph_string_and_object_forms_are_deterministic():
    data = storyboard(
        slides=[
            slide(
                "01_cover",
                role="cover",
                archetype="cover-hero",
                message="让会议回到决策",
                units=[{"id": "headline", "role": "hero"}],
                hierarchy=["headline"],
                transition="continuity",
                morph_to_next={"headline": "hero-number"},
            ),
            slide(
                "02_problem",
                archetype="big-kpi",
                message="每天浪费 90 分钟",
                units=[
                    {"id": "hero-number", "role": "hero"},
                    {"id": "support", "role": "supporting"},
                ],
                hierarchy=["hero-number", "support"],
                transition="continuity",
                morph_to_next={
                    "support": {"key": "hero-metric", "to": "metric"}
                },
            ),
            slide(
                "03_solution",
                archetype="statement",
                message="一个入口完成工作",
                units=[
                    {"id": "metric", "role": "hero"},
                    {"id": "support", "role": "secondary"},
                ],
                hierarchy=["metric", "support"],
                transition="default",
            ),
        ]
    )
    result = compile_storyboard(data, "apple")
    assert result.warnings == []
    animations = result.animations
    motion = load_motion("apple")

    assert animations["slides"]["01_cover"]["transition"] == {
        "effect": "fade",
        "duration": 0.5,
    }
    assert animations["slides"]["02_problem"]["transition"] == {
        "effect": "morph",
        "duration": motion["transition"]["continuity"]["duration"],
    }
    assert animations["slides"]["02_problem"]["morph"] == {
        "from": "01_cover",
        "pairs": {
            "hero-number": {"from": "headline", "to": "hero-number"}
        },
    }
    assert animations["slides"]["03_solution"]["transition"]["effect"] == "morph"
    assert animations["slides"]["03_solution"]["morph"] == {
        "from": "02_problem",
        "pairs": {"hero-metric": {"from": "support", "to": "metric"}},
    }


@pytest.mark.parametrize("software", ["Keynote", "WPS", "Other"])
def test_non_powerpoint_delivery_downgrades_morph_with_warning(software):
    brief = copy.deepcopy(BRIEF)
    brief["delivery"]["software"] = software
    data = storyboard(
        slides=[
            slide(
                "01_cover",
                role="cover",
                archetype="cover-hero",
                message="封面",
                units=[{"id": "headline", "role": "hero"}],
                hierarchy=["headline"],
                morph_to_next={"headline": "hero-number"},
            ),
            slide(
                "02_metric",
                archetype="big-kpi",
                message="数字",
                units=[{"id": "hero-number", "role": "hero"}],
                hierarchy=["hero-number"],
                transition="continuity",
            ),
        ]
    )
    result = compile_storyboard(data, "apple", brief=brief)
    destination = result.animations["slides"]["02_metric"]
    assert destination["transition"]["effect"] == "fade"
    assert "morph" not in destination
    assert any(
        software.casefold() in warning.casefold()
        and "downgrad" in warning.casefold()
        and "fade" in warning.casefold()
        for warning in result.warnings
    ), result.warnings


def test_consecutive_strong_transitions_emit_warning():
    slides = [
        slide(
            f"{index:02d}_step",
            message=f"步骤 {index}",
            units=[{"id": "headline", "role": "hero"}],
            hierarchy=["headline"],
            transition="default" if index == 1 else "section",
        )
        for index in range(1, 5)
    ]
    data = storyboard(motion_language="material", slides=slides)
    result = compile_storyboard(data, "material")
    assert result.animations["slides"]["02_step"]["transition"] == {
        "effect": "push",
        "duration": 0.45,
        "effect_options": {"direction": "right"},
    }
    assert any(
        "consecutive" in warning.casefold() and "push" in warning.casefold()
        for warning in result.warnings
    ), result.warnings


def test_compile_rejects_two_heroes_on_one_slide():
    data = storyboard(
        slides=[
            slide(
                "01_cover",
                role="cover",
                units=[
                    {"id": "headline", "role": "hero"},
                    {"id": "second-hero", "role": "hero"},
                ],
                hierarchy=["headline", "second-hero"],
            )
        ]
    )
    with pytest.raises(motion_compile.MotionCompileError, match="hero"):
        compile_storyboard(data, "apple")


def test_compile_rejects_style_storyboard_motion_mismatch():
    style = copy.deepcopy(STYLE)
    style["motion_language"] = "material"
    data = storyboard(
        slides=[
            slide(
                "01_cover",
                units=[{"id": "headline", "role": "hero"}],
                hierarchy=["headline"],
            )
        ]
    )
    with pytest.raises(
        motion_compile.MotionCompileError,
        match="style.motion_language",
    ):
        motion_compile.compile_motion(
            data,
            load_motion("apple"),
            style=style,
        )


def test_compile_rejects_forbidden_role_effect_and_unit_override():
    data = storyboard(
        slides=[
            slide(
                "01_cover",
                units=[
                    {
                        "id": "headline",
                        "role": "hero",
                        "effect_override": "entrance_bounce",
                    }
                ],
                hierarchy=["headline"],
            )
        ]
    )
    with pytest.raises(
        motion_compile.MotionCompileError,
        match="forbidden effect",
    ):
        compile_storyboard(data, "apple")

    broken_motion = load_motion("apple")
    broken_motion["roles"]["hero"]["effect"] = "entrance_bounce"
    with pytest.raises(motion_compile.MotionCompileError):
        motion_compile.compile_motion(data, broken_motion)


def test_compile_verifies_svg_direct_root_anchors(tmp_path):
    data = storyboard(
        slides=[
            slide(
                "01_cover",
                units=[
                    {"id": "headline", "role": "hero"},
                    {"id": "support", "role": "secondary"},
                ],
                hierarchy=["headline", "support"],
            )
        ]
    )
    svg_dir = tmp_path / "svg_output"
    svg_dir.mkdir()
    (svg_dir / "01_cover.svg").write_text(
        """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">
  <g id="headline" data-pptx-bounds="80 80 800 120"><text x="80" y="160">标题</text></g>
</svg>""",
        encoding="utf-8",
    )
    with pytest.raises(
        motion_compile.MotionCompileError,
        match="support",
    ):
        motion_compile.compile_motion(
            data,
            load_motion("apple"),
            svg_dir=svg_dir,
        )


def test_none_transition_is_exact_and_passes_engine_validation(tmp_path):
    deck = tmp_path / "none-deck"
    (deck / "svg_output").mkdir(parents=True)
    data = storyboard(
        slides=[
            slide(
                "01_quiet",
                units=[{"id": "headline", "role": "hero"}],
                hierarchy=["headline"],
                transition="none",
            )
        ]
    )
    write_json(deck / "storyboard.json", data)
    (deck / "svg_output" / "01_quiet.svg").write_text(
        """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">
  <g id="headline" data-pptx-bounds="80 80 800 120"><text x="80" y="160">安静的一页</text></g>
</svg>""",
        encoding="utf-8",
    )
    result = motion_compile.compile_deck_motion(deck)
    assert result.animations["slides"]["01_quiet"]["transition"] == {
        "effect": "none",
        "duration": 0.4,
    }
    report = engine.validate_animations(deck)
    assert report["ok"] is True, report["stdout"] + report["stderr"]


def _canonical_svgs() -> dict[str, str]:
    common_defs = """<defs><linearGradient id="grad1" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#FAFAF7"/><stop offset="1" stop-color="#E4572E"/></linearGradient></defs>"""
    common_wash = """<rect id="wash" data-pptx-role="decoration" x="1000" y="44" width="200" height="8" fill="url(#grad1)"/>"""
    return {
        "01_cover": f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" lang="zh-CN" data-pptx-page-role="cover" font-family="Segoe UI, Microsoft YaHei">
  {common_defs}
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  {common_wash}
  <g id="headline" data-pptx-bounds="80 170 1120 150"><text x="80" y="285" font-size="64" font-weight="bold" fill="#111111">让会议回到决策</text></g>
  <g id="subtitle" data-pptx-bounds="80 370 900 80"><text x="80" y="425" font-size="28" fill="#6B6B6B">更清晰的团队协作</text></g>
  <g id="glow" data-pptx-bounds="1040 520 180 100"><rect x="1040" y="520" width="180" height="100" rx="12" fill="url(#grad1)"/></g>
</svg>""",
        "02_problem": f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" lang="zh-CN" data-pptx-page-role="content" font-family="Segoe UI, Microsoft YaHei">
  {common_defs}
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  {common_wash}
  <g id="hero-number" data-pptx-bounds="80 140 900 180"><text x="80" y="285" font-size="92" font-weight="bold" fill="#E4572E">90 分钟</text></g>
  <g id="support" data-pptx-bounds="80 400 1000 100"><text x="80" y="455" font-size="30" fill="#111111">花在工具切换</text></g>
</svg>""",
        "03_solution": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" lang="zh-CN" data-pptx-page-role="content" font-family="Segoe UI, Microsoft YaHei">
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="metric" data-pptx-bounds="80 140 900 180"><text x="80" y="285" font-size="76" font-weight="bold" fill="#E4572E">一个入口</text></g>
  <g id="support" data-pptx-bounds="80 400 1000 100"><text x="80" y="455" font-size="30" fill="#111111">统一所有工作流</text></g>
</svg>""",
    }


def _integration_storyboard() -> dict:
    return storyboard(
        slides=[
            slide(
                "01_cover",
                role="cover",
                archetype="cover-hero",
                message="让会议回到决策",
                content={
                    "headline": "让会议回到决策",
                    "subtitle": "更清晰的团队协作",
                },
                units=[
                    {"id": "headline", "role": "hero"},
                    {"id": "subtitle", "role": "secondary"},
                    {"id": "glow", "role": "decor"},
                ],
                hierarchy=["headline", "subtitle", "glow"],
                density="anchor",
                notes="停顿一秒，让主张落地。",
                morph_to_next={"headline": "hero-number"},
            ),
            slide(
                "02_problem",
                archetype="big-kpi",
                message="每天浪费 90 分钟",
                content={"headline": "90 分钟", "support": "花在工具切换"},
                units=[
                    {"id": "hero-number", "role": "hero"},
                    {"id": "support", "role": "supporting"},
                ],
                hierarchy=["hero-number", "support"],
                notes="停两秒，让数字落地。",
                transition="continuity",
                morph_to_next={
                    "support": {"key": "hero-metric", "to": "metric"}
                },
            ),
            slide(
                "03_solution",
                archetype="statement",
                message="一个入口完成工作",
                content={"headline": "一个入口", "support": "统一所有工作流"},
                units=[
                    {"id": "metric", "role": "hero"},
                    {"id": "support", "role": "secondary"},
                ],
                hierarchy=["metric", "support"],
                notes="收束到行动。",
            ),
        ]
    )


def _build_integration_deck(base: Path) -> Path:
    deck = engine.init_deck(base / "motion-preview-deck")
    write_json(deck / "brief.json", BRIEF)
    write_json(deck / "style.json", STYLE)
    write_json(deck / "storyboard.json", _integration_storyboard())
    for slide_id, svg in _canonical_svgs().items():
        (deck / "svg_output" / f"{slide_id}.svg").write_text(
            svg,
            encoding="utf-8",
        )
    write_json(
        deck / "validation" / "deck_lint.json",
        {
            "findings": [
                {
                    "slide_id": "02_problem",
                    "severity": "warning",
                    "code": "TEXT_DENSITY_EXCEEDED",
                    "message": "正文略密，建议删去一行。",
                }
            ]
        },
    )
    return deck


def test_wave2b_integration_all_languages_preview_and_export(tmp_path):
    deck = _build_integration_deck(tmp_path)

    for motion_id in ("apple", "material", "claude"):
        result = motion_compile.compile_deck_motion(
            deck,
            motion_override=motion_id,
        )
        assert result.motion_id == motion_id
        assert result.warnings == []
        assert list(result.animations["slides"]) == [
            "01_cover",
            "02_problem",
            "03_solution",
        ]
        assert "glow" not in result.animations["slides"]["01_cover"]["groups"]
        report = engine.validate_animations(deck)
        assert report["ok"] is True, report["stdout"] + report["stderr"]

    cli = run_script(
        "motion_compile.py",
        str(deck),
        "--motion",
        "material",
        "--json",
    )
    assert cli.returncode == 0, cli.stderr
    cli_payload = json.loads(cli.stdout)
    assert cli_payload["ok"] is True
    assert cli_payload["motion"] == "material"
    assert Path(cli_payload["output"]).is_file()

    apple_cli = run_script(
        "motion_compile.py",
        str(deck),
        "--motion",
        "apple",
        "--json",
    )
    assert apple_cli.returncode == 0, apple_cli.stderr
    assert json.loads(apple_cli.stdout)["motion"] == "apple"

    preview_cli = run_script("preview_motion.py", str(deck))
    assert preview_cli.returncode == 0, preview_cli.stderr
    preview_path = deck / "preview" / "index.html"
    assert preview_path.is_file()
    page = preview_path.read_text(encoding="utf-8")

    ids = html_ids(page)
    duplicates = {
        identifier: count
        for identifier, count in Counter(ids).items()
        if count > 1
    }
    assert duplicates == {}
    assert "s1-bg" in ids
    assert "s2-bg" in ids
    assert "s3-bg" in ids
    assert "s1-grad1" in ids
    assert "s2-grad1" in ids
    assert 'id="grad1"' not in page
    assert "url(#s1-grad1)" in page
    assert "url(#s2-grad1)" in page
    assert 'data-group-id="headline"' in page
    assert 'data-group-id="hero-number"' in page
    assert "data-pptx-bounds" in page
    assert "getBBox" in page
    assert "el.animate(" in page
    assert "Play Full Deck" in page
    assert "Reset All" in page
    assert "Preview Morph Transition" in page

    assert "0.00s · headline · entrance_faded_zoom · 0.60s · decel 0.9" in page
    assert "0.09s · subtitle · entrance_fade · 0.50s · decel 0.8" in page
    assert "!!hero-number: 01_cover#headline → 02_problem#hero-number" in page
    assert "!!hero-metric: 02_problem#support → 03_solution#metric" in page
    assert "TEXT_DENSITY_EXCEEDED" in page
    assert "让会议回到决策" in page
    assert "<svg" in page

    quality = engine.quality_check(deck, stage="final")
    assert quality["ok"] is True, quality["stdout"] + quality["stderr"]

    exported = engine.export_deck(deck, notes=False)
    assert exported.is_file()
    presentation = Presentation(str(exported))
    assert len(presentation.slides) == 3
    with ZipFile(exported) as package:
        slide1 = package.read("ppt/slides/slide1.xml").decode("utf-8")
        slide2 = package.read("ppt/slides/slide2.xml").decode("utf-8")
        slide3 = package.read("ppt/slides/slide3.xml").decode("utf-8")
    for xml in (slide1, slide2, slide3):
        assert "<p:timing>" in xml
    assert "!!hero-number" in slide2
    assert "!!hero-metric" in slide3
    assert "p159:morph" in slide2
    assert "p159:morph" in slide3


def test_preview_api_writes_default_path(tmp_path):
    deck = tmp_path / "preview-api-deck"
    (deck / "svg_output").mkdir(parents=True)
    write_json(
        deck / "animations.json",
        {
            "version": 1,
            "defaults": {
                "transition": {"effect": "fade", "duration": 0.5},
                "animation": {"effect": "none", "trigger": "after-previous"},
            },
            "slides": {
                "01_cover": {
                    "transition": {"effect": "fade", "duration": 0.5},
                    "groups": {
                        "headline": {
                            "effects": [
                                {
                                    "effect": "entrance_fade",
                                    "duration": 0.5,
                                    "trigger": "after-previous",
                                    "delay": 0.0,
                                    "order": 1,
                                }
                            ]
                        }
                    },
                }
            },
        },
    )
    (deck / "svg_output" / "01_cover.svg").write_text(
        """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">
  <rect id="bg" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 80 800 120"><text x="80" y="160">标题</text></g>
</svg>""",
        encoding="utf-8",
    )
    output = preview_motion.build_motion_preview(deck)
    assert output == (deck / "preview" / "index.html").resolve()
    assert output.is_file()
    page = output.read_text(encoding="utf-8")
    assert 'data-group-id="headline"' in page
    assert "0.00s · headline · entrance_fade · 0.50s · linear" in page
