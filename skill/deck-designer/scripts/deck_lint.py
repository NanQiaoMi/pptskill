#!/usr/bin/env python3
"""Stage 7b design-rule linter for deck-designer.

The linter checks the design-facing invariants that the ppt-master technical
quality gate does not cover: narrative rhythm, text density, type hierarchy,
WCAG contrast, motion discipline, group alignment, and module-bounds overlap.
Every finding names the layer that must be repaired, so an automated repair
loop never edits the wrong artifact.

    python deck_lint.py work/my-deck
    python deck_lint.py work/my-deck --json -o validation/deck_lint.json \
        --md qa-report.md
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator
from xml.etree import ElementTree as ET

from validate import wcag_contrast_ratio

SKILL_DIR = Path(__file__).resolve().parent.parent
MOTION_REFERENCE_DIR = SKILL_DIR / "references" / "motion"
DEFAULT_LINT_PATH = Path("validation") / "deck_lint.json"

OWNING_LAYERS = ("outline", "style", "storyboard", "svg", "motion")
OWNING_LAYER_SET = frozenset(OWNING_LAYERS)
SEVERITIES = ("error", "warning")

DENSITY_BUDGETS = {
    "anchor": 50.0,
    "breathing": 100.0,
    "dense": 180.0,
}
DENSITY_ERROR_RATIO = 1.25
CUTOUT_PER_SLIDE_LIMIT = 2
CUTOUT_OVER_TEXT_MAX_OPACITY = 0.35
CUTOUT_ASPECT_TOLERANCE = 0.03
_XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
HEADLINE_WARNING_UNITS = 32.0
HEADLINE_ERROR_UNITS = 45.0

CHROME_ROLES = frozenset(
    {
        "background",
        "chrome",
        "decoration",
        "footer",
        "header",
        "logo",
        "page-number",
        "watermark",
    }
)

FORBIDDEN_AMATEUR_EFFECTS = frozenset(
    {
        "entrance_bounce",
        "entrance_spinner",
        "emphasis_spin",
        "entrance_boomerang",
        "entrance_pinwheel",
        "entrance_whip",
        "entrance_spiral",
    }
)

_CJK_RE = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]"
)
_LATIN_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_RGB_RE = re.compile(
    r"^rgba?\(\s*([0-9.]+)\s*[, ]\s*([0-9.]+)\s*[, ]\s*([0-9.]+)"
    r"(?:\s*[,/]\s*[0-9.]+)?\s*\)$",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"-?(?:\d+(?:\.\d*)?|\.\d+)")
_SLIDE_FILE_RE = re.compile(r"([0-9]{2,3}_[a-z0-9_-]+)\.svg")

_NAMED_COLORS = {
    "black": "#000000",
    "white": "#FFFFFF",
    "red": "#FF0000",
    "green": "#008000",
    "blue": "#0000FF",
    "gray": "#808080",
    "grey": "#808080",
    "silver": "#C0C0C0",
    "lightgray": "#D3D3D3",
    "lightgrey": "#D3D3D3",
    "darkgray": "#A9A9A9",
    "darkgrey": "#A9A9A9",
    "navy": "#000080",
    "orange": "#FFA500",
    "yellow": "#FFFF00",
    "purple": "#800080",
    "teal": "#008080",
    "maroon": "#800000",
    "olive": "#808000",
    "lime": "#00FF00",
    "aqua": "#00FFFF",
    "cyan": "#00FFFF",
    "fuchsia": "#FF00FF",
    "magenta": "#FF00FF",
}


@dataclass
class LintFinding:
    """One actionable design-rule violation."""

    code: str
    severity: str
    owning_layer: str
    message: str
    slide_id: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(f"invalid severity: {self.severity!r}")
        if self.owning_layer not in OWNING_LAYER_SET:
            raise ValueError(f"invalid owning_layer: {self.owning_layer!r}")

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code,
            "severity": self.severity,
            "owning_layer": self.owning_layer,
            "message": self.message,
        }
        if self.slide_id is not None:
            payload["slide_id"] = self.slide_id
        if self.details:
            payload["details"] = self.details
        return payload


@dataclass
class LintReport:
    """Aggregate lint result consumed by the CLI and the G4 QA report."""

    ok: bool
    findings: list[LintFinding]
    summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "findings": [finding.to_dict() for finding in self.findings],
            "summary": dict(self.summary),
        }


@dataclass(frozen=True)
class _TextBox:
    element: ET.Element
    ancestors: tuple[ET.Element, ...]
    chrome: bool
    hidden: bool
    tx: float
    ty: float
    sx: float
    sy: float


def _local_name(tag: Any) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _style_properties(element: ET.Element) -> dict[str, str]:
    raw = element.get("style")
    if not raw:
        return {}
    properties: dict[str, str] = {}
    for declaration in raw.split(";"):
        if ":" not in declaration:
            continue
        name, value = declaration.split(":", 1)
        properties[name.strip().casefold()] = value.strip()
    return properties


def _attribute(element: ET.Element, name: str) -> str | None:
    value = element.get(name)
    if value is not None:
        return value.strip()
    styled = _style_properties(element).get(name.casefold())
    return styled.strip() if styled is not None else None


def _effective_attribute(
    element: ET.Element,
    ancestors: tuple[ET.Element, ...],
    name: str,
) -> str | None:
    value = _attribute(element, name)
    if value is not None:
        return value
    for ancestor in reversed(ancestors):
        value = _attribute(ancestor, name)
        if value is not None:
            return value
    return None


def _number(value: Any, default: float | None = None) -> float | None:
    if value is None:
        return default
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        match = _NUMBER_RE.search(str(value))
        if not match:
            return default
        number = float(match.group(0))
    if number != number or math.isinf(number):
        return default
    return number


def _attribute_number(
    element: ET.Element,
    ancestors: tuple[ET.Element, ...],
    name: str,
    default: float | None = None,
) -> float | None:
    return _number(_effective_attribute(element, ancestors, name), default)


def _normalize_color(value: str | None) -> str | None:
    if value is None:
        return None
    color = value.strip()
    if not color or color.casefold() in {"none", "transparent", "inherit", "currentcolor"}:
        return None
    lowered = color.casefold()
    if lowered in _NAMED_COLORS:
        return _NAMED_COLORS[lowered]
    match = _RGB_RE.fullmatch(color)
    if match:
        channels = []
        for component in match.groups():
            channel = int(round(float(component)))
            channels.append(max(0, min(255, channel)))
        return "#{:02X}{:02X}{:02X}".format(*channels)
    match = _HEX_RE.fullmatch(color)
    if not match:
        return None
    digits = match.group(1)
    if len(digits) == 3:
        digits = "".join(component * 2 for component in digits)
    return "#" + digits.upper()


def _apply_transform(
    transform: str | None,
    tx: float,
    ty: float,
    sx: float,
    sy: float,
) -> tuple[float, float, float, float]:
    if not transform:
        return tx, ty, sx, sy
    for name, raw_arguments in re.findall(
        r"(translate|scale|matrix)\s*\(([^)]*)\)",
        transform,
        flags=re.IGNORECASE,
    ):
        values = [
            float(value)
            for value in re.split(r"[\s,]+", raw_arguments.strip())
            if value
        ]
        lowered = name.casefold()
        if lowered == "translate" and values:
            dx = values[0]
            dy = values[1] if len(values) > 1 else 0.0
            tx += sx * dx
            ty += sy * dy
        elif lowered == "scale" and values:
            scale_x = values[0]
            scale_y = values[1] if len(values) > 1 else values[0]
            sx *= scale_x
            sy *= scale_y
        elif lowered == "matrix" and len(values) == 6:
            a, _b, _c, d, e, f = values
            tx += sx * e
            ty += sy * f
            sx *= a
            sy *= d
    return tx, ty, sx, sy


def _is_hidden(element: ET.Element) -> bool:
    if (_attribute(element, "display") or "").casefold() == "none":
        return True
    if (_attribute(element, "visibility") or "").casefold() in {"hidden", "collapse"}:
        return True
    opacity = _number(_attribute(element, "opacity"))
    if opacity is not None and opacity <= 0:
        return True
    fill_opacity = _number(_attribute(element, "fill-opacity"))
    if fill_opacity is not None and fill_opacity <= 0:
        return True
    return False


def _walk(
    element: ET.Element,
    *,
    ancestors: tuple[ET.Element, ...] = (),
    chrome: bool = False,
    hidden: bool = False,
    tx: float = 0.0,
    ty: float = 0.0,
    sx: float = 1.0,
    sy: float = 1.0,
) -> Iterator[_TextBox]:
    role = (_attribute(element, "data-pptx-role") or "").strip().casefold()
    current_chrome = chrome or role in CHROME_ROLES
    current_hidden = hidden or _is_hidden(element)
    yield _TextBox(
        element=element,
        ancestors=ancestors,
        chrome=current_chrome,
        hidden=current_hidden,
        tx=tx,
        ty=ty,
        sx=sx,
        sy=sy,
    )
    child_tx, child_ty, child_sx, child_sy = _apply_transform(
        element.get("transform"),
        tx,
        ty,
        sx,
        sy,
    )
    for child in element:
        yield from _walk(
            child,
            ancestors=(*ancestors, element),
            chrome=current_chrome,
            hidden=current_hidden,
            tx=child_tx,
            ty=child_ty,
            sx=child_sx,
            sy=child_sy,
        )


def _element_text(element: ET.Element) -> str:
    return "".join(part or "" for part in element.itertext()).strip()


def cjk_equivalent_units(text: str) -> float:
    """Count 1.0 per CJK character and 1.5 per Latin/digit word token."""

    cjk_count = len(_CJK_RE.findall(text))
    latin_text = _CJK_RE.sub(" ", text)
    latin_count = len(_LATIN_TOKEN_RE.findall(latin_text))
    return float(cjk_count) + 1.5 * float(latin_count)


def _is_text_element(element: ET.Element) -> bool:
    return _local_name(element.tag) in {"text", "tspan"}


def _visible_text_boxes(root: ET.Element) -> list[_TextBox]:
    return [
        box
        for box in _walk(root)
        if _is_text_element(box.element)
        and not box.chrome
        and not box.hidden
        and _element_text(box.element)
    ]


def _visible_text(root: ET.Element) -> str:
    pieces = [
        _element_text(box.element)
        for box in _visible_text_boxes(root)
        if _local_name(box.element.tag) == "text"
    ]
    return " ".join(pieces)


def _text_anchor(box: _TextBox) -> tuple[float, float]:
    element = box.element
    ancestors = box.ancestors
    x = _attribute_number(element, ancestors, "x")
    y = _attribute_number(element, ancestors, "y")
    if _local_name(element.tag) == "tspan":
        parent_text = next(
            (
                ancestor
                for ancestor in reversed(ancestors)
                if _local_name(ancestor.tag) == "text"
            ),
            None,
        )
        if parent_text is not None:
            if x is None:
                x = _number(parent_text.get("x"))
            if y is None:
                y = _number(parent_text.get("y"))
            dy = _attribute_number(element, (), "dy", 0.0)
            if dy:
                y = (y or 0.0) + float(dy)
    return box.tx + box.sx * (x or 0.0), box.ty + box.sy * (y or 0.0)


def _effective_font_size(box: _TextBox) -> float:
    return float(
        _attribute_number(box.element, box.ancestors, "font-size", 16.0)
        or 16.0
    )


def _canvas_size(root: ET.Element) -> tuple[float, float]:
    viewbox = root.get("viewBox")
    if viewbox:
        numbers = [
            float(value)
            for value in re.split(r"[\s,]+", viewbox.strip())
            if value
        ]
        if len(numbers) == 4 and numbers[2] > 0 and numbers[3] > 0:
            return numbers[2], numbers[3]
    width = _number(root.get("width"), 1280.0) or 1280.0
    height = _number(root.get("height"), 720.0) or 720.0
    return width, height


def _page_background(root: ET.Element, fallback: str | None) -> str | None:
    canvas_width, canvas_height = _canvas_size(root)
    full_canvas_color: str | None = None
    for box in _walk(root):
        if box.hidden:
            continue
        element = box.element
        if _local_name(element.tag) != "rect":
            continue
        fill = _normalize_color(_effective_attribute(element, box.ancestors, "fill"))
        if fill is None:
            continue
        role = (_attribute(element, "data-pptx-role") or "").strip().casefold()
        if role == "background":
            return fill
        if full_canvas_color is None:
            x = box.tx + box.sx * (_number(element.get("x"), 0.0) or 0.0)
            y = box.ty + box.sy * (_number(element.get("y"), 0.0) or 0.0)
            width = abs(box.sx) * (_number(element.get("width"), 0.0) or 0.0)
            height = abs(box.sy) * (_number(element.get("height"), 0.0) or 0.0)
            if (
                x <= 1
                and y <= 1
                and width >= canvas_width - 1
                and height >= canvas_height - 1
            ):
                full_canvas_color = fill
    return full_canvas_color or _normalize_color(fallback) or "#FFFFFF"


def _rect_containers(
    root: ET.Element,
) -> list[tuple[float, float, float, float, str]]:
    containers: list[tuple[float, float, float, float, str]] = []
    for box in _walk(root):
        if box.hidden:
            continue
        element = box.element
        if _local_name(element.tag) != "rect":
            continue
        fill = _normalize_color(_effective_attribute(element, box.ancestors, "fill"))
        if fill is None:
            continue
        x = _number(element.get("x"), None)
        y = _number(element.get("y"), None)
        width = _number(element.get("width"), None)
        height = _number(element.get("height"), None)
        if x is None or y is None or width is None or height is None:
            continue
        absolute_x = box.tx + box.sx * x
        absolute_y = box.ty + box.sy * y
        absolute_width = abs(box.sx) * width
        absolute_height = abs(box.sy) * height
        if absolute_width < 1 or absolute_height < 1:
            continue
        containers.append(
            (absolute_x, absolute_y, absolute_width, absolute_height, fill)
        )
    return containers


def _topmost_fill(
    containers: list[tuple[float, float, float, float, str]],
    x: float,
    y: float,
    fallback: str | None,
) -> str | None:
    selected = fallback
    for left, top, width, height, fill in containers:
        if left <= x <= left + width and top <= y <= top + height:
            selected = fill
    return selected


def _distinct_font_sizes(root: ET.Element) -> set[int]:
    sizes: set[int] = set()
    for box in _visible_text_boxes(root):
        size = _effective_font_size(box)
        sizes.add(int(math.floor(size + 0.5)))
    return sizes


def _headline_units(root: ET.Element) -> float:
    headline_groups = [
        element
        for element in root.iter()
        if _local_name(element.tag) == "g" and element.get("id") == "headline"
    ]
    if headline_groups:
        total = 0.0
        for group in headline_groups:
            for box in _walk(group):
                if (
                    _local_name(box.element.tag) == "text"
                    and not box.chrome
                    and not box.hidden
                ):
                    total += cjk_equivalent_units(_element_text(box.element))
        return total

    best_size = -1.0
    best_text = ""
    for box in _visible_text_boxes(root):
        if _local_name(box.element.tag) != "text":
            continue
        size = _effective_font_size(box)
        if size > best_size:
            best_size = size
            best_text = _element_text(box.element)
    return cjk_equivalent_units(best_text) if best_text else 0.0


def _slide_id_from_message(message: str) -> str | None:
    match = _SLIDE_FILE_RE.search(message)
    return match.group(1) if match else None


def _finding_key(finding: LintFinding) -> tuple[str, str, str, str | None]:
    return (finding.code, finding.severity, finding.message, finding.slide_id)


def _append_unique(findings: list[LintFinding], finding: LintFinding) -> None:
    key = _finding_key(finding)
    if all(_finding_key(existing) != key for existing in findings):
        findings.append(finding)


def _effective_opacity(box: _TextBox) -> float:
    opacity = 1.0
    for element in (*box.ancestors, box.element):
        value = _number(_attribute(element, "opacity"))
        if value is not None:
            opacity *= max(0.0, min(1.0, value))
    return opacity


def _png_info(path: Path) -> tuple[tuple[int, int], bool] | None:
    try:
        from PIL import Image  # local import keeps the linter stdlib-only otherwise
    except ImportError:  # pragma: no cover - Pillow is a declared dependency
        return None
    try:
        with Image.open(path) as image:
            has_alpha = "A" in image.getbands() or (
                image.mode == "P" and "transparency" in image.info
            )
            return image.size, has_alpha
    except OSError:
        return None


def _check_cutouts(
    deck: Path,
    root: ET.Element,
    slide: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    """M8 rules for transparent decorative cutouts (storyboard images[].kind == "cutout")."""

    slide_id = str(slide.get("id"))
    cutouts = [
        image
        for image in slide.get("images") or []
        if isinstance(image, dict) and image.get("kind") == "cutout"
    ]
    if not cutouts:
        return
    if len(cutouts) > CUTOUT_PER_SLIDE_LIMIT:
        findings.append(
            LintFinding(
                code="CUTOUT_BUDGET",
                severity="warning",
                owning_layer="storyboard",
                slide_id=slide_id,
                message=(
                    f"{len(cutouts)} decorative cutouts on one slide (limit "
                    f"{CUTOUT_PER_SLIDE_LIMIT}); keep the strongest and drop the rest."
                ),
            )
        )

    by_name = {
        Path(str(image.get("path") or f"images/{image.get('id')}.png")).name: image
        for image in cutouts
    }
    text_points = [_text_anchor(box) for box in _visible_text_boxes(root)]
    for box in _walk(root):
        element = box.element
        if _local_name(element.tag) != "image" or box.hidden:
            continue
        href = element.get("href") or element.get(_XLINK_HREF) or ""
        image = by_name.get(Path(href).name) if href else None
        if image is None:
            continue
        image_id = str(image.get("id"))
        if not box.chrome:
            findings.append(
                LintFinding(
                    code="CUTOUT_NOT_DECORATION",
                    severity="error",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=(
                        f"cutout `{image_id}` must sit inside a "
                        "`data-pptx-role=\"decoration\"` group so it never counts as content "
                        "or receives a content animation."
                    ),
                )
            )

        x = _number(element.get("x"), 0.0) or 0.0
        y = _number(element.get("y"), 0.0) or 0.0
        width = _number(element.get("width"), 0.0) or 0.0
        height = _number(element.get("height"), 0.0) or 0.0
        png_path = (deck / "svg_output" / href).resolve()
        info = _png_info(png_path) if png_path.is_file() else None
        if info is not None:
            (png_w, png_h), has_alpha = info
            if not has_alpha:
                findings.append(
                    LintFinding(
                        code="CUTOUT_NOT_TRANSPARENT",
                        severity="error",
                        owning_layer="storyboard",
                        slide_id=slide_id,
                        message=(
                            f"cutout `{image_id}` ({png_path.name}) has no alpha channel; "
                            "regenerate it with `image_pipeline.py generate` and select again."
                        ),
                    )
                )
            if width > 0 and height > 0 and png_w > 0 and png_h > 0:
                drift = abs((width / height) / (png_w / png_h) - 1.0)
                if drift > CUTOUT_ASPECT_TOLERANCE:
                    findings.append(
                        LintFinding(
                            code="CUTOUT_ASPECT_MISMATCH",
                            severity="error",
                            owning_layer="svg",
                            slide_id=slide_id,
                            message=(
                                f"cutout `{image_id}` is placed at {width:g}x{height:g} but the "
                                f"trimmed PNG is {png_w}x{png_h}; match the PNG ratio."
                            ),
                            details={"svg_ratio": round(width / height, 4), "png_ratio": round(png_w / png_h, 4)},
                        )
                    )

        opacity = _effective_opacity(box)
        if opacity <= CUTOUT_OVER_TEXT_MAX_OPACITY or width <= 0 or height <= 0:
            continue
        left = box.tx + box.sx * x
        top = box.ty + box.sy * y
        right = left + box.sx * width
        bottom = top + box.sy * height
        covered = sum(
            1 for px, py in text_points if left <= px <= right and top <= py <= bottom
        )
        if covered:
            findings.append(
                LintFinding(
                    code="CUTOUT_OVER_TEXT",
                    severity="warning",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=(
                        f"cutout `{image_id}` covers {covered} text anchor(s) at opacity "
                        f"{opacity:.2f}; move it off the text block or drop it to "
                        f"<= {CUTOUT_OVER_TEXT_MAX_OPACITY} opacity."
                    ),
                )
            )


def _check_consecutive_archetypes(
    slides: list[dict[str, Any]],
    findings: list[LintFinding],
) -> None:
    start = 0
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
        run = slides[start:index]
        if len(run) >= 3 and all(isinstance(slide, dict) for slide in run):
            archetype = run[0].get("archetype")
            slide_ids = [str(slide.get("id")) for slide in run]
            findings.append(
                LintFinding(
                    code="CONSECUTIVE_ARCHETYPE",
                    severity="error",
                    owning_layer="storyboard",
                    slide_id=slide_ids[0],
                    message=(
                        f"{len(run)} consecutive slides use archetype "
                        f"{archetype!r}: {', '.join(slide_ids)}. "
                        "Break the run with a visually different archetype."
                    ),
                    details={
                        "archetype": archetype,
                        "slides": slide_ids,
                        "run_length": len(run),
                    },
                )
            )
        start = index


def _check_density(
    storyboard: dict[str, Any],
    svg_root: ET.Element,
    slide: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    slide_id = str(slide.get("id"))
    density = str(slide.get("density") or "breathing").casefold()
    budget = DENSITY_BUDGETS.get(density, DENSITY_BUDGETS["breathing"])
    measured = cjk_equivalent_units(_visible_text(svg_root))
    ratio = measured / budget if budget else 0.0
    if ratio > DENSITY_ERROR_RATIO:
        severity = "error"
    elif ratio > 1.0:
        severity = "warning"
    else:
        severity = None
    if severity:
        findings.append(
            LintFinding(
                code="TEXT_DENSITY_EXCEEDED",
                severity=severity,
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} has {measured:.1f} CJK-equivalent units "
                    f"of visible copy against a {density} budget of "
                    f"{budget:.0f} ({ratio:.0%}). Split, shorten, or promote "
                    "one idea to its own slide."
                ),
                details={
                    "measured": round(measured, 2),
                    "budget": budget,
                    "density": density,
                    "ratio": round(ratio, 3),
                },
            )
        )

    headline = _headline_units(svg_root)
    if headline > HEADLINE_ERROR_UNITS:
        severity = "error"
    elif headline > HEADLINE_WARNING_UNITS:
        severity = "warning"
    else:
        severity = None
    if severity:
        findings.append(
            LintFinding(
                code="TEXT_DENSITY_EXCEEDED",
                severity=severity,
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} headline is {headline:.1f} "
                    f"CJK-equivalent units; the hard cap is "
                    f"{HEADLINE_ERROR_UNITS:.0f} and the comfortable limit is "
                    f"{HEADLINE_WARNING_UNITS:.0f}."
                ),
                details={
                    "headline_units": round(headline, 2),
                    "warning_cap": HEADLINE_WARNING_UNITS,
                    "error_cap": HEADLINE_ERROR_UNITS,
                },
            )
        )


def _check_font_hierarchy(
    svg_root: ET.Element,
    slide: dict[str, Any],
    findings: list[LintFinding],
) -> None:
    role = (
        svg_root.get("data-pptx-page-role")
        or slide.get("role")
        or ""
    ).strip()
    if role != "content":
        return
    sizes = _distinct_font_sizes(svg_root)
    count = len(sizes)
    if count <= 3:
        return
    severity = "error" if count >= 5 else "warning"
    slide_id = str(slide.get("id"))
    findings.append(
        LintFinding(
            code="FONT_HIERARCHY_TOO_MANY_SIZES",
            severity=severity,
            owning_layer="svg",
            slide_id=slide_id,
            message=(
                f"Slide {slide_id} uses {count} distinct font sizes "
                f"({', '.join(str(size) for size in sorted(sizes))}px); "
                "keep at most 3 content sizes."
            ),
            details={"sizes_px": sorted(sizes), "distinct_sizes": count},
        )
    )


def _check_style_contrast(
    style: dict[str, Any] | None,
    findings: list[LintFinding],
) -> None:
    if not style:
        return
    palette = style.get("palette")
    if not isinstance(palette, dict):
        return
    background = _normalize_color(palette.get("bg"))
    text = _normalize_color(palette.get("text"))
    muted = _normalize_color(palette.get("muted"))
    if background and text:
        ratio = wcag_contrast_ratio(text, background)
        if ratio < 4.5:
            findings.append(
                LintFinding(
                    code="LOW_CONTRAST",
                    severity="error",
                    owning_layer="style",
                    message=(
                        f"style.palette.text {text} on palette.bg {background} "
                        f"is {ratio:.2f}:1; body text requires at least 4.5:1."
                    ),
                    details={
                        "foreground": text,
                        "background": background,
                        "ratio": round(ratio, 3),
                        "required": 4.5,
                    },
                )
            )
    if background and muted:
        ratio = wcag_contrast_ratio(muted, background)
        if ratio < 2.5:
            findings.append(
                LintFinding(
                    code="LOW_CONTRAST",
                    severity="error",
                    owning_layer="style",
                    message=(
                        f"style.palette.muted {muted} on palette.bg "
                        f"{background} is {ratio:.2f}:1; decorative/secondary "
                        "copy requires at least 2.5:1."
                    ),
                    details={
                        "foreground": muted,
                        "background": background,
                        "ratio": round(ratio, 3),
                        "required": 2.5,
                    },
                )
            )
        elif ratio < 3.0:
            findings.append(
                LintFinding(
                    code="LOW_CONTRAST",
                    severity="warning",
                    owning_layer="style",
                    message=(
                        f"style.palette.muted {muted} on palette.bg "
                        f"{background} is {ratio:.2f}:1; 3.0:1 is recommended."
                    ),
                    details={
                        "foreground": muted,
                        "background": background,
                        "ratio": round(ratio, 3),
                        "recommended": 3.0,
                    },
                )
            )


def _check_svg_contrast(
    svg_root: ET.Element,
    slide_id: str,
    fallback_background: str | None,
    findings: list[LintFinding],
) -> None:
    page_background = _page_background(svg_root, fallback_background)
    containers = _rect_containers(svg_root)
    checked: set[tuple[str, str, str, int]] = set()
    for box in _visible_text_boxes(svg_root):
        element = box.element
        if _local_name(element.tag) == "tspan" and _attribute(element, "fill") is None:
            continue
        text = _element_text(element)
        if not text:
            continue
        fill = _normalize_color(_effective_attribute(element, box.ancestors, "fill"))
        if fill is None:
            continue
        font_size = _effective_font_size(box)
        x, y = _text_anchor(box)
        background = _topmost_fill(containers, x, y, page_background)
        if background is None:
            continue
        required = 4.5 if font_size < 32 else 3.0
        ratio = wcag_contrast_ratio(fill, background)
        if ratio + 1e-9 >= required:
            continue
        fingerprint = (fill, background, text[:60], int(round(font_size)))
        if fingerprint in checked:
            continue
        checked.add(fingerprint)
        snippet = text if len(text) <= 36 else text[:35] + "…"
        findings.append(
            LintFinding(
                code="LOW_CONTRAST",
                severity="error",
                owning_layer="svg",
                slide_id=slide_id,
                message=(
                    f"Slide {slide_id} text {snippet!r} uses {fill} on "
                    f"{background} at {ratio:.2f}:1; {required:.1f}:1 is "
                    f"required for {font_size:.0f}px text."
                ),
                details={
                    "foreground": fill,
                    "background": background,
                    "ratio": round(ratio, 3),
                    "required": required,
                    "font_size": round(font_size, 2),
                    "anchor": [round(x, 2), round(y, 2)],
                    "text": text[:120],
                },
            )
        )


def _load_motion_reference(language: str) -> dict[str, Any] | None:
    path = MOTION_REFERENCE_DIR / f"{language}.json"
    return _load_json(path) if path.is_file() else None


def _forbidden_effects(
    language: str,
    motion_reference: dict[str, Any] | None,
) -> set[str]:
    forbidden = set(FORBIDDEN_AMATEUR_EFFECTS)
    if motion_reference:
        rules = motion_reference.get("rules")
        if isinstance(rules, dict):
            configured = rules.get("forbid")
            if isinstance(configured, list):
                forbidden.update(
                    value for value in configured if isinstance(value, str)
                )
    return forbidden


def _collect_effects(value: Any, path: str = "$") -> Iterator[tuple[str, str]]:
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}"
            if key == "effect" and isinstance(child, str):
                yield child_path, child
            yield from _collect_effects(child, child_path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            child_path = f"{path}[{index}]"
            if isinstance(child, str):
                yield child_path, child
            else:
                yield from _collect_effects(child, child_path)
    elif isinstance(value, str):
        yield path, value


def _normalize_slide_id(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    return value[:-4] if value.endswith(".svg") else value


def _transition_effect(
    slide: dict[str, Any],
    animations: dict[str, Any] | None,
    motion_reference: dict[str, Any] | None,
) -> str:
    slide_id = str(slide.get("id"))
    if animations and isinstance(animations.get("slides"), dict):
        entry = animations["slides"].get(slide_id)
        if not isinstance(entry, dict):
            entry = animations["slides"].get(f"{slide_id}.svg")
        if isinstance(entry, dict):
            transition = entry.get("transition")
            if isinstance(transition, dict) and isinstance(
                transition.get("effect"), str
            ):
                return transition["effect"].casefold()
    motion = slide.get("motion")
    token = (
        motion.get("transition")
        if isinstance(motion, dict)
        else None
    ) or "default"
    token = str(token).casefold()
    if token == "continuity":
        return "morph"
    if token == "none":
        return "none"
    if token == "section" and motion_reference:
        transition = motion_reference.get("transition")
        if isinstance(transition, dict):
            section = transition.get("section")
            if isinstance(section, dict) and isinstance(section.get("effect"), str):
                return section["effect"].casefold()
    return "fade"


def _check_motion_discipline(
    storyboard: dict[str, Any],
    animations: dict[str, Any] | None,
    style: dict[str, Any] | None,
    findings: list[LintFinding],
) -> None:
    slides = storyboard.get("slides")
    if not isinstance(slides, list):
        slides = []
    language = str(storyboard.get("motion_language") or "")
    motion_reference = _load_motion_reference(language) if language else None

    for slide in slides:
        if not isinstance(slide, dict):
            continue
        slide_id = str(slide.get("id"))
        motion = slide.get("motion")
        units = motion.get("units", []) if isinstance(motion, dict) else []
        heroes = [
            unit.get("id")
            for unit in units
            if isinstance(unit, dict) and unit.get("role") == "hero"
        ]
        if len(heroes) > 1:
            findings.append(
                LintFinding(
                    code="MOTION_DISCIPLINE",
                    severity="error",
                    owning_layer="motion",
                    slide_id=slide_id,
                    message=(
                        f"Slide {slide_id} declares {len(heroes)} hero units "
                        f"({', '.join(str(hero) for hero in heroes)}); only one "
                        "hero entrance is allowed per slide."
                    ),
                    details={"hero_units": heroes},
                )
            )

    if style:
        style_language = style.get("motion_language")
        if (
            isinstance(style_language, str)
            and style_language
            and language
            and style_language != language
        ):
            findings.append(
                LintFinding(
                    code="MOTION_DISCIPLINE",
                    severity="error",
                    owning_layer="motion",
                    message=(
                        f"style.motion_language {style_language!r} does not "
                        f"match storyboard.motion_language {language!r}; the "
                        "deck may use only one motion language."
                    ),
                    details={
                        "style_motion_language": style_language,
                        "storyboard_motion_language": language,
                    },
                )
            )

    if animations:
        forbidden = _forbidden_effects(language, motion_reference)
        for path, effect in _collect_effects(animations):
            if effect in forbidden:
                slide_id = None
                match = re.search(r"slides\.([0-9]{2,3}_[a-z0-9_-]+)", path)
                if match:
                    slide_id = match.group(1)
                findings.append(
                    LintFinding(
                        code="MOTION_DISCIPLINE",
                        severity="error",
                        owning_layer="motion",
                        slide_id=slide_id,
                        message=(
                            f"animations.json uses forbidden effect {effect!r} "
                            f"at {path}."
                        ),
                        details={"effect": effect, "path": path},
                    )
                )

    strong_run: list[str] = []

    def flush_strong_run() -> None:
        if len(strong_run) < 3:
            return
        findings.append(
            LintFinding(
                code="MOTION_DISCIPLINE",
                severity="warning",
                owning_layer="motion",
                slide_id=strong_run[0],
                message=(
                    f"{len(strong_run)} consecutive slides use a strong "
                    f"transition ({', '.join(strong_run)}); alternate with "
                    "fade or none so the deck does not feel restless."
                ),
                details={"slides": list(strong_run), "run_length": len(strong_run)},
            )
        )

    for slide in slides:
        if not isinstance(slide, dict):
            flush_strong_run()
            strong_run.clear()
            continue
        effect = _transition_effect(slide, animations, motion_reference)
        if effect not in {"fade", "none"}:
            strong_run.append(str(slide.get("id")))
        else:
            flush_strong_run()
            strong_run.clear()
    flush_strong_run()


def _direct_group_ids(root: ET.Element) -> set[str]:
    return {
        child.get("id")
        for child in root
        if _local_name(child.tag) == "g" and child.get("id")
    }


def _check_alignment(
    deck: Path,
    findings: list[LintFinding],
) -> None:
    try:
        from engine import verify_alignment

        alignment = verify_alignment(deck)
    except Exception as exc:  # engine unavailable or storyboard unreadable
        _append_unique(
            findings,
            LintFinding(
                code="ALIGNMENT_UNAVAILABLE",
                severity="warning",
                owning_layer="svg",
                message=f"engine.verify_alignment could not run: {exc}",
            ),
        )
        return

    group_markers = (
        "missing SVG page",
        "unexpected SVG page",
        "SVG page count",
        "required direct-root",
        "duplicate direct-root",
        "cannot parse",
    )
    bounds_markers = (
        "overlaps group",
        "bounds extend beyond",
        "bounds must start",
        "invalid data-pptx-bounds",
        "must have positive data-pptx-bounds",
    )
    for error in alignment.errors:
        slide_id = _slide_id_from_message(error)
        if any(marker in error for marker in bounds_markers):
            _append_unique(
                findings,
                LintFinding(
                    code="BOUNDS_OVERLAP",
                    severity="error",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=error,
                    details={"alignment_error": error},
                ),
            )
        elif any(marker in error for marker in group_markers):
            _append_unique(
                findings,
                LintFinding(
                    code="GROUP_ID_MISMATCH",
                    severity="error",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=error,
                    details={"alignment_error": error},
                ),
            )


def _check_animation_group_ids(
    deck: Path,
    storyboard: dict[str, Any],
    animations: dict[str, Any] | None,
    findings: list[LintFinding],
) -> None:
    if not animations:
        return
    direct_ids: dict[str, set[str]] = {}
    svg_dir = deck / "svg_output"
    for path in sorted(svg_dir.glob("*.svg")) if svg_dir.is_dir() else []:
        try:
            root = ET.parse(path).getroot()
        except (ET.ParseError, OSError):
            continue
        direct_ids[path.stem] = _direct_group_ids(root)

    slides = animations.get("slides")
    if not isinstance(slides, dict):
        return
    for raw_slide_id, entry in slides.items():
        slide_id = _normalize_slide_id(raw_slide_id)
        if not slide_id or not isinstance(entry, dict):
            continue
        available = direct_ids.get(slide_id, set())
        groups = entry.get("groups")
        if isinstance(groups, dict):
            for group_id in groups:
                if group_id not in available:
                    _append_unique(
                        findings,
                        LintFinding(
                            code="GROUP_ID_MISMATCH",
                            severity="error",
                            owning_layer="svg",
                            slide_id=slide_id,
                            message=(
                                f"animations.json targets group {group_id!r} on "
                                f"slide {slide_id}, but no direct-root "
                                f"<g id=\"{group_id}\"> exists in "
                                f"{slide_id}.svg."
                            ),
                            details={"group_id": group_id, "slide_id": slide_id},
                        ),
                    )
        morph = entry.get("morph")
        if not isinstance(morph, dict):
            continue
        source_slide = _normalize_slide_id(morph.get("from"))
        pairs = morph.get("pairs")
        if not isinstance(pairs, dict):
            continue
        for pair_key, pair in pairs.items():
            if not isinstance(pair, dict):
                continue
            source_id = pair.get("from")
            target_id = pair.get("to")
            if isinstance(source_id, str):
                source_groups = direct_ids.get(source_slide or slide_id, set())
                if source_id not in source_groups:
                    _append_unique(
                        findings,
                        LintFinding(
                            code="GROUP_ID_MISMATCH",
                            severity="error",
                            owning_layer="svg",
                            slide_id=source_slide or slide_id,
                            message=(
                                f"Morph pair {pair_key!r} source group "
                                f"{source_id!r} is not a direct-root <g id> on "
                                f"slide {source_slide or slide_id}."
                            ),
                            details={"group_id": source_id, "pair": pair_key},
                        ),
                    )
            if isinstance(target_id, str) and target_id not in available:
                _append_unique(
                    findings,
                    LintFinding(
                        code="GROUP_ID_MISMATCH",
                        severity="error",
                        owning_layer="svg",
                        slide_id=slide_id,
                        message=(
                            f"Morph pair {pair_key!r} target group "
                            f"{target_id!r} is not a direct-root <g id> on "
                            f"slide {slide_id}."
                        ),
                        details={"group_id": target_id, "pair": pair_key},
                    ),
                )


def _build_report(findings: list[LintFinding]) -> LintReport:
    errors = sum(1 for finding in findings if finding.severity == "error")
    warnings = sum(1 for finding in findings if finding.severity == "warning")
    by_code: dict[str, int] = {}
    by_layer: dict[str, dict[str, int]] = {}
    for finding in findings:
        by_code[finding.code] = by_code.get(finding.code, 0) + 1
        layer_summary = by_layer.setdefault(
            finding.owning_layer,
            {"error": 0, "warning": 0, "total": 0},
        )
        layer_summary[finding.severity] = layer_summary.get(finding.severity, 0) + 1
        layer_summary["total"] += 1
    summary = {
        "errors": errors,
        "warnings": warnings,
        "total": len(findings),
        "ok": errors == 0,
        "by_code": dict(sorted(by_code.items())),
        "by_layer": dict(sorted(by_layer.items())),
    }
    return LintReport(ok=errors == 0, findings=findings, summary=summary)


def lint_deck(deck_dir: Path | str) -> LintReport:
    """Lint a deck directory and return every actionable design finding."""

    deck = Path(deck_dir).expanduser().resolve()
    findings: list[LintFinding] = []
    if not deck.is_dir():
        findings.append(
            LintFinding(
                code="DECK_MISSING",
                severity="error",
                owning_layer="storyboard",
                message=f"deck directory does not exist: {deck}",
            )
        )
        return _build_report(findings)

    storyboard = _load_json(deck / "storyboard.json")
    if storyboard is None:
        findings.append(
            LintFinding(
                code="STORYBOARD_MISSING",
                severity="error",
                owning_layer="storyboard",
                message=(
                    "storyboard.json is missing or invalid; rhythm, density, "
                    "type hierarchy, and motion rules cannot be evaluated."
                ),
            )
        )
        storyboard = {}

    style = _load_json(deck / "style.json")
    animations = _load_json(deck / "animations.json")
    slides = [
        slide
        for slide in storyboard.get("slides", [])
        if isinstance(slide, dict)
    ] if isinstance(storyboard.get("slides"), list) else []

    if slides:
        _check_consecutive_archetypes(slides, findings)
    _check_style_contrast(style, findings)

    palette = style.get("palette") if isinstance(style, dict) else None
    fallback_background = (
        _normalize_color(palette.get("bg"))
        if isinstance(palette, dict)
        else None
    )
    svg_dir = deck / "svg_output"
    for slide in slides:
        slide_id = str(slide.get("id"))
        svg_path = svg_dir / f"{slide_id}.svg"
        if not svg_path.is_file():
            continue
        try:
            root = ET.parse(svg_path).getroot()
        except (ET.ParseError, OSError) as exc:
            findings.append(
                LintFinding(
                    code="SVG_PARSE_ERROR",
                    severity="error",
                    owning_layer="svg",
                    slide_id=slide_id,
                    message=f"cannot parse {svg_path.name}: {exc}",
                )
            )
            continue
        _check_density(storyboard, root, slide, findings)
        _check_font_hierarchy(root, slide, findings)
        _check_svg_contrast(root, slide_id, fallback_background, findings)
        _check_cutouts(deck, root, slide, findings)

    if slides:
        _check_motion_discipline(storyboard, animations, style, findings)
        _check_alignment(deck, findings)
        _check_animation_group_ids(deck, storyboard, animations, findings)

    return _build_report(findings)


def _repair_guidance(layer: str) -> str:
    return {
        "outline": "改 `outline.md`：合并/删减观点，重新分配每页核心信息。",
        "style": "改 `style.json` 或所选风格预设：调整色板、字体层级与对比度。",
        "storyboard": "改 `storyboard.json`：调整版式原型、密度标记与页面节奏。",
        "svg": "只改对应页的 `svg_output/<slide>.svg`：文字、字号、卡片底色、分组与 bounds。",
        "motion": "改 `storyboard.json` 的 `motion.units` 或重新编译 `animations.json`。",
    }[layer]


def render_markdown_report(
    report: LintReport,
    deck_dir: Path | str | None = None,
) -> str:
    """Render the lint report as a Gate G4 friendly Markdown document."""

    status = "PASS" if report.ok else "FAIL"
    lines = [
        "# QA Report — Gate G4",
        "",
    ]
    if deck_dir is not None:
        lines.append(f"- Deck: `{Path(deck_dir).expanduser().resolve()}`")
    lines.extend(
        [
            f"- Automated lint: **{status}**",
            f"- Errors: {report.summary.get('errors', 0)}",
            f"- Warnings: {report.summary.get('warnings', 0)}",
            f"- Findings: {report.summary.get('total', 0)}",
            "",
            "## 1. Automated lint summary",
            "",
            "| Severity | Count |",
            "|---|---|",
            f"| error | {report.summary.get('errors', 0)} |",
            f"| warning | {report.summary.get('warnings', 0)} |",
            "",
        ]
    )
    by_layer = report.summary.get("by_layer") or {}
    if by_layer:
        lines.extend(
            [
                "| Owning layer | Errors | Warnings | Total |",
                "|---|---|---|---|",
            ]
        )
        for layer in OWNING_LAYERS:
            if layer not in by_layer:
                continue
            counts = by_layer[layer]
            lines.append(
                f"| `{layer}` | {counts.get('error', 0)} | "
                f"{counts.get('warning', 0)} | {counts.get('total', 0)} |"
            )
        lines.append("")

    lines.extend(
        [
            "## 2. Findings",
            "",
        ]
    )
    if not report.findings:
        lines.extend(["- 无。所有设计规则检查通过。", ""])
    else:
        lines.extend(
            [
                "| Severity | Code | Owning layer | Slide | Message |",
                "|---|---|---|---|---|",
            ]
        )
        for finding in report.findings:
            message = finding.message.replace("|", "\\|")
            lines.append(
                f"| `{finding.severity}` | `{finding.code}` | "
                f"`{finding.owning_layer}` | "
                f"{finding.slide_id or '—'} | {message} |"
            )
        lines.append("")

    lines.extend(
        [
            "## 3. Layer-targeted repair",
            "",
        ]
    )
    layers = [
        layer
        for layer in OWNING_LAYERS
        if layer in by_layer
    ]
    if not layers:
        lines.append("- 无需修复。")
    else:
        for layer in layers:
            lines.append(f"- `{layer}` — {_repair_guidance(layer)}")
    lines.extend(
        [
            "",
            "## 4. Gate G4 decision",
            "",
            (
                "- 自动规则全部通过；继续完成 `snapshot.py --contact-sheet` "
                "的看图检查后放行。"
                if report.ok
                else "- 自动规则未通过；按 `owning_layer` 修复后重新运行 "
                "`deck_lint.py` 与被影响的下游步骤，最多自动修复 2 轮。"
            ),
            "",
        ]
    )
    return "\n".join(lines)


def _resolve_output_path(deck: Path, value: Path | str) -> Path:
    path = Path(value).expanduser()
    if path.is_absolute():
        return path.resolve()
    cwd_candidate = (Path.cwd() / path).resolve()
    if cwd_candidate == deck or deck in cwd_candidate.parents:
        return cwd_candidate
    return (deck / path).resolve()


def _write_json_report(path: Path, report: LintReport) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _print_human(report: LintReport) -> None:
    errors = report.summary.get("errors", 0)
    warnings = report.summary.get("warnings", 0)
    print(
        f"Deck lint: {'PASS' if report.ok else 'FAIL'} "
        f"({errors} error(s), {warnings} warning(s))"
    )
    for finding in report.findings:
        location = f" slide={finding.slide_id}" if finding.slide_id else ""
        print(
            f"{finding.severity.upper():7} {finding.code} "
            f"[{finding.owning_layer}]{location}: {finding.message}"
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Stage 7b design-rule linter for deck-designer."
    )
    parser.add_argument("deck_dir", type=Path, help="Deck working directory")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the full LintReport JSON to stdout",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help=(
            "JSON report path, relative paths resolve inside deck_dir "
            "(default: <deck_dir>/validation/deck_lint.json)"
        ),
    )
    parser.add_argument(
        "--no-output",
        action="store_true",
        help="Do not write validation/deck_lint.json",
    )
    parser.add_argument(
        "--md",
        type=Path,
        default=None,
        help=(
            "Also write a Markdown Gate G4 report; relative paths resolve "
            "inside deck_dir"
        ),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    deck = args.deck_dir.expanduser().resolve()
    report = lint_deck(deck)

    if not args.no_output:
        output = (
            _resolve_output_path(deck, args.output)
            if args.output is not None
            else deck / DEFAULT_LINT_PATH
        )
        _write_json_report(output, report)
        if not args.json:
            print(f"Lint JSON: {output}")

    if args.md is not None:
        markdown_path = _resolve_output_path(deck, args.md)
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(
            render_markdown_report(report, deck),
            encoding="utf-8",
        )
        if not args.json:
            print(f"Markdown report: {markdown_path}")

    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        _print_human(report)
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
