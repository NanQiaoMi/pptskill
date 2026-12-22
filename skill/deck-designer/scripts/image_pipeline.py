#!/usr/bin/env python3
"""M7/M8 local OpenAI-compatible image generation, candidate picking, and Pillow postprocessing.

Image kinds (storyboard images[].kind):
  photo  — opaque art-directed image; select applies palette harmony, optional safe-zone
           scrim and configurable edge feather, flattens onto style.palette.bg, and saves
           a Retina-ready JPEG (images/<id>.jpg).
  cutout — transparent-background decorative asset (M8). The prompt carries cutout-specific
           material/lighting guidance (never photographic backdrop/haze direction) plus an
           explicit transparency clause, and the request passes background=transparent.
           Every candidate is verified to have a real alpha channel (no painted
           checkerboard); failures retry once with a stronger clause, then fall back to a
           flat magenta plate that is chroma-keyed locally. select trims to the visible
           subject and keeps RGBA PNG (images/<id>.png).

Stages:
  0. doctor / suggest — check the gateway; propose which slides get an image (asset_plan.py).
  1. plan     — Build art-directed prompts from storyboard.json + style.json.
  2. generate — Invoke vendor/ppt-master/scripts/image_gen.py to create 2 candidates
                per image slot, cache results in images/candidates/manifest.json, and
                render a side-by-side HTML picker (images/candidates/index.html).
  3. select   — Post-process chosen candidates with Pillow (exact aspect fit + safe-zone
                gradient scrim tinted to style.palette.bg) into images/<id>.png and
                optionally write paths back to storyboard.json.
  4. fallback — Drop slots that could not be generated and record why.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image, ImageEnhance, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import asset_plan  # noqa: E402
import engine  # noqa: E402
import validate  # noqa: E402

REPO_ROOT = SCRIPT_DIR.parents[2]
DEFAULT_BASE_URL = "http://localhost:8000/v1"
DEFAULT_API_KEY = "local-gateway"
DEFAULT_MODEL = "gpt-image-2"
DEFAULT_CUTOUT_MODEL = "gpt-image-2.6"
DEFAULT_CANDIDATES = 2
DEFAULT_CONCURRENCY = 3
MAX_CONCURRENCY = 8
DEFAULT_ASPECT = "16:9"
DEFAULT_CUTOUT_ASPECT = "1:1"
IMAGE_KINDS = ("photo", "cutout")
CUTOUT_MAX_EDGE = 768
CUTOUT_PAD_RATIO = 0.04
CHROMA_KEY_HEX = "#FF00FF"

# Transparency gate thresholds for cutout candidates.
ALPHA_CLEAR = 8          # alpha <= this counts as fully transparent
ALPHA_VISIBLE = 32       # alpha >= this counts as visible subject
MIN_TRANSPARENT_RATIO = 0.15
MIN_VISIBLE_RATIO = 0.03
MIN_CLEAR_BORDER_RATIO = 0.80

ASPECT_DIMENSIONS: dict[str, tuple[int, int]] = {
    "16:9": (1920, 1080),
    "4:3": (1440, 1080),
    "3:2": (1620, 1080),
    "1:1": (1080, 1080),
    "3:4": (1080, 1440),
}

PHOTO_JPEG_QUALITY = 90
SHARP_EDGE_FLAGSHIP_PRESETS = frozenset({"editorial-magazine", "swiss-data", "keynote-apple"})
_FULL_BLEED_ROLE_TOKENS = ("full-bleed", "full_bleed", "fullbleed", "bleed")
_DIRECTION_TOKENS = ("left", "right", "top", "bottom")


@dataclass
class ImagePlanItem:
    slide_id: str
    image_id: str
    role: str
    prompt: str
    art_directed_prompt: str
    safe_zone: str
    aspect: str
    target_size: tuple[int, int]
    existing_path: str | None = None
    kind: str = "photo"
    edge_fade: bool = False
    storyboard_edge_fade: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "slide_id": self.slide_id,
            "image_id": self.image_id,
            "role": self.role,
            "kind": self.kind,
            "prompt": self.prompt,
            "art_directed_prompt": self.art_directed_prompt,
            "safe_zone": self.safe_zone,
            "aspect": self.aspect,
            "target_size": list(self.target_size),
            "edge_fade": self.edge_fade,
            "existing_path": self.existing_path,
        }


@dataclass
class ImageCandidateResult:
    image_id: str
    slide_id: str
    prompt: str
    aspect: str
    safe_zone: str
    candidates: list[Path] = field(default_factory=list)
    cached: bool = False
    kind: str = "photo"
    model: str = ""
    checks: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "image_id": self.image_id,
            "slide_id": self.slide_id,
            "kind": self.kind,
            "model": self.model,
            "prompt": self.prompt,
            "aspect": self.aspect,
            "safe_zone": self.safe_zone,
            "candidates": [str(path) for path in self.candidates],
            "cached": self.cached,
            "checks": list(self.checks),
        }


@dataclass
class ImageGenerationResult:
    ok: bool
    deck_dir: Path
    model: str
    base_url: str
    items: list[ImageCandidateResult] = field(default_factory=list)
    manifest_path: Path | None = None
    picker_html: Path | None = None
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "deck_dir": str(self.deck_dir),
            "model": self.model,
            "base_url": self.base_url,
            "items": [item.to_dict() for item in self.items],
            "manifest_path": str(self.manifest_path) if self.manifest_path else None,
            "picker_html": str(self.picker_html) if self.picker_html else None,
            "warnings": list(self.warnings),
            "errors": list(self.errors),
        }


@dataclass
class ImageSelectionResult:
    ok: bool
    deck_dir: Path
    selected: dict[str, Path] = field(default_factory=dict)
    sizes: dict[str, tuple[int, int]] = field(default_factory=dict)
    storyboard_updated: bool = False
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "deck_dir": str(self.deck_dir),
            "selected": {key: str(val) for key, val in self.selected.items()},
            "sizes": {key: list(val) for key, val in self.sizes.items()},
            "storyboard_updated": self.storyboard_updated,
            "warnings": list(self.warnings),
            "errors": list(self.errors),
        }


def _parse_dotenv_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key:
            values[key] = val
    return values


def load_env_defaults(
    deck_dir: Path | None = None,
    repo_root: Path | None = None,
) -> dict[str, str]:
    """Load non-empty .env entries from deck_dir then repo_root without overriding os.environ."""
    merged: dict[str, str] = {}
    search_roots: list[Path] = []
    if deck_dir is not None:
        search_roots.append(Path(deck_dir).resolve())
    search_roots.append((repo_root or REPO_ROOT).resolve())

    for root in search_roots:
        for key, val in _parse_dotenv_file(root / ".env").items():
            if key not in merged:
                merged[key] = val

    effective = dict(merged)
    for key, val in os.environ.items():
        effective[key] = val
    return effective


def resolve_gateway_config(
    deck_dir: Path | None = None,
    *,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    candidates: int | None = None,
    cutout_model: str | None = None,
    concurrency: int | None = None,
) -> dict[str, Any]:
    """Resolve OpenAI-compatible gateway configuration for explicit image generation."""
    env = load_env_defaults(deck_dir=deck_dir)
    raw_backend = (env.get("IMAGE_BACKEND") or "").strip().lower()
    if raw_backend in ("", "none"):
        backend = "openai"
    else:
        backend = raw_backend

    resolved_model = (
        (model or "").strip()
        or (env.get("OPENAI_MODEL") or "").strip()
        or (env.get("OPENAI_IMAGE_MODEL") or "").strip()
        or DEFAULT_MODEL
    )
    resolved_base_url = (
        (base_url or "").strip()
        or (env.get("OPENAI_BASE_URL") or "").strip()
        or DEFAULT_BASE_URL
    )
    resolved_api_key = (
        (api_key or "").strip()
        or (env.get("OPENAI_API_KEY") or "").strip()
        or DEFAULT_API_KEY
    )
    if candidates is not None:
        resolved_candidates = int(candidates)
    else:
        raw_candidates = (env.get("DECK_IMAGE_CANDIDATES") or "").strip()
        resolved_candidates = int(raw_candidates) if raw_candidates else DEFAULT_CANDIDATES
    if resolved_candidates < 1:
        raise ValueError("candidates must be >= 1")

    raw_concurrency = concurrency if concurrency is not None else (env.get("DECK_IMAGE_CONCURRENCY") or "").strip()
    resolved_concurrency = int(raw_concurrency) if raw_concurrency != "" else DEFAULT_CONCURRENCY
    if not 1 <= resolved_concurrency <= MAX_CONCURRENCY:
        raise ValueError(f"concurrency must be between 1 and {MAX_CONCURRENCY}")

    resolved_cutout_model = (
        (cutout_model or "").strip()
        or (env.get("DECK_CUTOUT_MODEL") or "").strip()
        or DEFAULT_CUTOUT_MODEL
    )

    return {
        "backend": backend,
        "model": resolved_model,
        "cutout_model": resolved_cutout_model,
        "base_url": resolved_base_url,
        "api_key": resolved_api_key,
        "candidates": resolved_candidates,
        "concurrency": resolved_concurrency,
    }


def check_gateway(deck_dir: Path | None, gateway: dict[str, Any]) -> asset_plan.GatewayReport:
    """Probe the configured gateway; an explicit IMAGE_BACKEND=none counts as switched off."""
    raw = (load_env_defaults(deck_dir=deck_dir).get("IMAGE_BACKEND") or "").strip().lower()
    return asset_plan.probe_gateway(gateway, disabled=raw == "none")


def normalize_aspect(raw: str | None) -> tuple[str, tuple[int, int]]:
    """Normalize aspect ratio string and return (canonical_aspect, (width, height))."""
    cleaned = (raw or "").strip()
    if not cleaned:
        return DEFAULT_ASPECT, ASPECT_DIMENSIONS[DEFAULT_ASPECT]
    normalized = cleaned.lower().replace("x", ":").replace("/", ":")
    if normalized not in ASPECT_DIMENSIONS:
        supported = ", ".join(ASPECT_DIMENSIONS)
        raise ValueError(f"Unsupported image aspect {raw!r}; expected one of: {supported}")
    return normalized, ASPECT_DIMENSIONS[normalized]


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise FileNotFoundError(f"Cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return data


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = (hex_color or "").strip().lstrip("#")
    if len(cleaned) != 6:
        return (255, 255, 255)
    try:
        return (
            int(cleaned[0:2], 16),
            int(cleaned[2:4], 16),
            int(cleaned[4:6], 16),
        )
    except ValueError:
        return (255, 255, 255)


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    return (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255.0


def _smoothstep(t: float) -> float:
    clamped = max(0.0, min(1.0, t))
    return clamped * clamped * (3.0 - 2.0 * clamped)


def _already_contains_direction(subject_prompt: str, image_direction: str) -> bool:
    subj_norm = re.sub(r"\s+", " ", subject_prompt.strip()).casefold()
    dir_norm = re.sub(r"\s+", " ", image_direction.strip().rstrip(".")).casefold()
    if not subj_norm or not dir_norm:
        return False
    if dir_norm in subj_norm:
        return True
    if len(dir_norm) >= 60 and dir_norm[:60] in subj_norm:
        return True
    return False


def _normalize_safe_zone(raw: str | None) -> str:
    cleaned = str(raw or "").strip()
    if cleaned.casefold() in ("", "none"):
        return ""
    return cleaned


def resolve_edge_fade(
    *,
    style: dict[str, Any] | None,
    safe_zone: str,
    role: str = "",
    storyboard_edge_fade: bool | None = None,
    cli_edge_fade: bool | None = None,
) -> bool:
    """Resolve whether photo perimeter edge feathering should run.

    Precedence:
      1. CLI override (--edge-fade / --no-edge-fade)
      2. Storyboard per-image images[].edge_fade
      3. Full-bleed role or empty/'none' safe_zone -> False
      4. Style-level style.json image_edge_fade
      5. Fallback: False for sharp flagship presets, True otherwise
    """
    if cli_edge_fade is not None:
        return bool(cli_edge_fade)
    if storyboard_edge_fade is not None:
        return bool(storyboard_edge_fade)
    normalized_sz = _normalize_safe_zone(safe_zone)
    role_lower = (role or "").strip().casefold()
    if not normalized_sz or any(tok in role_lower for tok in _FULL_BLEED_ROLE_TOKENS):
        return False
    if isinstance(style, dict):
        if isinstance(style.get("image_edge_fade"), bool):
            return bool(style["image_edge_fade"])
        preset = str(style.get("preset") or "").strip().casefold()
        if preset in SHARP_EDGE_FLAGSHIP_PRESETS:
            return False
    return True


def _compose_art_directed_prompt(
    *,
    subject_prompt: str,
    image_direction: str,
    safe_zone: str,
    role: str,
    palette_bg: str,
    palette_accent: str = "",
    set_direction: str = "",
) -> str:
    luminance = _relative_luminance(_hex_to_rgb(palette_bg))
    lighting_cue = (
        "Soft diffused natural daylight, delicate organic shadows, airy editorial atmosphere"
        if luminance >= 0.5
        else "Moody studio rim lighting, deep low-key shadows, atmospheric depth"
    )
    parts = [subject_prompt.strip().rstrip(".")]
    if image_direction.strip() and not _already_contains_direction(subject_prompt, image_direction):
        parts.append(f"Art direction: {image_direction.strip().rstrip('.')}")
    if set_direction:
        parts.append(set_direction.rstrip("."))
    if role.strip():
        parts.append(f"Visual role: {role.strip()}")
    parts.append(
        f"Lighting & lens: {lighting_cue}, shallow depth of field, subtle filmic grain, "
        f"cohesive color harmony with background {palette_bg}"
        + (f" and accent {palette_accent}" if palette_accent.strip() else "")
    )
    normalized_sz = _normalize_safe_zone(safe_zone)
    if normalized_sz:
        parts.append(
            f"Composition negative space: smoothly dissolve the {normalized_sz} edge into "
            f"clean, uncluttered, low-contrast negative space matching {palette_bg} for typography overlay"
        )
    parts.append("No embedded text, no letters, no labels, no watermarks, no logos")
    return ". ".join(part for part in parts if part) + "."


TRANSPARENCY_CLAUSE = (
    "TRANSPARENT BACKGROUND: output a PNG with a real alpha channel; every background "
    "pixel must be fully transparent (alpha 0). Do NOT draw a checkerboard pattern, "
    "backdrop, colored background, floor, ground shadow, frame or vignette"
)
TRANSPARENCY_RETRY_CLAUSE = (
    "IMPORTANT: a previous attempt painted an opaque background. The background must be "
    "genuinely transparent alpha, not a gray-and-white checkerboard drawn into the pixels"
)
CHROMA_CLAUSE = (
    f"Place the subject on a perfectly flat, uniform, pure magenta ({CHROMA_KEY_HEX}) "
    "background with no gradient, texture, floor or shadow; do not use magenta or pink "
    "anywhere in the subject itself"
)


def _compose_cutout_prompt(
    *,
    subject_prompt: str,
    image_direction: str = "",
    cutout_direction: str = "",
    role: str,
    palette_bg: str,
    palette_accent: str = "",
    palette_muted: str = "",
    set_direction: str = "",
) -> str:
    """Art-directed prompt for a transparent decorative cutout (never injects photo backdrop direction)."""
    del image_direction  # Photographic backdrop/horizon direction conflicts with alpha transparency.
    luminance = _relative_luminance(_hex_to_rgb(palette_bg))
    surface_cue = "a light paper-toned slide" if luminance >= 0.5 else "a deep dark slide"
    parts = [subject_prompt.strip().rstrip(".")]
    if cutout_direction.strip():
        parts.append(f"Material & lighting: {cutout_direction.strip().rstrip('.')}")
    elif luminance < 0.5:
        accent_hint = f"accented with a razor-clean {palette_accent.strip()} rim highlight" if palette_accent.strip() else "with a crisp studio rim highlight"
        parts.append(
            "Material & lighting: sculpted dark anodized metal and precision frosted glass micro-texture, "
            f"{accent_hint}, clean self-contained studio specular highlights on the object only"
        )
    else:
        parts.append(
            "Material & lighting: tactile matte editorial object finish (ceramic, brushed metal, warm paper, "
            "or natural botanical detail), soft neutral diffused studio lighting on the object only, crisp silhouette"
        )
    if set_direction:
        parts.append(set_direction.rstrip("."))
    if role.strip():
        parts.append(f"Visual role: {role.strip()} (decorative cutout asset)")
    colors = [c for c in (palette_accent.strip(), palette_muted.strip()) if c]
    color_cue = f"Color harmony: built from {' and '.join(colors)}" if colors else "Color harmony: restrained"
    parts.append(
        f"{color_cue}, designed to sit on {surface_cue} ({palette_bg}) without painting that background"
    )
    parts.append(
        "Single isolated subject, centered, with generous empty margin; nothing touches the canvas edges"
    )
    parts.append("No embedded text, no letters, no labels, no watermarks, no logos")
    parts.append(TRANSPARENCY_CLAUSE)
    return ". ".join(part for part in parts if part) + "."


def build_image_plan(deck_dir: Path | str) -> list[ImagePlanItem]:
    """Read storyboard.json + style.json and return normalized image plan items."""
    deck = Path(deck_dir).resolve()
    storyboard = _read_json(deck / "storyboard.json")
    style = _read_json(deck / "style.json")

    sb_res = validate.validate_data("storyboard", storyboard)
    if not sb_res.ok:
        raise ValueError(f"Invalid storyboard.json: {'; '.join(sb_res.errors)}")
    st_res = validate.validate_data("style", style)
    if not st_res.ok:
        raise ValueError(f"Invalid style.json: {'; '.join(st_res.errors)}")

    image_direction = str(style.get("image_direction") or "")
    cutout_direction = str(style.get("cutout_direction") or "")
    palette = style.get("palette") or {}
    palette_bg = str(palette.get("bg") or "#FFFFFF")
    palette_accent = str(palette.get("accent") or "")
    palette_muted = str(palette.get("muted") or "")
    set_direction = asset_plan.shared_direction(storyboard, style)

    items: list[ImagePlanItem] = []
    seen_ids: set[str] = set()
    for slide in storyboard.get("slides", []):
        slide_id = str(slide["id"])
        for img in slide.get("images") or []:
            image_id = str(img["id"])
            if image_id in seen_ids:
                raise ValueError(f"Duplicate image id {image_id!r} in storyboard.json")
            seen_ids.add(image_id)
            if img.get("reuse_of"):
                if str(img["reuse_of"]) not in seen_ids - {image_id}:
                    raise ValueError(f"Image {image_id!r} reuses {img['reuse_of']!r}, which no earlier slide declares")
                continue
            if img.get("original"):
                continue  # the user's own picture, already placed by use_original
            kind = str(img.get("kind") or "photo").strip().lower()
            if kind not in IMAGE_KINDS:
                raise ValueError(f"Image {image_id!r} has unsupported kind {kind!r}")
            role = str(img.get("role") or ("decor-object" if kind == "cutout" else "hero-visual"))
            raw_prompt = str(img.get("prompt") or "").strip()
            if not raw_prompt:
                raw_prompt = (
                    f"Editorial visual illustration representing: {slide.get('message', slide_id)}"
                )
            safe_zone = _normalize_safe_zone(img.get("safe_zone"))
            storyboard_edge_fade = img.get("edge_fade") if isinstance(img.get("edge_fade"), bool) else None
            if kind == "cutout":
                aspect, target_size = normalize_aspect(img.get("aspect") or DEFAULT_CUTOUT_ASPECT)
                safe_zone = ""
                effective_edge_fade = False
                art_prompt = _compose_cutout_prompt(
                    subject_prompt=raw_prompt,
                    cutout_direction=cutout_direction,
                    role=role,
                    palette_bg=palette_bg,
                    palette_accent=palette_accent,
                    palette_muted=palette_muted,
                    set_direction=set_direction,
                )
            else:
                aspect, target_size = normalize_aspect(img.get("aspect"))
                effective_edge_fade = resolve_edge_fade(
                    style=style,
                    safe_zone=safe_zone,
                    role=role,
                    storyboard_edge_fade=storyboard_edge_fade,
                )
                art_prompt = _compose_art_directed_prompt(
                    subject_prompt=raw_prompt,
                    image_direction=image_direction,
                    safe_zone=safe_zone,
                    role=role,
                    palette_bg=palette_bg,
                    palette_accent=palette_accent,
                    set_direction=set_direction,
                )
            items.append(
                ImagePlanItem(
                    slide_id=slide_id,
                    image_id=image_id,
                    role=role,
                    prompt=raw_prompt,
                    art_directed_prompt=art_prompt,
                    safe_zone=safe_zone,
                    aspect=aspect,
                    target_size=target_size,
                    existing_path=img.get("path"),
                    kind=kind,
                    edge_fade=effective_edge_fade,
                    storyboard_edge_fade=storyboard_edge_fade,
                )
            )
    return items


def _prompt_hash(prompt: str, model: str, aspect: str) -> str:
    payload = f"{model}\n{aspect}\n{prompt}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


def _apply_palette_harmony(image: Image.Image, bg_hex: str) -> Image.Image:
    """Nudge photo contrast, saturation, and ambient tone toward the slide palette."""
    rgb = image.convert("RGB")
    rgb = ImageEnhance.Color(rgb).enhance(0.94)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.04)
    tint = Image.new("RGB", rgb.size, _hex_to_rgb(bg_hex))
    return Image.blend(rgb, tint, 0.06).convert("RGBA")


def _apply_safe_zone_scrim(
    image: Image.Image,
    *,
    safe_zone: str,
    bg_hex: str,
) -> Image.Image:
    tokens = {
        tok
        for tok in re.split(r"[\s,;/|_-]+", (safe_zone or "").lower())
        if tok in _DIRECTION_TOKENS
    }
    if not tokens:
        return image

    width, height = image.size
    rgb = _hex_to_rgb(bg_hex)
    r, g, b = rgb
    luminance = _relative_luminance(rgb)
    max_alpha = 215 if luminance < 0.5 else 205

    rgba = image.convert("RGBA")
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))

    if "left" in tokens or "right" in tokens:
        band_w = max(1, int(round(width * 0.48)))
        strip = Image.new("RGBA", (band_w, 1))
        strip_pixels = []
        for x in range(band_w):
            t = 1.0 - (x / max(1, band_w - 1))
            alpha = int(round(max_alpha * _smoothstep(t)))
            strip_pixels.append((r, g, b, alpha))
        if "left" in tokens:
            strip.putdata(strip_pixels)
            band = strip.resize((band_w, height), Image.Resampling.NEAREST)
            overlay.alpha_composite(band, (0, 0))
        if "right" in tokens:
            strip.putdata(list(reversed(strip_pixels)))
            band = strip.resize((band_w, height), Image.Resampling.NEAREST)
            overlay.alpha_composite(band, (width - band_w, 0))

    if "top" in tokens or "bottom" in tokens:
        band_h = max(1, int(round(height * 0.44)))
        strip = Image.new("RGBA", (1, band_h))
        strip_pixels = []
        for y in range(band_h):
            t = 1.0 - (y / max(1, band_h - 1))
            alpha = int(round(max_alpha * _smoothstep(t)))
            strip_pixels.append((r, g, b, alpha))
        if "top" in tokens:
            strip.putdata(strip_pixels)
            band = strip.resize((width, band_h), Image.Resampling.NEAREST)
            overlay.alpha_composite(band, (0, 0))
        if "bottom" in tokens:
            strip.putdata(list(reversed(strip_pixels)))
            band = strip.resize((width, band_h), Image.Resampling.NEAREST)
            overlay.alpha_composite(band, (0, height - band_h))

    return Image.alpha_composite(rgba, overlay)


def _apply_edge_feather(
    image: Image.Image,
    *,
    bg_hex: str,
    safe_zone: str = "",
) -> Image.Image:
    """Smoothly melt image perimeter edges into bg_hex so placements feel organic."""
    tokens = {
        tok
        for tok in re.split(r"[\s,;/|_-]+", (safe_zone or "").lower())
        if tok in _DIRECTION_TOKENS
    }
    width, height = image.size
    r, g, b = _hex_to_rgb(bg_hex)
    rgba = image.convert("RGBA")
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))

    left_w = max(8, int(round(width * (0.10 if "left" in tokens else 0.04))))
    right_w = max(8, int(round(width * (0.10 if "right" in tokens else 0.04))))
    top_h = max(8, int(round(height * (0.10 if "top" in tokens else 0.04))))
    bottom_h = max(8, int(round(height * (0.10 if "bottom" in tokens else 0.04))))

    for span, is_x, is_start in (
        (left_w, True, True),
        (right_w, True, False),
        (top_h, False, True),
        (bottom_h, False, False),
    ):
        pixels = []
        for idx in range(span):
            t = 1.0 - (idx / max(1, span - 1))
            alpha = int(round(255 * _smoothstep(t)))
            pixels.append((r, g, b, alpha))
        if not is_start:
            pixels.reverse()
        if is_x:
            strip = Image.new("RGBA", (span, 1))
            strip.putdata(pixels)
            band = strip.resize((span, height), Image.Resampling.NEAREST)
            overlay.alpha_composite(band, (0 if is_start else width - span, 0))
        else:
            strip = Image.new("RGBA", (1, span))
            strip.putdata(pixels)
            band = strip.resize((width, span), Image.Resampling.NEAREST)
            overlay.alpha_composite(band, (0, 0 if is_start else height - span))

    return Image.alpha_composite(rgba, overlay)


def postprocess_image(
    src_path: Path | str,
    dst_path: Path | str,
    *,
    aspect: str = DEFAULT_ASPECT,
    safe_zone: str = "",
    bg_hex: str = "#FFFFFF",
    edge_fade: bool = False,
) -> Path:
    """Fit/crop image to canonical 2x aspect dimensions, harmonize palette, scrim, and save JPEG/PNG."""
    _, target_size = normalize_aspect(aspect)
    src = Path(src_path)
    dst = Path(dst_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(src) as opened:
        fitted = ImageOps.fit(
            opened.convert("RGBA"),
            target_size,
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )
    harmonized = _apply_palette_harmony(fitted, bg_hex=bg_hex)
    normalized_sz = _normalize_safe_zone(safe_zone)
    treated = _apply_safe_zone_scrim(harmonized, safe_zone=normalized_sz, bg_hex=bg_hex)
    if edge_fade:
        treated = _apply_edge_feather(treated, bg_hex=bg_hex, safe_zone=normalized_sz)
    rgb = Image.new("RGB", target_size, _hex_to_rgb(bg_hex))
    rgb.paste(treated, mask=treated.split()[3])
    if dst.suffix.lower() in (".jpg", ".jpeg"):
        rgb.save(dst, format="JPEG", quality=PHOTO_JPEG_QUALITY, optimize=True, progressive=True)
    else:
        rgb.save(dst, format="PNG", optimize=True)
    return dst


@dataclass
class TransparencyReport:
    ok: bool
    reason: str
    mode: str
    has_alpha: bool
    transparent_ratio: float = 0.0
    visible_ratio: float = 0.0
    clear_border_ratio: float = 0.0
    checkerboard: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "reason": self.reason,
            "mode": self.mode,
            "has_alpha": self.has_alpha,
            "transparent_ratio": round(self.transparent_ratio, 4),
            "visible_ratio": round(self.visible_ratio, 4),
            "clear_border_ratio": round(self.clear_border_ratio, 4),
            "checkerboard": self.checkerboard,
        }


def _looks_like_checkerboard(rgb: np.ndarray) -> bool:
    """Detect a painted 'transparency' checkerboard (two light near-gray tones) in the corners."""
    height, width = rgb.shape[:2]
    patch = max(16, min(height, width) // 8)
    corners = [
        rgb[:patch, :patch],
        rgb[:patch, width - patch:],
        rgb[height - patch:, :patch],
        rgb[height - patch:, width - patch:],
    ]
    hits = 0
    for corner in corners:
        px = corner.reshape(-1, 3).astype(np.int16)
        saturation = px.max(axis=1) - px.min(axis=1)
        if np.mean(saturation <= 12) < 0.9:
            continue
        gray = px.mean(axis=1)
        if np.mean(gray >= 150) < 0.9:
            continue
        levels = np.round(gray / 4.0) * 4.0
        values, counts = np.unique(levels, return_counts=True)
        order = np.argsort(counts)[::-1]
        if len(order) < 2:
            continue
        top, second = order[0], order[1]
        share = (counts[top] + counts[second]) / counts.sum()
        gap = abs(float(values[top]) - float(values[second]))
        if share >= 0.6 and counts[second] / counts.sum() >= 0.15 and 8 <= gap <= 90:
            hits += 1
    return hits >= 3


def check_transparency(path: Path | str) -> TransparencyReport:
    """Verify a cutout candidate really has a transparent background."""
    with Image.open(path) as opened:
        mode = opened.mode
        has_alpha = "A" in opened.getbands() or (
            mode == "P" and "transparency" in opened.info
        )
        rgba = np.asarray(opened.convert("RGBA"))
    rgb = rgba[..., :3]
    if not has_alpha:
        checker = _looks_like_checkerboard(rgb)
        reason = (
            "no alpha channel; model painted a fake checkerboard"
            if checker
            else "no alpha channel (opaque image)"
        )
        return TransparencyReport(False, reason, mode, False, checkerboard=checker)

    alpha = rgba[..., 3]
    total = alpha.size
    transparent_ratio = float(np.count_nonzero(alpha <= ALPHA_CLEAR)) / total
    visible_ratio = float(np.count_nonzero(alpha >= ALPHA_VISIBLE)) / total
    height, width = alpha.shape
    ring = max(2, min(height, width) // 50)
    border = np.concatenate(
        [
            alpha[:ring, :].ravel(),
            alpha[height - ring:, :].ravel(),
            alpha[:, :ring].ravel(),
            alpha[:, width - ring:].ravel(),
        ]
    )
    clear_border_ratio = float(np.count_nonzero(border <= ALPHA_CLEAR)) / border.size
    opaque_mask = alpha >= 250
    checker = False
    if opaque_mask.mean() > 0.6:
        checker = _looks_like_checkerboard(rgb)

    reason = "ok"
    if checker:
        reason = "opaque checkerboard painted into the image"
    elif transparent_ratio < MIN_TRANSPARENT_RATIO:
        reason = f"only {transparent_ratio:.0%} transparent pixels (< {MIN_TRANSPARENT_RATIO:.0%})"
    elif visible_ratio < MIN_VISIBLE_RATIO:
        reason = f"subject nearly empty ({visible_ratio:.1%} visible pixels)"
    elif clear_border_ratio < MIN_CLEAR_BORDER_RATIO:
        reason = (
            f"canvas border only {clear_border_ratio:.0%} transparent; subject or backdrop "
            "touches the edges"
        )
    return TransparencyReport(
        ok=reason == "ok",
        reason=reason,
        mode=mode,
        has_alpha=True,
        transparent_ratio=transparent_ratio,
        visible_ratio=visible_ratio,
        clear_border_ratio=clear_border_ratio,
        checkerboard=checker,
    )


def chroma_key_to_alpha(
    src_path: Path | str,
    dst_path: Path | str,
    *,
    key_hex: str = CHROMA_KEY_HEX,
    inner: float = 60.0,
    outer: float = 140.0,
) -> Path:
    """Turn a flat key-color plate into RGBA with a soft matte and magenta despill."""
    with Image.open(src_path) as opened:
        rgb = np.asarray(opened.convert("RGB")).astype(np.float32)
    key = np.asarray(_hex_to_rgb(key_hex), dtype=np.float32)
    distance = np.sqrt(((rgb - key) ** 2).sum(axis=2))
    alpha = np.clip((distance - inner) / max(1.0, outer - inner), 0.0, 1.0)
    # Despill: pull the key's dominant channels back toward the absent one on soft edges.
    absent = [idx for idx in range(3) if key[idx] < 128]
    present = [idx for idx in range(3) if key[idx] >= 128]
    if absent and present:
        reference = rgb[..., absent].max(axis=2)
        edge = alpha < 0.999
        for idx in present:
            channel = rgb[..., idx]
            spill = np.maximum(channel - reference, 0.0)
            channel[edge] = channel[edge] - spill[edge] * (1.0 - alpha[edge])
            rgb[..., idx] = channel
    out = np.dstack([np.clip(rgb, 0, 255), alpha * 255.0]).astype(np.uint8)
    dst = Path(dst_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out, "RGBA").save(dst, format="PNG", optimize=True)
    return dst


def postprocess_cutout(
    src_path: Path | str,
    dst_path: Path | str,
    *,
    max_edge: int = CUTOUT_MAX_EDGE,
    pad_ratio: float = CUTOUT_PAD_RATIO,
) -> tuple[Path, tuple[int, int]]:
    """Clean alpha haze, trim to the visible subject with padding, downscale, keep RGBA."""
    with Image.open(src_path) as opened:
        rgba = np.asarray(opened.convert("RGBA")).copy()
    alpha = rgba[..., 3]
    alpha[alpha <= ALPHA_CLEAR] = 0
    rgba[alpha == 0, :3] = 0  # avoid colored fringes when PowerPoint resamples
    ys, xs = np.nonzero(alpha)
    if ys.size == 0:
        raise ValueError(f"Cutout {src_path} has no visible pixels after alpha cleanup")
    top, bottom = int(ys.min()), int(ys.max()) + 1
    left, right = int(xs.min()), int(xs.max()) + 1
    pad = int(round(max(bottom - top, right - left) * pad_ratio))
    height, width = alpha.shape
    box = (
        max(0, left - pad),
        max(0, top - pad),
        min(width, right + pad),
        min(height, bottom + pad),
    )
    image = Image.fromarray(rgba, "RGBA").crop(box)
    if max(image.size) > max_edge:
        scale = max_edge / float(max(image.size))
        image = image.resize(
            (max(1, round(image.size[0] * scale)), max(1, round(image.size[1] * scale))),
            Image.Resampling.LANCZOS,
        )
    dst = Path(dst_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    image.save(dst, format="PNG", optimize=True)
    return dst, image.size


def _default_image_gen_runner(
    *,
    prompt: str,
    aspect: str,
    output_dir: Path,
    filename_stem: str,
    gateway: dict[str, Any],
    background: str | None = None,
) -> Path:
    engine_dir = engine.find_engine_dir()
    engine.run_attribution_guard(engine_dir)
    script = engine_dir / "scripts" / "image_gen.py"
    if not script.is_file():
        raise FileNotFoundError(f"Missing image_gen.py in engine: {script}")

    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["IMAGE_BACKEND"] = str(gateway["backend"])
    env["OPENAI_BASE_URL"] = str(gateway["base_url"])
    env["OPENAI_API_KEY"] = str(gateway["api_key"])
    env["OPENAI_MODEL"] = str(gateway["model"])

    command = [
        sys.executable,
        "-B",
        str(script),
        prompt,
        "--backend",
        str(gateway["backend"]),
        "--model",
        str(gateway["model"]),
        "--aspect_ratio",
        aspect,
        "--image_size",
        "1K",
        "-o",
        str(output_dir),
        "-f",
        filename_stem,
    ]
    if background:
        command.extend(["--background", background])
    completed = subprocess.run(
        command,
        cwd=str(engine_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=240,
        check=False,
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise RuntimeError(f"image_gen.py failed ({completed.returncode}): {detail[-600:]}")

    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        candidate = output_dir / f"{filename_stem}{ext}"
        if candidate.is_file() and candidate.stat().st_size > 0:
            return candidate
    matches = sorted(output_dir.glob(f"{filename_stem}.*"))
    if matches:
        return matches[0]
    raise RuntimeError(
        f"image_gen.py exited 0 but produced no file matching {filename_stem}.* in {output_dir}"
    )


def _render_picker_html(
    deck_dir: Path,
    items: list[ImageCandidateResult],
    *,
    model: str,
) -> Path:
    candidates_dir = deck_dir / "images" / "candidates"
    candidates_dir.mkdir(parents=True, exist_ok=True)
    picker_path = candidates_dir / "index.html"

    cards_html: list[str] = []
    for item in items:
        thumbs = []
        for idx, cand_path in enumerate(item.candidates, start=1):
            rel = cand_path.name
            thumbs.append(
                f"""
                <div class="cand{' cutout' if item.kind == 'cutout' else ''}">
                  <div class="cand-head">
                    <span>Candidate #{idx}</span>
                    <code>--choice {html.escape(item.image_id)}={idx}</code>
                  </div>
                  <img src="{html.escape(rel)}" alt="{html.escape(item.image_id)} candidate {idx}">
                </div>
                """
            )
        cards_html.append(
            f"""
            <section class="slot">
              <div class="slot-meta">
                <div>
                  <h2>{html.escape(item.slide_id)} · <span>{html.escape(item.image_id)}</span></h2>
                  <p class="prompt">{html.escape(item.prompt)}</p>
                </div>
                <div class="badges">
                  <span class="badge">{html.escape(item.kind)}</span>
                  <span class="badge">{html.escape(item.model or model)}</span>
                  <span class="badge">aspect {html.escape(item.aspect)}</span>
                  <span class="badge">safe_zone {html.escape(item.safe_zone or 'none')}</span>
                  {"<span class='badge cached'>cached</span>" if item.cached else ""}
                </div>
              </div>
              <div class="grid">{''.join(thumbs)}</div>
            </section>
            """
        )

    doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>Image Candidates — {html.escape(deck_dir.name)}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; padding: 28px; background: #111318; color: #f1f5f9; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
    header {{ max-width: 1280px; margin: 0 auto 24px; display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1px solid #262b36; padding-bottom: 14px; }}
    header h1 {{ margin: 0; font-size: 22px; }}
    header p {{ margin: 0; color: #94a3b8; font-size: 13px; }}
    main {{ max-width: 1280px; margin: 0 auto; display: flex; flex-direction: column; gap: 24px; }}
    .slot {{ background: #181c24; border: 1px solid #2a3140; border-radius: 10px; padding: 18px; }}
    .slot-meta {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; margin-bottom: 14px; }}
    .slot-meta h2 {{ margin: 0 0 6px; font-size: 16px; }}
    .slot-meta h2 span {{ color: #38bdf8; }}
    .prompt {{ margin: 0; color: #cbd5e1; font-size: 13px; line-height: 1.5; }}
    .badges {{ display: flex; gap: 8px; flex-shrink: 0; }}
    .badge {{ background: #232938; color: #cbd5e1; border-radius: 999px; padding: 4px 10px; font-size: 12px; }}
    .badge.cached {{ color: #34d399; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 16px; }}
    .cand {{ background: #0f1218; border: 1px solid #252b38; border-radius: 8px; overflow: hidden; }}
    .cand-head {{ display: flex; justify-content: space-between; align-items: center; padding: 8px 12px; font-size: 12px; color: #94a3b8; border-bottom: 1px solid #252b38; }}
    .cand img {{ display: block; width: 100%; height: auto; }}
    .cand.cutout img {{ background-color: #e5e7eb; background-image: linear-gradient(45deg, #cbd5e1 25%, transparent 25%), linear-gradient(-45deg, #cbd5e1 25%, transparent 25%), linear-gradient(45deg, transparent 75%, #cbd5e1 75%), linear-gradient(-45deg, transparent 75%, #cbd5e1 75%); background-size: 24px 24px; background-position: 0 0, 0 12px, 12px -12px, -12px 0; }}
    code {{ color: #fbbf24; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
  </style>
</head>
<body>
  <header>
    <h1>Image Candidates · {html.escape(deck_dir.name)}</h1>
    <p>Model: {html.escape(model)} · Select via image_pipeline.py select</p>
  </header>
  <main>
    {''.join(cards_html) or '<p>No images declared in storyboard.json.</p>'}
  </main>
</body>
</html>
"""
    picker_path.write_text(doc, encoding="utf-8")
    return picker_path


