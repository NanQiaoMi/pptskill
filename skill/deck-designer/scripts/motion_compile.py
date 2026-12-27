#!/usr/bin/env python3
"""Compile a storyboard + motion language into ppt-master animations.json.

The compiler is deliberately deterministic: slide order, hierarchy order,
stagger delays, and Morph pairing keys all come from the design files. It
never chooses an effect on its own.

Python API:

    from motion_compile import (
        MotionCompileError,
        CompileResult,
        load_motion_language,
        compile_motion,
        compile_deck_motion,
    )

CLI:

    python motion_compile.py <deck_dir_or_storyboard.json> \
        [--motion apple|material|claude|motion.json] \
        [--brief brief.json] [--style style.json] \
        [-o animations.json] [--no-engine-validate] [--json]
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from validate import resolve_morph_pairs, validate_data

SKILL_DIR = Path(__file__).resolve().parent.parent
MOTION_DIR = SKILL_DIR / "references" / "motion"
MOTION_IDS = ("apple", "material", "claude")
DEFAULT_ROLE_DURATION = 0.4
NONE_TRANSITION_DURATION = 0.4


class MotionCompileError(ValueError):
    """Raised when a design violates motion discipline or engine rules."""


@dataclass
class CompileResult:
    """The compiled sidecar plus diagnostic warnings."""

    animations: dict[str, Any]
    motion_id: str
    warnings: list[str] = field(default_factory=list)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise MotionCompileError(f"JSON file not found: {path}") from exc
    except OSError as exc:
        raise MotionCompileError(f"cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise MotionCompileError(
            f"{path}: invalid JSON at line {exc.lineno} column {exc.colno}: "
            f"{exc.msg}"
        ) from exc
    if not isinstance(data, dict):
        raise MotionCompileError(f"{path} must contain a JSON object")
    return data


def _validation_error(label: str, result: Any) -> MotionCompileError:
    details = "\n".join(f"- {message}" for message in result.errors)
    return MotionCompileError(f"{label} failed validation:\n{details}")


def _validate_or_raise(kind: str, data: Any, label: str) -> None:
    result = validate_data(kind, data)
    if not result.ok:
        raise _validation_error(label, result)


def load_motion_language(id_or_path: str | Path | dict[str, Any]) -> dict[str, Any]:
    """Load one motion language by id or JSON path and validate it."""

    if isinstance(id_or_path, dict):
        motion = copy.deepcopy(id_or_path)
        source = f"motion language {motion.get('id')!r}"
    else:
        raw = str(id_or_path).strip()
        if not raw:
            raise MotionCompileError("motion language id/path must not be empty")
        candidate = Path(raw).expanduser()
        if candidate.is_file():
            motion = _read_json(candidate)
            source = str(candidate)
        elif raw.endswith(".json") or "/" in raw or "\\" in raw:
            raise MotionCompileError(f"motion language file not found: {candidate}")
        elif raw in MOTION_IDS:
            path = MOTION_DIR / f"{raw}.json"
            if not path.is_file():
                raise MotionCompileError(
                    f"bundled motion language is missing: {path}"
                )
            motion = _read_json(path)
            source = str(path)
        else:
            valid = ", ".join(MOTION_IDS)
            raise MotionCompileError(
                f"unknown motion language {raw!r}; expected one of {valid} "
                "or a .json path"
            )

    result = validate_data("motion", motion)
    if not result.ok:
        raise _validation_error(f"{source}", result)
    return motion


def _sanitize_storyboard_for_validation(storyboard: dict[str, Any]) -> dict[str, Any]:
    """Allow the testing-only unit ``effect_override`` extension.

    The public storyboard contract intentionally exposes only roles. Custom
    experiments may add a unit-level effect override; the contract validator
    does not know that field, so validation runs on a copy without it. Every
    other schema and semantic rule still applies.
    """

    sanitized = copy.deepcopy(storyboard)
    slides = sanitized.get("slides")
    if isinstance(slides, list):
        for slide in slides:
            if not isinstance(slide, dict):
                continue
            motion = slide.get("motion")
            if not isinstance(motion, dict):
                continue
            units = motion.get("units")
            if not isinstance(units, list):
                continue
            for unit in units:
                if isinstance(unit, dict):
                    unit.pop("effect_override", None)
    return sanitized


def _coerce_optional_mapping(
    value: dict[str, Any] | None,
    kind: str,
    label: str,
) -> dict[str, Any] | None:
    if value is None:
        return None
    _validate_or_raise(kind, value, label)
    return value


def _check_language_consistency(
    storyboard: dict[str, Any],
    motion: dict[str, Any],
    style: dict[str, Any] | None,
    *,
    allow_language_override: bool,
) -> None:
    storyboard_language = str(storyboard.get("motion_language"))
    motion_id = str(motion.get("id"))
    if not allow_language_override and motion_id != storyboard_language:
        raise MotionCompileError(
            f"motion language {motion_id!r} does not match "
            f"storyboard.motion_language {storyboard_language!r}; pass an "
            "explicit override only when intentionally comparing languages"
        )
    if style is not None and not allow_language_override:
        style_language = str(style.get("motion_language"))
        if style_language != storyboard_language:
            raise MotionCompileError(
                f"style.motion_language {style_language!r} does not match "
                f"storyboard.motion_language {storyboard_language!r}; a deck "
                "must use a single motion language"
            )


def _resolved_effect(unit: dict[str, Any], role_spec: dict[str, Any]) -> str:
    override = unit.get("effect_override")
    if override is not None:
        if not isinstance(override, str) or not override.strip():
            raise MotionCompileError(
                f"motion unit {unit.get('id')!r} effect_override must be a "
                "non-empty string"
            )
        return override.strip()
    effect = role_spec.get("effect")
    if not isinstance(effect, str) or not effect.strip():
        raise MotionCompileError(
            f"motion role effect is invalid for unit {unit.get('id')!r}: "
            f"{effect!r}"
        )
    return effect


def _positive_number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise MotionCompileError(f"{label} must be a positive number")
    number = float(value)
    if number <= 0:
        raise MotionCompileError(f"{label} must be greater than zero")
    return number


def _non_negative_number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise MotionCompileError(f"{label} must be a number")
    number = float(value)
    if number < 0:
        raise MotionCompileError(f"{label} must be non-negative")
    return number


def _compile_groups(
    slide: dict[str, Any],
    motion: dict[str, Any],
    warnings: list[str],
    *,
    morph_targets: frozenset[str] = frozenset(),
    morph_sources: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    slide_id = str(slide.get("id"))
    units = slide["motion"]["units"]
    pushed_in = slide["motion"]["transition"] == "advance"
    hierarchy = slide.get("hierarchy") or []
    rules = motion["rules"]
    forbidden = {
        effect for effect in rules.get("forbid", []) if isinstance(effect, str)
    }

    hero_count = sum(
        1
        for unit in units
        if isinstance(unit, dict) and unit.get("role") == "hero"
    )
    max_hero = int(rules.get("max_hero_per_slide", 0))
    if hero_count > max_hero:
        raise MotionCompileError(
            f"slide {slide_id!r} has {hero_count} hero unit(s); "
            f"motion {motion.get('id')!r} allows at most {max_hero} per slide"
        )

    role_specs = motion["roles"]
    animated: list[dict[str, Any]] = []
    for declaration_index, unit in enumerate(units):
        role = unit.get("role")
        role_spec = role_specs.get(role)
        if not isinstance(role_spec, dict):
            raise MotionCompileError(
                f"slide {slide_id!r} unit {unit.get('id')!r} uses unknown "
                f"role {role!r}"
            )
        # A Morph target must be visible when the slide starts. An entrance would hide it
        # first, and PowerPoint would then have nothing to morph into.
        if unit.get("id") in morph_targets:
            continue
        # The push brings the content along; separate entrances would push in an empty page.
        if pushed_in and not _is_chart_id(str(unit.get("id"))):
            continue
        # ``decor`` is static by contract. Even a stray override must not
        # animate it; omission is the whole point of the role.
        if role_spec.get("effect") == "none":
            continue
        effect = _resolved_effect(unit, role_spec)
        if effect == "none":
            continue
        if effect in forbidden:
            raise MotionCompileError(
                f"slide {slide_id!r} unit {unit.get('id')!r} resolves to "
                f"forbidden effect {effect!r} in motion {motion.get('id')!r}"
            )
        animated.append(
            {
                "unit": unit,
                "role_spec": role_spec,
                "effect": effect,
                "declaration_index": declaration_index,
            }
        )

    max_animated = rules.get("max_animated_units_per_slide")
    if isinstance(max_animated, int) and len(animated) > max_animated:
        raise MotionCompileError(
            f"slide {slide_id!r} animates {len(animated)} units; "
            f"max_animated_units_per_slide is {max_animated}"
        )

    hierarchy_index = {
        token: index for index, token in enumerate(hierarchy) if isinstance(token, str)
    }
    for entry in animated:
        unit_id = str(entry["unit"].get("id"))
        if unit_id not in hierarchy_index and entry["unit"].get("role") != "visual":
            warnings.append(
                f"slide {slide_id!r}: animated unit {unit_id!r} is not listed "
                "in hierarchy; appended after hierarchy units in declaration order"
            )
    animated.sort(
        key=lambda entry: (
            0,
            hierarchy_index[str(entry["unit"].get("id"))],
        )
        if str(entry["unit"].get("id")) in hierarchy_index
        else (1, entry["declaration_index"])
    )

    trigger = motion.get("trigger")
    stagger = _non_negative_number(motion.get("stagger", 0), "motion.stagger")
    groups: dict[str, Any] = {}
    row_number = 0
    for order, entry in enumerate(animated, start=1):
        unit = entry["unit"]
        role_spec = entry["role_spec"]
        unit_id = str(unit.get("id"))
        duration = _positive_number(
            role_spec.get("duration", DEFAULT_ROLE_DURATION),
            f"slide {slide_id!r} unit {unit_id!r} duration",
        )
        row: dict[str, Any] = {
            "effect": entry["effect"],
            "duration": duration,
        }
        accelerate = role_spec.get("accelerate", 0)
        decelerate = role_spec.get("decelerate", 0)
        if accelerate:
            row["accelerate"] = _non_negative_number(
                accelerate,
                f"slide {slide_id!r} unit {unit_id!r} accelerate",
            )
        if decelerate:
            row["decelerate"] = _non_negative_number(
                decelerate,
                f"slide {slide_id!r} unit {unit_id!r} decelerate",
            )
        effect_options = role_spec.get("effect_options")
        if isinstance(effect_options, dict) and effect_options:
            row["effect_options"] = copy.deepcopy(effect_options)

        row_number += 1
        row["order"] = row_number
        if trigger == "on-click":
            row["trigger"] = "on-click"
            row["delay"] = 0.0
        elif order == 1:
            row["trigger"] = (
                "with-previous" if trigger == "with-previous" else "after-previous"
            )
            row["delay"] = 0.0
        else:
            row["trigger"] = "with-previous"
            row["delay"] = round((order - 1) * stagger, 3)

        groups[unit_id] = {"effects": [row]}
        follow = role_spec.get("follow")
        # A Morph leaves from the resting state, so its source does not drift.
        if isinstance(follow, dict) and unit_id not in morph_sources:
            row_number += 1
            groups[unit_id]["effects"].append(
                {
                    **copy.deepcopy(follow),
                    "order": row_number,
                    "trigger": "with-previous",
                    "delay": round(row["delay"] + duration, 3),
                }
            )
    return groups


def _is_chart_id(unit_id: str) -> bool:
    return unit_id == "chart" or unit_id.endswith("-chart")


def _is_diagram_id(unit_id: str) -> bool:
    return unit_id == "diagram" or unit_id.endswith("-diagram")


def _expand_charts(
    animations: dict[str, Any], motion: dict[str, Any], svg_dir: Path | None
) -> None:
    """Let a chart build up: frame first, then its parts one by one, the focus part last.

    ``chart_kit.py`` writes the parts as sibling root groups named ``<chart>-r1`` (rows, grow from
    the left), ``-c1`` (columns, rise) and ``-p1`` (panels), plus ``-ref`` (reference line, shown
    with the frame). A chart without parts, such as a line, is drawn from left to right.
    ``diagram_kit.py`` writes ``<diagram>-n1`` (steps, always in reading order) and ``-r1`` (rows);
    a diagram without parts keeps the entrance of its unit.
    """
    spec = motion.get("chart")
    if not isinstance(spec, dict):
        return
    base = {k: copy.deepcopy(spec[k]) for k in ("effect", "duration", "accelerate", "decelerate") if spec.get(k)}
    stagger, focus_delay = float(spec.get("stagger", 0.08)), float(spec.get("focus_delay", 0.2))
    for slide_id, config in animations["slides"].items():
        groups = config.get("groups") or {}
        if not any(_is_chart_id(unit_id) or _is_diagram_id(unit_id) for unit_id in groups):
            continue
        svg_path = svg_dir / f"{slide_id}.svg" if svg_dir else None
        root_ids = _root_group_order(svg_path) if svg_path and svg_path.is_file() else []
        rebuilt: dict[str, Any] = {}
        for unit_id, group in groups.items():
            rebuilt[unit_id] = group
            if not (_is_chart_id(unit_id) or _is_diagram_id(unit_id)):
                continue
            frame = group["effects"][0]
            found = [
                (match.group(1), bool(match.group(3)), root_id)
                for root_id in root_ids
                if (match := re.fullmatch(rf"{re.escape(unit_id)}-(ref|[rcpn])(\d*)(-focus)?", root_id))
            ]
            parts = sorted((p for p in found if p[0] != "ref"), key=lambda p: p[1] and p[0] != "n")
            if not parts and _is_diagram_id(unit_id):
                continue
            if not parts:
                frame.update(copy.deepcopy(base))
                frame["duration"] = round(1.6 * base["duration"], 3)
                frame["effect_options"] = {"direction": "right"}
                continue
            for _kind, _focus, root_id in (p for p in found if p[0] == "ref"):
                rebuilt[root_id] = {"effects": [{**copy.deepcopy(frame), "trigger": "with-previous"}]}
            start = frame["delay"] + 0.5 * frame["duration"]
            for index, (kind, focus, root_id) in enumerate(parts):
                delay = start + index * stagger + (focus_delay if focus and index and kind != "n" else 0.0)
                rebuilt[root_id] = {"effects": [{
                    **copy.deepcopy(base),
                    "effect_options": {"direction": "up" if kind == "c" else "right"},
                    "trigger": "with-previous",
                    "delay": round(delay, 3),
                }]}
        for order, row in enumerate((r for g in rebuilt.values() for r in g["effects"]), start=1):
            row["order"] = order
        config["groups"] = rebuilt


def _safe_default_transition(motion: dict[str, Any]) -> dict[str, Any]:
    transition = copy.deepcopy(motion["transition"]["default"])
    if transition.get("effect") == "morph":
        transition["effect"] = "fade"
        transition.pop("effect_options", None)
    return transition


def _morph_support(brief: dict[str, Any] | None) -> tuple[bool, str | None]:
    if not isinstance(brief, dict):
        return True, None
    delivery = brief.get("delivery")
    if not isinstance(delivery, dict):
        return True, None
    software = delivery.get("software")
    if not isinstance(software, str) or not software.strip():
        return True, None
    software = software.strip()
    return software.casefold().startswith("powerpoint"), software


def _compile_transitions(
    storyboard: dict[str, Any],
    motion: dict[str, Any],
    *,
    morph_supported: bool,
    software: str | None,
    warnings: list[str],
) -> dict[str, Any]:
    slides = storyboard["slides"]
    try:
        morph_pairs = resolve_morph_pairs(storyboard)
    except ValueError as exc:
        raise MotionCompileError(f"cannot resolve Morph pairs: {exc}") from exc

    incoming: dict[str, list[dict[str, str]]] = {}
    outgoing: dict[str, set[str]] = {}
    for pair in morph_pairs:
        incoming.setdefault(pair["target_slide"], []).append(pair)
        if morph_supported:
            outgoing.setdefault(pair["source_slide"], set()).add(pair["source_id"])

    transition_specs = motion["transition"]
    default_transition = _safe_default_transition(motion)
    compiled: dict[str, Any] = {}
    delivery_label = (
        f"delivery software {software!r} does not support deterministic Morph"
        if software
        else "the target delivery software does not support deterministic Morph"
    )

    for index, slide in enumerate(slides):
        slide_id = str(slide["id"])
        request = slide["motion"]["transition"]
        morph_block: dict[str, Any] | None = None
        pairs = incoming.get(slide_id, [])

        if index == 0:
            if request == "none":
                transition = {
                    "effect": "none",
                    "duration": NONE_TRANSITION_DURATION,
                }
            else:
                transition = copy.deepcopy(default_transition)
        elif pairs:
            if morph_supported:
                transition = copy.deepcopy(transition_specs["continuity"])
                transition["effect"] = "morph"
                pairs_by_key: dict[str, dict[str, str]] = {}
                for pair in pairs:
                    key = pair["pair_key"]
                    if key in pairs_by_key:
                        raise MotionCompileError(
                            f"slide {slide_id!r} receives multiple Morph pairs "
                            f"for the same key {key!r}"
                        )
                    pairs_by_key[key] = {
                        "from": pair["source_id"],
                        "to": pair["target_id"],
                    }
                morph_block = {
                    "from": str(slides[index - 1]["id"]),
                    "pairs": pairs_by_key,
                }
            else:
                transition = copy.deepcopy(default_transition)
                warnings.append(
                    f"Morph downgraded to "
                    f"{transition.get('effect', 'fade')} on slide {slide_id!r}: "
                    f"{delivery_label}"
                )
        elif request == "continuity":
            if morph_supported:
                transition = copy.deepcopy(transition_specs["continuity"])
            else:
                transition = copy.deepcopy(default_transition)
                warnings.append(
                    f"Morph/continuity downgraded to "
                    f"{transition.get('effect', 'fade')} on slide {slide_id!r}: "
                    f"{delivery_label}"
                )
        elif request in ("section", "advance"):
            transition = copy.deepcopy(transition_specs.get(request, default_transition))
            if not morph_supported and transition.get("effect") not in ("fade", "none"):
                warnings.append(
                    f"slide {slide_id!r}: transition {transition.get('effect')!r} has not been "
                    f"checked on a real device with {software}; it may play as a fade or a cut"
                )
        elif request == "none":
            transition = {
                "effect": "none",
                "duration": NONE_TRANSITION_DURATION,
            }
        else:
            transition = copy.deepcopy(default_transition)

        slide_config: dict[str, Any] = {"transition": transition}
        groups = _compile_groups(
            slide,
            motion,
            warnings,
            morph_targets=frozenset(p["target_id"] for p in pairs) if morph_block else frozenset(),
            morph_sources=frozenset(outgoing.get(slide_id, ())),
        )
        if groups:
            slide_config["groups"] = groups
        if morph_block is not None:
            slide_config["morph"] = morph_block
        compiled[slide_id] = slide_config

    max_strong = motion["rules"].get("max_consecutive_strong_transitions", 2)
    if not isinstance(max_strong, int) or max_strong < 0:
        max_strong = 2
    run: list[str] = []
    for slide in slides:
        slide_id = str(slide["id"])
        effect = compiled[slide_id]["transition"].get("effect")
        # Steps that move on in one direction read as one gesture, not as separate effects.
        strong = effect not in ("fade", "none", None) and slide["motion"]["transition"] != "advance"
        if strong:
            run.append(f"{slide_id} ({effect})")
        else:
            if len(run) > max_strong:
                warnings.append(
                    f"{len(run)} consecutive slides use strong transitions "
                    f"({', '.join(run)}); max_consecutive_strong_transitions "
                    f"is {max_strong}"
                )
            run = []
    if len(run) > max_strong:
        warnings.append(
            f"{len(run)} consecutive slides use strong transitions "
            f"({', '.join(run)}); max_consecutive_strong_transitions "
            f"is {max_strong}"
        )

    return {
        "version": 1,
        "defaults": {
            "transition": copy.deepcopy(transition_specs["default"]),
            "animation": {
                "effect": "none",
                "trigger": "after-previous",
            },
        },
        "slides": compiled,
    }


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _root_group_order(svg_path: Path) -> list[str]:
    try:
        root = ET.parse(str(svg_path)).getroot()
    except (OSError, ET.ParseError) as exc:
        raise MotionCompileError(f"cannot read SVG {svg_path}: {exc}") from exc
    return [str(c.get("id")) for c in root if _local_name(c.tag) == "g" and c.get("id")]


def _direct_group_ids(svg_path: Path) -> set[str]:
    try:
        root = ET.parse(str(svg_path)).getroot()
    except (OSError, ET.ParseError) as exc:
        raise MotionCompileError(f"cannot read SVG {svg_path}: {exc}") from exc
    ids: set[str] = set()
    duplicates: set[str] = set()
    for child in root:
        if _local_name(child.tag) != "g":
            continue
        group_id = child.get("id")
        if not group_id:
            continue
        if group_id in ids:
            duplicates.add(group_id)
        ids.add(group_id)
    if duplicates:
        raise MotionCompileError(
            f"{svg_path.name}: duplicate direct-root <g> id(s): "
            + ", ".join(sorted(duplicates))
        )
    return ids


def _verify_svg_anchors(
    storyboard: dict[str, Any],
    animations: dict[str, Any],
    svg_dir: Path,
) -> None:
    if not svg_dir.is_dir():
        return
    slides = storyboard["slides"]
    id_cache: dict[str, set[str]] = {}

    def ids_for(slide_id: str) -> set[str] | None:
        path = svg_dir / f"{slide_id}.svg"
        if not path.is_file():
            return None
        if slide_id not in id_cache:
            id_cache[slide_id] = _direct_group_ids(path)
        return id_cache[slide_id]

    errors: list[str] = []
    for index, slide in enumerate(slides):
        slide_id = str(slide["id"])
        direct_ids = ids_for(slide_id)
        if direct_ids is None:
            continue
        slide_config = animations["slides"].get(slide_id, {})
        for group_id in slide_config.get("groups", {}):
            if group_id not in direct_ids:
                errors.append(
                    f"{slide_id}.svg: missing direct-root "
                    f'<g id="{group_id}"> for animations.json'
                )
        morph = slide_config.get("morph")
        if isinstance(morph, dict):
            previous_ids = (
                ids_for(str(slides[index - 1]["id"])) if index > 0 else None
            )
            for key, pair in morph.get("pairs", {}).items():
                target = pair.get("to")
                source = pair.get("from")
                if target not in direct_ids:
                    errors.append(
                        f"{slide_id}.svg: Morph pair {key!r} targets missing "
                        f'direct-root <g id="{target}">'
                    )
                if (
                    previous_ids is not None
                    and source is not None
                    and source not in previous_ids
                ):
                    errors.append(
                        f"{slides[index - 1]['id']}.svg: Morph pair {key!r} "
                        f'sources missing direct-root <g id="{source}">'
                    )
    if errors:
        raise MotionCompileError("\n".join(errors))


def compile_motion(
    storyboard: dict[str, Any],
    motion_lang: dict[str, Any] | str | Path | None = None,
    *,
    brief: dict[str, Any] | None = None,
    style: dict[str, Any] | None = None,
    svg_dir: Path | str | None = None,
    _allow_language_override: bool = False,
) -> CompileResult:
    """Compile one storyboard into a ppt-master animation sidecar.

    ``motion_lang`` may be a validated dictionary, a bundled id, or a JSON
    path. When omitted, the storyboard's ``motion_language`` is used.
    """

    if not isinstance(storyboard, dict):
        raise MotionCompileError("storyboard must be a JSON object")
    _validate_or_raise(
        "storyboard",
        _sanitize_storyboard_for_validation(storyboard),
        "storyboard",
    )

    if motion_lang is None:
        motion = load_motion_language(storyboard["motion_language"])
    elif isinstance(motion_lang, dict):
        motion = load_motion_language(motion_lang)
    else:
        motion = load_motion_language(motion_lang)

    _coerce_optional_mapping(brief, "brief", "brief")
    _coerce_optional_mapping(style, "style", "style")
    _check_language_consistency(
        storyboard,
        motion,
        style,
        allow_language_override=_allow_language_override,
    )

    warnings: list[str] = []
    morph_supported, software = _morph_support(brief)
    animations = _compile_transitions(
        storyboard,
        motion,
        morph_supported=morph_supported,
        software=software,
        warnings=warnings,
    )
    _expand_charts(animations, motion, Path(svg_dir).expanduser() if svg_dir is not None else None)
    if svg_dir is not None:
        _verify_svg_anchors(storyboard, animations, Path(svg_dir).expanduser())
    return CompileResult(
        animations=animations,
        motion_id=str(motion["id"]),
        warnings=warnings,
    )


def _load_optional_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return _read_json(path)


def compile_deck_motion(
    deck_dir: Path | str,
    *,
    output_path: Path | str | None = None,
    motion_override: dict[str, Any] | str | Path | None = None,
    validate_engine: bool = True,
    _brief: dict[str, Any] | None = None,
    _style: dict[str, Any] | None = None,
) -> CompileResult:
    """Compile a deck directory and optionally run ppt-master's validator."""

    deck = Path(deck_dir).expanduser().resolve()
    if not deck.is_dir():
        raise MotionCompileError(f"deck directory does not exist: {deck}")
    storyboard_path = deck / "storyboard.json"
    if not storyboard_path.is_file():
        raise MotionCompileError(
            f"storyboard.json is missing from {deck}; run the storyboard stage first"
        )
    storyboard = _read_json(storyboard_path)
    brief = _brief if _brief is not None else _load_optional_json(deck / "brief.json")
    style = _style if _style is not None else _load_optional_json(deck / "style.json")

    result = compile_motion(
        storyboard,
        motion_override,
        brief=brief,
        style=style,
        svg_dir=deck / "svg_output",
        _allow_language_override=motion_override is not None,
    )

    destination = (
        Path(output_path).expanduser()
        if output_path is not None
        else deck / "animations.json"
    )
    if not destination.is_absolute():
        destination = (Path.cwd() / destination).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(result.animations, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    default_destination = (deck / "animations.json").resolve()
    svg_dir = deck / "svg_output"
    all_svgs = svg_dir.is_dir() and all(
        (svg_dir / f"{slide['id']}.svg").is_file()
        for slide in storyboard["slides"]
    )
    if validate_engine and all_svgs and destination.resolve() == default_destination:
        import engine  # Local import keeps pure compilation lightweight.

        try:
            report = engine.validate_animations(deck)
        except Exception as exc:  # EngineIntegrityError / EngineCommandError
            raise MotionCompileError(
                f"ppt-master animation validation could not run: {exc}"
            ) from exc
        if not report.get("ok"):
            detail = "\n".join(
                part
                for part in (
                    str(report.get("stdout", "")).strip(),
                    str(report.get("stderr", "")).strip(),
                )
                if part
            )
            raise MotionCompileError(
                "ppt-master rejected animations.json"
                + (f":\n{detail}" if detail else "")
            )
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Compile storyboard + motion language into animations.json."
    )
    parser.add_argument(
        "deck_or_storyboard",
        help="Deck directory or storyboard.json path",
    )
    parser.add_argument(
        "--motion",
        default=None,
        help="Motion language id (apple|material|claude) or JSON path",
    )
    parser.add_argument("--brief", type=Path, default=None, help="brief.json")
    parser.add_argument("--style", type=Path, default=None, help="style.json")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="animations.json output path",
    )
    parser.add_argument(
        "--no-engine-validate",
        action="store_true",
        help="Do not run ppt-master's animation validator",
    )
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    return parser


