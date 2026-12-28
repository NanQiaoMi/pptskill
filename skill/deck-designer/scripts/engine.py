#!/usr/bin/env python3
"""Read-only bridge from deck-designer to the vendored ppt-master v6.11.0 engine.

No function in this module edits files under the engine directory. Every engine
operation runs the official attribution guard first and disables Python bytecode
writing so the vendored tree stays untouched.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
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
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import host  # noqa: E402
from slide_selector import format_slide_scope, resolve_slide_ids  # noqa: E402
from style_registry import flagships  # noqa: E402
from validate import resolve_morph_pairs, validate_file  # noqa: E402

ENGINE_VERSION = "6.11.0"
REQUIRED_IMPORTS = ("pptx", "PIL", "fitz", "lxml", "jsonschema")
SKILL_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_DIR.parents[1]
VENDORED_ENGINE = REPO_ROOT / "vendor" / "ppt-master"
HOME_ENGINE = Path.home() / ".claude" / "skills" / "ppt-master"
STYLES_DNA_DIR = SKILL_DIR / "references" / "styles"
DEFAULT_EXEMPLARS_DIR = SKILL_DIR / "references" / "exemplars"
EXEMPLAR_FULL_SVG_MAX_BYTES = 12 * 1024
EXEMPLAR_EXCERPT_MAX_CHARS = 6000
FLAGSHIP_PRESETS = flagships()
TYPOGRAPHY_ROLE_ORDER = ("display", "heading", "body", "numeric", "caption")
GENERIC_CSS_FONT_FAMILIES = frozenset(
    {
        "sans-serif",
        "serif",
        "monospace",
        "cursive",
        "fantasy",
        "system-ui",
        "ui-sans-serif",
        "ui-serif",
        "ui-monospace",
        "-apple-system",
        "blinkmacsystemfont",
        "emoji",
        "math",
        "fangsong",
    }
)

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
    # Edge comes last: same engine, and every Windows 10/11 has it.
    return host.installed_program(
        "Google/Chrome/Application/chrome.exe",
        "Chromium/Application/chrome.exe",
        "Microsoft/Edge/Application/msedge.exe",
    )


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

    fonts_dir = (REPO_ROOT / ".fonts").resolve()
    font_files = (
        sorted(
            path.name
            for path in fonts_dir.iterdir()
            if path.is_file() and path.suffix.lower() in {".ttf", ".otf"}
        )
        if fonts_dir.is_dir()
        else []
    )
    if not font_files:
        warnings_out.append(
            f"Local OFL fonts directory is missing or empty ({fonts_dir}); "
            "run scripts/fetch_fonts.py to enable flagship font rendering and PPTX embedding"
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
        "fonts": {
            "dir": str(fonts_dir),
            "available": bool(font_files),
            "count": len(font_files),
        },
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


def is_flagship_style(style: dict[str, Any] | None) -> bool:
    """Return True when a style uses flagship tier or explicit type.roles."""

    if not isinstance(style, dict):
        return False
    if str(style.get("tier") or "").casefold() == "flagship":
        return True
    type_spec = style.get("type")
    if isinstance(type_spec, dict):
        roles = type_spec.get("roles")
        if isinstance(roles, dict) and bool(roles):
            return True
    return False


def quote_font_family_name(name: str) -> str:
    """Single-quote a concrete CSS/SVG font family name; keep generics unquoted."""

    cleaned = name.strip().strip("'\"")
    if not cleaned:
        return ""
    if cleaned.casefold() in GENERIC_CSS_FONT_FAMILIES:
        return cleaned
    escaped = cleaned.replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def format_quoted_font_stack(*parts: Any) -> str:
    """Join font family strings/lists into a deduplicated, properly quoted CSS/SVG stack."""

    faces: list[str] = []
    seen: set[str] = set()
    for part in parts:
        if isinstance(part, list):
            raw_items = [str(item) for item in part]
        elif isinstance(part, str):
            raw_items = part.split(",")
        else:
            raw_items = []
        for raw in raw_items:
            cleaned = raw.strip().strip("'\"")
            if not cleaned:
                continue
            key = cleaned.casefold()
            if key in seen:
                continue
            seen.add(key)
            formatted = quote_font_family_name(cleaned)
            if formatted:
                faces.append(formatted)
    return ", ".join(faces)


def role_font_stacks(style: dict[str, Any]) -> dict[str, str]:
    """Return quoted OFL + cross-platform fallback font stacks for every role in style.type.roles."""

    type_spec = style.get("type")
    if not isinstance(type_spec, dict):
        return {}
    roles = type_spec.get("roles")
    if not isinstance(roles, dict) or not roles:
        return {}

    ordered_keys: list[str] = [
        role for role in TYPOGRAPHY_ROLE_ORDER if role in roles
    ]
    for role in roles:
        if role not in ordered_keys:
            ordered_keys.append(role)

    stacks: dict[str, str] = {}
    for role in ordered_keys:
        spec = roles.get(role)
        if isinstance(spec, str):
            stack = format_quoted_font_stack(spec)
        elif isinstance(spec, dict):
            stack = format_quoted_font_stack(
                spec.get("family"),
                spec.get("font_family"),
                spec.get("latin"),
                spec.get("cjk"),
                spec.get("fallback"),
                spec.get("fallbacks"),
            )
        else:
            stack = ""
        if stack:
            stacks[role] = stack
    return stacks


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
    roles = type_spec.get("roles")
    if is_flagship_style(style) and isinstance(roles, dict) and roles:
        def _role_px(name: str, default: int) -> int:
            spec = roles.get(name)
            if isinstance(spec, dict) and isinstance(spec.get("size_px"), int):
                return int(spec["size_px"])
            return default

        body_px = max(22, _role_px("body", body))
        title_px = _role_px("heading", round(body_px * scale**2))
        hero_px = _role_px("display", round(body_px * scale**3))
        caption_px = max(16, _role_px("caption", max(16, round(body_px * 0.72))))
        subtitle_px = max(body_px + 4, round((body_px + title_px) / 2))
        return {
            "body": body_px,
            "subtitle": subtitle_px,
            "title": title_px,
            "hero": hero_px,
            "kicker": caption_px,
            "caption": caption_px,
        }
    return {
        "body": body,
        "subtitle": round(body * scale),
        "title": round(body * scale**2),
        "hero": round(body * scale**3),
        "kicker": max(14, round(body / scale)),
        "caption": max(12, round(body * 0.65)),
    }


CALIBRATION_ROLE_MAP: dict[str, str] = {
    "body": "body",
    "subtitle": "body",
    "title": "heading",
    "hero": "display",
    "kicker": "caption",
    "caption": "caption",
}


def _calibration_families(
    style: dict[str, Any],
    language: str,
) -> dict[str, str]:
    type_spec = style["type"]
    default_family = (
        str(type_spec["latin"])
        if language.casefold().startswith("en")
        else str(type_spec["cjk"])
    )
    roles_spec = type_spec.get("roles")
    families: dict[str, str] = {}
    for name in CALIBRATION_ROLES:
        role_family = default_family
        if isinstance(roles_spec, dict) and roles_spec:
            mapped_key = CALIBRATION_ROLE_MAP.get(name, name)
            spec = roles_spec.get(mapped_key)
            if isinstance(spec, dict) and isinstance(spec.get("family"), str) and spec["family"].strip():
                role_family = spec["family"].strip()
        families[name] = role_family
    return families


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
    roles = _calibration_sizes(style)
    language = _deck_language(deck)
    role_families = _calibration_families(style, language)
    family = role_families["body"]

    arguments = ["calibrate", str(deck)]
    for name in CALIBRATION_ROLES:
        arguments.extend(["--role", f"{name}:{role_families[name]}:{roles[name]}"])
    result = _run_engine_script("text_measure.py", arguments)

    output_path = deck / "validation" / "typography_calibration.txt"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(result.stdout, encoding="utf-8")
    return {
        "ok": True,
        "deck": str(deck),
        "path": str(output_path),
        "roles": roles,
        "role_families": role_families,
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


def canonical_font_stack(style: dict[str, Any], *, role: str = "body") -> str:
    """Return the canonical SVG font-family stack for a style.

    - Flagship styles (or any style defining ``type.roles``): emit single-quoted
      OFL stacks from ``type.roles[role]`` (falling back to ``body``) with
      cross-platform fallbacks, keeping CSS generic families unquoted.
    - Legacy presets: project ``type.latin`` / ``type.cjk`` onto PPT-safe
      Windows/cross-platform faces (e.g. ``Segoe UI, Microsoft YaHei``).
    """

    type_spec = style.get("type", {})
    if not isinstance(type_spec, dict):
        type_spec = {}

    if is_flagship_style(style):
        stacks = role_font_stacks(style)
        if role in stacks:
            return stacks[role]
        if "body" in stacks:
            return stacks["body"]
        if stacks:
            return next(iter(stacks.values()))
        fallback_stack = format_quoted_font_stack(
            type_spec.get("latin"),
            type_spec.get("cjk"),
            "Segoe UI",
            "Microsoft YaHei",
            "sans-serif",
        )
        if fallback_stack:
            return fallback_stack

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


def _demote_markdown_headings(text: str, levels: int = 2) -> str:
    """Demote Markdown headings outside fenced code blocks so embedded docs nest cleanly."""

    out: list[str] = []
    in_fence = False
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            out.append(line)
            continue
        if not in_fence:
            match = re.match(r"^(#{1,6})(\s+.+)$", line)
            if match:
                new_level = min(6, len(match.group(1)) + levels)
                out.append("#" * new_level + match.group(2))
                continue
        out.append(line)
    return "\n".join(out)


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


def _display_path(path: Path) -> str:
    """Prefer a readable repo-relative path when inside REPO_ROOT."""

    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return str(resolved)


def _resolve_style_dna_path(style: dict[str, Any], deck: Path) -> Path | None:
    """Locate the Style DNA Markdown doc referenced by style.json or preset."""

    dna_doc = style.get("dna_doc")
    if isinstance(dna_doc, str) and dna_doc.strip():
        raw = Path(dna_doc.strip()).expanduser()
        if raw.is_absolute():
            if raw.is_file():
                return raw.resolve()
        else:
            for root in (
                SKILL_DIR,
                SKILL_DIR / "references",
                deck,
                REPO_ROOT,
                Path.cwd(),
            ):
                candidate = (root / raw).resolve()
                if candidate.is_file():
                    return candidate

    preset = style.get("preset")
    if isinstance(preset, str) and preset.strip():
        candidate = (STYLES_DNA_DIR / f"{preset.strip()}.md").resolve()
        if candidate.is_file():
            return candidate
    return None


def _style_id_candidates(style: dict[str, Any]) -> list[str]:
    candidates: list[str] = []
    preset = style.get("preset")
    if isinstance(preset, str) and preset.strip():
        candidates.append(preset.strip())
    engine_spec = style.get("engine")
    if isinstance(engine_spec, dict):
        visual_style = engine_spec.get("visual_style")
        if (
            isinstance(visual_style, str)
            and visual_style.strip()
            and visual_style.strip() not in candidates
        ):
            candidates.append(visual_style.strip())
    return candidates


def _find_exemplar_bundle(
    exemplars_dir: Path,
    style_ids: list[str],
    archetype: str,
    composition_id: str | None = None,
) -> dict[str, Any] | None:
    """Look up <exemplars_dir>/<style_id>/<archetype>[--<composition>].{svg,png,md}."""
    import composition  # noqa: PLC0415

    if not archetype or not exemplars_dir.is_dir():
        return None
    for name in composition.exemplar_names(exemplars_dir, style_ids, archetype, composition_id):
        for style_id in style_ids:
            style_dir = exemplars_dir / style_id
            if not style_dir.is_dir():
                continue
            svg_path = style_dir / f"{name}.svg"
            png_path = style_dir / f"{name}.png"
            md_path = style_dir / f"{name}.md"
            if not md_path.is_file():
                alt_md = style_dir / f"{name}.notes.md"
                if alt_md.is_file():
                    md_path = alt_md
            found_svg = svg_path.resolve() if svg_path.is_file() else None
            found_png = png_path.resolve() if png_path.is_file() else None
            found_md = md_path.resolve() if md_path.is_file() else None
            if found_svg or found_png or found_md:
                return {
                    "style_id": style_id,
                    "archetype": name,
                    "svg": found_svg,
                    "png": found_png,
                    "md": found_md,
                }
    return None


def _exemplar_svg_snippet(svg_path: Path) -> tuple[str, bool, int]:
    """Return (svg_or_excerpt, truncated, total_bytes) for an exemplar SVG."""

    raw_bytes = svg_path.read_bytes()
    total_bytes = len(raw_bytes)
    text = raw_bytes.decode("utf-8", errors="replace").strip()
    if total_bytes <= EXEMPLAR_FULL_SVG_MAX_BYTES:
        return text, False, total_bytes

    # Large SVG (> ~12 KB): emit structural anchor summary + opening key excerpt
    summary_lines: list[str] = []
    try:
        root = ET.fromstring(text)
        vb = root.get("viewBox", "")
        role = root.get("data-pptx-page-role", "")
        ff = root.get("font-family", "")
        summary_lines.append(
            f"<!-- Structural summary: viewBox={vb!r} role={role!r} font-family={ff!r} -->"
        )
        for child in root:
            tag = _local_name(child.tag)
            cid = child.get("id") or ""
            bounds = child.get("data-pptx-bounds") or ""
            prole = child.get("data-pptx-role") or ""
            if tag in {"g", "rect"} and (cid or bounds or prole):
                attrs = " ".join(
                    part
                    for part in (
                        f'id="{cid}"' if cid else "",
                        f'data-pptx-role="{prole}"' if prole else "",
                        f'data-pptx-bounds="{bounds}"' if bounds else "",
                    )
                    if part
                )
                summary_lines.append(f"<!--   <{tag} {attrs}/> -->")
    except ET.ParseError:
        pass

    excerpt_lines: list[str] = list(summary_lines)
    char_budget = EXEMPLAR_EXCERPT_MAX_CHARS
    used = sum(len(line) + 1 for line in excerpt_lines)
    for line in text.splitlines():
        if used + len(line) + 1 > char_budget:
            break
        excerpt_lines.append(line)
        used += len(line) + 1
    excerpt_lines.append(
        f"<!-- ... truncated ({total_bytes:,} bytes total); "
        f"read full SVG at {_display_path(svg_path)} ... -->"
    )
    return "\n".join(excerpt_lines), True, total_bytes


# Feeling → concrete design means (mirrors references/design-rules.md §2.6).
FEELING_MEANS: dict[str, str] = {
    "震撼": "一个超大主角（数字 ≥ 136px 或单句 ≥ 72px），周围留白 ≥ 40%，其余文字全部降到辅助字号",
    "冷静": "单色或近单色，细线分隔，严格左对齐，字重不超过两档，不用强调色块",
    "权威": "清晰网格与直接标注的数据，来源/口径写在页脚，标题是结论句",
    "温暖": "暖色或人像/生活影像，较大行距，圆润而不卡通，语气词保留",
    "紧张": "高对比（强调色只给风险数字），留白收紧，对比或下滑方向一眼可见",
    "释然": "从紧到松：前一页的压力在这一页被解答，留白放大，强调色转为中性或正向色",
    "好奇": "先抛问题或悬念，答案留到下一页或用 Morph 揭示，画面留出未完成的空位",
    "专注": "单一信息块居中或沿阅读线展开，去掉一切装饰与次要信息，步骤编号清楚",
}


def _copy_spec_lines(slide: dict[str, Any]) -> list[str]:
    """Per-slide copy plan (M12.3): headline, hero, emphasis and derived numbers."""
    lines: list[str] = []
    copy = slide.get("copy")
    if isinstance(copy, dict):
        lines.append(f"- Headline (one line): {copy.get('headline', '')}")
        lines.append(
            f"- **Hero (single largest element, >= 1.25x any other text)**: `{copy.get('hero', '')}`"
        )
        emphasis = copy.get("emphasis") or []
        if emphasis:
            lines.append(
                "- Accent emphasis (max 2, besides the hero): "
                + " / ".join(f"`{item}`" for item in emphasis)
            )
        else:
            lines.append("- Accent emphasis: none besides the hero")
    if slide.get("content_units"):
        lines.append("- Content units: " + ", ".join(f"`{u}`" for u in slide["content_units"]))
    if slide.get("fit_reason"):
        lines.append(f"- Why this archetype: {slide['fit_reason']}")
    intent = slide.get("design_intent")
    if isinstance(intent, dict):
        feeling = str(intent.get("feeling", ""))
        lines.append(
            f"- **Design intent**: the audience should feel **{feeling}**; focal = `{intent.get('focal', '')}`; "
            f"reading path `{intent.get('reading_path', '')}`; whitespace `{intent.get('whitespace', '')}`"
        )
        if feeling in FEELING_MEANS:
            lines.append(f"  - How to get there: {FEELING_MEANS[feeling]}")
        if intent.get("note"):
            lines.append(f"  - Note: {intent['note']}")
        idea = intent.get("visual_idea")
        if isinstance(idea, dict):
            lines.append(
                f"  - **Visual idea**: {idea.get('image', '')} — it must say, with the copy covered: {idea.get('meaning', '')} "
                f"({idea.get('why', '')}). `idea_kit.py` draws `field`, `crowd`, `edge`, `unfinished` and `linework` "
                "(`references/visual-ideas.md`)."
            )
    visual = slide.get("visual")
    if isinstance(visual, dict):
        lines.append(
            f"- **Visual carrier**: `{visual.get('carrier', '')}` — what it must make clear: {visual.get('job', '')}"
        )
        if visual.get("source_units"):
            lines.append("  - Drawn from: " + ", ".join(f"`{u}`" for u in visual["source_units"]))
        if visual.get("carrier") == "chart":
            lines.append(
                f"  - Draw it with `chart_kit.py`, never by hand: write the data to `charts/{slide.get('id')}.json`, "
                "run `suggest-charts` on it, pick the type and the one `focus`, then `render … --into` this page's SVG "
                "(`references/charts.md`)."
            )
        elif visual.get("carrier") == "diagram":
            lines.append(
                f"  - Draw it with `diagram_kit.py` when it is a process, cycle, hierarchy, hub, 2x2 or before/after: write "
                f"the nodes to `diagrams/{slide.get('id')}.json`, then `render … --into` this page's SVG "
                "(`references/diagrams.md`). Draw other relations by hand."
            )
        elif visual.get("carrier") == "type-art":
            lines.append(
                f"  - Set it with `type_kit.py` (`crop`, `contrast`, `vertical` or `glyph`): write the words to "
                f"`diagrams/{slide.get('id')}.json`, then `render … --into` this page's SVG (`references/type-art.md`). "
                "No more than 2 such pages per deck."
            )
    for item in slide.get("derived") or []:
        if isinstance(item, dict):
            lines.append(f"- Derived number allowed: `{item.get('value')}` = `{item.get('expr')}`")
    return lines


def authoring_brief(
    deck_dir: Path | str,
    *,
    output_path: Path | str | None = None,
    exemplars_dir: Path | str | None = None,
    slides: str | Sequence[str] | None = None,
) -> Path:
    """Write the authoritative page-authoring specification for Quick SVG work."""

    import composition  # noqa: PLC0415

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    _load_valid_json(deck / "brief.json", "brief")
    style = _load_valid_json(deck / "style.json", "style")
    storyboard = _load_valid_json(deck / "storyboard.json", "storyboard")

    canvas = str(storyboard["canvas"])
    viewbox = CANVAS_VIEWBOXES.get(canvas)
    if viewbox is None:
        raise ValueError(f"unsupported storyboard canvas: {canvas}")
    viewbox_text = " ".join(f"{value:g}" for value in viewbox)
    width, height = viewbox[2], viewbox[3]

    language = str(storyboard.get("language", "zh-CN"))
    flagship = is_flagship_style(style)
    font_stack = canonical_font_stack(style, role="body")
    role_stacks = role_font_stacks(style)
    palette = style["palette"]
    typography = style["type"]
    preset_id = str(style.get("preset") or "custom")
    tier = str(style.get("tier") or ("flagship" if flagship else "legacy"))
    dna_path = _resolve_style_dna_path(style, deck)
    dna_text = dna_path.read_text(encoding="utf-8").strip() if dna_path else ""

    resolved_exemplars_dir = (
        Path(exemplars_dir).expanduser().resolve()
        if exemplars_dir is not None
        else DEFAULT_EXEMPLARS_DIR.resolve()
    )
    style_ids = _style_id_candidates(style)

    calibration_path = deck / "validation" / "typography_calibration.txt"
    calibration = (
        calibration_path.read_text(encoding="utf-8")
        if calibration_path.is_file()
        else ""
    )
    all_slides = storyboard["slides"]
    outgoing, incoming = _morph_maps(storyboard)
    counterpart_slides = {slide["id"]: slide for slide in all_slides}

    selected_ids: list[str] | None = None
    target_slides = all_slides
    if slides is not None:
        selected_ids = resolve_slide_ids(
            [str(slide["id"]) for slide in all_slides], slides
        )
        selected_set = set(selected_ids)
        target_slides = [
            slide for slide in all_slides if str(slide["id"]) in selected_set
        ]

    # Collect archetypes in first-seen order along with slides using them
    def layout_key(slide: dict[str, Any]) -> tuple[str, str]:
        return str(slide["archetype"]), str(slide.get("composition") or "")

    archetype_slides: dict[tuple[str, str], list[str]] = {}
    for slide in target_slides:
        archetype_slides.setdefault(layout_key(slide), []).append(str(slide["id"]))

    exemplar_by_layout: dict[tuple[str, str], dict[str, Any] | None] = {
        key: _find_exemplar_bundle(resolved_exemplars_dir, style_ids, *key)
        for key in archetype_slides
    }

    if flagship:
        font_contract_line = (
            f"- Flagship OFL root font stack (`type.roles.body`): `{font_stack}`. "
            "Put it as `font-family` on the root `<svg>`, and apply the exact per-role "
            "quoted stacks from Section 3 (`display`, `heading`, `body`, `numeric`, "
            "`caption`) on matching `<text>` elements. **Always single-quote concrete "
            "family names** (especially `'Source Serif 4'`, `'Source Han Sans SC'`, "
            "`'Source Han Serif SC'`), keeping CSS generics (`sans-serif`, `serif`) "
            "unquoted. Local `.fonts/` files are loaded automatically by `snapshot.py` "
            "and subset-embedded into `.pptx` on `engine.py export`."
        )
    else:
        font_contract_line = (
            f"- PPT-safe font stack: `{font_stack}`. Put it as "
            "`font-family` on the root `<svg>`. Use at most one Latin and one CJK "
            "face; never write `PingFang SC`, `Helvetica Neue`, `Inter`, or another "
            "macOS-only preview alias in the SVG."
        )

    lines: list[str] = [
        f"# Authoring Brief — {storyboard['deck']}",
        "",
        *(
            [
                f"- Scope: **partial rework** (`{format_slide_scope(selected_ids, len(all_slides))}`)",
                "",
            ]
            if selected_ids is not None
            else []
        ),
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
        font_contract_line,
        "- Required root shape:",
        "",
        _markdown_fence(
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="{viewbox_text}" lang="{language}" '
            f'data-pptx-page-role="<slide role>" font-family="{font_stack}">',
            "xml",
        ),
        "",
        "- The first visual child MUST be the full-canvas background primitive (the fill below is the usual page "
        "colour; where the Style DNA gives cover, section or closing pages another ground, use that one):",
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
        "`#RRGGBB`, or the literal `none` (or `url(#id)` for Style-DNA-permitted "
        "gradients).",
        "- Keep all meaning-bearing copy as live SVG `<text>`, not paths or "
        "images. Use direct `font-size`, `font-weight`, `letter-spacing`, "
        "and `fill` attributes.",
        "- Do not create `design_spec.md` or `spec_lock.md`; this is the "
        "Quick route and the storyboard is the design authority.",
        "",
        "## 2. Style DNA & visual direction",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| `preset` | `{preset_id}` |",
        f"| `tier` | `{tier}` |",
        f"| `engine.visual_style` | `{style.get('engine', {}).get('visual_style', '')}` |",
        f"| `engine.mode` | `{style.get('engine', {}).get('mode', '')}` |",
        f"| `motion_language` | `{style.get('motion_language', '')}` |",
    ]
    if dna_path:
        lines.append(f"| `dna_doc` | `{_display_path(dna_path)}` |")

    grid = style.get("grid")
    if isinstance(grid, dict) and grid:
        lines.extend(
            [
                "",
                "### Grid tokens (overrides default 12-column blueprint)",
                "",
                "| Parameter | Value |",
                "|---|---:|",
            ]
        )
        for key in ("columns", "margin_x", "margin_y", "gutter", "baseline"):
            if key in grid:
                lines.append(f"| `{key}` | `{grid[key]}` |")

    lines.extend(
        [
            "",
            "### Palette tokens",
            "",
            "| Token | Value |",
            "|---|---|",
        ]
    )
    for token in ("bg", "text", "muted", "accent", "accent_text", "surface", "border"):
        value = palette.get(token)
        if value:
            lines.append(f"| `{token}` | `{value}` |")
    brand = style.get("brand")
    if isinstance(brand, dict) and brand.get("color"):
        lines.extend(
            [
                "",
                f"**Brand colour**: this deck uses `{brand['color']}` wherever the style document, the exemplars or "
                f"their notes show the style's own accent `{brand.get('replaced')}`. Never draw the old accent.",
                f"- Areas: `{palette.get('accent')}`; words on such an area: `{brand.get('on_color')}`.",
                f"- Accent words and lines thinner than 8px: `{palette.get('accent_text') or palette.get('accent')}`.",
                "- Status colours that carry meaning (up/down, pass/fail) are not brand colours: leave them alone.",
            ]
        )

    shape_language = str(style.get("shape_language") or "").strip()
    image_direction = str(style.get("image_direction") or "").strip()
    signature_moves = style.get("signature_moves")
    forbidden_list = style.get("forbidden")

    lines.append("")
    if shape_language:
        lines.append(f"- **Shape language**: {shape_language}")
    if image_direction:
        lines.append(f"- **Image direction**: {image_direction}")
    if isinstance(signature_moves, list) and signature_moves:
        lines.extend(["", "### Signature moves (`style.json`)", ""])
        for move in signature_moves:
            lines.append(f"- {move}")
    if isinstance(forbidden_list, list) and forbidden_list:
        lines.extend(["", "### Forbidden list (`style.json` — hard DO NOTs)", ""])
        for item in forbidden_list:
            lines.append(f"- {item}")

    if dna_text:
        lines.extend(
            [
                "",
                f"### Full Style DNA specification (`{_display_path(dna_path)}`)",
                "",
                _demote_markdown_headings(dna_text, levels=2),
            ]
        )
    else:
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
            "## 3. Typography rules & role font-family stacks",
            "",
        ]
    )
    if role_stacks:
        roles_raw = typography.get("roles", {})
        lines.extend(
            [
                "Use these exact single-quoted `font-family` stacks from `style.json` `type.roles`:",
                "",
                "| Role | Exact SVG `font-family` stack | Weight | Size (px) | Line-height | Tracking (em) |",
                "|---|---|---:|---:|---:|---:|",
            ]
        )
        for role_name, stack_str in role_stacks.items():
            spec = roles_raw.get(role_name, {})
            if not isinstance(spec, dict):
                spec = {}
            weight = spec.get("weight", "—")
            size_px = spec.get("size_px", "—")
            lh = spec.get("line_height", "—")
            tracking = spec.get("tracking", "—")
            lines.append(
                f"| `{role_name}` | `{stack_str}` | `{weight}` | `{size_px}` | `{lh}` | `{tracking}` |"
            )
        lines.extend(
            [
                "",
                "- **Blink quoting rule (critical)**: family names containing spaces or digits "
                "(e.g. `'Source Serif 4'`, `'Source Han Sans SC'`, `'Source Han Serif SC'`) MUST "
                "be wrapped in single quotes inside SVG `font-family=\"...\"`; unquoted digits "
                "cause headless Chrome to silently discard the entire declaration.",
                "- **Numeric alignment**: use `'Inter'` + `text-anchor=\"end\"` for right-aligned "
                "table / KPI / chart columns. **Do NOT write `font-variant-numeric`** in SVG "
                "(it is not registered by the ppt-master engine contract and fails quality-check).",
            ]
        )
    else:
        lines.extend(
            [
                f"- Body: `{typography['body_px']}px`; type scale: `{typography['scale']}`.",
                f"- Latin family: `{typography['latin']}`; CJK family: `{typography['cjk']}`.",
                f"- Portable SVG stack: `{font_stack}`.",
            ]
        )

    lines.extend(
        [
            "",
            "### Typography craft summary (`references/typography.md`)",
            "",
            "- **Hard minimums (@1280×720)**: `body >= 22px` (recommended `22–28px`), "
            "`caption` / labels / sources `>= 16px` (only `footer` / `page-number` chrome "
            "exempt down to `>= 12px`). Never shrink font size or apply `transform=\"scale(...)\"` "
            "to squeeze excess copy.",
            "- **Role-based hierarchy**: keep content slides to `<= 3` distinct content font "
            "sizes with `>= 1.25×` jumps (`display` 72–140px, `heading` 40–56px, `body` 22–28px, "
            "`numeric` 48–136px, `caption` 16–18px).",
            "- **Line height & tracking**: CJK `body` line-height `1.50–1.70`, `heading` "
            "`1.20–1.32`, `display` `1.10–1.25`; CJK `display` tracking `-0.01em` to `-0.02em`, "
            "uppercase Latin captions `+0.04em` to `+0.08em`, `body` tracking `0`.",
            "- **Bilingual spacing & CJK line breaking**: keep 1 space between CJK and "
            "Latin/digits (`提升 38% 效率`), no space next to full-width CJK punctuation; "
            "manually break `<tspan>` at `18–28` CJK chars/line for body, prevent orphan/widow "
            "lines (1–3 chars), and obey CJK punctuation rules (no `，。、；：？！）」》】%` at "
            "line start; no `（「《【` at line end).",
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
            "## 4. Anti-template & Style-DNA craft checklist",
            "",
            "These rules mirror `deck_lint.py`'s aesthetic checks and `references/visual-review.md` "
            "hard caps. Every design decision is governed by the active Style DNA above — never "
            "fall back to generic SaaS dashboard templates:",
            "",
            "- [ ] **`MIN_FONT_SIZE`**: body `>= 22px` (lint warns `< 20px`), visible captions/labels "
            "`>= 16px`, footer/page-number `>= 12px`.",
            "- [ ] **`TEXT_BLOCK_COUNT`**: `<= 6` independent reading blocks per slide (error `> 9`); "
            "merge fragments or split slides instead of building multi-widget dashboards.",
            "- [ ] **`CARD_COUNT`**: `<= 3` text-bearing container rectangles per slide — and **`0`** "
            "whenever the Style DNA forbids cards (e.g. `keynote-apple`, `editorial-magazine`). "
            "Prefer open typography, hairline rules, asymmetric columns, and breathing whitespace.",
            "- [ ] **`NESTED_CARD`**: **`0`** nested containers (never place cards inside cards).",
            "- [ ] **`PILL_TAG_COUNT`**: `<= 2` pill badges per slide — and **`0`** when forbidden by "
            "Style DNA; use plain metadata text or inline `·` separators instead.",
            "- [ ] **`KICKER_REPETITION`**: avoid repeating small ALL-CAPS English eyebrow kickers "
            "on `> 30%` of slides; open directly with headlines and composition rhythm.",
            "- [ ] **`WHITESPACE_RATIO`**: keep content coverage `<= 65%` of the safe area (`>= 35%` "
            "deliberate whitespace; higher on `anchor` slides and `keynote-apple`).",
            "- [ ] **`ARCHETYPE_DIVERSITY`**: do not repeat the same layout structure across 3+ "
            "consecutive slides; use `>= ceil(n/2)` distinct archetypes on 6+ slide decks.",
            "- [ ] **`FONT_ROLE_MISMATCH`**: use only font families declared in `style.json` "
            "`type.roles` (properly single-quoted).",
            "- [ ] **`PROGRESS_BAR_DECOR`**: zero ornamental track+fill progress bars outside named "
            "chart groups (`id=\"chart\"` or `id=\"<x>-chart\"`; do NOT write `data-pptx-role=\"chart\"`, "
            "which is unregistered in the engine).",
            "- [ ] **No programmer art & Style-DNA-driven craft**: never fill empty halves with bare "
            "circles, empty boxes, or hand-drawn stick-figure icons. Only use icons (`engine.py "
            "sync-icons`), gradients, shadows, or M8 transparent cutouts when explicitly permitted "
            "by the Style DNA (e.g. `cn-launch-stage` uses controlled radial stage glow + 3D "
            "cutouts; `editorial-magazine` and `swiss-data` forbid drop shadows and gradients).",
            "- [ ] **Purposeful Morph**: when `morph_to_next` is specified, give the shared `!!<key>` "
            "element a clear spatial shift or scale transformation between adjacent slides.",
            "- [ ] **`HERO_NOT_DOMINANT` / `HERO_MISSING`**: on slides with `copy.hero`, the hero is live "
            "text and the single largest element (>= 1.25x any other text outside charts); parallel "
            "columns must not compete at the same size.",
            "- [ ] **`EMPHASIS_OVERUSE`**: besides the hero, at most 2 text runs in the accent colour "
            "(`copy.emphasis`); charts may highlight their focal series.",
            "- [ ] **Design intent**: on slides with `design_intent`, the focal element, reading path "
            "and whitespace match the intent, and the page delivers the stated feeling with the listed "
            "means; the visual review checks this per slide (unmet → `focal_hierarchy <= 3`).",
            "- [ ] **`FACT_TRACE`**: every number on the page (footers included) appears in the source "
            "material verbatim, or is listed in the slide's `derived` with its arithmetic `expr`. "
            "Never invent years, sample sizes or rounded variants.",
            "- [ ] **`VISUAL_CARRIER_MISSING` / `TYPE_ONLY_RUN`**: draw the carrier each slide plans; no more "
            "than 2 consecutive slides without a chart, diagram, image or icon set (unmet → "
            "`image_integration <= 3`).",
            "- [ ] **`LAYOUT_REPEAT`**: no two content slides place the same kinds of blocks in the same "
            "positions (unmet → `style_consistency <= 3`).",
            "- [ ] **`CHART_FORM_REPEAT`**: horizontal bars (or standing columns) on at most 2 slides in a row and "
            "3 in the deck. Bars rank values; draw a before/after as a slope, a share as one square per item, a gap "
            "to a goal as one bar with the missing part marked (unmet → `style_consistency <= 3`).",
            "- [ ] **No column stops halfway (`CONTENT_VERTICAL_BALANCE`)**: when the page has two columns, neither "
            "leaves 40% of the height empty below it. Closing slides too: end on the picture, colour ground or giant "
            "words the deck opened with, never on a plain list with rules.",
            "- [ ] **`ELEMENT_CROWDING` / `UNIT_DETACHED`**: keep >= 0.4x the label size between a label and the "
            "number under it, and >= 0.2x the size of a 96px+ number to whatever sits beside it; put a unit in "
            "a `<tspan>` of the number's own `<text>`, never at a guessed x.",
            "- [ ] **`COLUMN_CROWDING`**: a big number, a picture and a third block never share one row with less "
            "than 64px between them; put the third below, or split the slide (unmet → `whitespace_breathing <= 3`).",
            "- [ ] **Solid-colour pages (`BLEED_PAGE_BUDGET`)**: at most 2 content slides per deck, never in a "
            "row; on a colour block, keep the space above and below its content alike.",
            "",
            "## 5. Reference exemplars (per archetype used in this deck)",
            "",
            "> **Quality bar**: Open and visually inspect every matching exemplar PNG below "
            "before authoring slides of that archetype. **Match this quality bar; adapt the "
            "layout, spacing, and typography to this deck's content — do not copy exemplar "
            "text or numbers.**",
            "",
        ]
    )

    shown: set[tuple[str, str]] = set()
    for (arch, comp_id), slide_ids in archetype_slides.items():
        used_by = ", ".join(f"`{sid}`" for sid in slide_ids)
        comp_note = f" / composition `{comp_id}`" if comp_id else ""
        lines.append(f"### Archetype `{arch}`{comp_note} (used by: {used_by})")
        lines.append("")
        bundle = exemplar_by_layout.get((arch, comp_id))
        if not bundle:
            expected_rel = f"references/exemplars/{preset_id}/{arch}.{{svg,png,md}}"
            lines.extend(
                [
                    f"- No exemplar found for style `{preset_id}` / archetype `{arch}` "
                    f"(expected `{expected_rel}`).",
                    "- **Fallback**: follow Section 2 Style DNA grid, signature moves, and "
                    "forbidden list together with `references/archetypes.md`.",
                    "",
                ]
            )
            continue

        lines.append(f"- Matched exemplar: `{bundle['style_id']}/{bundle['archetype']}`")
        if comp_id and bundle["archetype"] != f"{arch}--{comp_id}" and not composition.is_default(arch, comp_id):
            lines.append(
                f"- This page shows another composition: take its finish, and place the modules by the zones of "
                f"`{comp_id}` in Section 7."
            )
        if (bundle["style_id"], bundle["archetype"]) in shown:
            lines.extend(["- Same exemplar as above; see its source there.", ""])
            continue
        shown.add((bundle["style_id"], bundle["archetype"]))
        if bundle["png"]:
            lines.append(
                f"- **Inspect PNG before authoring**: `{_display_path(bundle['png'])}` "
                f"(`{bundle['png']}`)"
            )
        if bundle["svg"]:
            lines.append(f"- Exemplar SVG: `{_display_path(bundle['svg'])}`")
        if bundle["md"]:
            lines.append(f"- Rationale doc: `{_display_path(bundle['md'])}`")
        lines.append(
            "- **Instruction**: Match this quality bar; adapt layout, proportion, and "
            "restraint to your storyboard — do not copy exemplar text."
        )

        if bundle["md"]:
            rationale_text = bundle["md"].read_text(encoding="utf-8", errors="replace").strip()
            if rationale_text:
                lines.extend(
                    [
                        "",
                        "#### Exemplar rationale",
                        "",
                        rationale_text,
                    ]
                )

        if bundle["svg"]:
            svg_snippet, truncated, total_bytes = _exemplar_svg_snippet(bundle["svg"])
            heading = (
                f"#### Exemplar SVG excerpt ({total_bytes:,} bytes total — see full file at "
                f"`{_display_path(bundle['svg'])}`)"
                if truncated
                else f"#### Exemplar SVG source ({total_bytes:,} bytes)"
            )
            lines.extend(
                [
                    "",
                    heading,
                    "",
                    _markdown_fence(svg_snippet, "xml"),
                ]
            )
        lines.append("")

    lines.extend(
        [
            "## 6. Grouping, bounds, and Morph rules",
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
            "## 7. Slide roster and per-slide specification",
            "",
        ]
    )

    for slide in target_slides:
        slide_id = str(slide["id"])
        arch = str(slide["archetype"])
        units = slide["motion"].get("units", [])
        content_json = json.dumps(
            slide.get("content", {}),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        bundle = exemplar_by_layout.get(layout_key(slide))
        exemplar_line = (
            f"- Reference exemplar PNG: `{_display_path(bundle['png'])}`"
            if bundle and bundle.get("png")
            else (
                f"- Reference exemplar SVG: `{_display_path(bundle['svg'])}`"
                if bundle and bundle.get("svg")
                else "- Reference exemplar: _(none — follow Style DNA + `references/archetypes.md`)_"
            )
        )
        lines.extend(
            [
                f"### `{slide_id}.svg`",
                "",
                f"- Role: `{slide['role']}`",
                f"- Archetype: `{arch}`",
                exemplar_line,
                f"- Density: `{slide['density']}`",
                f"- Core message: {slide['message']}",
                *composition.spec_lines(slide, style),
                *_copy_spec_lines(slide),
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
                source = (image.get("path") if image.get("original") else image.get("prompt")) or image.get("path") or ""
                lines.append(
                    f"| `{image['id']}` | `{image.get('kind', 'photo')}` | `{image['role']}` | "
                    f"`{image.get('safe_zone', '')}` | "
                    f"`{image.get('aspect', '')}` | {source} |"
                )
            lines.extend(
                f"- `{image['id']}` is here to: {image['purpose']}" for image in images if image.get("purpose")
            )
            if any(image.get("kind") == "cutout" for image in images):
                lines.extend(
                    [
                        "",
                        "Cutout placement: do **not** draw the `kind=cutout` `<image>` yourself. Lay out the "
                        "text so the asset has room (hero-object: keep about 40% of the width free on one side; "
                        "corner-bleed / carry: keep one corner free; beside-number: keep the space right of the "
                        "number free; overlap: leave a photo corner clear of text). Then run "
                        "`asset_kit.py place <deck> --slides <id>`: it computes the position from the real outline "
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
            "## 8. Completion gates (G3 & G4)",
            "",
            "1. Write exactly one SVG per storyboard slide, named `<slide.id>.svg`.",
            "2. Keep every direct-root animation unit id exactly equal to the storyboard.",
            "3. Keep all ordinary module bounds disjoint by more than 1px.",
            "4. Run the technical gates (`--stage final` quality check + alignment):",
            "",
            "```bash",
            "python skill/deck-designer/scripts/engine.py quality-check <deck_dir> --stage final --json",
            "python skill/deck-designer/scripts/engine.py verify-alignment <deck_dir> --json",
            "```",
            "",
            "5. After motion compilation (`G3`) and export (`engine.py export`, which automatically "
            "subset-embeds local OFL fonts), run Gate G4:",
            "   - `deck_lint.py <deck_dir> --json -o validation/deck_lint.json --md qa-report.md` "
            "(0 errors; fix or explicitly justify aesthetic warnings in `qa-report.md`)",
            "   - `snapshot.py <deck_dir> --contact-sheet --json` (loads local `.fonts/`)",
            "   - `visual_review.py packet <deck_dir>` → inspect `thumbnail_strip_25pct.png` and "
            "side-by-side PNGs → write evidence-backed `scores.json` → `visual_review.py record` "
            "→ `visual_review.py check` (must PASS: page avg >= 4.0, min dim >= 3, deck avg >= 4.2; "
            "max 2 automatic rework rounds by `owning_layer`, then hand to user).",
            "   - Shortcut: `engine.py g4-prepare <deck_dir>` runs Layer 1 + `deck_lint` + "
            "`snapshot` + `visual_review packet`; `engine.py g4-verify <deck_dir>` checks full G4 PASS.",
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


def verify_alignment(
    deck_dir: Path | str,
    *,
    slides: str | Sequence[str] | None = None,
) -> AlignmentResult:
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
    slides_list = storyboard["slides"]
    expected_ids = [slide["id"] for slide in slides_list]
    expected_files = [f"{slide_id}.svg" for slide_id in expected_ids]

    svg_dir = deck / "svg_output"
    actual_files = sorted(
        path.name for path in svg_dir.glob("*.svg") if path.is_file()
    ) if svg_dir.is_dir() else []

    if slides is not None:
        try:
            target_ids = resolve_slide_ids(expected_ids, slides)
        except ValueError as exc:
            result.errors.append(str(exc))
            result.ok = False
            return result
        target_files = [f"{slide_id}.svg" for slide_id in target_ids]
        result.svg_files = [name for name in actual_files if name in set(target_files)]
    else:
        target_ids = expected_ids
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
    slides_by_id = {slide["id"]: slide for slide in slides_list}
    for slide_id in target_ids:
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


def _passed_final_check(deck: Path) -> bool:
    """Whether the engine would accept these exact pages; it refuses pages changed since their check."""
    try:
        report = json.loads((deck / "validation" / "svg_quality_report.json").read_text(encoding="utf-8"))
        checked, blocking = report["source_fingerprint"], report["categories"]["blocking"]["count"]
        now = [
            {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            for path in sorted((deck / "svg_output").glob("*.svg"), key=lambda item: item.name)
        ]
        return report["stage"] == "final" and blocking == 0 and checked["files"] == now
    except (OSError, ValueError, KeyError, TypeError):
        return False


PAGE_CHECKS = Path("validation") / "page_checks.json"
MAX_UNCHECKED_PAGES = 4


def _page_hashes(deck: Path) -> dict[str, str]:
    return {
        path.stem: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted((deck / "svg_output").glob("*.svg"))
    }


def check_pages(deck_dir: Path | str) -> dict[str, Any]:
    """Both machine checks on the pages drawn so far, remembered so the review can tell what was checked."""

    import deck_lint  # noqa: PLC0415 - heavy, only needed here

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    hashes = _page_hashes(deck)
    if not hashes:
        raise FileNotFoundError(f"no pages in {deck / 'svg_output'}")
    planned = [str(slide.get("id")) for slide in _read_json(deck / "storyboard.json").get("slides") or []]
    missing = [slide_id for slide_id in planned if slide_id not in hashes]
    record = deck / PAGE_CHECKS
    known = json.loads(record.read_text(encoding="utf-8")).get("pages", {}) if record.is_file() else {}
    fresh = [slide_id for slide_id in hashes if slide_id not in known]

    quality = quality_check(deck, stage="early" if missing else "final")
    errors: list[str] = []
    if not quality["ok"]:
        lines = [line.strip() for line in (quality["stdout"] + "\n" + quality["stderr"]).splitlines()]
        errors += [f"quality-check: {line}" for line in lines if "[ERROR]" in line and "With errors:" not in line] or [
            f"quality-check failed, see {quality['report']}"
        ]
    if not missing:
        errors += [f"verify-alignment: {error}" for error in verify_alignment(deck).errors]
    # While pages are missing, only what is wrong with the drawn ones counts.
    drawn = [slide_id for slide_id in planned if slide_id in hashes] if missing else None
    report = deck_lint.lint_deck(deck, slides=drawn, include_deck_rules=not missing)
    warnings: list[str] = []
    for finding in report.findings:
        (errors if finding.severity == "error" else warnings).append(f"{finding.code}: {finding.message}")

    ok = not errors
    pages = {slide_id: digest for slide_id, digest in known.items() if slide_id in hashes}
    pages.update(hashes if ok else {slide_id: "" for slide_id in fresh})
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps({"schema_version": 1, "ok": ok, "pages": pages}, indent=2) + "\n", encoding="utf-8")
    return {
        "ok": ok,
        "checked": len(hashes),
        "missing": missing,
        "new_pages": fresh,
        "too_many_new_pages": len(fresh) > MAX_UNCHECKED_PAGES,
        "errors": errors,
        "warnings": warnings,
        "record": str(record),
    }


def unchecked_pages(deck_dir: Path | str, slides: Sequence[str] | None = None) -> list[str]:
    """Pages that were never passed by ``check-pages``, or changed since."""

    deck = Path(deck_dir).expanduser().resolve()
    record = deck / PAGE_CHECKS
    passed = json.loads(record.read_text(encoding="utf-8")).get("pages", {}) if record.is_file() else {}
    return [
        slide_id for slide_id, digest in _page_hashes(deck).items()
        if passed.get(slide_id) != digest and (slides is None or slide_id in slides)
    ]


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


def _load_local_script(module_name: str) -> Any:
    """Import a sibling script from skill/deck-designer/scripts."""

    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    return importlib.import_module(module_name)


def _postprocess_exported_fonts(
    pptx_path: Path,
    deck: Path,
    *,
    embed_fonts: bool = True,
    bundle_fonts: bool = False,
    fonts_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Run fonts.embed_pptx (and/or font bundling) gracefully after export."""

    if not embed_fonts and not bundle_fonts:
        return {
            "status": "disabled",
            "reason": "font embedding disabled via --no-embed-fonts",
            "input_pptx": str(pptx_path),
            "output_pptx": str(pptx_path),
            "warnings": [],
            "parts": [],
            "bundle": None,
        }

    try:
        fonts_mod = _load_local_script("fonts")
    except Exception as exc:
        warning = f"fonts.py could not be imported ({exc}); skipped font post-processing"
        return {
            "status": "skipped",
            "reason": warning,
            "input_pptx": str(pptx_path),
            "output_pptx": str(pptx_path),
            "warnings": [warning],
            "parts": [],
            "bundle": None,
        }

    if embed_fonts:
        try:
            return dict(
                fonts_mod.embed_pptx(
                    pptx_path,
                    deck_dir=deck,
                    fonts_dir=fonts_dir,
                    bundle=bundle_fonts,
                )
            )
        except Exception as exc:
            warning = f"font embedding skipped due to error: {exc}"
            return {
                "status": "skipped",
                "reason": warning,
                "input_pptx": str(pptx_path),
                "output_pptx": str(pptx_path),
                "warnings": [warning],
                "parts": [],
                "bundle": None,
            }

    # --no-embed-fonts with --bundle-fonts: skip PPTX EOT embedding, only bundle TTFs
    resolved_dir = fonts_mod.default_fonts_dir(fonts_dir)
    resolution = fonts_mod.resolve(deck, fonts_dir=resolved_dir)
    if not resolution.available or not resolution.fonts:
        reason = (
            f"local fonts unavailable for bundling ({resolved_dir})"
            if not resolution.available
            else "no local OFL fonts matched style.json or SVGs for bundling"
        )
        return {
            "status": "disabled",
            "reason": f"font embedding disabled via --no-embed-fonts; {reason}",
            "input_pptx": str(pptx_path),
            "output_pptx": str(pptx_path),
            "warnings": [reason],
            "parts": [],
            "bundle": None,
        }
    bundle_info = fonts_mod.write_font_bundle(
        resolution.fonts,
        deck / "exports" / "fonts",
        fonts_dir=resolved_dir,
    )
    return {
        "status": "disabled",
        "reason": "font embedding disabled via --no-embed-fonts; fonts bundled only",
        "input_pptx": str(pptx_path),
        "output_pptx": str(pptx_path),
        "warnings": [],
        "parts": [],
        "bundle": bundle_info,
    }