def _set_aside(path: Path, image_id: str, idx: int, attempt: int) -> str:
    """Keep a rejected attempt for inspection under a name select never globs."""
    rejected = path.with_name(f"{image_id}_rejected{idx}_a{attempt}{path.suffix}")
    if rejected.exists():
        rejected.unlink()
    path.rename(rejected)
    return rejected.name


def _generate_cutout_candidate(
    runner: Callable[..., Path],
    *,
    item: ImagePlanItem,
    idx: int,
    prompt: str,
    candidates_dir: Path,
    gateway: dict[str, Any],
) -> tuple[Path | None, list[dict[str, Any]], str | None]:
    """Generate one transparent cutout: native alpha, stronger retry, then chroma-key fallback."""
    stem = f"{item.image_id}_c{idx}"
    attempts: list[dict[str, Any]] = []
    last_error: str | None = None

    native_prompts = (prompt, f"{prompt} {TRANSPARENCY_RETRY_CLAUSE}.")
    for attempt, attempt_prompt in enumerate(native_prompts, start=1):
        try:
            produced = Path(
                runner(
                    prompt=attempt_prompt,
                    aspect=item.aspect,
                    output_dir=candidates_dir,
                    filename_stem=stem,
                    gateway=gateway,
                    background="transparent",
                )
            ).resolve()
        except Exception as exc:  # noqa: BLE001 - surface gateway errors per attempt
            last_error = str(exc)
            attempts.append({"attempt": attempt, "method": "native-alpha", "error": last_error})
            continue
        report = check_transparency(produced)
        entry = {"attempt": attempt, "method": "native-alpha", **report.to_dict()}
        attempts.append(entry)
        if report.ok:
            return produced, attempts, None
        entry["rejected_file"] = _set_aside(produced, item.image_id, idx, attempt)
        last_error = report.reason

    attempt = len(native_prompts) + 1
    plate_prompt = prompt.replace(TRANSPARENCY_CLAUSE, CHROMA_CLAUSE)
    try:
        plate = Path(
            runner(
                prompt=plate_prompt,
                aspect=item.aspect,
                output_dir=candidates_dir,
                filename_stem=f"{item.image_id}_plate{idx}",
                gateway=gateway,
            )
        ).resolve()
        keyed = chroma_key_to_alpha(plate, candidates_dir / f"{stem}.png")
    except Exception as exc:  # noqa: BLE001
        last_error = str(exc)
        attempts.append({"attempt": attempt, "method": "chroma-key", "error": last_error})
        return None, attempts, last_error
    report = check_transparency(keyed)
    entry = {"attempt": attempt, "method": "chroma-key", **report.to_dict()}
    attempts.append(entry)
    if report.ok:
        return keyed.resolve(), attempts, None
    entry["rejected_file"] = _set_aside(keyed, item.image_id, idx, attempt)
    return None, attempts, report.reason


