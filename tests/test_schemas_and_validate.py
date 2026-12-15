from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from validate import (
    detect_kind,
    resolve_morph_pairs,
    validate_data,
    validate_file,
    wcag_contrast_ratio,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATE_SCRIPT = REPO_ROOT / "skill" / "deck-designer" / "scripts" / "validate.py"
SCHEMA_DIR = REPO_ROOT / "skill" / "deck-designer" / "schemas"


BASE_BRIEF = {
    "purpose": "product-launch",
    "audience": "外部客户，非技术",
    "duration_min": 15,
    "slide_count": {"min": 12, "max": 16},
    "tone": "沉稳、有信心",
    "must_keep": ["三项核心数据", "客户案例 A"],
    "brand": {
        "colors": ["#0A0A0A"],
        "fonts": [],
        "logo": None,
    },
    "delivery": {"mode": "presenter", "software": "PowerPoint 365"},
    "language": "zh-CN",
}

BASE_STYLE = {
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

BASE_MOTION = {
    "id": "apple",
    "roles": {
        "hero": {
            "effect": "entrance_faded_zoom",
            "duration": 0.6,
            "decelerate": 0.9,
        },
        "secondary": {
            "effect": "entrance_fade",
            "duration": 0.5,
            "decelerate": 0.8,
        },
        "supporting": {
            "effect": "entrance_fade",
            "duration": 0.4,
            "decelerate": 0.8,
        },
        "decor": {"effect": "none"},
    },
    "stagger": 0.09,
    "trigger": "after-previous",
    "transition": {
        "default": {"effect": "fade", "duration": 0.5},
        "continuity": {"effect": "morph", "duration": 0.8},
        "section": {"effect": "fade", "duration": 0.9},
    },
    "rules": {
        "max_hero_per_slide": 1,
        "forbid": [
            "entrance_bounce",
            "entrance_spinner",
            "emphasis_spin",
        ],
    },
}


def make_brief(**updates):
    data = copy.deepcopy(BASE_BRIEF)
    data.update(updates)
    return data


def make_style(**updates):
    data = copy.deepcopy(BASE_STYLE)
    data.update(updates)
    return data


def make_motion(**updates):
    data = copy.deepcopy(BASE_MOTION)
    data.update(updates)
    return data


def make_slide(
    slide_id: str,
    *,
    role: str = "content",
    archetype: str = "statement",
    message: str = "一个清晰的核心观点",
    units: list[dict] | None = None,
    content: dict | None = None,
    hierarchy: list[str] | None = None,
    density: str = "breathing",
    **updates,
):
    data = {
        "id": slide_id,
        "role": role,
        "archetype": archetype,
        "message": message,
        "content": content or {"headline": message},
        "hierarchy": hierarchy or ["headline"],
        "density": density,
        "images": [],
        "motion": {
            "units": units or [{"id": "headline", "role": "hero"}],
            "transition": "default",
        },
    }
    data.update(updates)
    return data


def make_storyboard(slides=None, **updates):
    data = {
        "deck": "launch-2027",
        "canvas": "ppt169",
        "motion_language": "apple",
        "slides": copy.deepcopy(slides)
        if slides is not None
        else [
            make_slide(
                "01_cover",
                role="cover",
                archetype="cover-hero",
                message="让会议回到决策",
                content={"headline": "让会议回到决策"},
                units=[{"id": "headline", "role": "hero"}],
                density="anchor",
            ),
            make_slide(
                "02_metric",
                archetype="big-kpi",
                message="用户每天浪费 90 分钟",
                content={"headline": "每天 90 分钟"},
                units=[{"id": "headline", "role": "hero"}],
            ),
        ],
    }
    data.update(updates)
    return data


def two_slide_morph_storyboard(policy=None, *, second_units=None):
    slides = [
        make_slide(
            "01_cover",
            role="cover",
            archetype="cover-hero",
            message="让会议回到决策",
            content={"headline": "让会议回到决策"},
            units=[{"id": "headline", "role": "hero"}],
            density="anchor",
        ),
        make_slide(
            "02_metric",
            archetype="big-kpi",
            message="用户每天浪费 90 分钟",
            content={"headline": "每天 90 分钟"},
            units=second_units or [{"id": "hero-number", "role": "hero"}],
        ),
    ]
    slides[0]["morph_to_next"] = {
        "headline": policy if policy is not None else "hero-number"
    }
    return make_storyboard(slides=slides)


def run_validate_cli(*arguments: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-B", str(VALIDATE_SCRIPT), *arguments],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )


def write_json(path: Path, data) -> Path:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def test_all_schemas_are_draft_2020_12():
    for name in (
        "brief.schema.json",
        "style.schema.json",
        "motion.schema.json",
        "storyboard.schema.json",
    ):
        schema = json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8"))
        assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"


def test_design_doc_brief_example_is_valid():
    result = validate_data("brief", BASE_BRIEF)
    assert result.ok, result.errors
    assert result.errors == []
    assert detect_kind(BASE_BRIEF) == "brief"


def test_brief_optional_metadata_and_slide_count_semantics():
    data = make_brief(title="2027 产品发布", notes="内部备注")
    assert validate_data("brief", data).ok

    data["slide_count"] = {"min": 16, "max": 12}
    result = validate_data("brief", data)
    assert not result.ok
    assert any("slide_count.max" in error and "slide_count.min" in error for error in result.errors)


@pytest.mark.parametrize(
    "mutator, expected_fragment",
    [
        (lambda data: data["brand"].update(colors=["#0a0a0a"]), "brand.colors"),
        (lambda data: data["delivery"].update(mode="meeting"), "delivery.mode"),
        (lambda data: data.update(language="not a tag"), "language"),
        (lambda data: data.update(must_keep="三项数据"), "must_keep"),
    ],
)
def test_brief_schema_rejects_invalid_values(mutator, expected_fragment):
    data = make_brief()
    mutator(data)
    result = validate_data("brief", data)
    assert not result.ok
    assert any(expected_fragment in error for error in result.errors)


def test_design_doc_style_example_is_valid_with_ppt_safe_fonts():
    result = validate_data("style", BASE_STYLE)
    assert result.ok, result.errors
    assert result.warnings == []
    assert detect_kind(BASE_STYLE) == "style"


def test_style_name_description_are_allowed_for_preset_files():
    data = make_style(
        name="Swiss Minimal",
        description="Grid, precise rules, generous air.",
        palette={
            "bg": "#FAFAF7",
            "text": "#111111",
            "muted": "#6B6B6B",
            "accent": "#E4572E",
            "surface": "#FFFFFF",
            "border": "#D8D8D2",
        },
        type={
            "latin": "Segoe UI",
            "cjk": "Microsoft YaHei",
            "mono": "Consolas",
            "display": "Cambria",
            "title_weight": 700,
            "scale": 1.333,
            "body_px": 24,
        },
    )
    result = validate_data("style", data)
    assert result.ok, result.errors


def test_style_macos_only_fonts_emit_warnings_but_remain_valid():
    data = make_style()
    data["type"]["latin"] = "Inter"
    data["type"]["cjk"] = "PingFang SC"
    result = validate_data("style", data)
    assert result.ok, result.errors
    assert any("macOS-only" in warning and "latin" in warning for warning in result.warnings)
    assert any("macOS-only" in warning and "cjk" in warning for warning in result.warnings)


def test_style_muted_contrast_warns_between_2_5_and_3_0():
    data = make_style()
    data["palette"]["muted"] = "#999999"
    result = validate_data("style", data)
    assert result.ok, result.errors
    assert any("muted" in warning and "3.0:1" in warning for warning in result.warnings)


def test_style_muted_contrast_below_2_5_is_an_error():
    data = make_style()
    data["palette"]["muted"] = "#B0B0B0"
    result = validate_data("style", data)
    assert not result.ok
    assert any("muted" in error and "2.5:1" in error for error in result.errors)


def test_style_text_and_surface_contrast_must_pass():
    data = make_style()
    data["palette"]["text"] = "#777777"
    result = validate_data("style", data)
    assert not result.ok
    assert any("text vs palette.bg" in error for error in result.errors)

    data = make_style()
    data["palette"]["surface"] = "#1A1A1A"
    result = validate_data("style", data)
    assert not result.ok
    assert any("text vs palette.surface" in error for error in result.errors)


def test_style_rejects_lowercase_hex_and_unknown_engine_ids():
    data = make_style()
    data["palette"]["bg"] = "#fafaf7"
    result = validate_data("style", data)
    assert not result.ok
    assert any("palette.bg" in error for error in result.errors)

    data = make_style(engine={"visual_style": "not-a-style", "mode": "pyramid"})
    result = validate_data("style", data)
    assert not result.ok
    assert any("visual_style" in error for error in result.errors)


def test_design_doc_motion_example_is_valid():
    result = validate_data("motion", BASE_MOTION)
    assert result.ok, result.errors
    assert result.warnings == []
    assert detect_kind(BASE_MOTION) == "motion"

    with_metadata = make_motion(name="Apple", description="Calm, confident motion")
    assert validate_data("motion", with_metadata).ok


def test_motion_easing_budget_and_forbidden_effect():
    data = make_motion()
    data["roles"]["hero"]["accelerate"] = 0.5
    data["roles"]["hero"]["decelerate"] = 0.6
    result = validate_data("motion", data)
    assert not result.ok
    assert any("accelerate + decelerate" in error for error in result.errors)

    data = make_motion()
    data["roles"]["hero"]["effect"] = "entrance_bounce"
    result = validate_data("motion", data)
    assert not result.ok
    assert any("rules.forbid" in error for error in result.errors)


def test_motion_transition_duration_must_be_positive():
    data = make_motion()
    data["transition"]["continuity"]["duration"] = 0
    result = validate_data("motion", data)
    assert not result.ok
    assert any("transition.continuity.duration" in error for error in result.errors)


def test_design_doc_storyboard_example_and_string_shorthand_morph():
    storyboard = two_slide_morph_storyboard()
    result = validate_data("storyboard", storyboard)
    assert result.ok, result.errors
    assert detect_kind(storyboard) == "storyboard"
    pairs = resolve_morph_pairs(storyboard)
    assert pairs == [
        {
            "source_slide": "01_cover",
            "source_id": "headline",
            "pair_key": "hero-number",
            "target_slide": "02_metric",
            "target_id": "hero-number",
        }
    ]


def test_storyboard_explicit_morph_object_resolves():
    storyboard = two_slide_morph_storyboard(
        {"key": "hero-number", "to": "hero-metric"},
        second_units=[{"id": "hero-metric", "role": "hero"}],
    )
    result = validate_data("storyboard", storyboard)
    assert result.ok, result.errors
    pairs = resolve_morph_pairs(storyboard)
    assert pairs[0]["pair_key"] == "hero-number"
    assert pairs[0]["target_id"] == "hero-metric"


def test_storyboard_explicit_morph_bad_target_is_an_error():
    storyboard = two_slide_morph_storyboard(
        {"key": "hero-number", "to": "ghost"},
        second_units=[{"id": "hero-metric", "role": "hero"}],
    )
    result = validate_data("storyboard", storyboard)
    assert not result.ok
    assert any("explicitly targets 'ghost'" in error for error in result.errors)


def test_storyboard_morph_in_mapping_resolves():
    storyboard = two_slide_morph_storyboard(
        "pair-x",
        second_units=[{"id": "hero-metric", "role": "hero"}],
    )
    storyboard["slides"][1]["morph_in"] = {"pair-x": "hero-metric"}
    result = validate_data("storyboard", storyboard)
    assert result.ok, result.errors
    assert resolve_morph_pairs(storyboard)[0]["target_id"] == "hero-metric"


def test_storyboard_morph_in_bad_mapping_is_an_error():
    storyboard = two_slide_morph_storyboard(
        "pair-x",
        second_units=[{"id": "hero-metric", "role": "hero"}],
    )
    storyboard["slides"][1]["morph_in"] = {"pair-x": "ghost"}
    result = validate_data("storyboard", storyboard)
    assert not result.ok
    assert any("morph_in['pair-x']" in error for error in result.errors)


def test_storyboard_morph_fallback_to_source_name_and_unresolvable_error():
    slides = [
        make_slide(
            "01_cover",
            role="cover",
            archetype="cover-hero",
            units=[{"id": "headline", "role": "hero"}],
        ),
        make_slide(
            "02_metric",
            archetype="big-kpi",
            units=[{"id": "headline", "role": "hero"}],
        ),
    ]
    slides[0]["morph_to_next"] = {"headline": "unused-pair-key"}
    storyboard = make_storyboard(slides=slides)
    assert validate_data("storyboard", storyboard).ok
    assert resolve_morph_pairs(storyboard)[0]["target_id"] == "headline"

    slides[1]["motion"]["units"] = [{"id": "different", "role": "hero"}]
    storyboard = make_storyboard(slides=slides)
    result = validate_data("storyboard", storyboard)
    assert not result.ok
    assert any("cannot be resolved" in error for error in result.errors)


def test_storyboard_final_slide_morph_is_rejected():
    storyboard = two_slide_morph_storyboard()
    storyboard["slides"][1]["morph_to_next"] = {"hero-number": "headline"}
    result = validate_data("storyboard", storyboard)
    assert not result.ok
    assert any("final slide" in error for error in result.errors)


def test_storyboard_morph_source_must_be_a_unit():
    storyboard = two_slide_morph_storyboard()
    storyboard["slides"][0]["morph_to_next"] = {"ghost": "hero-number"}
    result = validate_data("storyboard", storyboard)
    assert not result.ok
    assert any("does not name a motion unit" in error for error in result.errors)


def test_storyboard_ids_must_be_unique_and_strictly_increasing():
    duplicate = two_slide_morph_storyboard()
    duplicate["slides"][1]["id"] = "01_metric"
    result = validate_data("storyboard", duplicate)
    assert not result.ok
    assert any("strictly increase" in error for error in result.errors)

    repeated = two_slide_morph_storyboard()
    repeated["slides"][1]["id"] = "01_cover"
    result = validate_data("storyboard", repeated)
    assert not result.ok
    assert any("duplicates" in error for error in result.errors)


def test_storyboard_motion_unit_ids_must_be_unique():
    storyboard = make_storyboard(
        slides=[
            make_slide(
                "01_cover",
                role="cover",
                archetype="cover-hero",
                units=[
                    {"id": "headline", "role": "hero"},
                    {"id": "headline", "role": "secondary"},
                ],
            )
        ]
    )
    result = validate_data("storyboard", storyboard)
    assert not result.ok
    assert any("duplicated" in error for error in result.errors)


def test_storyboard_three_consecutive_archetypes_warn():
    slides = [
        make_slide(f"{index:02d}_statement", archetype="statement")
        for index in range(1, 4)
    ]
    storyboard = make_storyboard(slides=slides)
    result = validate_data("storyboard", storyboard)
    assert result.ok, result.errors
    assert any("3 consecutive slides" in warning for warning in result.warnings)


def test_storyboard_unknown_hierarchy_entry_warns():
    storyboard = two_slide_morph_storyboard()
    storyboard["slides"][0]["hierarchy"] = ["headline", "unmapped"]
    result = validate_data("storyboard", storyboard)
    assert result.ok, result.errors
    assert any("hierarchy entry 'unmapped'" in warning for warning in result.warnings)


def test_storyboard_schema_rejects_invalid_enums_and_id_pattern():
    storyboard = make_storyboard(
        slides=[
            make_slide(
                "1_cover",
                role="intro",
                archetype="hero",
                density="sparse",
            )
        ]
    )
    result = validate_data("storyboard", storyboard)
    assert not result.ok
    joined = "\n".join(result.errors)
    assert "slides[0].id" in joined
    assert "slides[0].role" in joined
    assert "slides[0].archetype" in joined
    assert "slides[0].density" in joined


def test_wcag_contrast_ratio_known_values_and_validation():
    assert wcag_contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert wcag_contrast_ratio("#FFFFFF", "#FFFFFF") == pytest.approx(1.0)
    ratio = wcag_contrast_ratio("#777777", "#FFFFFF")
    assert 4.4 < ratio < 4.5
    with pytest.raises(ValueError):
        wcag_contrast_ratio("red", "#FFFFFF")


def test_detect_kind_uses_path_hint_when_content_is_not_enough(tmp_path):
    assert detect_kind({}, Path("style.json")) == "style"
    with pytest.raises(ValueError):
        detect_kind({"hello": "world"}, Path("unknown.json"))


def test_validate_file_auto_and_json_parse_errors(tmp_path):
    brief_path = write_json(tmp_path / "brief.json", BASE_BRIEF)
    result = validate_file(brief_path)
    assert result.ok, result.errors
    assert result.kind == "brief"

    invalid_json = tmp_path / "broken.json"
    invalid_json.write_text("{not json", encoding="utf-8")
    result = validate_file(invalid_json)
    assert not result.ok
    assert any("invalid JSON" in error for error in result.errors)

    missing = validate_file(tmp_path / "missing.json")
    assert not missing.ok
    assert any("file not found" in error for error in missing.errors)


def test_validate_cli_single_argument_and_two_argument_json(tmp_path):
    brief_path = write_json(tmp_path / "brief.json", BASE_BRIEF)
    one_arg = run_validate_cli(str(brief_path))
    assert one_arg.returncode == 0, one_arg.stderr
    assert "[OK] brief" in one_arg.stdout

    two_arg = run_validate_cli("brief", str(brief_path), "--json")
    assert two_arg.returncode == 0, two_arg.stderr
    payload = json.loads(two_arg.stdout)
    assert payload["ok"] is True
    assert payload["kind"] == "brief"

    invalid = make_brief()
    invalid["slide_count"] = {"min": 9, "max": 2}
    invalid_path = write_json(tmp_path / "invalid.json", invalid)
    failed = run_validate_cli("brief", str(invalid_path), "--json")
    assert failed.returncode == 1
    payload = json.loads(failed.stdout)
    assert payload["ok"] is False
    assert payload["errors"]


def test_validate_cli_style_warnings_do_not_fail(tmp_path):
    style = make_style()
    style["type"]["latin"] = "Inter"
    style_path = write_json(tmp_path / "style.json", style)
    result = run_validate_cli(str(style_path), "--json")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["warnings"]


def test_validate_cli_directory_mode(tmp_path):
    write_json(tmp_path / "brief.json", BASE_BRIEF)
    write_json(tmp_path / "style.json", BASE_STYLE)
    result = run_validate_cli(str(tmp_path))
    assert result.returncode == 0, result.stderr
    assert "[OK] auto" in result.stdout
