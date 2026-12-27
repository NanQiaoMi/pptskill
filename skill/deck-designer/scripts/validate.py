#!/usr/bin/env python3
"""Validate deck-designer JSON contracts and their semantic invariants.

The module exposes reusable functions for later waves while keeping the CLI
small and deterministic:

    python validate.py brief.json
    python validate.py storyboard storyboard.json --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schemas"
SCHEMA_FILES = {
    "brief": "brief.schema.json",
    "style": "style.schema.json",
    "storyboard": "storyboard.schema.json",
    "motion": "motion.schema.json",
    "content_map": "content_map.schema.json",
}
KINDS = tuple(SCHEMA_FILES)

PPT_SAFE_FONTS = frozenset(
    {
        "microsoft yahei",
        "simsun",
        "kaiti",
        "segoe ui",
        "arial",
        "calibri",
        "cambria",
        "times new roman",
        "georgia",
        "consolas",
        "trebuchet ms",
        "verdana",
    }
)
MACOS_ONLY_FONTS = frozenset(
    {
        "pingfang sc",
        "pingfang tc",
        "pingfang hk",
        "helvetica neue",
        "helvetica",
        "inter",
        "sf pro",
        "sf pro display",
        "sf pro text",
        "-apple-system",
        "blinkmacsystemfont",
        "avenir",
        "avenir next",
        "hiragino sans",
    }
)
FLAGSHIP_OFL_FONTS = frozenset(
    {
        "inter",
        "inter display",
        "source serif 4",
        "source han sans sc",
        "source han serif sc",
        "noto sans sc",
        "noto serif sc",
        "lxgw wenkai lite",
        "lxgw wenkai lite medium",
        "smiley sans oblique",
    }
)
GENERIC_FONT_FAMILIES = frozenset({"sans-serif", "serif", "monospace"})
TYPE_ROLE_NAMES = ("display", "heading", "body", "numeric", "caption")
FLAGSHIP_MIN_BODY_PX = 22
FLAGSHIP_MIN_CAPTION_PX = 16

_HEX_COLOR_RE = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_SLIDE_ID_RE = re.compile(r"^([0-9]{2,3})_[a-z0-9_-]+$")
_FLOAT_EPSILON = 1e-9


@dataclass
class ValidationResult:
    """Structured result shared by the API, the CLI, and later waves."""

    ok: bool
    kind: str
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "kind": self.kind,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
        }


def _rgb(hex_color: str) -> tuple[int, int, int]:
    value = str(hex_color).strip()
    match = _HEX_COLOR_RE.fullmatch(value)
    if not match:
        raise ValueError(f"expected a #RRGGBB color, got {hex_color!r}")
    digits = match.group(1)
    if len(digits) == 3:
        digits = "".join(channel * 2 for channel in digits)
    return tuple(int(digits[index : index + 2], 16) for index in (0, 2, 4))


def _relative_luminance(hex_color: str) -> float:
    def channel(component: int) -> float:
        value = component / 255.0
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = _rgb(hex_color)
    return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)


def wcag_contrast_ratio(hex_fg: str, hex_bg: str) -> float:
    """Return the WCAG 2.1 sRGB contrast ratio between two colors."""

    foreground = _relative_luminance(hex_fg)
    background = _relative_luminance(hex_bg)
    lighter = max(foreground, background)
    darker = min(foreground, background)
    return (lighter + 0.05) / (darker + 0.05)


@lru_cache(maxsize=None)
def _validator(kind: str) -> Draft202012Validator:
    schema_path = SCHEMA_DIR / SCHEMA_FILES[kind]
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def _json_path(parts: tuple[Any, ...]) -> str:
    rendered = "$"
    for part in parts:
        if isinstance(part, int):
            rendered += f"[{part}]"
        else:
            rendered += f".{part}"
    return rendered


def _detect_kind_from_keys(data: dict[str, Any]) -> str | None:
    signatures = {
        "brief": ("purpose", "audience", "slide_count", "must_keep", "brand", "delivery"),
        "style": ("preset", "engine", "palette", "type"),
        "storyboard": ("deck", "canvas", "slides"),
        "motion": ("id", "roles", "stagger", "transition", "rules"),
        "content_map": ("version", "status", "sources", "units"),
    }
    scores = {
        kind: sum(1 for key in keys if key in data)
        for kind, keys in signatures.items()
    }
    best_score = max(scores.values(), default=0)
    if best_score == 0:
        return None
    best = [kind for kind, score in scores.items() if score == best_score]
    return best[0] if len(best) == 1 else None


def _detect_kind_from_path(path: Path | None) -> str | None:
    if path is None:
        return None
    name = path.stem.casefold()
    for kind in KINDS:
        if kind in name:
            return kind
    return None


def detect_kind(data: dict[str, Any], path: Path | None = None) -> str:
    """Detect which contract a JSON document represents."""

    if not isinstance(data, dict):
        raise ValueError("JSON document root must be an object")
    detected = _detect_kind_from_keys(data)
    if detected:
        return detected
    hinted = _detect_kind_from_path(path)
    if hinted:
        return hinted
    raise ValueError(
        "cannot auto-detect document kind; expected brief, style, storyboard, motion, or content_map"
    )


def _font_faces(value: Any) -> list[str]:
    if isinstance(value, list):
        faces: list[str] = []
        for item in value:
            faces.extend(_font_faces(item))
        return faces
    if not isinstance(value, str):
        return []
    return [
        face.strip().strip("'\"").casefold()
        for face in value.split(",")
        if face.strip().strip("'\"")
    ]


def _check_font_portability(style: dict[str, Any], result: ValidationResult) -> None:
    type_spec = style.get("type")
    if not isinstance(type_spec, dict):
        return
    is_flagship = style.get("tier") == "flagship"
    allowed_flagship = PPT_SAFE_FONTS | FLAGSHIP_OFL_FONTS
    for field_name in ("latin", "cjk"):
        faces = _font_faces(type_spec.get(field_name))
        if not faces:
            continue
        if is_flagship:
            if all(face in allowed_flagship for face in faces):
                continue
            unsafe = [
                face
                for face in faces
                if face in MACOS_ONLY_FONTS and face not in FLAGSHIP_OFL_FONTS
            ]
            if unsafe:
                result.warnings.append(
                    f"style.type.{field_name} uses macOS-only font alias(es) "
                    f"{unsafe}; flagship styles should use bundled OFL fonts "
                    "with PPT-safe fallbacks"
                )
            else:
                result.warnings.append(
                    f"style.type.{field_name} font {type_spec.get(field_name)!r} is not "
                    "in the flagship OFL or PPT-safe font list; verify it is bundled "
                    "or installed on the delivery machine"
                )
            continue
        unsafe = [face for face in faces if face in MACOS_ONLY_FONTS]
        safe = [face for face in faces if face in PPT_SAFE_FONTS]
        if unsafe:
            result.warnings.append(
                f"style.type.{field_name} uses macOS-only font alias(es) "
                f"{unsafe}; export with a PPT-safe face such as "
                "'Segoe UI, Microsoft YaHei'"
            )
        elif not safe:
            result.warnings.append(
                f"style.type.{field_name} font {type_spec.get(field_name)!r} is not "
                "in the PPT-safe cross-platform face list; verify it is installed "
                "on the delivery machine"
            )


def _check_style_dna(data: dict[str, Any], result: ValidationResult) -> None:
    tier = data.get("tier") or "legacy"
    is_flagship = tier == "flagship"
    type_spec = data.get("type") if isinstance(data.get("type"), dict) else {}
    roles = type_spec.get("roles")
    grid = data.get("grid")
    forbidden = data.get("forbidden")

    if is_flagship:
        if not isinstance(roles, dict):
            result.errors.append(
                "flagship style must define style.type.roles "
                "(display, heading, body, numeric, caption)"
            )
        if not isinstance(grid, dict):
            result.errors.append("flagship style must define style.grid")
        if not isinstance(forbidden, list) or not forbidden:
            result.errors.append(
                "flagship style must define a non-empty style.forbidden list"
            )
        body_px = type_spec.get("body_px")
        if isinstance(body_px, int) and body_px < FLAGSHIP_MIN_BODY_PX:
            result.errors.append(
                f"flagship style.type.body_px ({body_px}) must be >= "
                f"{FLAGSHIP_MIN_BODY_PX}"
            )
        signature_moves = data.get("signature_moves")
        if not isinstance(signature_moves, list) or not signature_moves:
            result.warnings.append(
                "flagship style should define a non-empty style.signature_moves list"
            )
        dna_doc = data.get("dna_doc")
        if not isinstance(dna_doc, str) or not dna_doc.strip():
            result.warnings.append("flagship style should specify style.dna_doc")

    if isinstance(roles, dict):
        body_role = roles.get("body")
        if isinstance(body_role, dict):
            body_size = body_role.get("size_px")
            if isinstance(body_size, int) and body_size < FLAGSHIP_MIN_BODY_PX:
                result.errors.append(
                    f"style.type.roles.body.size_px ({body_size}) must be >= "
                    f"{FLAGSHIP_MIN_BODY_PX}"
                )
        caption_role = roles.get("caption")
        if isinstance(caption_role, dict):
            caption_size = caption_role.get("size_px")
            if isinstance(caption_size, int) and caption_size < FLAGSHIP_MIN_CAPTION_PX:
                result.errors.append(
                    f"style.type.roles.caption.size_px ({caption_size}) must be >= "
                    f"{FLAGSHIP_MIN_CAPTION_PX}"
                )
        for role_name in TYPE_ROLE_NAMES:
            role_spec = roles.get(role_name)
            if not isinstance(role_spec, dict):
                continue
            fallback_faces = _font_faces(role_spec.get("fallback"))
            has_safe_fallback = any(
                face in PPT_SAFE_FONTS or face in GENERIC_FONT_FAMILIES
                for face in fallback_faces
            )
            if not has_safe_fallback:
                result.warnings.append(
                    f"style.type.roles.{role_name}.fallback should include a "
                    "cross-platform PPT-safe or generic font fallback"
                )

    if isinstance(grid, dict):
        columns = grid.get("columns")
        margin_x = grid.get("margin_x")
        margin_y = grid.get("margin_y")
        gutter = grid.get("gutter")
        if (
            isinstance(columns, int)
            and isinstance(margin_x, int)
            and isinstance(gutter, int)
        ):
            usable_width = 1280 - 2 * margin_x - (columns - 1) * gutter
            if usable_width <= 0:
                result.errors.append(
                    "style.grid leaves no positive column width on a 1280px canvas "
                    f"(columns={columns}, margin_x={margin_x}, gutter={gutter})"
                )
        if isinstance(margin_y, int) and 2 * margin_y >= 720:
            result.errors.append(
                f"style.grid.margin_y ({margin_y}) leaves no positive content height "
                "on a 720px canvas"
            )


def _check_brief(data: dict[str, Any], result: ValidationResult) -> None:
    slide_count = data.get("slide_count")
    if isinstance(slide_count, dict):
        minimum = slide_count.get("min")
        maximum = slide_count.get("max")
        if (
            isinstance(minimum, int)
            and isinstance(maximum, int)
            and maximum < minimum
        ):
            result.errors.append(
                "brief.slide_count.max "
                f"({maximum}) must be greater than or equal to "
                f"brief.slide_count.min ({minimum})"
            )


def _check_style(data: dict[str, Any], result: ValidationResult) -> None:
    palette = data.get("palette")
    if not isinstance(palette, dict):
        return
    try:
        text_contrast = wcag_contrast_ratio(palette["text"], palette["bg"])
        muted_contrast = wcag_contrast_ratio(palette["muted"], palette["bg"])
    except (KeyError, TypeError, ValueError) as exc:
        result.errors.append(f"style.palette cannot be evaluated for contrast: {exc}")
        return

    if text_contrast < 4.5:
        result.errors.append(
            "style.palette.text vs palette.bg contrast "
            f"{text_contrast:.2f}:1 is below the required 4.5:1"
        )
    if muted_contrast < 2.5:
        result.errors.append(
            "style.palette.muted vs palette.bg contrast "
            f"{muted_contrast:.2f}:1 is below the minimum 2.5:1"
        )
    elif muted_contrast < 3.0:
        result.warnings.append(
            "style.palette.muted vs palette.bg contrast "
            f"{muted_contrast:.2f}:1 is below the recommended 3.0:1"
        )

    surface = palette.get("surface")
    if isinstance(surface, str):
        try:
            surface_contrast = wcag_contrast_ratio(palette["text"], surface)
        except (KeyError, TypeError, ValueError) as exc:
            result.errors.append(
                f"style.palette.surface cannot be evaluated for contrast: {exc}"
            )
        else:
            if surface_contrast < 4.5:
                result.errors.append(
                    "style.palette.text vs palette.surface contrast "
                    f"{surface_contrast:.2f}:1 is below the required 4.5:1"
                )

    _check_style_dna(data, result)
    _check_font_portability(data, result)


def _check_motion(data: dict[str, Any], result: ValidationResult) -> None:
    roles = data.get("roles")
    rules = data.get("rules")
    if not isinstance(roles, dict) or not isinstance(rules, dict):
        return
    forbidden = {
        effect
        for effect in rules.get("forbid", [])
        if isinstance(effect, str)
    }
    for role_name, role_spec in roles.items():
        if not isinstance(role_spec, dict):
            continue
        accelerate = role_spec.get("accelerate", 0) or 0
        decelerate = role_spec.get("decelerate", 0) or 0
        if (
            isinstance(accelerate, (int, float))
            and isinstance(decelerate, (int, float))
            and accelerate + decelerate > 1.0 + _FLOAT_EPSILON
        ):
            result.errors.append(
                f"motion.roles.{role_name} accelerate + decelerate "
                f"({accelerate + decelerate:g}) must be <= 1.0"
            )
        effect = role_spec.get("effect")
        if isinstance(effect, str) and effect in forbidden:
            result.errors.append(
                f"motion.roles.{role_name}.effect {effect!r} is listed in "
                "motion.rules.forbid"
            )


def _policy_key(value: Any) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    return value


def _resolve_morph_destination(
    slides: list[dict[str, Any]],
    index: int,
    source_id: str,
    policy: Any,
) -> tuple[str | None, str | None]:
    next_slide = slides[index + 1]
    next_motion = next_slide.get("motion")
    next_units = (
        next_motion.get("units", [])
        if isinstance(next_motion, dict)
        else []
    )
    next_ids = {
        unit.get("id")
        for unit in next_units
        if isinstance(unit, dict) and isinstance(unit.get("id"), str)
    }

    if isinstance(policy, dict):
        target = policy.get("to")
        if isinstance(target, str) and target in next_ids:
            return target, None
        return None, (
            f"morph_to_next[{source_id!r}] explicitly targets "
            f"{target!r}, but that id is not a motion unit on slide "
            f"{next_slide.get('id')!r}"
        )

    key = _policy_key(policy)
    if key is None:
        return None, (
            f"morph_to_next[{source_id!r}] must be a pair key string or "
            "a {key, to} object"
        )

    morph_in = next_slide.get("morph_in")
    if isinstance(morph_in, dict) and key in morph_in:
        mapped = morph_in[key]
        if isinstance(mapped, str) and mapped in next_ids:
            return mapped, None
        return None, (
            f"morph_in[{key!r}] on slide {next_slide.get('id')!r} maps to "
            f"{mapped!r}, which is not a motion unit on that slide"
        )
    if key in next_ids:
        return key, None
    if source_id in next_ids:
        return source_id, None
    return None, (
        f"morph_to_next[{source_id!r}] -> {key!r} cannot be resolved on "
        f"slide {next_slide.get('id')!r}: no morph_in mapping, no unit "
        f"named {key!r}, and no unit named {source_id!r}"
    )


def resolve_morph_pairs(storyboard: dict[str, Any]) -> list[dict[str, str]]:
    """Resolve every Morph declaration into explicit slide/group pairs.

    Raises:
        ValueError: if the storyboard is malformed or a pair is unresolvable.
    """

    slides = storyboard.get("slides")
    if not isinstance(slides, list):
        raise ValueError("storyboard.slides must be an array")
    resolved: list[dict[str, str]] = []
    for index, slide in enumerate(slides[:-1]):
        if not isinstance(slide, dict):
            continue
        morph = slide.get("morph_to_next")
        if not isinstance(morph, dict):
            continue
        for source_id, policy in morph.items():
            target, error = _resolve_morph_destination(
                slides, index, source_id, policy
            )
            if error:
                raise ValueError(error)
            if target is None:
                raise ValueError(
                    f"morph_to_next[{source_id!r}] on slide "
                    f"{slide.get('id')!r} could not be resolved"
                )
            pair_key = (
                policy.get("key")
                if isinstance(policy, dict)
                else policy
            )
            resolved.append(
                {
                    "source_slide": str(slide.get("id")),
                    "source_id": source_id,
                    "pair_key": str(pair_key),
                    "target_slide": str(slides[index + 1].get("id")),
                    "target_id": target,
                }
            )
    return resolved


INTENT_WHITESPACE_BY_DENSITY: dict[str, tuple[str, ...]] = {
    "anchor": ("generous", "balanced"),
    "breathing": ("balanced", "generous"),
    "dense": ("compact", "balanced"),
}

_CJK_CHAR_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


def _cjk_units(text: str) -> float:
    cjk = len(_CJK_CHAR_RE.findall(text))
    rest = _CJK_CHAR_RE.sub(" ", text)
    return cjk + 1.5 * len(re.findall(r"[A-Za-z0-9][A-Za-z0-9.,%'\-]*", rest))


def evaluate_expression(expr: str) -> float:
    """Evaluate a +-*/() arithmetic expression without eval()."""

    import ast  # noqa: PLC0415
    import operator  # noqa: PLC0415

    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}

    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in ops:
            return ops[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = walk(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        raise ValueError("only numbers and + - * / ( ) are allowed")

    return walk(ast.parse(expr, mode="eval"))


def check_derived_expression(expr: str, value: str) -> str | None:
    """Return a problem description, or None when expr rounds to value."""

    try:
        result = evaluate_expression(expr)
        target = float(value)
    except (ValueError, SyntaxError, ZeroDivisionError) as exc:
        return f"cannot evaluate expr {expr!r}: {exc}"
    decimals = len(value.split(".", 1)[1]) if "." in value else 0
    tolerance = 0.5 * 10 ** (-decimals) + 1e-9
    if abs(result - target) <= tolerance or (target and abs(result - target) / abs(target) <= 0.01):
        return None
    return f"expr {expr!r} = {result:g}, which does not round to value {value}"


def _check_storyboard(data: dict[str, Any], result: ValidationResult) -> None:
    slides = data.get("slides")
    if not isinstance(slides, list) or not slides:
        return

    seen_ids: dict[str, int] = {}
    previous_prefix: int | None = None
    for index, slide in enumerate(slides):
        if not isinstance(slide, dict):
            continue
        slide_id = slide.get("id")
        if not isinstance(slide_id, str):
            continue
        if slide_id in seen_ids:
            result.errors.append(
                f"storyboard.slides[{index}].id {slide_id!r} duplicates "
                f"slides[{seen_ids[slide_id]}].id"
            )
        else:
            seen_ids[slide_id] = index
        match = _SLIDE_ID_RE.fullmatch(slide_id)
        if match:
            prefix = int(match.group(1))
            if previous_prefix is not None and prefix <= previous_prefix:
                result.errors.append(
                    f"storyboard slide numeric prefixes must strictly increase: "
                    f"{slide_id!r} follows a slide with prefix {previous_prefix:02d}"
                )
            previous_prefix = prefix

        chosen = slide.get("composition")
        if chosen is not None:
            import composition  # noqa: PLC0415

            options = composition.CATALOG.get(str(slide.get("archetype")), ())
            if chosen not in {option.id for option in options}:
                known = ", ".join(option.id for option in options) or "none: this archetype has a single layout"
                result.errors.append(
                    f"{slide_id}: composition {chosen!r} does not belong to archetype "
                    f"{slide.get('archetype')!r} (choose from: {known})"
                )

        motion = slide.get("motion")
        units = motion.get("units", []) if isinstance(motion, dict) else []
        unit_ids: list[str] = []
        seen_units: set[str] = set()
        for unit_index, unit in enumerate(units):
            if not isinstance(unit, dict):
                continue
            unit_id = unit.get("id")
            if not isinstance(unit_id, str):
                continue
            if unit_id in seen_units:
                result.errors.append(
                    f"storyboard.slides[{index}].motion.units[{unit_index}].id "
                    f"{unit_id!r} is duplicated on slide {slide_id!r}"
                )
            else:
                seen_units.add(unit_id)
                unit_ids.append(unit_id)

        hierarchy = slide.get("hierarchy")
        content = slide.get("content")
        content_keys = set(content) if isinstance(content, dict) else set()
        if isinstance(hierarchy, list):
            known = set(unit_ids) | content_keys
            for token in hierarchy:
                if isinstance(token, str) and token not in known:
                    result.warnings.append(
                        f"storyboard.slides[{index}].hierarchy entry {token!r} "
                        "matches neither a motion unit id nor a content key"
                    )

        morph = slide.get("morph_to_next")
        if isinstance(morph, dict):
            if index == len(slides) - 1:
                result.errors.append(
                    f"slide {slide_id!r} is the final slide and must not "
                    "declare morph_to_next"
                )
            else:
                for source_id, policy in morph.items():
                    if source_id not in seen_units:
                        result.errors.append(
                            f"morph_to_next[{source_id!r}] on slide {slide_id!r} "
                            "does not name a motion unit on that slide"
                        )
                        continue
                    target, error = _resolve_morph_destination(
                        slides, index, source_id, policy
                    )
                    if error:
                        result.errors.append(error)
                    elif target is None:
                        result.errors.append(
                            f"morph_to_next[{source_id!r}] on slide {slide_id!r} "
                            "could not be resolved"
                        )

    ideas: list[str] = []
    plans_visuals = any(isinstance(s, dict) and isinstance(s.get("visual"), dict) for s in slides)
    for index, slide in enumerate(slides):
        if not isinstance(slide, dict):
            continue
        slide_id = slide.get("id")
        copy = slide.get("copy")
        if isinstance(copy, dict):
            headline = str(copy.get("headline") or "")
            units = _cjk_units(headline)
            if units > 26:
                result.warnings.append(
                    f"slide {slide_id!r} copy.headline is {units:g} CJK units; keep it to one line (<= 26)"
                )
        intent = slide.get("design_intent")
        if isinstance(intent, dict):
            density = str(slide.get("density") or "")
            whitespace = str(intent.get("whitespace") or "")
            allowed = INTENT_WHITESPACE_BY_DENSITY.get(density)
            if allowed and whitespace and whitespace not in allowed:
                result.errors.append(
                    f"slide {slide_id!r} design_intent.whitespace {whitespace!r} contradicts density "
                    f"{density!r} (allowed: {', '.join(allowed)})"
                )
            hero = str((copy or {}).get("hero") or "").strip() if isinstance(copy, dict) else ""
            focal = str(intent.get("focal") or "").strip()
            if hero and focal and hero not in focal and focal not in hero:
                result.warnings.append(
                    f"slide {slide_id!r} design_intent.focal {focal!r} is not the copy.hero {hero!r}; "
                    "the focal element and the hero should be the same thing"
                )
            idea = intent.get("visual_idea")
            if isinstance(idea, dict):
                ideas.append(str(slide_id))
                unit = idea.get("source_unit")
                if unit and unit not in (slide.get("content_units") or []):
                    result.warnings.append(
                        f"slide {slide_id!r} design_intent.visual_idea.source_unit {unit!r} is not in its content_units"
                    )
        visual = slide.get("visual")
        if isinstance(visual, dict):
            stray = [u for u in visual.get("source_units") or [] if u not in (slide.get("content_units") or [])]
            if stray:
                result.warnings.append(
                    f"slide {slide_id!r} visual.source_units {', '.join(stray)} are not in its content_units"
                )
        elif plans_visuals and slide.get("role") == "content":
            result.warnings.append(
                f"slide {slide_id!r} has no `visual` while other slides plan one; "
                "choose a carrier for every content slide"
            )
        for d_index, derived in enumerate(slide.get("derived") or []):
            if not isinstance(derived, dict):
                continue
            problem = check_derived_expression(str(derived.get("expr", "")), str(derived.get("value", "")))
            if problem:
                result.errors.append(f"slide {slide_id!r} derived[{d_index}]: {problem}")

    if len(ideas) > 3:
        result.warnings.append(
            f"{len(ideas)} slides declare a visual_idea ({', '.join(ideas)}); keep it to 3 so the strong pages stay strong"
        )

    run_start = 0
    for index in range(1, len(slides) + 1):
        if index < len(slides):
            previous = slides[index - 1]
            current = slides[index]
            same = (
                isinstance(previous, dict)
                and isinstance(current, dict)
                and previous.get("archetype") == current.get("archetype")
            )
        else:
            same = False
        if same:
            continue
        run_length = index - run_start
        if run_length >= 3:
            run = slides[run_start:index]
            archetype = run[0].get("archetype") if isinstance(run[0], dict) else None
            ids = ", ".join(
                str(slide.get("id"))
                for slide in run
                if isinstance(slide, dict)
            )
            result.warnings.append(
                f"{run_length} consecutive slides use archetype "
                f"{archetype!r}: {ids}"
            )
        run_start = index


def _check_content_map(data: dict[str, Any], result: ValidationResult) -> None:
    """Structural checks that need no files; content_analyze.py validate does the rest."""

    source_ids = {entry.get("id") for entry in data.get("sources", []) if isinstance(entry, dict)}
    seen: set[str] = set()
    for index, unit in enumerate(data.get("units", [])):
        if not isinstance(unit, dict):
            continue
        uid = unit.get("id")
        if uid in seen:
            result.errors.append(f"content_map.units[{index}].id {uid!r} is duplicated")
        seen.add(uid)
        if unit.get("source") not in source_ids:
            result.errors.append(
                f"content_map.units[{index}].source {unit.get('source')!r} is not declared in sources"
            )
        lines = unit.get("lines")
        if isinstance(lines, list) and len(lines) == 2 and lines[1] < lines[0]:
            result.errors.append(f"content_map.units[{index}].lines end {lines[1]} < start {lines[0]}")
    if data.get("status") == "draft" and not str(data.get("deck", {}).get("thesis", "")).strip():
        result.warnings.append("content_map is a draft: fill deck.thesis / deck.tone and review units")


def validate_data(kind: str, data: dict[str, Any]) -> ValidationResult:
    """Validate one already-decoded JSON document."""

    normalized_kind = str(kind).casefold()
    result = ValidationResult(ok=True, kind=normalized_kind)
    if normalized_kind not in SCHEMA_FILES:
        result.errors.append(
            f"unknown validation kind {kind!r}; expected one of {', '.join(KINDS)}"
        )
        result.ok = False
        return result
    if not isinstance(data, dict):
        result.errors.append("JSON document root must be an object")
        result.ok = False
        return result

    validator = _validator(normalized_kind)
    schema_errors = sorted(
        validator.iter_errors(data),
        key=lambda error: (list(error.absolute_path), error.message),
    )
    for error in schema_errors:
        message = f"{_json_path(tuple(error.absolute_path))}: {error.message}"
        if message not in result.errors:
            result.errors.append(message)

    if not result.errors:
        if normalized_kind == "brief":
            _check_brief(data, result)
        elif normalized_kind == "style":
            _check_style(data, result)
        elif normalized_kind == "motion":
            _check_motion(data, result)
        elif normalized_kind == "storyboard":
            _check_storyboard(data, result)
        elif normalized_kind == "content_map":
            _check_content_map(data, result)

    result.ok = not result.errors
    return result


def validate_file(path: Path | str, kind: str = "auto") -> ValidationResult:
    """Read and validate one JSON file."""

    file_path = Path(path).expanduser()
    requested_kind = str(kind).casefold()
    if not file_path.exists():
        return ValidationResult(
            ok=False,
            kind=requested_kind,
            errors=[f"file not found: {file_path}"],
        )
    if not file_path.is_file():
        return ValidationResult(
            ok=False,
            kind=requested_kind,
            errors=[f"not a file: {file_path}"],
        )
    try:
        text = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        return ValidationResult(
            ok=False,
            kind=requested_kind,
            errors=[f"cannot read {file_path}: {exc}"],
        )
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return ValidationResult(
            ok=False,
            kind=requested_kind,
            errors=[f"{file_path}: invalid JSON at line {exc.lineno} column {exc.colno}: {exc.msg}"],
        )
    if requested_kind == "auto":
        try:
            detected = detect_kind(data, file_path)
        except ValueError as exc:
            return ValidationResult(
                ok=False,
                kind="auto",
                errors=[f"{file_path}: {exc}"],
            )
        return validate_data(detected, data)
    result = validate_data(requested_kind, data)
    if result.errors:
        result.errors = [f"{file_path}: {message}" for message in result.errors]
    if result.warnings:
        result.warnings = [f"{file_path}: {message}" for message in result.warnings]
    return result


def _print_result(path: Path, result: ValidationResult, json_output: bool) -> None:
    if json_output:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return
    status = "OK" if result.ok else "FAIL"
    print(f"[{status}] {result.kind}: {path}")
    for error in result.errors:
        print(f"  ERROR: {error}")
    for warning in result.warnings:
        print(f"  WARNING: {warning}")


def _validate_directory(
    directory: Path,
    kind: str,
    json_output: bool,
) -> ValidationResult:
    files = sorted(
        path
        for path in directory.glob("*.json")
        if path.is_file()
    )
    if not files:
        result = ValidationResult(
            ok=False,
            kind=kind,
            errors=[f"directory contains no JSON files: {directory}"],
        )
        _print_result(directory, result, json_output)
        return result

    aggregate = ValidationResult(ok=True, kind=kind)
    for file_path in files:
        result = validate_file(file_path, kind)
        aggregate.errors.extend(result.errors)
        aggregate.warnings.extend(result.warnings)
    aggregate.ok = not aggregate.errors
    _print_result(directory, aggregate, json_output)
    return aggregate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate deck-designer brief/style/storyboard/motion JSON."
    )
    parser.add_argument(
        "kind_or_path",
        help="Kind (auto|brief|style|storyboard|motion|content_map) or the JSON path",
    )
    parser.add_argument(
        "path",
        nargs="?",
        help="JSON file or directory when the first argument is a kind",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print a machine-readable ValidationResult",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.path is None:
        kind = "auto"
        raw_path = args.kind_or_path
    else:
        if args.kind_or_path.casefold() not in (*KINDS, "auto"):
            parser.error(
                "first argument must be auto, brief, style, storyboard, motion, or content_map"
            )
        kind = args.kind_or_path.casefold()
        raw_path = args.path

    path = Path(raw_path).expanduser()
    if path.is_dir():
        result = _validate_directory(path, kind, args.json)
    else:
        result = validate_file(path, kind)
        _print_result(path, result, args.json)
    return 0 if result.ok else 1


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