def generate_candidates(
    deck_dir: Path | str,
    *,
    candidates: int | None = None,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    force: bool = False,
    image_gen_runner: Callable[..., Path] | None = None,
    cutout_model: str | None = None,
    concurrency: int | None = None,
) -> ImageGenerationResult:
    """Generate candidate images for all storyboard image slots with manifest caching.

    Slots run in parallel. The manifest is rewritten after every finished slot, so an
    interrupted run keeps what it already has.
    """
    deck = Path(deck_dir).resolve()
    gateway = resolve_gateway_config(
        deck,
        model=model,
        base_url=base_url,
        api_key=api_key,
        candidates=candidates,
        cutout_model=cutout_model,
        concurrency=concurrency,
    )
    cutout_gateway = {**gateway, "model": gateway["cutout_model"]}
    plan = build_image_plan(deck)

    candidates_dir = deck / "images" / "candidates"
    candidates_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = candidates_dir / "manifest.json"
    existing_manifest: dict[str, Any] = {}
    if manifest_path.is_file() and not force:
        try:
            existing_manifest = _read_json(manifest_path)
        except Exception:
            existing_manifest = {}

    existing_slots = existing_manifest.get("slots") if isinstance(existing_manifest, dict) else {}
    if not isinstance(existing_slots, dict):
        existing_slots = {}

    runner = image_gen_runner or _default_image_gen_runner
    errors: list[str] = []
    warnings: list[str] = []

    def outcome(results: list[ImageCandidateResult], picker: Path | None) -> ImageGenerationResult:
        return ImageGenerationResult(
            ok=not errors,
            deck_dir=deck,
            model=gateway["model"],
            base_url=gateway["base_url"],
            items=results,
            manifest_path=manifest_path if manifest_path.is_file() else None,
            picker_html=picker,
            warnings=warnings,
            errors=errors,
        )

    problems = [f"{image_id}: {text}" for image_id, text in asset_plan.slot_problems(deck)]
    if asset_plan.imagery_mode(deck) is None:
        warnings.extend(problems)  # decks from before brief.imagery keep working
    elif problems:
        errors.extend(problems)
        return outcome([], None)

    def slot_model(item: ImagePlanItem) -> dict[str, Any]:
        return cutout_gateway if item.kind == "cutout" else gateway

    finished: dict[str, ImageCandidateResult] = {}
    slot_errors: dict[str, list[str]] = {}

    def result_for(
        item: ImagePlanItem, paths: list[Path], checks: list[dict[str, Any]], *, cached: bool
    ) -> ImageCandidateResult:
        return ImageCandidateResult(
            image_id=item.image_id,
            slide_id=item.slide_id,
            prompt=item.art_directed_prompt,
            aspect=item.aspect,
            safe_zone=item.safe_zone,
            candidates=paths,
            cached=cached,
            kind=item.kind,
            model=slot_model(item)["model"],
            checks=checks,
        )

    pending: list[ImagePlanItem] = []
    for item in plan:
        prev = existing_slots.get(item.image_id)
        p_hash = _prompt_hash(item.art_directed_prompt, slot_model(item)["model"], item.aspect)
        if (
            isinstance(prev, dict)
            and prev.get("prompt_hash") == p_hash
            and len(prev.get("candidates") or []) >= gateway["candidates"]
        ):
            paths = [candidates_dir / Path(p).name for p in prev["candidates"][: gateway["candidates"]]]
            if all(p.is_file() and p.stat().st_size > 0 for p in paths) and (
                item.kind != "cutout" or all(check_transparency(p).ok for p in paths)
            ):
                finished[item.image_id] = result_for(item, paths, list(prev.get("checks") or []), cached=True)
                continue
        pending.append(item)

    if pending and image_gen_runner is None:
        report = check_gateway(deck, gateway)
        if not report.ok:
            errors.append(f"生图网关不可用：{report.problem()}")
            errors.append("修好后重跑；或用 image_pipeline.py fallback --reason 记录原因，改用矢量画面继续")
            return outcome([finished[i.image_id] for i in plan if i.image_id in finished], None)

    def write_manifest() -> None:
        slots = {
            item.image_id: {
                "slide_id": item.slide_id,
                "role": item.role,
                "aspect": item.aspect,
                "safe_zone": item.safe_zone,
                "kind": item.kind,
                "prompt": item.art_directed_prompt,
                "prompt_hash": _prompt_hash(item.art_directed_prompt, slot_model(item)["model"], item.aspect),
                "model": slot_model(item)["model"],
                "candidates": [path.name for path in finished[item.image_id].candidates],
                "checks": finished[item.image_id].checks,
            }
            for item in plan
            if item.image_id in finished
        }
        payload = {
            "version": 2,
            "model": gateway["model"],
            "cutout_model": gateway["cutout_model"],
            "base_url": gateway["base_url"],
            "candidates_per_slot": gateway["candidates"],
            "slots": slots,
        }
        manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def produce(item: ImagePlanItem, idx: int) -> tuple[Path | None, dict[str, Any] | None, str | None]:
        prompt = item.art_directed_prompt
        if idx > 1:
            prompt = f"{prompt} Alternative composition variant {idx}."
        if item.kind == "cutout":
            path, attempts, failure = _generate_cutout_candidate(
                runner, item=item, idx=idx, prompt=prompt, candidates_dir=candidates_dir, gateway=cutout_gateway
            )
            error = None if path else f"not transparent after {len(attempts)} attempts ({failure})"
            return path, {"candidate": idx, "attempts": attempts}, error
        failure = ""
        for _ in range(2):  # one retry: gateways drop single requests now and then
            try:
                path = runner(
                    prompt=prompt,
                    aspect=item.aspect,
                    output_dir=candidates_dir,
                    filename_stem=f"{item.image_id}_c{idx}",
                    gateway=gateway,
                )
                return Path(path).resolve(), None, None
            except Exception as exc:  # noqa: BLE001 - reported per candidate
                failure = str(exc)
        return None, None, failure

    parts: dict[str, dict[int, tuple[Path | None, dict[str, Any] | None, str | None]]] = {
        item.image_id: {} for item in pending
    }
    with ThreadPoolExecutor(max_workers=gateway["concurrency"]) as pool:
        jobs = {
            pool.submit(produce, item, idx): (item, idx)
            for item in pending
            for idx in range(1, gateway["candidates"] + 1)
        }
        for job in as_completed(jobs):
            item, idx = jobs[job]
            done = parts[item.image_id]
            done[idx] = job.result()
            if len(done) < gateway["candidates"]:
                continue
            ordered = [done[i] for i in sorted(done)]
            finished[item.image_id] = result_for(
                item, [p for p, _, _ in ordered if p], [c for _, c, _ in ordered if c], cached=False
            )
            slot_errors[item.image_id] = [
                f"{item.image_id} candidate #{i}: {done[i][2]}" for i in sorted(done) if done[i][2]
            ]
            write_manifest()
    errors.extend(e for item in plan for e in slot_errors.get(item.image_id, []))
    write_manifest()
    results = [finished[item.image_id] for item in plan]
    picker_html = _render_picker_html(deck, results, model=gateway["model"])
    if not plan:
        warnings.append("storyboard.json declares no images[]; created empty manifest and picker")
    return outcome(results, picker_html)


