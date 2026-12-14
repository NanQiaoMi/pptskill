#!/usr/bin/env python3
"""M7 local OpenAI-compatible image generation, candidate picking, and Pillow postprocessing.

Stages:
  1. plan     — Build art-directed prompts from storyboard.json + style.json.
  2. generate — Invoke vendor/ppt-master/scripts/image_gen.py to create 2 candidates
                per image slot, cache results in images/candidates/manifest.json, and
                render a side-by-side HTML picker (images/candidates/index.html).
  3. select   — Post-process chosen candidates with Pillow (exact aspect fit + safe-zone
                gradient scrim tinted to style.palette.bg) into images/<id>.png and
                optionally write paths back to storyboard.json.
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
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageEnhance, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import engine  # noqa: E402
import validate  # noqa: E402

REPO_ROOT = SCRIPT_DIR.parents[2]
DEFAULT_BASE_URL = "http://localhost:8000/v1"
DEFAULT_API_KEY = "local-gateway"
DEFAULT_MODEL = "gpt-image-2"
DEFAULT_CANDIDATES = 2
DEFAULT_ASPECT = "16:9"

ASPECT_DIMENSIONS: dict[str, tuple[int, int]] = {
    "16:9": (1280, 720),
    "4:3": (960, 720),
    "3:2": (1080, 720),
    "1:1": (720, 720),
    "3:4": (540, 720),
}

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

    def to_dict(self) -> dict[str, Any]:
        return {
            "slide_id": self.slide_id,
            "image_id": self.image_id,
            "role": self.role,
            "prompt": self.prompt,
            "art_directed_prompt": self.art_directed_prompt,
            "safe_zone": self.safe_zone,
            "aspect": self.aspect,
            "target_size": list(self.target_size),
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

    def to_dict(self) -> dict[str, Any]:
        return {
            "image_id": self.image_id,
            "slide_id": self.slide_id,
            "prompt": self.prompt,
            "aspect": self.aspect,
            "safe_zone": self.safe_zone,
            "candidates": [str(path) for path in self.candidates],
            "cached": self.cached,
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
    storyboard_updated: bool = False
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "deck_dir": str(self.deck_dir),
            "selected": {key: str(val) for key, val in self.selected.items()},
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

    return {
        "backend": backend,
        "model": resolved_model,
        "base_url": resolved_base_url,
        "api_key": resolved_api_key,
        "candidates": resolved_candidates,
    }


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


def _compose_art_directed_prompt(
    *,
    subject_prompt: str,
    image_direction: str,
    safe_zone: str,
    role: str,
    palette_bg: str,
    palette_accent: str = "",
) -> str:
    luminance = _relative_luminance(_hex_to_rgb(palette_bg))
    lighting_cue = (
        "Soft diffused natural daylight, delicate organic shadows, airy editorial atmosphere"
        if luminance >= 0.5
        else "Moody studio rim lighting, deep low-key shadows, atmospheric depth"
    )
    parts = [subject_prompt.strip().rstrip(".")]
    if image_direction.strip():
        parts.append(f"Art direction: {image_direction.strip().rstrip('.')}")
    if role.strip():
        parts.append(f"Visual role: {role.strip()}")
    parts.append(
        f"Lighting & lens: {lighting_cue}, shallow depth of field, subtle filmic grain, "
        f"cohesive color harmony with background {palette_bg}"
        + (f" and accent {palette_accent}" if palette_accent.strip() else "")
    )
    if safe_zone.strip():
        parts.append(
            f"Composition negative space: smoothly dissolve the {safe_zone.strip()} edge into "
            f"clean, uncluttered, low-contrast negative space matching {palette_bg} for typography overlay"
        )
    parts.append("No embedded text, no letters, no labels, no watermarks, no logos")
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
    palette = style.get("palette") or {}
    palette_bg = str(palette.get("bg") or "#FFFFFF")
    palette_accent = str(palette.get("accent") or "")

    items: list[ImagePlanItem] = []
    seen_ids: set[str] = set()
    for slide in storyboard.get("slides", []):
        slide_id = str(slide["id"])
        for img in slide.get("images") or []:
            image_id = str(img["id"])
            if image_id in seen_ids:
                raise ValueError(f"Duplicate image id {image_id!r} in storyboard.json")
            seen_ids.add(image_id)
            role = str(img.get("role") or "hero-visual")
            raw_prompt = str(img.get("prompt") or "").strip()
            if not raw_prompt:
                raw_prompt = (
                    f"Editorial visual illustration representing: {slide.get('message', slide_id)}"
                )
            safe_zone = str(img.get("safe_zone") or "").strip()
            aspect, target_size = normalize_aspect(img.get("aspect"))
            art_prompt = _compose_art_directed_prompt(
                subject_prompt=raw_prompt,
                image_direction=image_direction,
                safe_zone=safe_zone,
                role=role,
                palette_bg=palette_bg,
                palette_accent=palette_accent,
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
    edge_fade: bool = True,
) -> Path:
    """Fit/crop image to canonical aspect dimensions, harmonize palette, scrim, and save PNG."""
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
    treated = _apply_safe_zone_scrim(harmonized, safe_zone=safe_zone, bg_hex=bg_hex)
    if edge_fade:
        treated = _apply_edge_feather(treated, bg_hex=bg_hex, safe_zone=safe_zone)
    rgb = Image.new("RGB", target_size, _hex_to_rgb(bg_hex))
    rgb.paste(treated, mask=treated.split()[3])
    rgb.save(dst, format="PNG", optimize=True)
    return dst


def _default_image_gen_runner(
    *,
    prompt: str,
    aspect: str,
    output_dir: Path,
    filename_stem: str,
    gateway: dict[str, Any],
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
                <div class="cand">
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
    code {{ color: #fbbf24; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
  </style>
</head>
<body>
  <header>
    <h1>M7 Image Candidates · {html.escape(deck_dir.name)}</h1>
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


def generate_candidates(
    deck_dir: Path | str,
    *,
    candidates: int | None = None,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    force: bool = False,
    image_gen_runner: Callable[..., Path] | None = None,
) -> ImageGenerationResult:
    """Generate candidate images for all storyboard image slots with manifest caching."""
    deck = Path(deck_dir).resolve()
    gateway = resolve_gateway_config(
        deck,
        model=model,
        base_url=base_url,
        api_key=api_key,
        candidates=candidates,
    )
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
    results: list[ImageCandidateResult] = []
    manifest_slots: dict[str, Any] = {}
    errors: list[str] = []
    warnings: list[str] = []

    for item in plan:
        p_hash = _prompt_hash(item.art_directed_prompt, gateway["model"], item.aspect)
        prev = existing_slots.get(item.image_id)
        cached_paths: list[Path] = []
        if (
            not force
            and isinstance(prev, dict)
            and prev.get("prompt_hash") == p_hash
            and len(prev.get("candidates") or []) >= gateway["candidates"]
        ):
            raw_paths = [candidates_dir / Path(p).name for p in prev["candidates"][: gateway["candidates"]]]
            if all(p.is_file() and p.stat().st_size > 0 for p in raw_paths):
                cached_paths = raw_paths

        if cached_paths:
            cand_paths = cached_paths
            is_cached = True
        else:
            cand_paths = []
            is_cached = False
            for idx in range(1, gateway["candidates"] + 1):
                stem = f"{item.image_id}_c{idx}"
                variant_prompt = (
                    item.art_directed_prompt
                    if idx == 1
                    else f"{item.art_directed_prompt} Alternative composition variant {idx}."
                )
                try:
                    generated_path = runner(
                        prompt=variant_prompt,
                        aspect=item.aspect,
                        output_dir=candidates_dir,
                        filename_stem=stem,
                        gateway=gateway,
                    )
                    cand_paths.append(Path(generated_path).resolve())
                except Exception as exc:
                    errors.append(f"{item.image_id} candidate #{idx}: {exc}")

        manifest_slots[item.image_id] = {
            "slide_id": item.slide_id,
            "role": item.role,
            "aspect": item.aspect,
            "safe_zone": item.safe_zone,
            "prompt": item.art_directed_prompt,
            "prompt_hash": p_hash,
            "model": gateway["model"],
            "candidates": [path.name for path in cand_paths],
        }
        results.append(
            ImageCandidateResult(
                image_id=item.image_id,
                slide_id=item.slide_id,
                prompt=item.art_directed_prompt,
                aspect=item.aspect,
                safe_zone=item.safe_zone,
                candidates=cand_paths,
                cached=is_cached,
            )
        )

    manifest_payload = {
        "version": 1,
        "model": gateway["model"],
        "base_url": gateway["base_url"],
        "candidates_per_slot": gateway["candidates"],
        "slots": manifest_slots,
    }
    manifest_path.write_text(
        json.dumps(manifest_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    picker_html = _render_picker_html(deck, results, model=gateway["model"])
    if not plan:
        warnings.append("storyboard.json declares no images[]; created empty manifest and picker")

    return ImageGenerationResult(
        ok=len(errors) == 0,
        deck_dir=deck,
        model=gateway["model"],
        base_url=gateway["base_url"],
        items=results,
        manifest_path=manifest_path,
        picker_html=picker_html,
        warnings=warnings,
        errors=errors,
    )


def select_candidates(
    deck_dir: Path | str,
    *,
    choices: dict[str, int] | None = None,
    auto_first: bool = False,
    update_storyboard: bool = False,
) -> ImageSelectionResult:
    """Post-process chosen candidate images into images/<id>.png."""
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

        dst_file = deck / "images" / f"{item.image_id}.png"
        postprocess_image(
            src_file,
            dst_file,
            aspect=item.aspect,
            safe_zone=item.safe_zone,
            bg_hex=bg_hex,
            edge_fade=True,
        )
        selected[item.image_id] = dst_file

    storyboard_updated = False
    if update_storyboard and selected and not errors:
        sb_path = deck / "storyboard.json"
        storyboard = _read_json(sb_path)
        for slide in storyboard.get("slides", []):
            for img in slide.get("images") or []:
                img_id = str(img["id"])
                if img_id in selected:
                    img["path"] = f"images/{img_id}.png"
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
        storyboard_updated=storyboard_updated,
        warnings=warnings,
        errors=errors,
    )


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

    p_plan = sub.add_parser("plan", help="Show art-directed image plan from storyboard.json")
    p_plan.add_argument("deck_dir")
    p_plan.add_argument("--json", action="store_true")

    p_gen = sub.add_parser("generate", help="Generate candidate images via local gateway")
    p_gen.add_argument("deck_dir")
    p_gen.add_argument("--candidates", type=int, default=None)
    p_gen.add_argument("--model", default=None)
    p_gen.add_argument("--base-url", default=None)
    p_gen.add_argument("--force", action="store_true")
    p_gen.add_argument("--json", action="store_true")

    p_sel = sub.add_parser("select", help="Post-process selected candidates into images/<id>.png")
    p_sel.add_argument("deck_dir")
    p_sel.add_argument("--choice", action="append", default=[])
    p_sel.add_argument("--auto-first", action="store_true")
    p_sel.add_argument("--update-storyboard", action="store_true")
    p_sel.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "plan":
            items = build_image_plan(args.deck_dir)
            if args.json:
                print(json.dumps([item.to_dict() for item in items], ensure_ascii=False, indent=2))
            else:
                for item in items:
                    print(
                        f"{item.slide_id} | {item.image_id} ({item.aspect}, safe_zone={item.safe_zone or 'none'}): "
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
            )
            if args.json:
                print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
            else:
                for item in result.items:
                    status = "cached" if item.cached else "generated"
                    print(f"{item.image_id} [{status}]: {', '.join(str(p) for p in item.candidates)}")
                if result.picker_html:
                    print(f"Picker: {result.picker_html}")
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
            )
            if args.json:
                print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
            else:
                for img_id, path in result.selected.items():
                    print(f"{img_id} -> {path}")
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