def export_deck(
    deck_dir: Path | str,
    *,
    output: Path | str | None = None,
    notes: bool | None = None,
    embed_fonts: bool = True,
    bundle_fonts: bool = False,
    fonts_dir: Path | str | None = None,
    native_charts: bool = False,
    return_report: bool = False,
) -> Path | dict[str, Any]:
    """Export a native PPTX through svg_to_pptx.py --quick-generate and embed fonts.

    ``native_charts`` writes a second file whose charts keep their data sheet (chart_native.py);
    the deck's own pages, animations and default export stay as they are.
    """

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    explicit_output: Path | None = None
    if output:
        explicit_output = Path(output).expanduser()
        if not explicit_output.is_absolute():
            explicit_output = (Path.cwd() / explicit_output).resolve()
        explicit_output.parent.mkdir(parents=True, exist_ok=True)

    with_notes = _notes_present(deck) if notes is None else bool(notes)
    note_flag = "--with-notes" if with_notes else "--no-notes"
    chart_report = None
    solid_paths = _load_local_script("solid_paths")
    if native_charts:
        chart_native = _load_local_script("chart_native")
        if explicit_output is None:
            explicit_output = (deck / "exports" / f"{deck.name}{chart_native.SUFFIX}.pptx").resolve()
            explicit_output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="deck-native-charts-") as scratch:
            staged = Path(scratch).resolve() / deck.name
            chart_report = chart_native.stage(deck, staged)
            solid, joined_paths, path_warnings = solid_paths.solid_pages(staged)
            solid_paths.overlay(staged, solid)
            quality = quality_check(staged)
            if not quality["ok"]:
                output = quality["stdout"] or quality["stderr"]
                errors = [line.strip() for line in output.splitlines() if "[ERROR]" in line and "With errors" not in line]
                raise EngineCommandError(
                    "the pages with native charts did not pass the quality check:\n" + ("\n".join(errors) or output),
                    stdout=quality["stdout"], stderr=quality["stderr"], returncode=quality["returncode"],
                )
            arguments = [str(staged), "--quick-generate", note_flag, "--native-charts-and-tables", "-o", str(explicit_output)]
            result = _run_engine_script("svg_to_pptx.py", arguments, check=False)
        if result.returncode == 0 and explicit_output.is_file():
            chart_native.fix_labels(explicit_output, chart_report)
    else:
        extra = ["--quick-generate", note_flag, *(["-o", str(explicit_output)] if explicit_output is not None else [])]
        # Pages that did not pass their check go to the engine as they are, and it refuses them.
        solid, joined_paths, path_warnings = solid_paths.solid_pages(deck) if _passed_final_check(deck) else ({}, {}, [])
        if solid:
            # PowerPoint empties the overlaps inside one path; join them on a copy of the pages.
            with tempfile.TemporaryDirectory(prefix="deck-solid-paths-") as scratch:
                staged = Path(scratch).resolve() / deck.name
                solid_paths.stage(deck, staged, solid)
                quality = quality_check(staged)
                if not quality["ok"]:
                    raise EngineCommandError(
                        "the pages did not pass the quality check after their overlapping shapes were joined:\n"
                        + (quality["stdout"] or quality["stderr"]),
                        stdout=quality["stdout"], stderr=quality["stderr"], returncode=quality["returncode"],
                    )
                arguments = [str(staged), *extra]
                result = _run_engine_script("svg_to_pptx.py", arguments, check=False)
                if result.returncode == 0:
                    solid_paths.bring_back(staged, deck)
        else:
            arguments = [str(deck), *extra]
            result = _run_engine_script("svg_to_pptx.py", arguments, check=False)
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

    vertical_columns = _load_local_script("vertical_text").join_columns(exported)

    font_report = _postprocess_exported_fonts(
        exported,
        deck,
        embed_fonts=embed_fonts,
        bundle_fonts=bundle_fonts,
        fonts_dir=fonts_dir,
    )

    latest_pptx = exported
    if explicit_output is None:
        stable_path = (deck / "exports" / f"{deck.name}.pptx").resolve()
        if exported.resolve() != stable_path:
            stable_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(exported, stable_path)
            latest_pptx = stable_path

    if return_report:
        return {
            "ok": True,
            "deck": str(deck),
            "pptx": str(exported),
            "latest_pptx": str(latest_pptx),
            "with_notes": with_notes,
            "embed_fonts": embed_fonts,
            "bundle_fonts": bundle_fonts,
            "font_embed": font_report,
            "vertical_columns": vertical_columns,
            "joined_paths": joined_paths,
            "path_warnings": path_warnings,
            "native_charts": chart_report.to_dict() if chart_report else None,
        }
    return exported