def _command(args: argparse.Namespace) -> int:
    target = Path(args.deck_or_storyboard).expanduser()
    brief = _read_json(args.brief) if args.brief else None
    style = _read_json(args.style) if args.style else None

    if target.is_dir():
        result = compile_deck_motion(
            target,
            output_path=args.output,
            motion_override=args.motion,
            validate_engine=not args.no_engine_validate,
            _brief=brief,
            _style=style,
        )
        output = args.output or (target.resolve() / "animations.json")
        output = Path(output).expanduser()
        if not output.is_absolute():
            output = (Path.cwd() / output).resolve()
    elif target.is_file():
        storyboard = _read_json(target)
        svg_dir = target.parent / "svg_output"
        result = compile_motion(
            storyboard,
            args.motion,
            brief=brief,
            style=style,
            svg_dir=svg_dir if svg_dir.is_dir() else None,
            _allow_language_override=args.motion is not None,
        )
        output = None
        if args.output is not None:
            output = Path(args.output).expanduser()
            if not output.is_absolute():
                output = (Path.cwd() / output).resolve()
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(result.animations, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
    else:
        raise MotionCompileError(
            f"input is neither a deck directory nor a storyboard file: {target}"
        )

    if args.json:
        payload: dict[str, Any] = {
            "ok": True,
            "motion": result.motion_id,
            "warnings": list(result.warnings),
            "animations": result.animations,
        }
        if output is not None:
            payload["output"] = str(output)
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    for warning in result.warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    if output is not None:
        print(f"Compiled {len(result.animations['slides'])} slide(s) with "
              f"motion {result.motion_id!r}: {output}")
    else:
        print(json.dumps(result.animations, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return _command(args)
    except (MotionCompileError, ValueError, OSError) as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