def select_candidates(
    deck_dir: Path | str,
    *,
    choices: dict[str, int] | None = None,
    auto_first: bool = False,
    update_storyboard: bool = False,
    edge_fade: bool | None = None,
) -> ImageSelectionResult:
    """Post-process chosen candidate images into images/<id>.jpg (photo) or images/<id>.png (cutout)."""
    deck = Path(deck_dir).resolve()
    plan = build_image_plan(deck)
    style = _read_json(deck / "style.json")
    bg_hex = str((style.get("palette") or {}).get("bg") or "#FFFFFF")

    candidates_dir = deck / "images" / "candidates"
    manifest_path = candidates_dir / "manifest.json"
    manifest_slots: dict[str, Any] = {}
    if manifest_path.is_file():
        manifest = _read_json(manifest_path)
        if isinstance(manifest.get("slots"), dict):
            manifest_slots = manifest["slots"]

    choices = choices or {}
    selected: dict[str, Path] = {}
    sizes: dict[str, tuple[int, int]] = {}
    warnings: list[str] = []
    errors: list[str] = []

    for item in plan:
        slot_info = manifest_slots.get(item.image_id) or {}
        cand_names = slot_info.get("candidates") or []
        cand_files = [candidates_dir / Path(name).name for name in cand_names]
        if not cand_files:
            cand_files = sorted(candidates_dir.glob(f"{item.image_id}_c*.*"))

        if not cand_files:
            errors.append(f"No candidates found for {item.image_id} in {candidates_dir}")
            continue

        choice_idx = choices.get(item.image_id)
        if choice_idx is None:
            if auto_first or len(cand_files) == 1:
                choice_idx = 1
            else:
                errors.append(
                    f"Missing --choice {item.image_id}=<1..{len(cand_files)}> (or pass --auto-first)"
                )
                continue

        if choice_idx < 1 or choice_idx > len(cand_files):
            errors.append(
                f"Invalid choice {choice_idx} for {item.image_id}; available: 1..{len(cand_files)}"
            )
            continue

        src_file = cand_files[choice_idx - 1]
        if not src_file.is_file():
            errors.append(f"Candidate file missing: {src_file}")
            continue

        if item.kind == "cutout":
            dst_file = deck / "images" / f"{item.image_id}.png"
            report = check_transparency(src_file)
            if not report.ok:
                errors.append(
                    f"Cutout candidate {src_file.name} for {item.image_id} is not transparent: "
                    f"{report.reason}"
                )
                continue
            _, size = postprocess_cutout(src_file, dst_file)
        else:
            dst_file = deck / "images" / f"{item.image_id}.jpg"
            use_edge_fade = resolve_edge_fade(
                style=style,
                safe_zone=item.safe_zone,
                role=item.role,
                storyboard_edge_fade=item.storyboard_edge_fade,
                cli_edge_fade=edge_fade,
            )
            postprocess_image(
                src_file,
                dst_file,
                aspect=item.aspect,
                safe_zone=item.safe_zone,
                bg_hex=bg_hex,
                edge_fade=use_edge_fade,
            )
            size = item.target_size
        selected[item.image_id] = dst_file
        sizes[item.image_id] = (int(size[0]), int(size[1]))

    storyboard_updated = False
    if update_storyboard and selected and not errors:
        sb_path = deck / "storyboard.json"
        storyboard = _read_json(sb_path)
        for slide in storyboard.get("slides", []):
            for img in slide.get("images") or []:
                img_id = str(img["id"])
                if img_id in selected:
                    img["path"] = f"images/{selected[img_id].name}"
        sb_res = validate.validate_data("storyboard", storyboard)
        if not sb_res.ok:
            errors.append(f"Updated storyboard failed validation: {'; '.join(sb_res.errors)}")
        else:
            sb_path.write_text(
                json.dumps(storyboard, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            storyboard_updated = True

    return ImageSelectionResult(
        ok=len(errors) == 0,
        deck_dir=deck,
        selected=selected,
        sizes=sizes,
        storyboard_updated=storyboard_updated,
        warnings=warnings,
        errors=errors,
    )


def use_original(deck_dir: Path | str, image_id: str, source: Path | str) -> dict[str, Any]:
    """Fill a slot with the user's own picture: cropped to the slot's aspect, colours untouched."""
    deck = Path(deck_dir).resolve()
    src = Path(source).expanduser()
    if not src.is_absolute():
        src = next((p for p in (deck / src, Path.cwd() / src) if p.is_file()), deck / src)
    if not src.is_file():
        raise ValueError(f"找不到图片：{source}")
    path = deck / "storyboard.json"
    board = _read_json(path)
    slot = next((i for s in board.get("slides", []) for i in s.get("images") or [] if i.get("id") == image_id), None)
    if slot is None:
        raise ValueError(f"storyboard.json 里没有图片位 {image_id!r}")
    if slot.get("reuse_of"):
        raise ValueError(f"{image_id!r} 复用 {slot['reuse_of']!r} 的图片，请换掉那一处")

    warnings: list[str] = []
    if slot.get("kind") == "cutout":
        report = check_transparency(src)
        if not report.ok:
            raise ValueError(f"{src.name} 不是透明底图片（{report.reason}）；改用照片位，或先去掉背景")
        target = deck / "images" / f"{image_id}.png"
        _, size = postprocess_cutout(src, target)
    else:
        with Image.open(src) as opened:
            picture = ImageOps.exif_transpose(opened).convert("RGBA")
        ground = Image.new("RGBA", picture.size, "#FFFFFF")
        picture = Image.alpha_composite(ground, picture).convert("RGB")
        _, wanted = normalize_aspect(slot.get("aspect"))
        scale = min(1.0, picture.width / wanted[0], picture.height / wanted[1])  # never enlarge
        size = (max(1, round(wanted[0] * scale)), max(1, round(wanted[1] * scale)))
        kept = min(picture.width / picture.height, wanted[0] / wanted[1]) / max(
            picture.width / picture.height, wanted[0] / wanted[1]
        )
        if kept < 0.75:
            warnings.append(f"裁掉了约 {1 - kept:.0%} 的画面，请看图确认主体还在；不合适就换 aspect")
        if max(size) < asset_plan.ORIGINAL_MIN_EDGE:
            warnings.append(f"裁好后只有 {size[0]}×{size[1]}，投影时会发虚，只适合小图")
        target = deck / "images" / f"{image_id}.jpg"
        target.parent.mkdir(parents=True, exist_ok=True)
        ImageOps.fit(picture, size, method=Image.Resampling.LANCZOS).save(
            target, format="JPEG", quality=PHOTO_JPEG_QUALITY, optimize=True, progressive=True
        )
    slot["path"] = f"images/{target.name}"
    slot["original"] = src.relative_to(deck).as_posix() if src.is_relative_to(deck) else src.name
    checked = validate.validate_data("storyboard", board)
    if not checked.ok:
        raise ValueError(f"Updated storyboard failed validation: {'; '.join(checked.errors)}")
    path.write_text(json.dumps(board, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "image_id": image_id, "path": slot["path"], "size": list(size), "warnings": warnings}


def _parse_choices(raw_choices: list[str]) -> dict[str, int]:
    parsed: dict[str, int] = {}
    for entry in raw_choices:
        if "=" not in entry:
            raise ValueError(f"Invalid --choice {entry!r}; expected <image_id>=<1|2>")
        img_id, idx_raw = entry.split("=", 1)
        img_id = img_id.strip()
        try:
            idx = int(idx_raw.strip())
        except ValueError as exc:
            raise ValueError(f"Invalid candidate index in --choice {entry!r}") from exc
        if not img_id:
            raise ValueError(f"Empty image id in --choice {entry!r}")
        parsed[img_id] = idx
    return parsed


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Local OpenAI-compatible image generation & post-processing for deck-designer."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_doc = sub.add_parser("doctor", help="Check gateway, key and models without generating anything")
    p_doc.add_argument("deck_dir", nargs="?", default=None)
    p_doc.add_argument("--json", action="store_true")

    p_sug = sub.add_parser("suggest", help="Suggest which slides get a photo or a transparent asset")
    p_sug.add_argument("deck_dir")
    p_sug.add_argument("--write", action="store_true", help="Add the slots (without prompts) to storyboard.json")
    p_sug.add_argument("--json", action="store_true")

    p_fall = sub.add_parser("fallback", help="Drop slots that have no image file and record why")
    p_fall.add_argument("deck_dir")
    p_fall.add_argument("--reason", required=True, help="Shown to the user in the QA report")
    p_fall.add_argument("--json", action="store_true")

    p_use = sub.add_parser("use", help="Fill a slot with the user's own picture instead of generating one")
    p_use.add_argument("deck_dir")
    p_use.add_argument("pairs", nargs="+", metavar="IMAGE_ID=PATH")
    p_use.add_argument("--json", action="store_true")

    p_plan = sub.add_parser("plan", help="Show art-directed image plan from storyboard.json")
    p_plan.add_argument("deck_dir")
    p_plan.add_argument("--json", action="store_true")

    p_gen = sub.add_parser("generate", help="Generate candidate images via local gateway")
    p_gen.add_argument("deck_dir")
    p_gen.add_argument("--candidates", type=int, default=None)
    p_gen.add_argument("--model", default=None)
    p_gen.add_argument("--base-url", default=None)
    p_gen.add_argument(
        "--cutout-model",
        default=None,
        help=f"Model for kind=cutout slots (default env DECK_CUTOUT_MODEL or {DEFAULT_CUTOUT_MODEL})",
    )
    p_gen.add_argument(
        "--concurrency",
        type=int,
        default=None,
        help=f"Images generated at the same time (default env DECK_IMAGE_CONCURRENCY or {DEFAULT_CONCURRENCY})",
    )
    p_gen.add_argument("--force", action="store_true")
    p_gen.add_argument("--json", action="store_true")

    p_sel = sub.add_parser("select", help="Post-process selected candidates into images/<id>.{jpg,png}")
    p_sel.add_argument("deck_dir")
    p_sel.add_argument("--choice", action="append", default=[])
    p_sel.add_argument("--auto-first", action="store_true")
    p_sel.add_argument("--update-storyboard", action="store_true")
    fade_group = p_sel.add_mutually_exclusive_group()
    fade_group.add_argument(
        "--edge-fade",
        dest="edge_fade",
        action="store_true",
        default=None,
        help="Force perimeter edge feathering on selected photo images",
    )
    fade_group.add_argument(
        "--no-edge-fade",
        dest="edge_fade",
        action="store_false",
        default=None,
        help="Disable perimeter edge feathering (sharp 90-degree / bleed edges)",
    )
    p_sel.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "doctor":
            deck = Path(args.deck_dir).resolve() if args.deck_dir else None
            report = check_gateway(deck, resolve_gateway_config(deck))
            if args.json:
                print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
            else:
                for check in report.checks:
                    mark = {True: "OK", False: "FAIL", None: "?"}[check["ok"]]
                    print(f"[{mark}] {check['message']}" + (f"；{check['fix']}" if check["fix"] else ""))
            return 0 if report.ok else 1

        if args.command == "suggest":
            suggestion = asset_plan.suggest_assets(args.deck_dir)
            gateway = resolve_gateway_config(Path(args.deck_dir).resolve())
            new = [s for s in suggestion.suggestions if not s.entry.get("reuse_of")]
            images = len(new) * gateway["candidates"]
            seconds = asset_plan.estimate_seconds(images, gateway["concurrency"])
            written = asset_plan.write_suggestions(args.deck_dir, suggestion) if args.write else 0
            if args.json:
                payload = {**suggestion.to_dict(), "images_to_generate": images,
                           "estimated_seconds": seconds, "written": written}
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                for item in suggestion.suggestions:
                    print(f"{item.slide_id} | {item.kind} | {item.placement} | {item.reason}")
                    print(f"  取材自：{item.idea_from}")
                if suggestion.note:
                    print(suggestion.note)
                if suggestion.originals:
                    print("材料里自带的图片，合适就优先用（image_pipeline.py use <deck> <图片位>=<路径>），不必生成：")
                    for original in suggestion.originals:
                        print(f"  {original['path']}  {original['width']}×{original['height']}")
                if images:
                    print(f"共 {len(suggestion.suggestions)} 处，其中 {len(new)} 处要生成 {images} 张候选，预计约 {seconds} 秒")
                if written:
                    print(f"已写入 {written} 处，请给要生成的 {len(new)} 处补上 prompt")
            return 0

        if args.command == "fallback":
            payload = asset_plan.drop_missing(args.deck_dir, args.reason)
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(f"移除 {len(payload['dropped'])} 处没有图片的配图，剩 {payload['remaining']} 处")
                if payload["replan_visual"]:
                    print("这些页原本以图片为主，要改用别的画面：" + "、".join(payload["replan_visual"]))
            return 0

        if args.command == "use":
            done = []
            for pair in args.pairs:
                image_id, _, source = pair.partition("=")
                if not image_id or not source:
                    raise ValueError(f"Invalid {pair!r}; expected <image_id>=<path>")
                done.append(use_original(args.deck_dir, image_id, source))
            if args.json:
                print(json.dumps({"ok": True, "images": done}, ensure_ascii=False, indent=2))
            else:
                for item in done:
                    print(f"{item['image_id']} -> {item['path']} ({item['size'][0]}x{item['size'][1]})")
                    for warning in item["warnings"]:
                        print(f"  注意：{warning}")
            return 0

        if args.command == "plan":
            items = build_image_plan(args.deck_dir)
            if args.json:
                print(json.dumps([item.to_dict() for item in items], ensure_ascii=False, indent=2))
            else:
                for item in items:
                    print(
                        f"{item.slide_id} | {item.image_id} [{item.kind}] ({item.aspect}, "
                        f"safe_zone={item.safe_zone or 'none'}): "
                        f"{item.art_directed_prompt}"
                    )
            return 0

        if args.command == "generate":
            result = generate_candidates(
                args.deck_dir,
                candidates=args.candidates,
                model=args.model,
                base_url=args.base_url,
                force=args.force,
                cutout_model=args.cutout_model,
                concurrency=args.concurrency,
            )
            if args.json:
                print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
            else:
                for item in result.items:
                    status = "cached" if item.cached else "generated"
                    if item.kind == "cutout":
                        status += f", cutout via {item.model}"
                    print(f"{item.image_id} [{status}]: {', '.join(str(p) for p in item.candidates)}")
                if result.picker_html:
                    print(f"Picker: {result.picker_html}")
                for warning in result.warnings:
                    print(f"WARNING: {warning}", file=sys.stderr)
                for err in result.errors:
                    print(f"ERROR: {err}", file=sys.stderr)
            return 0 if result.ok else 1

        if args.command == "select":
            parsed_choices = _parse_choices(args.choice)
            result = select_candidates(
                args.deck_dir,
                choices=parsed_choices,
                auto_first=args.auto_first,
                update_storyboard=args.update_storyboard,
                edge_fade=args.edge_fade,
            )
            if args.json:
                print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
            else:
                for img_id, path in result.selected.items():
                    width, height = result.sizes.get(img_id, (0, 0))
                    print(f"{img_id} -> {path} ({width}x{height})")
                for err in result.errors:
                    print(f"ERROR: {err}", file=sys.stderr)
            return 0 if result.ok else 1
    except Exception as exc:
        if getattr(args, "json", False):
            print(json.dumps({"ok": False, "errors": [str(exc)]}, ensure_ascii=False, indent=2))
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