def g4_prepare(
    deck_dir: Path | str,
    *,
    exemplars_dir: Path | str | None = None,
    local_fonts: bool = True,
    fonts_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Run automated Gate G4 preparation: Layer 1 -> deck_lint -> snapshot -> visual_review packet."""

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    errors: list[str] = []
    warnings_out: list[str] = []

    # Layer 1: technical & SVG contract
    qc = quality_check(deck, stage="final")
    if not qc["ok"]:
        errors.append(f"quality-check --stage final failed (rc={qc['returncode']})")

    alignment = verify_alignment(deck)
    if not alignment.ok:
        errors.extend(f"verify-alignment: {err}" for err in alignment.errors)

    anim_report: dict[str, Any] | None = None
    if (deck / "animations.json").is_file():
        anim_report = validate_animations(deck)
        if not anim_report["ok"]:
            errors.append(
                f"validate-animations failed (rc={anim_report['returncode']})"
            )

    # Layer 2: design & anti-template lint
    deck_lint_mod = _load_local_script("deck_lint")
    lint_report = deck_lint_mod.lint_deck(deck)
    lint_json_path = deck / "validation" / "deck_lint.json"
    lint_json_path.parent.mkdir(parents=True, exist_ok=True)
    lint_json_path.write_text(
        json.dumps(lint_report.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    qa_report_path = deck / "qa-report.md"
    qa_report_path.write_text(
        deck_lint_mod.render_markdown_report(lint_report, deck),
        encoding="utf-8",
    )
    if not lint_report.ok:
        errors.append(
            f"deck_lint reported {lint_report.summary['errors']} error(s)"
        )
    lint_warnings = [
        f.to_dict() for f in lint_report.findings if f.severity == "warning"
    ]
    if lint_warnings:
        warnings_out.append(
            f"deck_lint reported {len(lint_warnings)} warning(s) — fix or "
            "explicitly justify each aesthetic warning in qa-report.md"
        )

    # Layer 3a: headless Chrome screenshots with local fonts
    snapshot_mod = _load_local_script("snapshot")
    snap_result = snapshot_mod.render_snapshots(
        deck,
        contact_sheet=True,
        local_fonts=local_fonts,
        fonts_dir=fonts_dir,
    )
    if not snap_result.ok:
        errors.extend(f"snapshot: {err}" for err in snap_result.errors)
    warnings_out.extend(snap_result.warnings)

    # Layer 3b: visual review packet (side-by-side exemplar comparisons + 25% strip)
    packet_info: dict[str, Any] | None = None
    if snap_result.ok:
        vr_mod = _load_local_script("visual_review")
        packet_res = vr_mod.build_review_packet(
            deck,
            exemplars_dir=exemplars_dir,
        )
        packet_info = packet_res.to_dict()
        if not packet_res.ok:
            errors.extend(f"visual_review packet: {err}" for err in packet_res.errors)
    else:
        errors.append("visual_review packet skipped because snapshot rendering failed")

    return {
        "ok": not errors,
        "deck": str(deck),
        "layer1": {
            "quality_check_ok": qc["ok"],
            "quality_report": qc["report"],
            "alignment_ok": alignment.ok,
            "animations_ok": anim_report["ok"] if anim_report is not None else None,
        },
        "layer2": {
            "ok": lint_report.ok,
            "errors": lint_report.summary["errors"],
            "warnings": lint_report.summary["warnings"],
            "by_code": lint_report.summary["by_code"],
            "deck_lint_json": str(lint_json_path),
            "qa_report_md": str(qa_report_path),
            "aesthetic_warnings": lint_warnings,
        },
        "layer3": {
            "snapshot": snap_result.to_dict(),
            "review_packet": packet_info,
        },
        "errors": errors,
        "warnings": warnings_out,
        "next_steps": [
            "1. Inspect validation/review_packet/thumbnail_strip_25pct.png and each <slide_id>.png side-by-side comparison.",
            "2. Fill validation/review_packet/scores_template.json -> scores.json following references/visual-review.md.",
            "3. Run: visual_review.py record <deck_dir> --input <deck_dir>/validation/review_packet/scores.json",
            "4. Run: visual_review.py check <deck_dir> --md <deck_dir>/validation/visual_review.md (or engine.py g4-verify <deck_dir>).",
            "5. If FAIL: rework strictly by owning_layer (max 2 automatic rounds), then hand to user.",
        ],
    }


def g4_verify(
    deck_dir: Path | str,
    *,
    md_path: Path | str | None = None,
) -> dict[str, Any]:
    """Verify full Gate G4 pass: attribution guard + Layer 1 + deck_lint + visual_review check."""

    deck = _resolve_deck_path(deck_dir, must_exist=True)
    errors: list[str] = []

    run_attribution_guard()

    qc = quality_check(deck, stage="final")
    if not qc["ok"]:
        errors.append(f"quality-check --stage final failed (rc={qc['returncode']})")

    alignment = verify_alignment(deck)
    if not alignment.ok:
        errors.extend(f"verify-alignment: {err}" for err in alignment.errors)

    deck_lint_mod = _load_local_script("deck_lint")
    lint_report = deck_lint_mod.lint_deck(deck)
    if not lint_report.ok:
        errors.append(
            f"deck_lint reported {lint_report.summary['errors']} error(s)"
        )

    vr_mod = _load_local_script("visual_review")
    passed, vr_eval, vr_rounds = vr_mod.check_review(deck)
    if md_path is not None:
        md_file = Path(md_path).expanduser()
        if not md_file.is_absolute():
            md_file = (Path.cwd() / md_file).resolve()
        else:
            md_file = md_file.resolve()
        md_file.parent.mkdir(parents=True, exist_ok=True)
        md_file.write_text(
            vr_mod.render_markdown_section(vr_eval, vr_rounds, deck),
            encoding="utf-8",
        )
    if not passed:
        errors.append(
            f"visual_review check FAILED (deck_avg={vr_eval.get('deck_avg')}, "
            f"reasons={vr_eval.get('reasons')})"
        )

    return {
        "ok": not errors,
        "deck": str(deck),
        "attribution_guard_ok": True,
        "quality_check_ok": qc["ok"],
        "alignment_ok": alignment.ok,
        "deck_lint": lint_report.summary,
        "visual_review": vr_eval,
        "errors": errors,
    }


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
    fonts_info = report.get("fonts")
    if isinstance(fonts_info, dict):
        if fonts_info.get("available"):
            print(
                f"Local fonts: {fonts_info['count']} file(s) ({fonts_info['dir']})"
            )
        else:
            print(
                f"Local fonts: not found (warning; run scripts/fetch_fonts.py)"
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


def _command_suggest_archetypes(args: argparse.Namespace) -> int:
    import archetype_fit  # noqa: PLC0415

    argv = [str(args.deck_dir)]
    if args.json:
        argv.append("--json")
    if args.output:
        argv.extend(["-o", str(args.output)])
    return archetype_fit.main(argv)


def _command_suggest_ideas(args: argparse.Namespace) -> int:
    import visual_idea  # noqa: PLC0415

    return visual_idea.run(args)


def _command_review(args: argparse.Namespace) -> int:
    import review_desk  # noqa: PLC0415

    index = review_desk.build(args.deck_dir)
    print(f"看稿页面：{index}")
    print("在浏览器里打开它；意见只存在那个浏览器里，复制修改清单后再关闭。")
    return 0


def _command_page_variants(args: argparse.Namespace) -> int:
    import page_variants  # noqa: PLC0415

    return page_variants.run(args)


def _command_authoring_brief(args: argparse.Namespace) -> int:
    path = authoring_brief(
        args.deck_dir,
        output_path=args.output,
        exemplars_dir=args.exemplars,
        slides=args.slides,
    )
    print(f"Authoring brief written: {path}")
    return 0


def _command_verify(args: argparse.Namespace) -> int:
    result = verify_alignment(args.deck_dir, slides=args.slides)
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


def _command_check_pages(args: argparse.Namespace) -> int:
    result = check_pages(args.deck_dir)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 1
    for error in result["errors"]:
        print(f"ERROR   {error}")
    for warning in result["warnings"]:
        print(f"WARNING {warning}")
    print(
        f"{'PASS' if result['ok'] else 'FAIL'}: {result['checked']} page(s) checked, "
        f"{len(result['errors'])} error(s), {len(result['warnings'])} warning(s)"
        + (f"; still to draw: {', '.join(result['missing'])}" if result["missing"] else "")
    )
    if result["too_many_new_pages"]:
        print(
            f"NOTE: {len(result['new_pages'])} new pages in one go. Check every 2-{MAX_UNCHECKED_PAGES} pages: "
            "the same mistake is then fixed once, not on every page."
        )
    return 0 if result["ok"] else 1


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
    report = export_deck(
        args.deck_dir,
        output=args.output,
        notes=notes,
        embed_fonts=not args.no_embed_fonts,
        bundle_fonts=args.bundle_fonts,
        fonts_dir=args.fonts_dir,
        native_charts=args.native_charts,
        return_report=True,
    )
    assert isinstance(report, dict)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"Exported PPTX: {report['pptx']}")
    latest_pptx = report.get("latest_pptx")
    if latest_pptx and latest_pptx != report["pptx"]:
        print(f"Latest PPTX: {latest_pptx}")
    if report["joined_paths"]:
        print(f"Overlapping shapes joined for PowerPoint: {sum(report['joined_paths'].values())} on {len(report['joined_paths'])} pages")
    for warning in report["path_warnings"]:
        print(f"[WARN] PowerPoint may leave a hole in {warning}", file=sys.stderr)
    charts = report.get("native_charts")
    if charts:
        print(f"Native charts: {len(charts['converted'])} editable, {len(charts['kept'])} kept as shapes")
        for row in charts["converted"]:
            print(f"  {row['slide']}/{row['chart']} ({row['type']}): 可右键“编辑数据”")
            if row["manual"]:
                print(f"    改数据后要手动改：{'；'.join(row['manual'])}")
            if row["lost"]:
                print(f"    与形状版的差别：没有{'、'.join(row['lost'])}")
        for row in charts["kept"]:
            print(f"  {row['slide']}/{row['chart']}: 保留形状版，{row['reason']}")
    font_embed = report.get("font_embed") or {}
    status = font_embed.get("status", "skipped")
    if status == "embedded":
        parts = font_embed.get("parts") or []
        delta = font_embed.get("delta_bytes", 0)
        vendor_ok = font_embed.get("vendor_contract_ok")
        print(
            f"Fonts embedded: {len(parts)} part(s) (+{delta} bytes, "
            f"theme_rewrites={font_embed.get('theme_rewrites', 0)}, "
            f"slide_rewrites={font_embed.get('slide_rewrites', 0)}, "
            f"vendor_contract_ok={vendor_ok})"
        )
    elif status == "disabled":
        print(f"Fonts: skipped ({font_embed.get('reason', '--no-embed-fonts')})")
    else:
        print(f"Fonts: skipped ({font_embed.get('reason', 'local fonts unavailable')})")
    if status == "embedded":
        for warning in font_embed.get("warnings") or []:
            print(f"  WARN: {warning}")
    bundle = font_embed.get("bundle")
    if isinstance(bundle, dict) and bundle.get("bundle_dir"):
        files = bundle.get("files") or []
        print(
            f"Fonts bundled: {len(files)} TTF(s) + OFL.txt + 安装字体说明.md -> "
            f"{bundle['bundle_dir']}"
        )
    return 0


def _command_g4_prepare(args: argparse.Namespace) -> int:
    report = g4_prepare(
        args.deck_dir,
        exemplars_dir=args.exemplars,
        local_fonts=not args.no_local_fonts,
        fonts_dir=args.fonts_dir,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        l1 = report["layer1"]
        l2 = report["layer2"]
        l3 = report["layer3"]
        print(
            f"Layer 1: quality_check={'OK' if l1['quality_check_ok'] else 'FAIL'}, "
            f"alignment={'OK' if l1['alignment_ok'] else 'FAIL'}"
        )
        print(
            f"Layer 2 (deck_lint): {'OK' if l2['ok'] else 'FAIL'} "
            f"(errors={l2['errors']}, warnings={l2['warnings']})"
        )
        snap = l3["snapshot"]
        print(
            f"Layer 3a (snapshot): {'OK' if snap['ok'] else 'FAIL'} "
            f"({len(snap['images'])} image(s), local_fonts={snap.get('local_fonts_loaded')})"
        )
        pkt = l3["review_packet"]
        if isinstance(pkt, dict):
            print(f"Layer 3b (review packet): {pkt.get('packet_dir')}")
        for warning in report["warnings"]:
            print(f"WARNING: {warning}")
        for error in report["errors"]:
            print(f"ERROR: {error}")
        if report["ok"]:
            print("Next steps:")
            for step in report["next_steps"]:
                print(f"  {step}")
        print(f"G4 PREPARE: {'OK' if report['ok'] else 'FAIL'}")
    return 0 if report["ok"] else 1


def _command_g4_verify(args: argparse.Namespace) -> int:
    report = g4_verify(
        args.deck_dir,
        md_path=args.md,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"Attribution guard: OK")
        print(f"Quality check (final): {'OK' if report['quality_check_ok'] else 'FAIL'}")
        print(f"Verify alignment: {'OK' if report['alignment_ok'] else 'FAIL'}")
        dl = report["deck_lint"]
        print(f"Deck lint: errors={dl['errors']}, warnings={dl['warnings']}")
        vr = report["visual_review"]
        if isinstance(vr, dict):
            print(
                f"Visual review: {'PASS' if vr.get('passed') else 'FAIL'} "
                f"(deck_avg={vr.get('deck_avg')}, round={vr.get('round')})"
            )
        for error in report["errors"]:
            print(f"ERROR: {error}")
        print(f"GATE G4: {'PASS' if report['ok'] else 'FAIL'}")
    return 0 if report["ok"] else 1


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
        help="Generate the page-authoring specification (DNA + exemplars + fonts)",
    )
    authoring.add_argument("deck_dir")
    authoring.add_argument("-o", "--output", type=Path, default=None)
    authoring.add_argument(
        "--exemplars",
        type=Path,
        default=None,
        help="Optional override for exemplars directory (default: references/exemplars)",
    )
    authoring.add_argument(
        "--slides",
        default=None,
        help="Only emit per-slide specification and exemplars for selected slides (e.g. '03,05')",
    )
    authoring.set_defaults(func=_command_authoring_brief)

    verify = subparsers.add_parser(
        "verify-alignment",
        help="Verify SVG pages against the storyboard",
    )
    verify.add_argument("deck_dir")
    verify.add_argument(
        "--slides",
        default=None,
        help="Only verify selected slides (e.g. '03,05')",
    )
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

    pages = subparsers.add_parser("check-pages", help="Quality gate and design rules on the pages drawn so far")
    pages.add_argument("deck_dir")
    pages.add_argument("--json", action="store_true")
    pages.set_defaults(func=_command_check_pages)

    groups = subparsers.add_parser("list-groups", help="List animatable group ids")
    groups.add_argument("deck_dir")
    groups.set_defaults(func=_command_list_groups)

    animations = subparsers.add_parser(
        "validate-animations",
        help="Validate the animations.json sidecar",
    )
    animations.add_argument("deck_dir")
    animations.set_defaults(func=_command_validate_animations)

    export = subparsers.add_parser(
        "export",
        help="Export a native PPTX (embeds local OFL fonts by default)",
    )
    export.add_argument("deck_dir")
    export.add_argument("-o", "--output", type=Path, default=None)
    notes_group = export.add_mutually_exclusive_group()
    notes_group.add_argument("--with-notes", action="store_true")
    notes_group.add_argument("--no-notes", action="store_true")
    export.add_argument(
        "--no-embed-fonts",
        action="store_true",
        help="Skip post-export PPTX font subset embedding",
    )
    export.add_argument(
        "--bundle-fonts",
        action="store_true",
        help="Also write exports/fonts/ with full TTFs, OFL.txt, and 安装字体说明.md",
    )
    export.add_argument(
        "--fonts-dir",
        type=Path,
        default=None,
        help="Override local fonts directory (default: .fonts/)",
    )
    export.add_argument(
        "--native-charts",
        action="store_true",
        help="Write exports/<deck>_native_charts.pptx, whose charts can be changed with PowerPoint's Edit Data",
    )
    export.add_argument("--json", action="store_true")
    export.set_defaults(func=_command_export)

    g4_prep = subparsers.add_parser(
        "g4-prepare",
        help="Run G4 automated checks: Layer 1 -> deck_lint -> snapshot -> visual_review packet",
    )
    g4_prep.add_argument("deck_dir")
    g4_prep.add_argument("--exemplars", type=Path, default=None)
    g4_prep.add_argument("--no-local-fonts", action="store_true")
    g4_prep.add_argument("--fonts-dir", type=Path, default=None)
    g4_prep.add_argument("--json", action="store_true")
    g4_prep.set_defaults(func=_command_g4_prepare)

    suggest_cmd = subparsers.add_parser(
        "suggest-archetypes",
        help="Rank top-3 archetypes per outline page from content_map shapes, Style DNA and rhythm",
    )
    suggest_cmd.add_argument("deck_dir")
    suggest_cmd.add_argument("--json", action="store_true")
    suggest_cmd.add_argument("-o", "--output", type=Path, default=None)
    suggest_cmd.set_defaults(func=_command_suggest_archetypes)

    ideas_cmd = subparsers.add_parser(
        "suggest-ideas",
        help="List pictures that could carry the meaning of the cover and key pages",
    )
    ideas_cmd.add_argument("deck_dir")
    ideas_cmd.add_argument("--slides", default=None, help="Default: the cover and up to two core pages")
    ideas_cmd.add_argument("--json", action="store_true")
    ideas_cmd.set_defaults(func=_command_suggest_ideas)

    variants_cmd = subparsers.add_parser(
        "page-variants",
        help="Draft 2-3 compositions of a key page, compare them side by side and keep the chosen one",
    )
    variants_cmd.add_argument("deck_dir")
    variants_cmd.add_argument("--slides", default=None, help="Default: the cover and up to two core pages")
    variants_cmd.add_argument("--count", type=int, choices=(2, 3), default=3)
    step = variants_cmd.add_mutually_exclusive_group()
    step.add_argument("--ideas", type=Path, metavar="JSON", help="Compare 2-3 visual ideas per page instead of compositions")
    step.add_argument("--render", action="store_true", help="Check the drafts and build variants/index.html")
    step.add_argument("--choose", action="append", metavar="SLIDE=LETTER", help="Keep a draft, e.g. 01=B")
    variants_cmd.add_argument("--json", action="store_true")
    variants_cmd.set_defaults(func=_command_page_variants)

    review_cmd = subparsers.add_parser(
        "review", help="Build review/index.html: pages, drafts, styles, motion and check results on one local page"
    )
    review_cmd.add_argument("deck_dir")
    review_cmd.set_defaults(func=_command_review)

    g4_ver = subparsers.add_parser(
        "g4-verify",
        help="Verify full Gate G4 pass (guard + Layer 1 + deck_lint + visual_review check)",
    )
    g4_ver.add_argument("deck_dir")
    g4_ver.add_argument("--md", type=Path, default=None)
    g4_ver.add_argument("--json", action="store_true")
    g4_ver.set_defaults(func=_command_g4_verify)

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
    host.use_utf8_stdio()
    raise SystemExit(main())
