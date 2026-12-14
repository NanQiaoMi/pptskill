#!/usr/bin/env python3
"""Read-only bridge from deck-designer to the vendored ppt-master v6.11.0 engine.

No function in this module edits files under the engine directory. Every engine
operation runs the official attribution guard first and disables Python bytecode
writing so the vendored tree stays untouched.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from validate import resolve_morph_pairs, validate_file

ENGINE_VERSION = "6.11.0"
REQUIRED_IMPORTS = ("pptx", "PIL", "fitz", "lxml", "jsonschema")
SKILL_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_DIR.parents[1]
VENDORED_ENGINE = REPO_ROOT / "vendor" / "ppt-master"
HOME_ENGINE = Path.home() / ".claude" / "skills" / "ppt-master"

CANVAS_VIEWBOXES: dict[str, tuple[float, float, float, float]] = {
    "ppt169": (0.0, 0.0, 1280.0, 720.0),
    "ppt43": (0.0, 0.0, 1024.0, 768.0),
    "wechat": (0.0, 0.0, 900.0, 383.0),
    "xiaohongshu": (0.0, 0.0, 1242.0, 1660.0),
    "moments": (0.0, 0.0, 1080.0, 1080.0),
    "story": (0.0, 0.0, 1080.0, 1920.0),
    "banner": (0.0, 0.0, 1920.0, 1080.0),
    "a4": (0.0, 0.0, 1240.0, 1754.0),
}

PPT_SAFE_CANONICAL = {
    "microsoft yahei": "Microsoft YaHei",
    "simsun": "SimSun",
    "kaiti": "KaiTi",
    "segoe ui": "Segoe UI",
    "arial": "Arial",
    "calibri": "Calibri",
    "cambria": "Cambria",
    "times new roman": "Times New Roman",
    "georgia": "Georgia",
    "consolas": "Consolas",
    "trebuchet ms": "Trebuchet MS",
    "verdana": "Verdana",
}

STRUCTURAL_ROLES = frozenset(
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
BOUNDS_TOLERANCE = 1.0

PROJECT_DIRECTORIES = (
    "sources",
    "svg_output",
    "notes",
    "exports",
    "validation",
    "preview",
    "images",
    "icons",
    "templates",
    "analysis",
    "live_preview",
)

CALIBRATION_ROLES = ("body", "subtitle", "title", "hero", "kicker", "caption")


class EngineIntegrityError(RuntimeError):
    """The vendored engine is missing or failed its integrity gate."""


class EngineCommandError(RuntimeError):
    """An engine subprocess failed or returned unusable output."""

    def __init__(
        self,
        message: str,
        *,
        command: list[str] | None = None,
        stdout: str = "",
        stderr: str = "",
        returncode: int | None = None,
    ) -> None:
        super().__init__(message)
        self.command = command or []
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


@dataclass
class AlignmentResult:
    """Result of comparing storyboard intent with authored SVG pages."""

    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    slides: list[dict[str, Any]] = field(default_factory=list)
    svg_files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "slides": list(self.slides),
            "svg_files": list(self.svg_files),
        }


def _subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONUTF8", "1")
    return env


def _run_process(
    command: list[str],
    *,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=_subprocess_env(),
            check=False,
        )
    except OSError as exc:
        raise EngineCommandError(
            f"cannot start command {command[0]!r}: {exc}",
            command=command,
        ) from exc


def find_engine_dir() -> Path:
    """Locate the read-only ppt-master engine."""

    configured = os.environ.get("PPT_MASTER_DIR")
    if configured:
        candidate = Path(configured).expanduser()
        if not candidate.is_absolute():
            candidate = Path.cwd() / candidate
        candidate = candidate.resolve()
        if candidate.is_dir():
            return candidate
        raise EngineIntegrityError(
            f"PPT_MASTER_DIR does not point to a directory: {candidate}"
        )
    for candidate in (VENDORED_ENGINE, HOME_ENGINE):
        if candidate.is_dir():
            return candidate.resolve()
    raise EngineIntegrityError(
        "ppt-master engine not found; set PPT_MASTER_DIR, vendor the engine at "
        f"{VENDORED_ENGINE}, or install it at {HOME_ENGINE}"
    )


def run_attribution_guard(engine_dir: Path | None = None) -> None:
    """Run the official integrity gate and fail closed on any non-zero exit."""

    engine = Path(engine_dir).expanduser().resolve() if engine_dir else find_engine_dir()
    guard = engine / "scripts" / "attribution_guard.py"
    if not guard.is_file():
        raise EngineIntegrityError(
            f"attribution_guard.py is missing from the engine: {guard}"
        )
    result = _run_process(
        [sys.executable, "-B", str(guard)],
        cwd=engine,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise EngineIntegrityError(
            "ppt-master attribution guard failed with exit code "
            f"{result.returncode}: {detail}"
        )


def _run_engine_script(
    script_name: str,
    arguments: list[str],
    *,
    engine_dir: Path | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    engine = Path(engine_dir).expanduser().resolve() if engine_dir else find_engine_dir()
    run_attribution_guard(engine)
    script = engine / "scripts" / script_name
    if not script.is_file():
        raise EngineIntegrityError(f"engine script is missing: {script}")
    command = [sys.executable, "-B", str(script), *arguments]
    result = _run_process(command, cwd=engine)
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise EngineCommandError(
            f"{script_name} failed with exit code {result.returncode}: {detail}",
            command=command,
            stdout=result.stdout,
            stderr=result.stderr,
            returncode=result.returncode,
        )
    return result


def _engine_version(engine: Path) -> str | None:
    skill_file = engine / "SKILL.md"
    if not skill_file.is_file():
        return None
    text = skill_file.read_text(encoding="utf-8")
    match = re.search(r'(?m)^\s{2}version:\s*"?([^"\n]+?)"?\s*$', text)
    return match.group(1).strip() if match else None


def _can_import(module_name: str) -> tuple[bool, str | None]:
    try:
        sink = io.StringIO()
        with warnings.catch_warnings(), contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            warnings.simplefilter("ignore")
            importlib.import_module(module_name)
    except Exception as exc:  # pragma: no cover - depends on host environment
        return False, f"{type(exc).__name__}: {exc}"
    return True, None


def find_chrome() -> str | None:
    """Return a usable Chrome/Chromium executable path, if present."""

    configured = os.environ.get("CHROME_BIN")
    if configured:
        candidate = Path(configured).expanduser()
        if candidate.is_file():
            return str(candidate)
        resolved = shutil.which(configured)
        if resolved:
            return resolved
    for path in (
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ):
        if Path(path).is_file():
            return path
    for command in (
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
    ):
        resolved = shutil.which(command)
        if resolved:
            return resolved
    return None


def check_environment(engine_dir: Path | None = None) -> dict[str, Any]:
    """Check Python, engine integrity, imports, and browser availability."""

    errors: list[str] = []
    warnings_out: list[str] = []
    python_ok = sys.version_info >= (3, 10)
    if not python_ok:
        errors.append(
            f"Python >= 3.10 is required; running {sys.version.split()[0]}"
        )

    engine: Path | None = None
    engine_report: dict[str, Any] = {
        "path": None,
        "exists": False,
        "version": None,
        "version_ok": False,
        "attribution_guard_ok": False,
    }
    try:
        engine = (
            Path(engine_dir).expanduser().resolve()
            if engine_dir
            else find_engine_dir()
        )
    except EngineIntegrityError as exc:
        errors.append(str(exc))
    else:
        engine_report["path"] = str(engine)
        engine_report["exists"] = engine.is_dir()
        if not engine.is_dir():
            errors.append(f"engine directory does not exist: {engine}")
        else:
            version = _engine_version(engine)
            engine_report["version"] = version
            engine_report["version_ok"] = version == ENGINE_VERSION
            if version != ENGINE_VERSION:
                errors.append(
                    f"ppt-master version must be {ENGINE_VERSION}; found {version!r}"
                )
            try:
                run_attribution_guard(engine)
            except EngineIntegrityError as exc:
                errors.append(str(exc))
            else:
                engine_report["attribution_guard_ok"] = True

    imports: dict[str, bool] = {}
    for module_name in REQUIRED_IMPORTS:
        ok, detail = _can_import(module_name)
        imports[module_name] = ok
        if not ok:
            errors.append(f"required import {module_name!r} failed: {detail}")

    chrome = find_chrome()
    if not chrome:
        warnings_out.append(
            "Chrome/Chromium was not found; SVG snapshot rendering will be unavailable"
        )

    return {
        "ok": not errors,
        "python": {
            "executable": sys.executable,
            "version": sys.version.split()[0],
            "version_ok": python_ok,
        },
        "engine": engine_report,
        "imports": imports,
        "chrome": {"path": chrome, "found": chrome is not None},
        "errors": errors,
        "warnings": warnings_out,
    }


def _resolve_deck_path(deck_dir: Path | str, *, must_exist: bool) -> Path:
    deck = Path(deck_dir).expanduser().resolve()
    engine = find_engine_dir()
    try:
        deck.relative_to(engine)
    except ValueError:
        pass
    else:
        raise EngineCommandError(
            "the working deck must never be inside the read-only engine "
            f"({engine})"
        )
    if must_exist and not deck.is_dir():
        raise EngineCommandError(f"deck directory does not exist: {deck}")
    return deck


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"required JSON file is missing: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def _load_valid_json(path: Path, kind: str) -> dict[str, Any]:
    result = validate_file(path, kind)
    if not result.ok:
        errors = "\n".join(f"- {error}" for error in result.errors)
        raise ValueError(f"{path.name} failed validation:\n{errors}")
    return _read_json(path)


def init_deck(
    deck_dir: Path | str,
    *,
    canvas_format: str = "ppt169",
    force: bool = False,
) -> Path:
    """Initialize a deck at the exact requested directory name."""

    deck = _resolve_deck_path(deck_dir, must_exist=False)
    if deck.exists():
        if not deck.is_dir():
            raise EngineCommandError(f"target path exists and is not a directory: {deck}")
        if any(deck.iterdir()):
            if not force:
                raise EngineCommandError(
                    f"target deck directory is not empty: {deck}; pass --force"
                )
            shutil.rmtree(deck)
        else:
            deck.rmdir()

    deck.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="deck-designer-init-",
        dir=str(deck.parent),
    ) as temporary:
        temp_root = Path(temporary)
        _run_engine_script(
            "project_manager.py",
            [
                "init",
                "deck",
                "--dir",
                str(temp_root),
                "--format",
                canvas_format,
                "--quick-generate",
            ],
        )
        initialized = sorted(
            path for path in temp_root.iterdir() if path.is_dir()
        )
        if len(initialized) != 1:
            raise EngineCommandError(
                "project_manager.py init did not create exactly one project "
                f"directory in {temp_root}"
            )
        shutil.move(str(initialized[0]), str(deck))

    for directory in PROJECT_DIRECTORIES:
        (deck / directory).mkdir(parents=True, exist_ok=True)
    return deck


def _parse_json_lines(text: str) -> list[dict[str, Any]]:
    objects: list[dict[str, Any]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("{"):
            continue
        try:
            value = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            objects.append(value)
    return objects


def ingest_sources(
    deck_dir: Path | str,
    inputs: list[Path | str],
    *,
    images: bool = True,
) -> dict[str, Any]:
    """Convert inputs to Markdown under <deck>/sources/ via source_to_md.py."""

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    if not inputs:
        raise ValueError("at least one input is required")
    sources = deck / "sources"
    sources.mkdir(parents=True, exist_ok=True)

    normalized_inputs: list[str] = []
    for item in inputs:
        value = str(item)
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", value):
            normalized_inputs.append(value)
            continue
        path = Path(value).expanduser()
        if not path.is_absolute():
            path = Path.cwd() / path
        normalized_inputs.append(str(path.resolve()))

    arguments = [
        *normalized_inputs,
        "-o",
        f"{sources}{os.sep}",
        "--json",
    ]
    if not images:
        arguments.append("--no-images")
    result = _run_engine_script("source_to_md.py", arguments)
    records = _parse_json_lines(result.stdout)
    markdown: list[str] = []
    for record in records:
        value = record.get("markdown")
        if isinstance(value, str) and value:
            markdown.append(str(Path(value).resolve()))
    if not markdown:
        markdown = [
            str(path.resolve())
            for path in sorted(sources.glob("*.md"))
        ]
    return {
        "ok": True,
        "deck": str(deck),
        "markdown": markdown,
        "results": records,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def _deck_language(deck: Path) -> str:
    brief_path = deck / "brief.json"
    if brief_path.is_file():
        try:
            brief = _read_json(brief_path)
        except ValueError:
            brief = {}
        language = brief.get("language")
        if isinstance(language, str) and language:
            return language
    storyboard_path = deck / "storyboard.json"
    if storyboard_path.is_file():
        try:
            storyboard = _read_json(storyboard_path)
        except ValueError:
            storyboard = {}
        language = storyboard.get("language")
        if isinstance(language, str) and language:
            return language
    return "zh-CN"


def _calibration_sizes(style: dict[str, Any]) -> dict[str, int]:
    type_spec = style.get("type")
    if not isinstance(type_spec, dict):
        raise ValueError("style.type is required for calibration")
    body = type_spec.get("body_px")
    scale = type_spec.get("scale")
    if not isinstance(body, int):
        raise ValueError("style.type.body_px must be an integer")
    if not isinstance(scale, (int, float)):
        raise ValueError("style.type.scale must be a number")
    return {
        "body": body,
        "subtitle": round(body * scale),
        "title": round(body * scale**2),
        "hero": round(body * scale**3),
        "kicker": max(14, round(body / scale)),
        "caption": max(12, round(body * 0.65)),
    }


def calibrate_typography(
    deck_dir: Path | str,
    *,
    style_path: Path | str | None = None,
) -> dict[str, Any]:
    """Calibrate ppt-master typography roles from the selected style."""

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    style_file = (
        Path(style_path).expanduser()
        if style_path
        else deck / "style.json"
    )
    if not style_file.is_absolute():
        style_file = (Path.cwd() / style_file).resolve()
    style = _load_valid_json(style_file, "style")
    type_spec = style["type"]
    roles = _calibration_sizes(style)
    language = _deck_language(deck)
    family = (
        str(type_spec["latin"])
        if language.casefold().startswith("en")
        else str(type_spec["cjk"])
    )

    arguments = ["calibrate", str(deck)]
    for name in CALIBRATION_ROLES:
        arguments.extend(["--role", f"{name}:{family}:{roles[name]}"])
    result = _run_engine_script("text_measure.py", arguments)

    output_path = deck / "validation" / "typography_calibration.txt"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(result.stdout, encoding="utf-8")
    return {
        "ok": True,
        "deck": str(deck),
        "path": str(output_path),
        "roles": roles,
        "family": family,
        "language": language,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def _safe_face(value: Any, fallback: str) -> str:
    if not isinstance(value, str):
        return fallback
    for raw_face in value.split(","):
        face = raw_face.strip().strip("'\"")
        canonical = PPT_SAFE_CANONICAL.get(face.casefold())
        if canonical:
            return canonical
    return fallback


def canonical_font_stack(style: dict[str, Any]) -> str:
    type_spec = style.get("type", {})
    if not isinstance(type_spec, dict):
        type_spec = {}
    latin = _safe_face(type_spec.get("latin"), "Segoe UI")
    cjk = _safe_face(type_spec.get("cjk"), "Microsoft YaHei")
    stack = [latin]
    if cjk.casefold() != latin.casefold():
        stack.append(cjk)
    return ", ".join(stack)


def _morph_maps(
    storyboard: dict[str, Any],
) -> tuple[dict[str, list[dict[str, str]]], dict[str, list[dict[str, str]]]]:
    outgoing: dict[str, list[dict[str, str]]] = {}
    incoming: dict[str, list[dict[str, str]]] = {}
    for pair in resolve_morph_pairs(storyboard):
        outgoing.setdefault(pair["source_slide"], []).append(pair)
        incoming.setdefault(pair["target_slide"], []).append(pair)
    return outgoing, incoming


def _markdown_fence(text: str, language: str = "") -> str:
    return f"```{language}\n{text.rstrip()}\n```"


def _visual_style_excerpt(visual_style: str) -> str:
    """Read-only lookup of the vendored ppt-master visual-style reference."""

    if not visual_style or visual_style == "custom":
        return ""
    try:
        engine_dir = find_engine_dir()
    except EngineIntegrityError:
        return ""
    ref_path = engine_dir / "references" / "visual-styles" / f"{visual_style}.md"
    if not ref_path.is_file():
        return ""
    return ref_path.read_text(encoding="utf-8").strip()


def authoring_brief(
    deck_dir: Path | str,
    *,
    output_path: Path | str | None = None,
) -> Path:
    """Write the authoritative page-authoring specification for Quick SVG work."""

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    brief = _load_valid_json(deck / "brief.json", "brief")
    style = _load_valid_json(deck / "style.json", "style")
    storyboard = _load_valid_json(deck / "storyboard.json", "storyboard")

    canvas = str(storyboard["canvas"])
    viewbox = CANVAS_VIEWBOXES.get(canvas)
    if viewbox is None:
        raise ValueError(f"unsupported storyboard canvas: {canvas}")
    viewbox_text = " ".join(f"{value:g}" for value in viewbox)
    width, height = viewbox[2], viewbox[3]

    language = str(storyboard.get("language", "zh-CN"))
    font_stack = canonical_font_stack(style)
    palette = style["palette"]
    typography = style["type"]
    calibration_path = deck / "validation" / "typography_calibration.txt"
    calibration = (
        calibration_path.read_text(encoding="utf-8")
        if calibration_path.is_file()
        else ""
    )
    outgoing, incoming = _morph_maps(storyboard)
    counterpart_slides = {
        slide["id"]: slide for slide in storyboard["slides"]
    }

    lines: list[str] = [
        f"# Authoring Brief — {storyboard['deck']}",
        "",
        "> Generated by `deck-designer/scripts/engine.py`. This file is the "
        "authoritative page-authoring specification for ppt-master v6.11.0 "
        "Quick Generate. Follow it exactly. Do not change the slide roster, "
        "invent content, rename groups, or rewrite the Morph relationships.",
        "",
        "## 1. Non-negotiable page contract",
        "",
        f"- Canvas `{canvas}`: every root `<svg>` MUST use "
        f"`viewBox=\"{viewbox_text}\"` and no root transform.",
        f"- Deck language `{language}`: every root `<svg>` MUST carry "
        f"`lang=\"{language}\"`.",
        f"- PPT-safe font stack: `{font_stack}`. Put it as "
        "`font-family` on the root `<svg>`. Use at most one Latin and one CJK "
        "face; never write `PingFang SC`, `Helvetica Neue`, `Inter`, or another "
        "macOS-only preview alias in the SVG.",
        "- Required root shape:",
        "",
        _markdown_fence(
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="{viewbox_text}" lang="{language}" '
            f'data-pptx-page-role="<slide role>" font-family="{font_stack}">',
            "xml",
        ),
        "",
        "- The first visual child MUST be the full-canvas background primitive:",
        "",
        _markdown_fence(
            f'<rect id="bg" data-pptx-role="background" x="0" y="0" '
            f'width="{width:g}" height="{height:g}" '
            f'fill="{palette["bg"]}"/>',
            "xml",
        ),
        "",
        "- Use only SVG presentation attributes or registered inline style "
        "properties. Never use `<style>`, `class`, `mask`, `@font-face`, CSS "
        "variables, blend modes, or HTML named entities such as `&mdash;`.",
        "- Every color MUST be an uppercase six-digit hex value in the form "
        "`#RRGGBB`, or the literal `none`.",
        "- Keep all meaning-bearing copy as live SVG `<text>`, not paths or "
        "images. Use direct `font-size`, `font-weight`, `letter-spacing`, "
        "and `fill` attributes.",
        "- Do not create `design_spec.md` or `spec_lock.md`; this is the "
        "Quick route and the storyboard is the design authority.",
        "",
        "## 2. Palette and typography anchors",
        "",
        "| Token | Value |",
        "|---|---|",
    ]
    for token in ("bg", "text", "muted", "accent", "surface", "border"):
        value = palette.get(token)
        if value:
            lines.append(f"| `{token}` | `{value}` |")
    lines.extend(
        [
            "",
            f"- Body: `{typography['body_px']}px`; type scale: "
            f"`{typography['scale']}`.",
            f"- Latin family: `{typography['latin']}`; CJK family: "
            f"`{typography['cjk']}`.",
            "- The exported SVG stack above is the portable projection of "
            "those families; local browser previews may add a CSS fallback in "
            "the surrounding HTML, never inside the SVG.",
        ]
    )
    if calibration:
        lines.extend(
            [
                "",
                "### Calibrated role sizes (from `validation/typography_calibration.txt`)",
                "",
                _markdown_fence(calibration, "text"),
            ]
        )
    else:
        lines.extend(
            [
                "",
                "> No typography calibration table exists yet. Run "
                "`engine.py calibrate <deck_dir>` before authoring if text-fit "
                "precision matters.",
            ]
        )

    lines.extend(
        [
            "",
            "## 2.5 Visual craft & anti-mediocrity standards",
            "",
            "- **No programmer art**: never fill empty canvas halves with "
            "random bare circles, empty squares, disconnected dashed lines, "
            "or hand-drawn 3-line stick-figure icons. Every visual region must "
            "carry real information: a data chart (bars/donuts/progress), a "
            "product UI schematic, a structured before/after architecture "
            "diagram, or an editorial photograph/illustration.",
            "- **Real icon library**: sync icons from the bundled 12,027-icon "
            "library (`engine.py sync-icons <deck> phosphor-duotone/<name>` or "
            "`tabler-outline/<name>`), place them with `<use data-icon=\"...\" "
            "x=\"...\" y=\"...\" width=\"...\" height=\"...\" fill=\"#...\"/>`, "
            "and expand them via `engine.py finalize <deck> --only embed-icons`.",
            "- **Light/dark pacing contrast**: avoid making every slide an "
            "identical pale-white page. Use deep ink/charcoal anchor surfaces "
            "(for cover, dramatic turn/impact, or closing CTA) alternating with "
            "crisp light content surfaces so the deck breathes with editorial "
            "tension, while keeping WCAG contrast >= 4.5:1 for body and >= 3.0:1 "
            "for large display text.",
            "- **Native SVG craft (`svg-effects.md`)**: use subtle "
            "`<linearGradient>` / `<radialGradient>` in `<defs>` for depth or "
            "ambient hero glow, one consistent `feDropShadow` elevation for "
            "raised focal cards/CTAs, pill badges, and hairline dividers.",
            "- **Card ergonomics**: never leave >35% dead white void inside a "
            "card. Pair each card's title and core claim with concrete "
            "micro-evidence (metric bar, deliverable tag, or concise proof).",
            "- **Purposeful Morph**: when a slide uses `morph_to_next`, give "
            "the shared `!!<key>` object a clear spatial shift or scale change "
            "between slides so the motion tells a visual transformation story.",
        ]
    )
    visual_style_name = str(style.get("engine", {}).get("visual_style", ""))
    style_excerpt = _visual_style_excerpt(visual_style_name)
    if style_excerpt:
        lines.extend(
            [
                "",
                f"### Engine visual-style reference (`{visual_style_name}`)",
                "",
                style_excerpt,
            ]
        )

    lines.extend(
        [
            "",
            "## 3. Grouping, bounds, and Morph rules",
            "",
            "- Every entry in `slides[].motion.units[]` MUST become a "
            "**direct root child** `<g id=\"<unit id>\">` whose id is exactly "
            "the storyboard unit id. Never rename, nest-only, merge, or split "
            "an animation unit.",
            "- Every such direct-root `<g>` MUST declare positive "
            "root-coordinate `data-pptx-bounds=\"x y width height\"` at most "
            "two decimals per value. The bounds describe the intended module "
            "zone; they do not clip or reflow content.",
            "- Do not wrap the whole page in one giant group. Use one root "
            "group per semantic unit and keep their bounds disjoint by more "
            "than 1px.",
            "- Ordinary direct-root module groups may never overlap by more "
            "than 1px. Bounds overlap is exempt only for a group carrying a "
            "structural `data-pptx-role` (`background`, `decoration`, "
            "`header`, `footer`, `chrome`, `logo`, `watermark`, "
            "`page-number`), a structured placeholder group, or a wholly "
            "off-canvas Morph endpoint marked "
            "`data-pptx-morph-staging=\"true\"`.",
            "- Nested implementation groups may be anonymous and need no "
            "bounds. Only direct-root module groups are animation anchors and "
            "Morph targets.",
            "- A Morph source group and its destination group MUST both exist "
            "as direct-root `<g id=\"...\">` anchors with valid "
            "`data-pptx-bounds`. The destination page owns the target id named "
            "below.",
            "- Do not add `data-pptx-bounds` to a nested group to hide an "
            "overlap. Repair the zone geometry instead.",
            "",
            "## 4. Slide roster and per-slide specification",
            "",
        ]
    )

    for slide in storyboard["slides"]:
        slide_id = str(slide["id"])
        units = slide["motion"].get("units", [])
        content_json = json.dumps(
            slide.get("content", {}),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        lines.extend(
            [
                f"### `{slide_id}.svg`",
                "",
                f"- Role: `{slide['role']}`",
                f"- Archetype: `{slide['archetype']}`",
                f"- Density: `{slide['density']}`",
                f"- Core message: {slide['message']}",
                f"- Root role: "
                f"`data-pptx-page-role=\"{slide['role']}\"`",
                f"- Root canvas: `viewBox=\"{viewbox_text}\"`",
                f"- Root language: `lang=\"{language}\"`",
                f"- Root font: `font-family=\"{font_stack}\"`",
                f"- Background: "
                f"`<rect id=\"bg\" data-pptx-role=\"background\" x=\"0\" y=\"0\" "
                f"width=\"{width:g}\" height=\"{height:g}\" "
                f"fill=\"{palette['bg']}\"/>`",
                "",
                "Hierarchy (reading and animation order):",
                "",
                "```text",
                " > ".join(str(item) for item in slide["hierarchy"]),
                "```",
                "",
                "Content object from the storyboard:",
                "",
                _markdown_fence(content_json, "json"),
                "",
                "Required direct-root animation anchors:",
                "",
                "| Group id | Motion role | Required bounds |",
                "|---|---|---|",
            ]
        )
        for unit in units:
            role = unit["role"]
            lines.append(
                f"| `{unit['id']}` | `{role}` | positive, disjoint root-coordinate "
                "`data-pptx-bounds` |"
            )
        if not units:
            lines.append("| _(none)_ | — | — |")

        images = slide.get("images", [])
        if images:
            lines.extend(
                [
                    "",
                    "Image requirements:",
                    "",
                    "| Image id | Kind | Role | Safe zone | Aspect | Prompt or path |",
                    "|---|---|---|---|---|---|",
                ]
            )
            for image in images:
                source = image.get("prompt") or image.get("path") or ""
                lines.append(
                    f"| `{image['id']}` | `{image.get('kind', 'photo')}` | `{image['role']}` | "
                    f"`{image.get('safe_zone', '')}` | "
                    f"`{image.get('aspect', '')}` | {source} |"
                )
            if any(image.get("kind") == "cutout" for image in images):
                lines.extend(
                    [
                        "",
                        "Cutout placement: put each `kind=cutout` `<image>` inside a "
                        "`data-pptx-role=\"decoration\"` group, keep its width/height ratio equal "
                        "to the trimmed PNG, and do not cover body text at full opacity "
                        "(see `references/decoration.md` §5).",
                    ]
                )

        outgoing_pairs = outgoing.get(slide_id, [])
        incoming_pairs = incoming.get(slide_id, [])
        if outgoing_pairs:
            lines.extend(
                [
                    "",
                    "Morph targets on the next page (all must be direct-root `<g>` anchors):",
                    "",
                ]
            )
            for pair in outgoing_pairs:
                lines.append(
                    f"- Source `{pair['source_id']}` -> pair key "
                    f"`{pair['pair_key']}` -> next-page target "
                    f"`{pair['target_id']}` on `{pair['target_slide']}.svg`."
                )
        if incoming_pairs:
            lines.extend(
                [
                    "",
                    "Morph continuity from the previous page:",
                    "",
                ]
            )
            for pair in incoming_pairs:
                target = counterpart_slides[pair["target_slide"]]
                target_role = next(
                    (
                        unit["role"]
                        for unit in target["motion"].get("units", [])
                        if unit["id"] == pair["target_id"]
                    ),
                    "unknown",
                )
                lines.append(
                    f"- Target `{pair['target_id']}` (role `{target_role}`) "
                    f"continues pair key `{pair['pair_key']}` from "
                    f"`{pair['source_slide']}.svg` / `{pair['source_id']}`."
                )
        if slide.get("morph_in"):
            lines.extend(
                [
                    "",
                    "Incoming pair-key aliases (`morph_in`):",
                    "",
                    _markdown_fence(
                        json.dumps(
                            slide["morph_in"],
                            ensure_ascii=False,
                            indent=2,
                            sort_keys=True,
                        ),
                        "json",
                    ),
                ]
            )
        notes = slide.get("notes") or slide["message"]
        lines.extend(
            [
                "",
                "Speaker notes (do not put these into visible body copy):",
                "",
                _markdown_fence(str(notes), "text"),
                "",
            ]
        )

    lines.extend(
        [
            "## 5. Completion gates",
            "",
            "1. Write exactly one SVG per storyboard slide, named `<slide.id>.svg`.",
            "2. Keep every direct-root animation unit id exactly equal to the storyboard.",
            "3. Keep all ordinary module bounds disjoint by more than 1px.",
            "4. Run the canonical Quick quality gate before export:",
            "",
            "```bash",
            "python <engine>/scripts/svg_quality_checker.py <deck_dir> "
            "--quick-generate --canonical-authoring --stage final --json",
            "```",
            "",
            "5. Run `python skill/deck-designer/scripts/engine.py "
            "verify-alignment <deck_dir>`.",
            "6. The page is not complete while either gate reports an error.",
            "",
        ]
    )

    output = (
        Path(output_path).expanduser()
        if output_path
        else deck / "authoring-prompt.md"
    )
    if not output.is_absolute():
        output = (Path.cwd() / output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    return output


def _local_name(tag: Any) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _parse_float_tuple(value: str | None, expected: int) -> tuple[float, ...] | None:
    if not isinstance(value, str):
        return None
    parts = value.split()
    if len(parts) != expected:
        return None
    try:
        numbers = tuple(float(part) for part in parts)
    except ValueError:
        return None
    if not all(number == number and abs(number) != float("inf") for number in numbers):
        return None
    return numbers


def _parse_bounds(value: str | None) -> tuple[float, float, float, float] | None:
    parsed = _parse_float_tuple(value, 4)
    if parsed is None:
        return None
    x, y, width, height = parsed
    if width <= 0 or height <= 0:
        return None
    return parsed


def _disjoint(
    bounds: tuple[float, float, float, float],
    canvas: tuple[float, float, float, float],
) -> bool:
    x, y, width, height = bounds
    cx, cy, cwidth, cheight = canvas
    return (
        x + width <= cx
        or x >= cx + cwidth
        or y + height <= cy
        or y >= cy + cheight
    )


def _group_is_exempt(
    group: ET.Element,
    bounds: tuple[float, float, float, float],
    canvas: tuple[float, float, float, float],
) -> bool:
    role = (group.get("data-pptx-role") or "").strip().casefold()
    if role in STRUCTURAL_ROLES:
        return True
    if group.get("data-pptx-placeholder") is not None:
        return True
    if group.get("data-pptx-morph-staging") == "true" and _disjoint(bounds, canvas):
        return True
    return False


def _required_anchor_ids(
    storyboard: dict[str, Any],
) -> dict[str, set[str]]:
    required: dict[str, set[str]] = {}
    for slide in storyboard["slides"]:
        ids = {
            unit["id"]
            for unit in slide["motion"].get("units", [])
            if unit.get("role") != "decor"
        }
        morph_in = slide.get("morph_in")
        if isinstance(morph_in, dict):
            ids.update(
                value for value in morph_in.values() if isinstance(value, str)
            )
        required[slide["id"]] = ids
    for pair in resolve_morph_pairs(storyboard):
        required.setdefault(pair["source_slide"], set()).add(pair["source_id"])
        required.setdefault(pair["target_slide"], set()).add(pair["target_id"])
    return required


def verify_alignment(deck_dir: Path | str) -> AlignmentResult:
    """Verify that authored SVGs exactly implement the storyboard contract."""

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    result = AlignmentResult(ok=True)
    storyboard_path = deck / "storyboard.json"
    validation = validate_file(storyboard_path, "storyboard")
    result.warnings.extend(validation.warnings)
    if not validation.ok:
        result.errors.extend(
            f"storyboard.json: {error}" for error in validation.errors
        )
        result.ok = False
        return result
    storyboard = _read_json(storyboard_path)

    canvas_name = str(storyboard["canvas"])
    canvas = CANVAS_VIEWBOXES.get(canvas_name)
    if canvas is None:
        result.errors.append(f"unsupported storyboard canvas: {canvas_name}")
        result.ok = False
        return result
    language = str(storyboard.get("language", "zh-CN"))
    slides = storyboard["slides"]
    expected_ids = [slide["id"] for slide in slides]
    expected_files = [f"{slide_id}.svg" for slide_id in expected_ids]

    svg_dir = deck / "svg_output"
    actual_files = sorted(
        path.name for path in svg_dir.glob("*.svg") if path.is_file()
    ) if svg_dir.is_dir() else []
    result.svg_files = actual_files

    missing = sorted(set(expected_files) - set(actual_files))
    extra = sorted(set(actual_files) - set(expected_files))
    for name in missing:
        result.errors.append(f"missing SVG page: {name}")
    for name in extra:
        result.errors.append(f"unexpected SVG page: {name}")
    if len(actual_files) != len(expected_files):
        result.errors.append(
            f"SVG page count {len(actual_files)} does not match storyboard "
            f"slide count {len(expected_files)}"
        )

    required_anchors = _required_anchor_ids(storyboard)
    slides_by_id = {slide["id"]: slide for slide in slides}
    for slide_id in expected_ids:
        svg_path = svg_dir / f"{slide_id}.svg"
        slide_report: dict[str, Any] = {
            "id": slide_id,
            "file": svg_path.name,
            "ok": False,
            "errors": [],
        }
        if not svg_path.is_file():
            slide_report["errors"].append("file missing")
            result.slides.append(slide_report)
            continue
        try:
            tree = ET.parse(svg_path)
        except (ET.ParseError, OSError) as exc:
            message = f"cannot parse {svg_path.name}: {exc}"
            slide_report["errors"].append(message)
            result.errors.append(message)
            result.slides.append(slide_report)
            continue
        root = tree.getroot()
        if _local_name(root.tag) != "svg":
            message = f"{svg_path.name}: root element is not <svg>"
            slide_report["errors"].append(message)
            result.errors.append(message)
        viewbox = _parse_float_tuple(root.get("viewBox"), 4)
        if viewbox != canvas:
            message = (
                f"{svg_path.name}: viewBox {root.get('viewBox')!r} does not match "
                f"the {canvas_name} canvas "
                f"{' '.join(f'{value:g}' for value in canvas)}"
            )
            slide_report["errors"].append(message)
            result.errors.append(message)
        if (root.get("lang") or "").strip() != language:
            message = (
                f"{svg_path.name}: lang {root.get('lang')!r} does not match "
                f"storyboard language {language!r}"
            )
            slide_report["errors"].append(message)
            result.errors.append(message)
        expected_role = slides_by_id[slide_id]["role"]
        if (root.get("data-pptx-page-role") or "").strip() != expected_role:
            message = (
                f"{svg_path.name}: data-pptx-page-role "
                f"{root.get('data-pptx-page-role')!r} does not match slide role "
                f"{expected_role!r}"
            )
            slide_report["errors"].append(message)
            result.errors.append(message)
        root_font = (root.get("font-family") or "").strip()
        if not root_font:
            message = f"{svg_path.name}: root <svg> is missing font-family"
            slide_report["errors"].append(message)
            result.errors.append(message)

        direct_groups: dict[str, ET.Element] = {}
        root_children = [child for child in root if _local_name(child.tag) == "g"]
        for group in root_children:
            group_id = group.get("id")
            if not group_id:
                continue
            if group_id in direct_groups:
                message = f"{svg_path.name}: duplicate direct-root group id {group_id!r}"
                slide_report["errors"].append(message)
                result.errors.append(message)
            else:
                direct_groups[group_id] = group

        for anchor_id in sorted(required_anchors.get(slide_id, set())):
            group = direct_groups.get(anchor_id)
            if group is None:
                message = (
                    f"{svg_path.name}: required direct-root <g id=\"{anchor_id}\"> "
                    "is missing"
                )
                slide_report["errors"].append(message)
                result.errors.append(message)
                continue
            bounds = _parse_bounds(group.get("data-pptx-bounds"))
            if bounds is None:
                message = (
                    f"{svg_path.name}: group {anchor_id!r} must have positive "
                    "data-pptx-bounds=\"x y width height\""
                )
                slide_report["errors"].append(message)
                result.errors.append(message)

        bounded_groups: list[tuple[str, tuple[float, float, float, float], ET.Element]] = []
        for group in root_children:
            group_id = group.get("id") or "<anonymous>"
            raw_bounds = group.get("data-pptx-bounds")
            if raw_bounds is None:
                if group_id not in required_anchors.get(slide_id, set()):
                    result.warnings.append(
                        f"{svg_path.name}: direct-root group {group_id!r} has no "
                        "data-pptx-bounds"
                    )
                continue
            bounds = _parse_bounds(raw_bounds)
            if bounds is None:
                message = (
                    f"{svg_path.name}: group {group_id!r} has invalid "
                    f"data-pptx-bounds {raw_bounds!r}"
                )
                slide_report["errors"].append(message)
                result.errors.append(message)
                continue
            x, y, group_width, group_height = bounds
            if x < 0 or y < 0:
                message = (
                    f"{svg_path.name}: group {group_id!r} bounds must start at "
                    "non-negative x/y coordinates"
                )
                slide_report["errors"].append(message)
                result.errors.append(message)
            if (
                group.get("data-pptx-morph-staging") != "true"
                and (
                    x + group_width > canvas[2] + BOUNDS_TOLERANCE
                    or y + group_height > canvas[3] + BOUNDS_TOLERANCE
                )
            ):
                message = (
                    f"{svg_path.name}: group {group_id!r} bounds extend beyond "
                    "the canvas viewBox"
                )
                slide_report["errors"].append(message)
                result.errors.append(message)
            bounded_groups.append((group_id, bounds, group))

        for first_index, (first_id, first_bounds, first_group) in enumerate(bounded_groups):
            if _group_is_exempt(first_group, first_bounds, canvas):
                continue
            for second_id, second_bounds, second_group in bounded_groups[first_index + 1 :]:
                if _group_is_exempt(second_group, second_bounds, canvas):
                    continue
                overlap_width = max(
                    min(first_bounds[0] + first_bounds[2], second_bounds[0] + second_bounds[2])
                    - max(first_bounds[0], second_bounds[0]),
                    0.0,
                )
                overlap_height = max(
                    min(first_bounds[1] + first_bounds[3], second_bounds[1] + second_bounds[3])
                    - max(first_bounds[1], second_bounds[1]),
                    0.0,
                )
                if overlap_width > BOUNDS_TOLERANCE and overlap_height > BOUNDS_TOLERANCE:
                    message = (
                        f"{svg_path.name}: group {first_id!r} overlaps group "
                        f"{second_id!r} by {overlap_width:.1f}px x "
                        f"{overlap_height:.1f}px (tolerance 1px)"
                    )
                    slide_report["errors"].append(message)
                    result.errors.append(message)

        slide_report["ok"] = not slide_report["errors"]
        result.slides.append(slide_report)

    result.ok = not result.errors
    return result


def sync_icons(
    deck_dir: Path | str,
    icons: list[str],
) -> dict[str, Any]:
    """Copy bundled ppt-master icons into <deck>/icons/ via icon_sync.py."""

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    if not icons:
        raise ValueError("at least one library/icon name is required")
    result = _run_engine_script("icon_sync.py", [str(deck), *icons])
    return {
        "ok": True,
        "deck": str(deck),
        "icons": list(icons),
        "icons_dir": str(deck / "icons"),
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def finalize_svgs(
    deck_dir: Path | str,
    *,
    only: list[str] | None = None,
    sync_to_output: bool = True,
) -> dict[str, Any]:
    """Run finalize_svg.py (e.g. embed-icons, align-images) on a deck."""

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    arguments: list[str] = [str(deck)]
    if only:
        arguments.extend(["--only", *only])
    result = _run_engine_script("finalize_svg.py", arguments)
    synced: list[str] = []
    svg_final = deck / "svg_final"
    svg_output = deck / "svg_output"
    if sync_to_output and svg_final.is_dir():
        svg_output.mkdir(parents=True, exist_ok=True)
        for finalized in sorted(svg_final.glob("*.svg")):
            target = svg_output / finalized.name
            shutil.copy2(finalized, target)
            synced.append(str(target))
        if synced:
            _run_engine_script(
                "compact_svg_coordinates.py",
                [str(svg_output), "--inplace", "--keep-native-frames"],
            )
            _run_engine_script(
                "compact_svg_styles.py",
                [str(svg_output), "--inplace"],
            )
    return {
        "ok": True,
        "deck": str(deck),
        "only": list(only) if only else ["all"],
        "synced_to_output": synced,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def sync_notes(deck_dir: Path | str) -> dict[str, Any]:
    """Generate notes/total.md from the storyboard and split it per slide."""

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    storyboard_path = deck / "storyboard.json"
    validation = validate_file(storyboard_path, "storyboard")
    if not validation.ok:
        raise ValueError(
            "storyboard.json failed validation:\n"
            + "\n".join(f"- {error}" for error in validation.errors)
        )
    storyboard = _read_json(storyboard_path)
    sections: list[str] = []
    for index, slide in enumerate(storyboard["slides"], start=1):
        notes = slide.get("notes")
        if not isinstance(notes, str) or not notes.strip():
            notes = str(slide["message"])
        sections.append(f"# Slide {index}\n\n{notes.strip()}\n")
    total_text = "\n---\n\n".join(sections)
    if not total_text.endswith("\n"):
        total_text += "\n"

    notes_dir = deck / "notes"
    notes_dir.mkdir(parents=True, exist_ok=True)
    total_path = notes_dir / "total.md"
    total_path.write_text(total_text, encoding="utf-8")
    result = _run_engine_script(
        "total_md_split.py",
        [str(deck)],
    )
    return {
        "ok": True,
        "total_md": str(total_path),
        "notes_dir": str(notes_dir),
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def quality_check(
    deck_dir: Path | str,
    *,
    stage: str = "final",
) -> dict[str, Any]:
    """Run the canonical Quick SVG quality gate."""

    if stage not in {"early", "final"}:
        raise ValueError("stage must be 'early' or 'final'")
    deck = _resolve_deck_path(deck_dir, must_exist=True)
    result = _run_engine_script(
        "svg_quality_checker.py",
        [
            str(deck),
            "--quick-generate",
            "--canonical-authoring",
            "--stage",
            stage,
            "--json",
        ],
        check=False,
    )
    report_name = {
        "early": "svg_quality_early_report.json",
        "final": "svg_quality_report.json",
    }[stage]
    report_path = deck / "validation" / report_name
    return {
        "ok": result.returncode == 0,
        "returncode": result.returncode,
        "stage": stage,
        "report": str(report_path),
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def list_groups(deck_dir: Path | str) -> dict[str, Any]:
    """List animatable direct-root group ids using animation_config.py."""

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    result = _run_engine_script("animation_config.py", ["list-groups", str(deck)])
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    warnings_out = [
        line.strip()
        for line in result.stderr.splitlines()
        if line.strip()
    ]
    return {"ok": True, "lines": lines, "warnings": warnings_out}


def validate_animations(deck_dir: Path | str) -> dict[str, Any]:
    """Validate an animations.json sidecar through the engine."""

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    result = _run_engine_script(
        "animation_config.py",
        ["validate", str(deck)],
        check=False,
    )
    return {
        "ok": result.returncode == 0,
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def _notes_present(deck: Path) -> bool:
    notes_dir = deck / "notes"
    if not notes_dir.is_dir():
        return False
    return any(path.is_file() and path.suffix == ".md" for path in notes_dir.iterdir())


def _exported_path(
    deck: Path,
    stdout: str,
    explicit_output: Path | None,
) -> Path | None:
    if explicit_output is not None:
        return explicit_output if explicit_output.is_file() else None
    candidates: list[Path] = []
    for line in stdout.splitlines():
        stripped = line.strip()
        match = re.match(r"^\[PPTX\]\s+(.+\.pptx)$", stripped)
        if not match:
            match = re.match(r"^\[Done\] Saved:\s+(.+\.pptx)$", stripped)
        if not match:
            match = re.match(r"^\s*Output file:\s+(.+\.pptx)$", stripped)
        if match:
            candidate = Path(match.group(1).strip()).expanduser()
            if not candidate.is_absolute():
                candidate = deck / candidate
            candidates.append(candidate)
    for candidate in reversed(candidates):
        if candidate.is_file():
            return candidate.resolve()
    exports_dir = deck / "exports"
    if exports_dir.is_dir():
        pptx_files = sorted(
            (path for path in exports_dir.glob("*.pptx") if path.is_file()),
            key=lambda path: path.stat().st_mtime,
        )
        if pptx_files:
            return pptx_files[-1].resolve()
    return None


def export_deck(
    deck_dir: Path | str,
    *,
    output: Path | str | None = None,
    notes: bool | None = None,
) -> Path:
    """Export a native PPTX through svg_to_pptx.py --quick-generate."""

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    explicit_output: Path | None = None
    if output:
        explicit_output = Path(output).expanduser()
        if not explicit_output.is_absolute():
            explicit_output = (Path.cwd() / explicit_output).resolve()
        explicit_output.parent.mkdir(parents=True, exist_ok=True)

    with_notes = _notes_present(deck) if notes is None else bool(notes)
    arguments = [str(deck), "--quick-generate"]
    arguments.append("--with-notes" if with_notes else "--no-notes")
    if explicit_output is not None:
        arguments.extend(["-o", str(explicit_output)])
    result = _run_engine_script(
        "svg_to_pptx.py",
        arguments,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise EngineCommandError(
            f"svg_to_pptx.py failed with exit code {result.returncode}: {detail}",
            command=["svg_to_pptx.py", *arguments],
            stdout=result.stdout,
            stderr=result.stderr,
            returncode=result.returncode,
        )
    exported = _exported_path(deck, result.stdout, explicit_output)
    if exported is None:
        raise EngineCommandError(
            "svg_to_pptx.py reported success but no .pptx output was found",
            stdout=result.stdout,
            stderr=result.stderr,
            returncode=result.returncode,
        )
    return exported


def _print_environment(report: dict[str, Any]) -> None:
    python = report["python"]
    engine = report["engine"]
    print(
        f"Python {python['version']} ({python['executable']}) "
        f"[{'OK' if python['version_ok'] else 'FAIL'}]"
    )
    print(f"Engine: {engine['path'] or '(not found)'}")
    print(
        f"Version: {engine['version'] or '(unknown)'} "
        f"[{'OK' if engine['version_ok'] else 'FAIL'}]"
    )
    print(
        "Attribution guard: "
        f"{'OK' if engine['attribution_guard_ok'] else 'FAIL'}"
    )
    for module_name, ok in report["imports"].items():
        print(f"Import {module_name}: {'OK' if ok else 'FAIL'}")
    chrome = report["chrome"]
    print(
        "Chrome: "
        + (str(chrome["path"]) if chrome["found"] else "not found (warning)")
    )
    for error in report["errors"]:
        print(f"ERROR: {error}")
    for warning in report["warnings"]:
        print(f"WARNING: {warning}")
    print(f"RESULT: {'OK' if report['ok'] else 'FAIL'}")


def _command_check_env(args: argparse.Namespace) -> int:
    report = check_environment(args.engine_dir)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_environment(report)
    return 0 if report["ok"] else 1


def _command_init(args: argparse.Namespace) -> int:
    deck = init_deck(
        args.deck_dir,
        canvas_format=args.format,
        force=args.force,
    )
    print(f"Deck initialized: {deck}")
    return 0


def _command_ingest(args: argparse.Namespace) -> int:
    result = ingest_sources(
        args.deck_dir,
        args.inputs,
        images=not args.no_images,
    )
    if args.json:
        print(
            json.dumps(
                {
                    key: result[key]
                    for key in ("ok", "deck", "markdown", "results")
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for path in result["markdown"]:
            print(f"Markdown: {path}")
    return 0


def _command_calibrate(args: argparse.Namespace) -> int:
    result = calibrate_typography(args.deck_dir, style_path=args.style)
    if result["stdout"]:
        print(result["stdout"].rstrip())
    print(f"Typography calibration saved: {result['path']}")
    return 0


def _command_authoring_brief(args: argparse.Namespace) -> int:
    path = authoring_brief(args.deck_dir, output_path=args.output)
    print(f"Authoring brief written: {path}")
    return 0


def _command_verify(args: argparse.Namespace) -> int:
    result = verify_alignment(args.deck_dir)
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        for error in result.errors:
            print(f"ERROR: {error}")
        for warning in result.warnings:
            print(f"WARNING: {warning}")
        print(
            f"Alignment: {'OK' if result.ok else 'FAIL'} "
            f"({len(result.slides)} slide(s))"
        )
    return 0 if result.ok else 1


def _command_sync_icons(args: argparse.Namespace) -> int:
    result = sync_icons(args.deck_dir, list(args.icons))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if result["stdout"]:
            print(result["stdout"].rstrip())
        print(f"Icons synced: {result['icons_dir']}")
    return 0


def _command_finalize(args: argparse.Namespace) -> int:
    result = finalize_svgs(args.deck_dir, only=args.only)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if result["stdout"]:
            print(result["stdout"].rstrip())
        print(f"SVG finalization complete: {result['deck']}")
    return 0


def _command_sync_notes(args: argparse.Namespace) -> int:
    result = sync_notes(args.deck_dir)
    if result["stdout"]:
        print(result["stdout"].rstrip())
    print(f"Speaker notes: {result['total_md']}")
    return 0


def _command_quality_check(args: argparse.Namespace) -> int:
    result = quality_check(args.deck_dir, stage=args.stage)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if result["stdout"]:
            print(result["stdout"].rstrip())
        if result["stderr"]:
            print(result["stderr"].rstrip(), file=sys.stderr)
        print(f"Quality report: {result['report']}")
    return int(result["returncode"])


def _command_list_groups(args: argparse.Namespace) -> int:
    result = list_groups(args.deck_dir)
    for line in result["lines"]:
        print(line)
    for warning in result["warnings"]:
        print(warning, file=sys.stderr)
    return 0


def _command_validate_animations(args: argparse.Namespace) -> int:
    result = validate_animations(args.deck_dir)
    if result["stdout"]:
        print(result["stdout"].rstrip())
    if result["stderr"]:
        print(result["stderr"].rstrip(), file=sys.stderr)
    return int(result["returncode"])


def _command_export(args: argparse.Namespace) -> int:
    notes: bool | None = None
    if args.with_notes:
        notes = True
    elif args.no_notes:
        notes = False
    path = export_deck(
        args.deck_dir,
        output=args.output,
        notes=notes,
    )
    print(f"Exported PPTX: {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only bridge to the vendored ppt-master v6.11.0 engine."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("check-env", help="Check engine readiness")
    check.add_argument("--json", action="store_true")
    check.add_argument("--engine-dir", type=Path, default=None)
    check.set_defaults(func=_command_check_env)

    init = subparsers.add_parser("init", help="Initialize a deck directory")
    init.add_argument("deck_dir")
    init.add_argument("--format", default="ppt169")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=_command_init)

    ingest = subparsers.add_parser("ingest", help="Convert sources to Markdown")
    ingest.add_argument("deck_dir")
    ingest.add_argument("inputs", nargs="+")
    ingest.add_argument("--no-images", action="store_true")
    ingest.add_argument("--json", action="store_true")
    ingest.set_defaults(func=_command_ingest)

    calibrate = subparsers.add_parser("calibrate", help="Calibrate typography roles")
    calibrate.add_argument("deck_dir")
    calibrate.add_argument("--style", type=Path, default=None)
    calibrate.set_defaults(func=_command_calibrate)

    authoring = subparsers.add_parser(
        "authoring-brief",
        help="Generate the page-authoring specification",
    )
    authoring.add_argument("deck_dir")
    authoring.add_argument("-o", "--output", type=Path, default=None)
    authoring.set_defaults(func=_command_authoring_brief)

    verify = subparsers.add_parser(
        "verify-alignment",
        help="Verify SVG pages against the storyboard",
    )
    verify.add_argument("deck_dir")
    verify.add_argument("--json", action="store_true")
    verify.set_defaults(func=_command_verify)

    icons_cmd = subparsers.add_parser(
        "sync-icons",
        help="Copy bundled ppt-master SVG icons into <deck>/icons/",
    )
    icons_cmd.add_argument("deck_dir")
    icons_cmd.add_argument("icons", nargs="+")
    icons_cmd.add_argument("--json", action="store_true")
    icons_cmd.set_defaults(func=_command_sync_icons)

    finalize_cmd = subparsers.add_parser(
        "finalize",
        help="Expand icons / align images via finalize_svg.py",
    )
    finalize_cmd.add_argument("deck_dir")
    finalize_cmd.add_argument(
        "--only",
        nargs="+",
        choices=("embed-icons", "align-images", "flatten-text"),
        default=None,
    )
    finalize_cmd.add_argument("--json", action="store_true")
    finalize_cmd.set_defaults(func=_command_finalize)

    notes = subparsers.add_parser("sync-notes", help="Generate and split speaker notes")
    notes.add_argument("deck_dir")
    notes.set_defaults(func=_command_sync_notes)

    quality = subparsers.add_parser("quality-check", help="Run the SVG quality gate")
    quality.add_argument("deck_dir")
    quality.add_argument("--stage", choices=("early", "final"), default="final")
    quality.add_argument("--json", action="store_true")
    quality.set_defaults(func=_command_quality_check)

    groups = subparsers.add_parser("list-groups", help="List animatable group ids")
    groups.add_argument("deck_dir")
    groups.set_defaults(func=_command_list_groups)

    animations = subparsers.add_parser(
        "validate-animations",
        help="Validate the animations.json sidecar",
    )
    animations.add_argument("deck_dir")
    animations.set_defaults(func=_command_validate_animations)

    export = subparsers.add_parser("export", help="Export a native PPTX")
    export.add_argument("deck_dir")
    export.add_argument("-o", "--output", type=Path, default=None)
    notes_group = export.add_mutually_exclusive_group()
    notes_group.add_argument("--with-notes", action="store_true")
    notes_group.add_argument("--no-notes", action="store_true")
    export.set_defaults(func=_command_export)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (EngineIntegrityError, EngineCommandError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
