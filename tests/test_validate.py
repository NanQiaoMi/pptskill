from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from validate import validate_data, validate_file

REPO_ROOT = Path(__file__).resolve().parents[1]
PRESET_DIR = REPO_ROOT / "skill" / "deck-designer" / "references" / "style-presets"


def _load_preset(name: str) -> dict:
    return json.loads((PRESET_DIR / f"{name}.json").read_text(encoding="utf-8"))


def test_flagship_style_requires_roles_grid_and_forbidden():
    base = _load_preset("keynote-apple")

    no_roles = copy.deepcopy(base)
    del no_roles["type"]["roles"]
    res_roles = validate_data("style", no_roles)
    assert res_roles.ok is False
    assert any("style.type.roles" in err for err in res_roles.errors)

    no_grid = copy.deepcopy(base)
    del no_grid["grid"]
    res_grid = validate_data("style", no_grid)
    assert res_grid.ok is False
    assert any("style.grid" in err for err in res_grid.errors)

    empty_forbidden = copy.deepcopy(base)
    empty_forbidden["forbidden"] = []
    res_forb = validate_data("style", empty_forbidden)
    assert res_forb.ok is False
    assert any("style.forbidden" in err for err in res_forb.errors)


def test_flagship_body_and_caption_minimum_sizes():
    base = _load_preset("editorial-magazine")

    small_body_px = copy.deepcopy(base)
    small_body_px["type"]["body_px"] = 20
    res_body_px = validate_data("style", small_body_px)
    assert res_body_px.ok is False
    assert any("body_px" in err and "22" in err for err in res_body_px.errors)

    small_body_role = copy.deepcopy(base)
    small_body_role["type"]["roles"]["body"]["size_px"] = 21
    res_body_role = validate_data("style", small_body_role)
    assert res_body_role.ok is False
    assert any("roles.body.size_px" in err and "22" in err for err in res_body_role.errors)

    small_caption_role = copy.deepcopy(base)
    small_caption_role["type"]["roles"]["caption"]["size_px"] = 14
    res_caption_role = validate_data("style", small_caption_role)
    assert res_caption_role.ok is False
    assert any("roles.caption.size_px" in err and "16" in err for err in res_caption_role.errors)


def test_grid_geometry_semantic_checks():
    base = _load_preset("swiss-data")

    impossible_width = copy.deepcopy(base)
    impossible_width["grid"] = {
        "columns": 20,
        "margin_x": 200,
        "margin_y": 56,
        "gutter": 80,
        "baseline": 8,
    }
    res_w = validate_data("style", impossible_width)
    assert res_w.ok is False
    assert any("column width" in err for err in res_w.errors)

    impossible_height = copy.deepcopy(base)
    impossible_height["grid"]["margin_y"] = 180
    # Valid in schema (<= 180), still leaves 720 - 360 = 360 > 0
    assert validate_data("style", impossible_height).ok is True


def test_flagship_contrast_and_font_portability_checks():
    base = _load_preset("cn-launch-stage")

    # Low text/bg contrast fails
    low_contrast = copy.deepcopy(base)
    low_contrast["palette"]["text"] = "#22283A"
    res_contrast = validate_data("style", low_contrast)
    assert res_contrast.ok is False
    assert any("contrast" in err for err in res_contrast.errors)

    # Low text/surface contrast fails
    low_surface = copy.deepcopy(base)
    low_surface["palette"]["surface"] = "#E2E8F0"
    res_surface = validate_data("style", low_surface)
    assert res_surface.ok is False
    assert any("surface" in err for err in res_surface.errors)

    # macOS-only font warns on flagship
    macos_font = copy.deepcopy(base)
    macos_font["type"]["cjk"] = "PingFang SC"
    res_macos = validate_data("style", macos_font)
    assert res_macos.ok is True
    assert any("macOS-only" in warn for warn in res_macos.warnings)

    # Role fallback without safe or generic font warns
    unsafe_fallback = copy.deepcopy(base)
    unsafe_fallback["type"]["roles"]["body"]["fallback"] = "SF Pro Text, PingFang SC"
    res_fb = validate_data("style", unsafe_fallback)
    assert res_fb.ok is True
    assert any("roles.body.fallback" in warn for warn in res_fb.warnings)

    # Missing signature_moves or dna_doc produces advisory warnings
    minimal_flagship = copy.deepcopy(base)
    del minimal_flagship["signature_moves"]
    del minimal_flagship["dna_doc"]
    res_min = validate_data("style", minimal_flagship)
    assert res_min.ok is True
    assert any("signature_moves" in warn for warn in res_min.warnings)
    assert any("dna_doc" in warn for warn in res_min.warnings)


def test_legacy_style_remains_backward_compatible_without_dna_fields(tmp_path: Path):
    legacy = _load_preset("swiss-minimal")
    # Even without explicit `tier` (old files before M9), validation must succeed cleanly
    old_style = copy.deepcopy(legacy)
    old_style.pop("tier", None)
    style_path = tmp_path / "legacy-style.json"
    style_path.write_text(json.dumps(old_style, ensure_ascii=False, indent=2), encoding="utf-8")

    result = validate_file(style_path, "style")
    assert result.ok is True, result.errors
    assert result.errors == []
    assert result.warnings == []
