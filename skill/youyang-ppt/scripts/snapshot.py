#!/usr/bin/env python3
"""Stage 7b headless SVG screenshots and whole-deck contact sheet.

The primary visual-inspection backend is Google Chrome/Chromium in headless
mode. Each canonical SVG is inlined into a zero-margin HTML wrapper placed next
to the SVG, so relative ``<image href="...">`` assets keep resolving. The
browser is forced to a 1x device scale factor so the PNG is exactly the SVG
viewBox size (1280x720 for ppt169).

    python snapshot.py work/my-deck
    python snapshot.py work/my-deck --contact-sheet --json
    python snapshot.py work/my-deck --pptx exports/deck.pptx
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import host  # noqa: E402
from slide_selector import resolve_slide_ids  # noqa: E402

SKILL_DIR = SCRIPTS_DIR.parent
DEFAULT_SIZE = (1280, 720)
CONTACT_COLUMNS = 3


@dataclass
class SnapshotResult:
    """Result shared by the Python API and the CLI."""

    ok: bool
    images: list[Path] = field(default_factory=list)
    contact_sheet: Path | None = None
    backend: str = "none"
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    pptx_images: list[Path] = field(default_factory=list)
    local_fonts_loaded: bool = False
    rendered_slides: list[str] = field(default_factory=list)
    reused_slides: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "images": [str(path) for path in self.images],
            "contact_sheet": (
                str(self.contact_sheet) if self.contact_sheet else None
            ),
            "backend": self.backend,
            "warnings": list(self.warnings),
            "errors": list(self.errors),
            "pptx_images": [str(path) for path in self.pptx_images],
            "local_fonts_loaded": self.local_fonts_loaded,
            "rendered_slides": list(self.rendered_slides),
            "reused_slides": list(self.reused_slides),
        }


def _load_find_chrome():
    try:
        from engine import find_chrome
    except Exception:
        return None
    return find_chrome


def _find_chrome() -> str | None:
    finder = _load_find_chrome()
    return finder() if finder else None


def _svg_size(path: Path) -> tuple[int, int]:
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError):
        return DEFAULT_SIZE
    viewbox = root.get("viewBox")
    if viewbox:
        parts = [
            value
            for value in re.split(r"[\s,]+", viewbox.strip())
            if value
        ]
        if len(parts) == 4:
            try:
                width = float(parts[2])
                height = float(parts[3])
            except ValueError:
                pass
            else:
                if width > 0 and height > 0:
                    return int(round(width)), int(round(height))
    width = root.get("width")
    height = root.get("height")
    try:
        parsed_width = int(round(float(re.sub(r"[^0-9.]", "", width or ""))))
        parsed_height = int(round(float(re.sub(r"[^0-9.]", "", height or ""))))
    except (TypeError, ValueError):
        return DEFAULT_SIZE
    if parsed_width > 0 and parsed_height > 0:
        return parsed_width, parsed_height
    return DEFAULT_SIZE


def _inline_svg(svg_text: str) -> str:
    text = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", svg_text, count=1)
    text = re.sub(r"<!DOCTYPE[^>]*>", "", text, count=1, flags=re.IGNORECASE)
    return text.strip()


GENERIC_CSS_FAMILIES = frozenset(
    {
        "serif",
        "sans-serif",
        "monospace",
        "cursive",
        "fantasy",
        "system-ui",
        "-apple-system",
        "blinkmacsystemfont",
        "ui-serif",
        "ui-sans-serif",
        "ui-monospace",
    }
)


def _quote_font_family_value(value: str) -> str:
    """Quote family names containing spaces or digits so Blink never drops them."""
    parts: list[str] = []
    for raw in value.split(","):
        token = raw.strip()
        if not token:
            continue
        if (token.startswith("'") and token.endswith("'")) or (
            token.startswith('"') and token.endswith('"')
        ):
            parts.append(token)
            continue
        if token.casefold() in GENERIC_CSS_FAMILIES:
            parts.append(token)
            continue
        if re.search(r"[\s0-9]", token):
            escaped = token.replace("\\", "\\\\").replace("'", "\\'")
            parts.append(f"'{escaped}'")
        else:
            parts.append(token)
    return ", ".join(parts)


def _normalize_svg_font_families(svg_text: str) -> str:
    """Normalize SVG font-family attributes in the HTML wrapper copy for Chrome."""
    return re.sub(
        r'font-family="([^"]+)"',
        lambda m: f'font-family="{_quote_font_family_value(m.group(1))}"',
        svg_text,
    )


def _load_local_font_css(
    deck_dir: Path | None,
    *,
    local_fonts: bool = True,
    fonts_dir: Path | str | None = None,
) -> str:
    if not local_fonts:
        return ""
    try:
        from fonts import build_font_face_css
    except Exception:
        return ""
    try:
        return build_font_face_css(deck_dir, fonts_dir=fonts_dir)
    except Exception:
        return ""


def _html_wrapper(
    svg_text: str,
    width: int,
    height: int,
    *,
    font_css: str = "",
) -> str:
    inlined = _inline_svg(svg_text)
    if font_css:
        inlined = _normalize_svg_font_families(inlined)
    font_block = f"{font_css}\n" if font_css else ""
    return (
        "<!doctype html>\n"
        "<html><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        "<style>"
        f"{font_block}"
        "html,body{margin:0;padding:0;overflow:hidden;background:#FFFFFF;}"
        f"body>svg{{display:block;width:{width}px;height:{height}px;}}"
        "img{display:block;}"
        "</style></head><body>\n"
        f"{inlined}\n"
        "</body></html>\n"
    )


def _normalize_png(path: Path, width: int, height: int) -> str | None:
    from PIL import Image, ImageStat

    try:
        with Image.open(path) as image:
            image.load()
            original_size = image.size
            normalized = image.convert("RGB")
            if original_size != (width, height):
                if original_size == (width * 2, height * 2):
                    normalized = normalized.resize(
                        (width, height),
                        Image.Resampling.LANCZOS,
                    )
                elif (
                    original_size[0] >= width
                    and original_size[1] >= height
                ):
                    left = (original_size[0] - width) // 2
                    top = (original_size[1] - height) // 2
                    normalized = normalized.crop(
                        (left, top, left + width, top + height)
                    )
                else:
                    normalized = normalized.resize(
                        (width, height),
                        Image.Resampling.LANCZOS,
                    )
                normalized.save(path)
            else:
                normalized.save(path)
            variance = ImageStat.Stat(normalized.convert("L")).var[0]
            if variance < 1.0:
                return f"{path.name}: rendered image is essentially blank"
    except OSError as exc:
        return f"cannot inspect rendered PNG {path}: {exc}"
    return None


def _chrome_command(
    chrome: str,
    html_path: Path,
    png_path: Path,
    width: int,
    height: int,
    profile_dir: Path,
    *,
    virtual_time_budget_ms: int = 1500,
) -> list[str]:
    command = [
        chrome,
        "--headless",
        "--disable-gpu",
        "--hide-scrollbars",
        "--force-device-scale-factor=1",
        f"--window-size={width},{height}",
        f"--screenshot={png_path}",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--disable-background-networking",
        "--allow-file-access-from-files",
        f"--virtual-time-budget={virtual_time_budget_ms}",
    ]
    if sys.platform.startswith("linux"):
        command.append("--no-sandbox")
    command.append(html_path.as_uri())
    return command


RENDER_ATTEMPTS = 3


def _render_svg_with_chrome(
    chrome: str,
    svg_path: Path,
    output_path: Path,
    width: int,
    height: int,
    profile_dir: Path,
    warnings: list[str],
    errors: list[str],
    *,
    font_css: str = "",
) -> Path | None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()
    wrapper_path: Path | None = None
    try:
        svg_text = svg_path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"cannot read {svg_path}: {exc}")
        return None
    try:
        descriptor, raw_path = tempfile.mkstemp(
            prefix=f".snapshot-{svg_path.stem}-",
            suffix=".html",
            dir=svg_path.parent,
        )
        os.close(descriptor)
        wrapper_path = Path(raw_path)
        wrapper_path.write_text(
            _html_wrapper(svg_text, width, height, font_css=font_css),
            encoding="utf-8",
        )
        command = _chrome_command(
            chrome,
            wrapper_path,
            output_path.resolve(),
            width,
            height,
            profile_dir,
            virtual_time_budget_ms=2000 if font_css else 1500,
        )
        # Chrome sometimes dies while starting when the computer is busy; the same page then renders on the next try.
        for attempt in range(1, RENDER_ATTEMPTS + 1):
            try:
                completed = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=60,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                errors.append(f"Chrome timed out while rendering {svg_path.name}")
                return None
            except OSError as exc:
                errors.append(f"cannot start Chrome for {svg_path.name}: {exc}")
                return None
            else:
                if output_path.is_file() and output_path.stat().st_size > 0:
                    break
                detail = (completed.stderr or completed.stdout).strip()
                problem = f"Chrome did not produce a PNG for {svg_path.name}" + (f": {detail[-400:]}" if detail else "")
            output_path.unlink(missing_ok=True)
            if attempt == RENDER_ATTEMPTS:
                errors.append(problem)
                return None
            time.sleep(attempt)
        if attempt > 1:
            warnings.append(f"{svg_path.name} needed {attempt} tries to render")
        warning = _normalize_png(output_path, width, height)
        if warning:
            warnings.append(warning)
        if completed.returncode != 0:
            warnings.append(
                f"Chrome exited {completed.returncode} for {svg_path.name}, "
                "but a PNG was produced"
            )
        return output_path
    finally:
        if wrapper_path is not None:
            try:
                wrapper_path.unlink()
            except OSError:
                pass


def _font(size: int, bold: bool = False):
    from PIL import ImageFont

    candidates = (
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial.ttf",
        *host.windows_fonts("arial.ttf"),
    )
    for candidate in candidates:
        if not Path(candidate).is_file():
            continue
        try:
            return ImageFont.truetype(candidate, size=size)
        except (OSError, ValueError):
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _compose_contact_sheet(images: list[Path], output_path: Path) -> Path:
    from PIL import Image, ImageDraw

    columns = min(CONTACT_COLUMNS, max(1, len(images)))
    rows = int(math.ceil(len(images) / columns))
    thumb_width = 400
    thumb_height = 225
    card_padding = 14
    label_height = 34
    gap = 20
    margin = 28
    title_height = 62
    card_width = thumb_width + card_padding * 2
    card_height = thumb_height + card_padding * 2 + label_height
    sheet_width = margin * 2 + columns * card_width + (columns - 1) * gap
    sheet_height = (
        title_height
        + margin
        + rows * card_height
        + (rows - 1) * gap
        + margin
    )

    background = "#EDEDE8"
    sheet = Image.new("RGB", (sheet_width, sheet_height), background)
    draw = ImageDraw.Draw(sheet)
    title_font = _font(24, bold=True)
    subtitle_font = _font(14)
    label_font = _font(14)
    draw.text(
        (margin, 18),
        "Deck Contact Sheet",
        fill="#1D1D1B",
        font=title_font,
    )
    draw.text(
        (margin + 228, 26),
        f"{len(images)} page(s) · inspect rhythm, alignment and contrast",
        fill="#6B6B63",
        font=subtitle_font,
    )

    for index, image_path in enumerate(images):
        column = index % columns
        row = index // columns
        left = margin + column * (card_width + gap)
        top = title_height + row * (card_height + gap)
        draw.rounded_rectangle(
            (left, top, left + card_width, top + card_height),
            radius=10,
            fill="#FFFFFF",
            outline="#D7D7D0",
            width=1,
        )
        try:
            with Image.open(image_path) as image:
                thumbnail = image.convert("RGB").resize(
                    (thumb_width, thumb_height),
                    Image.Resampling.LANCZOS,
                )
                sheet.paste(
                    thumbnail,
                    (left + card_padding, top + card_padding),
                )
        except OSError:
            draw.rectangle(
                (
                    left + card_padding,
                    top + card_padding,
                    left + card_padding + thumb_width,
                    top + card_padding + thumb_height,
                ),
                fill="#F2F2EE",
            )
            draw.text(
                (left + card_padding + 12, top + card_padding + 100),
                "preview unavailable",
                fill="#9A9A92",
                font=label_font,
            )
        draw.text(
            (left + card_padding, top + card_padding + thumb_height + 9),
            f"{index + 1:02d}  {image_path.stem}",
            fill="#3E3E39",
            font=label_font,
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output_path, "PNG")
    return output_path


def _find_soffice() -> str | None:
    configured = shutil.which("soffice")
    if configured:
        return configured
    for candidate in (
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        "/usr/bin/soffice",
        "/usr/local/bin/soffice",
    ):
        if Path(candidate).is_file():
            return candidate
    # soffice.com waits for the conversion to finish; soffice.exe may return early.
    return host.installed_program(
        "LibreOffice/program/soffice.com",
        "LibreOffice/program/soffice.exe",
    )


def _render_pptx_fallback(
    pptx_path: Path,
    output_dir: Path,
    warnings: list[str],
    errors: list[str],
) -> list[Path]:
    soffice = _find_soffice()
    if not soffice:
        warnings.append(
            "LibreOffice not installed; skipped PPTX fallback rendering"
        )
        return []
    if not pptx_path.is_file():
        errors.append(f"PPTX fallback source not found: {pptx_path}")
        return []
    rendered: list[Path] = []
    with tempfile.TemporaryDirectory(prefix="deck-snapshot-pptx-") as temporary:
        temp_dir = Path(temporary)
        try:
            completed = subprocess.run(
                [
                    soffice,
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(temp_dir),
                    str(pptx_path),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=240,
                check=False,
            )
        except (subprocess.TimeoutExpired, OSError) as exc:
            warnings.append(f"LibreOffice PPTX conversion failed: {exc}")
            return []
        pdf_files = sorted(temp_dir.glob("*.pdf"))
        if completed.returncode != 0 or not pdf_files:
            detail = (completed.stderr or completed.stdout).strip()
            warnings.append(
                "LibreOffice PPTX conversion failed"
                + (f": {detail[-400:]}" if detail else "")
            )
            return []

        try:
            import fitz
        except Exception as exc:  # pragma: no cover - depends on host
            warnings.append(f"PyMuPDF unavailable; skipped PPTX page rendering: {exc}")
            return []

        pptx_dir = output_dir / "pptx"
        pptx_dir.mkdir(parents=True, exist_ok=True)
        try:
            document = fitz.open(str(pdf_files[0]))
        except Exception as exc:
            warnings.append(f"cannot open converted PDF: {exc}")
            return []
        try:
            for page_index, page in enumerate(document, start=1):
                page_width = page.rect.width or 1280
                zoom = 1280.0 / page_width
                pixmap = page.get_pixmap(
                    matrix=fitz.Matrix(zoom, zoom),
                    alpha=False,
                )
                image_path = pptx_dir / f"page-{page_index:02d}.png"
                pixmap.save(str(image_path))
                rendered.append(image_path)
        finally:
            document.close()
    return rendered


def _resolve_deck_relative(deck: Path, value: Path | str) -> Path:
    path = Path(value).expanduser()
    if path.is_absolute():
        return path.resolve()
    cwd_candidate = (Path.cwd() / path).resolve()
    if cwd_candidate == deck or deck in cwd_candidate.parents:
        return cwd_candidate
    return (deck / path).resolve()


def render_snapshots(
    deck_dir: Path | str,
    *,
    output_dir: Path | str | None = None,
    contact_sheet: bool = False,
    pptx_path: Path | str | None = None,
    local_fonts: bool = True,
    fonts_dir: Path | str | None = None,
    slides: str | Sequence[str] | None = None,
) -> SnapshotResult:
    """Render SVG pages to PNG and optionally build a contact sheet."""

    deck = Path(deck_dir).expanduser().resolve()
    result = SnapshotResult(ok=False)
    if not deck.is_dir():
        result.errors.append(f"deck directory does not exist: {deck}")
        return result
    svg_dir = deck / "svg_output"
    svg_files = (
        sorted(path for path in svg_dir.glob("*.svg") if path.is_file())
        if svg_dir.is_dir()
        else []
    )
    if not svg_files:
        result.errors.append(f"no SVG pages found in {svg_dir}")

    selected_set: set[str] | None = None
    if slides is not None and svg_files:
        try:
            selected_ids = resolve_slide_ids([path.stem for path in svg_files], slides)
            selected_set = set(selected_ids)
        except ValueError as exc:
            result.errors.append(str(exc))
            return result

    snapshots_dir = (
        _resolve_deck_relative(deck, output_dir)
        if output_dir is not None
        else deck / "snapshots"
    )
    snapshots_dir.mkdir(parents=True, exist_ok=True)

    font_css = _load_local_font_css(
        deck,
        local_fonts=local_fonts,
        fonts_dir=fonts_dir,
    )
    result.local_fonts_loaded = bool(font_css)

    if svg_files:
        if selected_set is None:
            to_render = list(svg_files)
        else:
            to_render = [
                svg_path
                for svg_path in svg_files
                if svg_path.stem in selected_set
                or (
                    contact_sheet
                    and not (snapshots_dir / f"{svg_path.stem}.png").is_file()
                )
            ]
    else:
        to_render = []

    chrome = _find_chrome() if to_render else None
    if to_render and not chrome:
        result.errors.append(
            "Chrome/Chromium not found; cannot render SVG snapshots. "
            "Install Chrome or set CHROME_BIN."
        )
    if chrome and to_render:
        # Chrome's helpers can hold the profile for a moment after exit, and Windows
        # refuses to delete open files; a leftover temp folder must not fail the run.
        with tempfile.TemporaryDirectory(
            prefix="deck-snapshot-profile-",
            ignore_cleanup_errors=host.is_windows(),
        ) as profile:
            profile_dir = Path(profile)
            for svg_path in svg_files:
                output_path = snapshots_dir / f"{svg_path.stem}.png"
                is_selected = selected_set is None or svg_path.stem in selected_set
                if is_selected:
                    width, height = _svg_size(svg_path)
                    rendered = _render_svg_with_chrome(
                        chrome,
                        svg_path,
                        output_path,
                        width,
                        height,
                        profile_dir,
                        result.warnings,
                        result.errors,
                        font_css=font_css,
                    )
                    if rendered is not None:
                        result.images.append(rendered)
                        result.rendered_slides.append(svg_path.stem)
                elif contact_sheet:
                    if output_path.is_file():
                        result.images.append(output_path)
                        result.reused_slides.append(svg_path.stem)
                    else:
                        result.warnings.append(
                            f"missing cached snapshot for {svg_path.stem}; "
                            "rendering so contact sheet is complete"
                        )
                        width, height = _svg_size(svg_path)
                        rendered = _render_svg_with_chrome(
                            chrome,
                            svg_path,
                            output_path,
                            width,
                            height,
                            profile_dir,
                            result.warnings,
                            result.errors,
                            font_css=font_css,
                        )
                        if rendered is not None:
                            result.images.append(rendered)
                            result.rendered_slides.append(svg_path.stem)
                elif output_path.is_file():
                    result.reused_slides.append(svg_path.stem)

    if pptx_path is not None:
        source = _resolve_deck_relative(deck, pptx_path)
        result.pptx_images.extend(
            _render_pptx_fallback(
                source,
                snapshots_dir,
                result.warnings,
                result.errors,
            )
        )

    if contact_sheet and result.images:
        sheet_path = snapshots_dir / "contact_sheet.png"
        try:
            result.contact_sheet = _compose_contact_sheet(
                result.images,
                sheet_path,
            )
        except OSError as exc:
            result.errors.append(f"cannot create contact sheet: {exc}")

    if result.images and result.pptx_images:
        result.backend = "chrome+libreoffice"
    elif result.images:
        result.backend = "chrome"
    elif result.pptx_images:
        result.backend = "libreoffice"
    elif chrome:
        result.backend = "chrome"
    else:
        result.backend = "none"

    svg_ok = bool(result.images) or not svg_files
    pptx_ok = pptx_path is None or not result.errors
    result.ok = svg_ok and pptx_ok and not result.errors
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Stage 7b headless SVG screenshots and contact sheet."
    )
    parser.add_argument("deck_dir", type=Path, help="Deck working directory")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help=(
            "Snapshot directory; relative paths resolve inside deck_dir "
            "(default: <deck_dir>/snapshots)"
        ),
    )
    parser.add_argument(
        "--contact-sheet",
        action="store_true",
        help="Compose <snapshots_dir>/contact_sheet.png from rendered pages",
    )
    parser.add_argument(
        "--pptx",
        type=Path,
        default=None,
        help=(
            "Optional PPTX fallback rendered through LibreOffice + PyMuPDF; "
            "relative paths resolve inside deck_dir"
        ),
    )
    parser.add_argument(
        "--no-local-fonts",
        action="store_true",
        help="Disable @font-face injection from local .fonts/ directory",
    )
    parser.add_argument(
        "--fonts-dir",
        type=Path,
        default=None,
        help="Optional override for the local fonts directory (default: <repo>/.fonts)",
    )
    parser.add_argument(
        "--slides",
        default=None,
        help=(
            "Only re-render selected slides (e.g. '03,05' or '2-4' or '03_impact'); "
            "with --contact-sheet, reuses cached PNGs for unselected slides"
        ),
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print a machine-readable SnapshotResult",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    result = render_snapshots(
        args.deck_dir,
        output_dir=args.output,
        contact_sheet=args.contact_sheet,
        pptx_path=args.pptx,
        local_fonts=not args.no_local_fonts,
        fonts_dir=args.fonts_dir,
        slides=args.slides,
    )
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(f"Snapshot backend: {result.backend}")
        for image in result.images:
            print(f"PNG: {image}")
        if result.contact_sheet:
            print(f"Contact sheet: {result.contact_sheet}")
        for image in result.pptx_images:
            print(f"PPTX PNG: {image}")
        for warning in result.warnings:
            print(f"WARNING: {warning}")
        for error in result.errors:
            print(f"ERROR: {error}")
        print(f"RESULT: {'OK' if result.ok else 'FAIL'}")
    return 0 if result.ok else 1


if __name__ == "__main__":
    host.use_utf8_stdio()
    raise SystemExit(main())
