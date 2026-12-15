#!/usr/bin/env python3
"""Wave 0 Spike S2 prototype: render an SVG slide with headless Chrome using
repo-local fonts from `.fonts/` via injected `@font-face` rules (zero OS font
installation).

Produces a before (no local fonts -> OS fallback) and after (`@font-face` from
`.fonts/`) PNG pair plus a side-by-side comparison image, and measures pixel
diff to prove headless Chrome actually rendered the repo-local fonts.

Usage:
    .venv/bin/python docs/spikes/snapshot_fonts_proto.py \\
        --svg work/spike/s2-serif-slide.svg \\
        --fonts-dir .fonts \\
        --out-dir docs/spikes/img
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "skill" / "deck-designer" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from engine import find_chrome  # noqa: E402
from snapshot import _inline_svg, _svg_size  # noqa: E402


@dataclass(frozen=True)
class LocalFontFace:
    family: str
    filename: str
    weight: int | str = 400
    style: str = "normal"


DEFAULT_FACES: tuple[LocalFontFace, ...] = (
    LocalFontFace("Inter", "Inter-Regular.ttf", 400, "normal"),
    LocalFontFace("Inter", "Inter-Medium.ttf", 500, "normal"),
    LocalFontFace("Inter", "Inter-Bold.ttf", 700, "normal"),
    LocalFontFace("Inter", "Inter-Black.ttf", 900, "normal"),
    LocalFontFace("Source Serif 4", "SourceSerif4-Regular.ttf", 400, "normal"),
    LocalFontFace("Source Serif 4", "SourceSerif4-Semibold.ttf", 600, "normal"),
    LocalFontFace("Source Serif 4", "SourceSerif4-Bold.ttf", 700, "normal"),
    LocalFontFace("Source Serif 4", "SourceSerif4-It.ttf", 400, "italic"),
    LocalFontFace(
        "Source Serif 4 Display", "SourceSerif4Display-Regular.ttf", 400, "normal"
    ),
    LocalFontFace(
        "Source Serif 4 Display", "SourceSerif4Display-Bold.ttf", 700, "normal"
    ),
    LocalFontFace("Noto Sans SC", "NotoSansSC-Regular.ttf", 400, "normal"),
    LocalFontFace("Noto Sans SC", "NotoSansSC-Medium.ttf", 500, "normal"),
    LocalFontFace("Noto Sans SC", "NotoSansSC-Bold.ttf", 700, "normal"),
    LocalFontFace("Noto Sans SC", "NotoSansSC-Black.ttf", 900, "normal"),
    LocalFontFace("Noto Serif SC", "NotoSerifSC-Regular.ttf", 400, "normal"),
    LocalFontFace("Noto Serif SC", "NotoSerifSC-Medium.ttf", 500, "normal"),
    LocalFontFace("Noto Serif SC", "NotoSerifSC-Bold.ttf", 700, "normal"),
    LocalFontFace("Noto Serif SC", "NotoSerifSC-Black.ttf", 900, "normal"),
    # Also alias Adobe Source Han SC names to the identical Noto SC static TTFs
    LocalFontFace("Source Han Sans SC", "NotoSansSC-Regular.ttf", 400, "normal"),
    LocalFontFace("Source Han Sans SC", "NotoSansSC-Bold.ttf", 700, "normal"),
    LocalFontFace("Source Han Sans SC", "NotoSansSC-Black.ttf", 900, "normal"),
    LocalFontFace("Source Han Serif SC", "NotoSerifSC-Regular.ttf", 400, "normal"),
    LocalFontFace("Source Han Serif SC", "NotoSerifSC-Bold.ttf", 700, "normal"),
    LocalFontFace("Source Han Serif SC", "NotoSerifSC-Black.ttf", 900, "normal"),
)


def build_font_face_css(
    fonts_dir: Path,
    faces: tuple[LocalFontFace, ...] = DEFAULT_FACES,
    *,
    mode: str = "file-uri",
) -> str:
    """Build CSS @font-face rules pointing to repo-local font files.

    mode:
      - 'file-uri': url('file:///abs/path/.fonts/foo.ttf') format('truetype')
      - 'data-uri': inline base64 data URI (slow for 10MB CJK fonts; for fallback test)
    """
    rules: list[str] = []
    for face in faces:
        font_path = (fonts_dir / face.filename).resolve()
        if not font_path.is_file():
            continue
        ext = font_path.suffix.lower()
        fmt = "opentype" if ext == ".otf" else "truetype"
        if mode == "data-uri":
            mime = "font/otf" if ext == ".otf" else "font/ttf"
            b64 = base64.b64encode(font_path.read_bytes()).decode("ascii")
            src = f"url('data:{mime};base64,{b64}') format('{fmt}')"
        else:
            src = f"url('{font_path.as_uri()}') format('{fmt}')"
        rules.append(
            f"@font-face{{"
            f"font-family:'{face.family}';"
            f"font-style:{face.style};"
            f"font-weight:{face.weight};"
            f"font-display:block;"
            f"src:{src};"
            f"}}"
        )
    return "\n".join(rules)


def build_html_wrapper(
    svg_text: str,
    width: int,
    height: int,
    font_css: str = "",
) -> str:
    return (
        "<!doctype html>\n"
        '<html><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<style>\n"
        f"{font_css}\n"
        "html,body{margin:0;padding:0;overflow:hidden;background:#FFFFFF;}"
        f"body>svg{{display:block;width:{width}px;height:{height}px;}}"
        "img{display:block;}"
        "</style></head><body>\n"
        f"{_inline_svg(svg_text)}\n"
        "</body></html>\n"
    )


def render_svg_png(
    chrome: str,
    svg_path: Path,
    png_path: Path,
    *,
    font_css: str = "",
    virtual_time_budget_ms: int = 2000,
    extra_flags: list[str] | None = None,
) -> dict[str, object]:
    width, height = _svg_size(svg_path)
    svg_text = svg_path.read_text(encoding="utf-8")
    png_path.parent.mkdir(parents=True, exist_ok=True)
    if png_path.exists():
        png_path.unlink()

    with tempfile.TemporaryDirectory(prefix="spike-s2-profile-") as profile:
        fd, raw_html = tempfile.mkstemp(
            prefix=f".spike-s2-{svg_path.stem}-",
            suffix=".html",
            dir=svg_path.parent,
        )
        os.close(fd)
        html_path = Path(raw_html)
        try:
            html_path.write_text(
                build_html_wrapper(svg_text, width, height, font_css=font_css),
                encoding="utf-8",
            )
            cmd = [
                chrome,
                "--headless",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                f"--window-size={width},{height}",
                f"--screenshot={png_path.resolve()}",
                f"--user-data-dir={profile}",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-extensions",
                "--disable-background-networking",
                "--allow-file-access-from-files",
                f"--virtual-time-budget={virtual_time_budget_ms}",
            ]
            if extra_flags:
                cmd.extend(extra_flags)
            if sys.platform.startswith("linux"):
                cmd.append("--no-sandbox")
            cmd.append(html_path.as_uri())

            completed = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                check=False,
            )
            if not png_path.is_file() or png_path.stat().st_size == 0:
                raise RuntimeError(
                    f"Chrome failed to render {svg_path}: {completed.stderr[-400:]}"
                )
            with Image.open(png_path) as im:
                rgb = im.convert("RGB")
                if rgb.size != (width, height):
                    rgb = rgb.resize((width, height), Image.Resampling.LANCZOS)
                rgb.save(png_path)
            return {
                "png": str(png_path),
                "size": [width, height],
                "bytes": png_path.stat().st_size,
                "returncode": completed.returncode,
            }
        finally:
            try:
                html_path.unlink()
            except OSError:
                pass


def create_sample_serif_svg(sample_svg: Path, dest_svg: Path) -> Path:
    """Copy a sample slide SVG and swap its font-family to Source Serif 4 +
    Noto Serif SC (思源宋体) so font loading is unmistakably visible vs OS sans
    fallback (Helvetica / PingFang SC).

    NOTE: Font family names containing digits (like 'Source Serif 4') MUST be
    quoted in CSS/SVG font-family lists; otherwise Blink rejects the entire
    font-family declaration as invalid CSS syntax!
    """
    text = sample_svg.read_text(encoding="utf-8")
    updated = re.sub(
        r'font-family="[^"]*"',
        "font-family=\"'Source Serif 4 Display', 'Source Serif 4', 'Noto Serif SC'\"",
        text,
        count=1,
    )
    updated = updated.replace(
        "Segoe UI, Microsoft YaHei",
        "'Source Serif 4', 'Noto Serif SC'",
    )
    dest_svg.parent.mkdir(parents=True, exist_ok=True)
    dest_svg.write_text(updated, encoding="utf-8")
    return dest_svg


def compare_before_after(
    before_png: Path, after_png: Path, out_compare: Path
) -> dict[str, object]:
    with Image.open(before_png) as b_im, Image.open(after_png) as a_im:
        b = b_im.convert("RGB")
        a = a_im.convert("RGB")
        diff = ImageChops.difference(b, a)
        stat = ImageStat.Stat(diff.convert("L"))
        # Count pixels with non-trivial difference (>10 luma)
        hist = diff.convert("L").histogram()
        total_px = b.width * b.height
        changed_px = sum(hist[11:])

        # Build a clean 2-up vertical comparison image for quick visual review
        pad = 24
        label_h = 36
        canvas = Image.new(
            "RGB",
            (b.width + pad * 2, b.height * 2 + pad * 3 + label_h * 2),
            "#1A1D24",
        )
        draw = ImageDraw.Draw(canvas)
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 20)
        except OSError:
            font = ImageFont.load_default()
        draw.text(
            (pad, pad + 6),
            "BEFORE (no @font-face -> OS fallback sans-serif)",
            fill="#F3F4F6",
            font=font,
        )
        canvas.paste(b, (pad, pad + label_h))
        y2 = pad * 2 + label_h + b.height
        draw.text(
            (pad, y2 + 6),
            "AFTER (@font-face file:// .fonts/ -> Source Serif 4 + Noto Serif SC)",
            fill="#6EE7B7",
            font=font,
        )
        canvas.paste(a, (pad, y2 + label_h))
        out_compare.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_compare)

    return {
        "mean_luma_diff": round(stat.mean[0], 3),
        "changed_pixels": changed_px,
        "changed_ratio": round(changed_px / total_px, 4),
        "comparison_png": str(out_compare),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Wave 0 S2 headless Chrome repo-local font rendering prototype"
    )
    parser.add_argument(
        "--source-svg",
        type=Path,
        default=REPO_ROOT / "samples" / "product-launch" / "svg_output" / "01_cover.svg",
    )
    parser.add_argument("--fonts-dir", type=Path, default=REPO_ROOT / ".fonts")
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "docs" / "spikes" / "img")
    parser.add_argument(
        "--mode",
        choices=("file-uri", "data-uri"),
        default="file-uri",
    )
    args = parser.parse_args(argv)

    chrome = find_chrome()
    if not chrome:
        print("ERROR: Google Chrome not found", file=sys.stderr)
        return 1

    work_svg = REPO_ROOT / "work" / "spike" / "s2_cover_serif.svg"
    create_sample_serif_svg(args.source_svg, work_svg)

    before_png = args.out_dir / "s2_before_os_fallback.png"
    after_png = args.out_dir / "s2_after_local_fonts.png"
    compare_png = args.out_dir / "s2_before_after_compare.png"

    font_css = build_font_face_css(args.fonts_dir, mode=args.mode)

    before_info = render_svg_png(chrome, work_svg, before_png, font_css="")
    after_info = render_svg_png(chrome, work_svg, after_png, font_css=font_css)
    diff_info = compare_before_after(before_png, after_png, compare_png)

    print(
        json.dumps(
            {
                "chrome": chrome,
                "mode": args.mode,
                "font_face_rules": font_css.count("@font-face"),
                "before": before_info,
                "after": after_info,
                "diff": diff_info,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
