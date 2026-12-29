#!/usr/bin/env python3
"""Font resolution, W3C EOT 2.2 PPTX subset embedding, bundling, and @font-face CSS.

Design-layer typography runtime for ``skill/deck-designer``. Operates strictly on
the exported ``.pptx`` and local ``.fonts/`` directory without ever modifying
``vendor/ppt-master/``.

CLI usage:
    python fonts.py resolve <deck_dir_or_style_json> [--fonts-dir .fonts] [--json]
    python fonts.py embed <pptx_path> --deck <deck_dir> [--bundle] [-o out.pptx]
    python fonts.py css <deck_dir> [--fonts-dir .fonts]
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import zipfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

SKILL_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_DIR.parents[1]
DEFAULT_LOCK_PATH = REPO_ROOT / "fonts.lock.json"
DEFAULT_FONTS_DIR = REPO_ROOT / ".fonts"

CHART_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
PML_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
DML_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"

FONT_REL_TYPE = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/font"
)
FONT_CONTENT_TYPE = "application/x-fontdata"

EOT_VERSION_22 = 0x00020002
EOT_MAGIC = 0x504C
EOT_FLAG_TTEMBED_SUBSET = 0x00000001
EOT_ROOTSTRING_CS_XORKEY = 0x50475342
EOT_FIXED_FMT = "<4I10sBBIHH4I2II4I"

ET.register_namespace("c", CHART_NS)
ET.register_namespace("p", PML_NS)
ET.register_namespace("a", DML_NS)
ET.register_namespace("r", REL_NS)


def _parse(xml: bytes | str) -> ET.Element:
    """Read a part and remember its prefixes. ``mc:Choice Requires="p159"`` names one in its text: written back as ``ns4``, a slide
    with a Morph is a file PowerPoint refuses to open."""
    text = xml if isinstance(xml, str) else xml.decode("utf-8", "ignore")
    for prefix, uri in re.findall(r"""\bxmlns:([\w.-]+)=["']([^"']+)["']""", text):
        if not re.fullmatch(r"ns\d+", prefix):
            ET.register_namespace(prefix, uri)
    return ET.fromstring(xml)

# Canonical family aliases (bidirectional mapping into local OFL families)
FAMILY_ALIASES: dict[str, str] = {
    "inter": "Inter",
    "inter display": "Inter",
    "source serif 4": "Source Serif 4",
    "source serif 4 display": "Source Serif 4",
    "source serif pro": "Source Serif 4",
    "noto sans sc": "Noto Sans SC",
    "noto sans cjk sc": "Noto Sans SC",
    "source han sans sc": "Noto Sans SC",
    "source han sans cn": "Noto Sans SC",
    "思源黑体": "Noto Sans SC",
    "思源黑体 sc": "Noto Sans SC",
    "思源黑体 cn": "Noto Sans SC",
    "noto serif sc": "Noto Serif SC",
    "noto serif cjk sc": "Noto Serif SC",
    "source han serif sc": "Noto Serif SC",
    "source han serif cn": "Noto Serif SC",
    "思源宋体": "Noto Serif SC",
    "思源宋体 sc": "Noto Serif SC",
    "思源宋体 cn": "Noto Serif SC",
    "lxgw wenkai lite": "LXGW WenKai Lite",
    "lxgw wenkai": "LXGW WenKai Lite",
    "霞鹜文楷 轻便版": "LXGW WenKai Lite",
    "霞鹜文楷": "LXGW WenKai Lite",
    "smiley sans oblique": "Smiley Sans Oblique",
    "smiley sans": "Smiley Sans Oblique",
    "得意黑": "Smiley Sans Oblique",
}

# CSS aliases emitted alongside canonical family names so SVGs using either
# Adobe Source Han or Google Noto names render identically in headless Chrome.
CANONICAL_CSS_ALIASES: dict[str, tuple[str, ...]] = {
    "Inter": ("Inter Display",),
    "Source Serif 4": ("Source Serif 4 Display",),
    "Noto Sans SC": (
        "Source Han Sans SC",
        "Source Han Sans CN",
        "Noto Sans CJK SC",
        "思源黑体 SC",
        "思源黑体",
    ),
    "Noto Serif SC": (
        "Source Han Serif SC",
        "Source Han Serif CN",
        "Noto Serif CJK SC",
        "思源宋体 SC",
        "思源宋体",
    ),
    "LXGW WenKai Lite": ("LXGW WenKai", "霞鹜文楷 轻便版", "霞鹜文楷"),
    "Smiley Sans Oblique": ("Smiley Sans", "得意黑"),
}

# The read-only engine does not know these faces are Chinese: on its own it would set their Han
# characters in SimSun or YaHei. Each has a face the engine does know; it carries the text through
# the export, is renamed back here, and is the closest look where the embedded font cannot load.
CJK_STAND_INS = {"LXGW WenKai Lite": "KaiTi", "Smiley Sans Oblique": "SimHei"}

CJK_FAMILIES = frozenset({"Noto Sans SC", "Noto Serif SC", *CJK_STAND_INS})
SERIF_CJK_FAMILIES = frozenset({"Noto Serif SC"})
SANS_CJK_FAMILIES = frozenset({"Noto Sans SC"})
SERIF_LATIN_FAMILIES = frozenset({"Source Serif 4"})
SANS_LATIN_FAMILIES = frozenset({"Inter"})

# Built-in fallback catalog mirroring fonts.lock.json (used if lockfile is absent)
BUILTIN_CATALOG: tuple[dict[str, Any], ...] = (
    {"file": "Inter-Regular.ttf", "family": "Inter", "typeface": "Inter", "slot": "regular", "weight": 400, "style": "normal"},
    {"file": "Inter-Medium.ttf", "family": "Inter", "typeface": "Inter Medium", "slot": "regular", "weight": 500, "style": "normal"},
    {"file": "Inter-Bold.ttf", "family": "Inter", "typeface": "Inter", "slot": "bold", "weight": 700, "style": "normal"},
    {"file": "Inter-Black.ttf", "family": "Inter", "typeface": "Inter Black", "slot": "regular", "weight": 900, "style": "normal"},
    {"file": "SourceSerif4-Regular.ttf", "family": "Source Serif 4", "typeface": "Source Serif 4", "slot": "regular", "weight": 400, "style": "normal"},
    {"file": "SourceSerif4-Semibold.ttf", "family": "Source Serif 4", "typeface": "Source Serif 4 Semibold", "slot": "regular", "weight": 600, "style": "normal"},
    {"file": "SourceSerif4-Bold.ttf", "family": "Source Serif 4", "typeface": "Source Serif 4", "slot": "bold", "weight": 700, "style": "normal"},
    {"file": "SourceSerif4-It.ttf", "family": "Source Serif 4", "typeface": "Source Serif 4", "slot": "italic", "weight": 400, "style": "italic"},
    {"file": "NotoSansSC-Regular.ttf", "family": "Noto Sans SC", "typeface": "Noto Sans SC", "slot": "regular", "weight": 400, "style": "normal"},
    {"file": "NotoSansSC-Medium.ttf", "family": "Noto Sans SC", "typeface": "Noto Sans SC Medium", "slot": "regular", "weight": 500, "style": "normal"},
    {"file": "NotoSansSC-Bold.ttf", "family": "Noto Sans SC", "typeface": "Noto Sans SC", "slot": "bold", "weight": 700, "style": "normal"},
    {"file": "NotoSansSC-Black.ttf", "family": "Noto Sans SC", "typeface": "Noto Sans SC Black", "slot": "regular", "weight": 900, "style": "normal"},
    {"file": "NotoSerifSC-Regular.ttf", "family": "Noto Serif SC", "typeface": "Noto Serif SC", "slot": "regular", "weight": 400, "style": "normal"},
    {"file": "NotoSerifSC-Bold.ttf", "family": "Noto Serif SC", "typeface": "Noto Serif SC", "slot": "bold", "weight": 700, "style": "normal"},
    {"file": "NotoSerifSC-Black.ttf", "family": "Noto Serif SC", "typeface": "Noto Serif SC Black", "slot": "regular", "weight": 900, "style": "normal"},
    {"file": "LXGWWenKaiLite-Regular.ttf", "family": "LXGW WenKai Lite", "typeface": "LXGW WenKai Lite", "slot": "regular", "weight": 400, "style": "normal"},
    {"file": "LXGWWenKaiLite-Medium.ttf", "family": "LXGW WenKai Lite", "typeface": "LXGW WenKai Lite Medium", "slot": "regular", "weight": 500, "style": "normal"},
    {"file": "SmileySans-Oblique.ttf", "family": "Smiley Sans Oblique", "typeface": "Smiley Sans Oblique", "slot": "regular", "weight": 400, "style": "normal"},
)

WEIGHT_NAME_MAP: dict[str, int] = {
    "thin": 100,
    "extralight": 200,
    "ultralight": 200,
    "light": 300,
    "normal": 400,
    "regular": 400,
    "medium": 500,
    "semibold": 600,
    "demibold": 600,
    "bold": 700,
    "extrabold": 800,
    "ultrabold": 800,
    "black": 900,
    "heavy": 900,
}

OFL_LICENSE_TEXT = """\
Bundled Font Copyright Notices (SIL Open Font License 1.1)
==========================================================

- Inter: Copyright 2016 The Inter Project Authors (https://github.com/rsms/inter)
- Source Serif 4: Copyright 2014-2023 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'.
- Noto Sans SC: Copyright 2014-2021 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'.
- Noto Serif SC: Copyright 2017-2024 Adobe (http://www.adobe.com/).
- LXGW WenKai Lite: Copyright 2021-2026 LXGW (https://github.com/lxgw/LxgwWenKai-Lite), with Reserved Font Name '霞鹜', '霞鶩', '落霞孤鹜', '落霞孤鶩' and 'LXGW'.
  Copyright 2020 The Klee Project Authors (https://github.com/fontworks-fonts/Klee)
- Smiley Sans: Copyright 2022-2024 atelierAnchor (https://atelier-anchor.com), with Reserved Font Name 'Smiley' and '得意黑'.

------------------------------------------------------------------------------
SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
------------------------------------------------------------------------------

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide
development of collaborative font projects, to support the font creation
efforts of academic and linguistic communities, and to provide a free and
open framework in which fonts may be shared and improved in partnership
with others.

The OFL allows the licensed fonts to be used, studied, modified and
redistributed freely as long as they are not sold by themselves. The
fonts, including any derivative works, can be bundled, embedded,
redistributed and/or sold with any software provided that any reserved
names are not used by derivative works. The fonts and derivatives,
however, cannot be released under any other type of license. The
requirement for fonts to remain under this license does not apply
to any document created using the fonts or their derivatives.

DEFINITIONS
"Font Software" refers to the set of files released by the Copyright
Holder(s) under this license and clearly marked as such. This may
include source files, build scripts and documentation.

"Reserved Font Name" refers to any names specified as such after the
copyright statement(s).

"Original Version" refers to the collection of Font Software components as
distributed by the Copyright Holder(s).

"Modified Version" refers to any derivative made by adding to, deleting,
or substituting -- in part or in whole -- any of the components of the
Original Version, by changing formats or by porting the Font Software to a
new environment.

"Author" refers to any designer, engineer, contributor, technical
writer or other person who created or contributed to the Font Software.

PERMISSION & CONDITIONS
Permission is hereby granted, free of charge, to any person obtaining
a copy of the Font Software, to use, study, copy, merge, embed, modify,
redistribute, and sell modified and unmodified copies of the Font
Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components,
in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled,
redistributed and/or sold with any software, provided that each copy
contains the above copyright notice and this license. These can be
included either as stand-alone text files, human-readable headers or
in the appropriate machine-readable metadata fields within text or
binary files as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font
Name(s) unless explicit written permission is granted by the Copyright
Holder. This restriction only applies to the primary font name as
specified to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font
Software shall not be used to endorse or promote products derived from
the Font Software without specific prior written permission.

5) The Font Software, modified or unmodified, in part or in whole,
must be distributed using this license, and may not be distributed under
any other license. The requirement for fonts to remain under this
license does not apply to any document created using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions are
not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
OF COPYRIGHT, PATENT, TRADE MARK, OR OTHER RIGHT. IN NO EVENT SHALL THE
COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
INCLUDING ANY ACTION IN CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT
OF OR IN CONNECTION WITH THE FONT SOFTWARE OR THE USE OR OTHER DEALINGS
IN THE FONT SOFTWARE.
"""


@dataclass(frozen=True)
class FontAsset:
    """One local static font file mapped to its OOXML / CSS metadata."""

    family: str
    typeface: str
    slot: str  # regular | bold | italic | boldItalic
    weight: int
    style: str  # normal | italic
    path: Path
    script: str = "latin"  # latin | cjk
    requested_family: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "typeface": self.typeface,
            "slot": self.slot,
            "weight": self.weight,
            "style": self.style,
            "path": str(self.path),
            "file": self.path.name,
            "script": self.script,
            "requested_family": self.requested_family or self.family,
        }


@dataclass
class FontResolution:
    """Result of resolving a style or deck against local font files."""

    fonts_dir: Path
    available: bool
    fonts: list[FontAsset] = field(default_factory=list)
    latin_family: str | None = None
    cjk_family: str | None = None
    heading_latin_family: str | None = None
    heading_cjk_family: str | None = None
    requested_families: list[str] = field(default_factory=list)
    missing_families: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "fonts_dir": str(self.fonts_dir),
            "available": self.available,
            "latin_family": self.latin_family,
            "cjk_family": self.cjk_family,
            "heading_latin_family": self.heading_latin_family,
            "heading_cjk_family": self.heading_cjk_family,
            "requested_families": list(self.requested_families),
            "missing_families": list(self.missing_families),
            "fonts": [asset.to_dict() for asset in self.fonts],
        }


@dataclass
class EmbeddedPartReport:
    typeface: str
    slot: str
    source_file: str
    outline_format: str
    source_bytes: int
    subset_font_bytes: int
    eot_bytes: int
    zip_compressed_bytes: int
    glyphs_before: int
    glyphs_after: int
    part_name: str
    rel_id: str


def default_fonts_dir(fonts_dir: Path | str | None = None) -> Path:
    """Resolve the local font directory (arg > env > repo default)."""
    if fonts_dir is not None:
        return Path(fonts_dir).expanduser().resolve()
    env_dir = os.environ.get("DECK_DESIGNER_FONTS_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return DEFAULT_FONTS_DIR.resolve()


def canonicalize_family(name: str) -> str:
    """Normalize a font family name and apply known OFL aliases."""
    cleaned = name.strip().strip("'\"")
    if not cleaned:
        return ""
    key = re.sub(r"\s+", " ", cleaned).casefold()
    if key in FAMILY_ALIASES:
        return FAMILY_ALIASES[key]
    # Handle explicit weight suffixes like "Noto Sans SC Black" or "Source Han Sans SC Heavy"
    for suffix in (" black", " heavy", " bold", " semibold", " medium", " regular"):
        if key.endswith(suffix):
            base = key[: -len(suffix)].strip()
            if base in FAMILY_ALIASES:
                return FAMILY_ALIASES[base]
    return cleaned


def _parse_family_list(raw: Any) -> list[str]:
    """Extract ordered family names from a CSS stack string or list."""
    if raw is None:
        return []
    items: list[str] = []
    if isinstance(raw, str):
        parts = raw.split(",")
    elif isinstance(raw, (list, tuple)):
        parts = []
        for entry in raw:
            if isinstance(entry, str):
                parts.extend(entry.split(","))
    else:
        return []
    for part in parts:
        cleaned = part.strip().strip("'\"")
        if cleaned and cleaned.casefold() not in {
            "sans-serif",
            "serif",
            "monospace",
            "system-ui",
            "-apple-system",
            "blinkmacsystemfont",
        }:
            items.append(cleaned)
    return items


def _parse_weight(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value if 100 <= value <= 950 else None
    if isinstance(value, float):
        iv = int(round(value))
        return iv if 100 <= iv <= 950 else None
    if isinstance(value, str):
        stripped = value.strip().casefold()
        if stripped in WEIGHT_NAME_MAP:
            return WEIGHT_NAME_MAP[stripped]
        if stripped.isdigit():
            iv = int(stripped)
            return iv if 100 <= iv <= 950 else None
    return None


def _load_catalog(lock_path: Path | None = None) -> list[dict[str, Any]]:
    path = lock_path or DEFAULT_LOCK_PATH
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            fonts = data.get("fonts")
            if isinstance(fonts, list) and fonts:
                return fonts
        except (OSError, json.JSONDecodeError):
            pass
    return [dict(item) for item in BUILTIN_CATALOG]


def _is_cjk_family(canonical_family: str) -> bool:
    return canonical_family in CJK_FAMILIES or any(
        token in canonical_family.casefold()
        for token in (" sc", " cn", " cjk", "han ", "yahei", "simsun", "黑体", "宋体")
    )


def _discover_local_catalog(
    fonts_dir: Path,
    *,
    lock_path: Path | None = None,
) -> list[FontAsset]:
    """Return all available local FontAssets in fonts_dir."""
    if not fonts_dir.is_dir():
        return []
    assets: list[FontAsset] = []
    seen_files: set[str] = set()
    for entry in _load_catalog(lock_path):
        filename = str(entry.get("file", "")).strip()
        if not filename:
            continue
        candidate = (fonts_dir / filename).resolve()
        if not candidate.is_file():
            continue
        family = str(entry.get("family", "")).strip()
        typeface = str(entry.get("typeface") or family).strip()
        slot = str(entry.get("slot") or "regular").strip()
        weight = _parse_weight(entry.get("weight")) or 400
        style = str(entry.get("style") or "normal").strip()
        assets.append(
            FontAsset(
                family=family,
                typeface=typeface,
                slot=slot,
                weight=weight,
                style=style,
                path=candidate,
                script="cjk" if _is_cjk_family(family) else "latin",
            )
        )
        seen_files.add(candidate.name)

    # Also inspect any extra .ttf/.otf files in fonts_dir (useful for custom/test fixtures)
    for font_file in sorted(fonts_dir.iterdir()):
        if not font_file.is_file() or font_file.name in seen_files:
            continue
        if font_file.suffix.lower() not in {".ttf", ".otf"}:
            continue
        meta = _inspect_ttf_basic(font_file)
        if meta is None:
            continue
        assets.append(
            FontAsset(
                family=meta["family"],
                typeface=meta["typeface"],
                slot=meta["slot"],
                weight=meta["weight"],
                style=meta["style"],
                path=font_file.resolve(),
                script="cjk" if _is_cjk_family(meta["family"]) else "latin",
            )
        )
    return assets


def _inspect_ttf_basic(font_path: Path) -> dict[str, Any] | None:
    """Read minimal family/weight/style metadata from an arbitrary TTF/OTF."""
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        return None
    try:
        tt = TTFont(font_path, lazy=True)
    except Exception:
        return None
    try:
        name_tbl = tt["name"]
        os2 = tt["OS/2"] if "OS/2" in tt else None
        id1 = (name_tbl.getDebugName(1) or font_path.stem).strip()
        id2 = (name_tbl.getDebugName(2) or "Regular").strip()
        id16 = (name_tbl.getDebugName(16) or "").strip()
        family = canonicalize_family(id16 or id1)
        weight = int(os2.usWeightClass) if os2 is not None else 400
        is_italic = bool(os2.fsSelection & 0x01) if os2 is not None else ("italic" in id2.casefold())
        style = "italic" if is_italic else "normal"
        sub = id2.casefold()
        if "bold" in sub and "italic" in sub:
            slot = "boldItalic"
        elif "bold" in sub:
            slot = "bold"
        elif "italic" in sub:
            slot = "italic"
        else:
            slot = "regular"
        return {
            "family": family,
            "typeface": id1,
            "slot": slot,
            "weight": weight,
            "style": style,
        }
    finally:
        tt.close()


def _extract_style_requests(
    style: dict[str, Any],
) -> tuple[list[tuple[str, str]], dict[str, set[int]], bool, dict[str, str]]:
    """Extract requested families, weights per canonical family, italic flag, and role map.

    Supports both M9 ``type.roles`` (display/heading/body/numeric/caption) and
    legacy ``type.latin`` / ``type.cjk`` / ``type.display`` / ``type.mono``.
    """
    type_spec = style.get("type") if isinstance(style, dict) else None
    if not isinstance(type_spec, dict):
        return [], {}, False, {}

    requested: list[tuple[str, str]] = []  # (raw_name, canonical_name)
    weights_by_family: dict[str, set[int]] = {}
    want_italic = False
    role_primaries: dict[str, str] = {}

    def record(raw_name: str, weight: int | None = None, role_key: str | None = None) -> None:
        nonlocal want_italic
        canon = canonicalize_family(raw_name)
        if not canon:
            return
        if all(c != canon for _, c in requested):
            requested.append((raw_name, canon))
        weights_by_family.setdefault(canon, {400, 700})
        if weight is not None:
            weights_by_family[canon].add(weight)
        # Check explicit suffix weight like "Noto Sans SC Black" or "Inter Medium"
        low = raw_name.casefold()
        for wname, wval in WEIGHT_NAME_MAP.items():
            if low.endswith(f" {wname}"):
                weights_by_family[canon].add(wval)
        if role_key:
            script = "cjk" if _is_cjk_family(canon) else "latin"
            role_primaries.setdefault(f"{role_key}_{script}", canon)

    # 1. M9 role-based schema: type.roles.{display, heading, body, numeric, caption, ...}
    roles = type_spec.get("roles")
    if isinstance(roles, dict):
        for role_name, role_val in roles.items():
            if isinstance(role_val, str):
                for fam in _parse_family_list(role_val):
                    record(fam, role_key=role_name)
            elif isinstance(role_val, dict):
                w = _parse_weight(role_val.get("weight") or role_val.get("font_weight"))
                st = str(role_val.get("style") or role_val.get("font_style") or "").casefold()
                if st == "italic":
                    want_italic = True
                role_weights: list[int] = []
                if w is not None:
                    role_weights.append(w)
                extra_weights = role_val.get("weights")
                if isinstance(extra_weights, list):
                    for ew in extra_weights:
                        pw = _parse_weight(ew)
                        if pw is not None:
                            role_weights.append(pw)
                fams: list[str] = []
                for key in ("family", "font_family", "font", "latin", "cjk", "families"):
                    fams.extend(_parse_family_list(role_val.get(key)))
                for fam in fams:
                    if role_weights:
                        for rw in role_weights:
                            record(fam, weight=rw, role_key=role_name)
                    else:
                        record(fam, role_key=role_name)

    # 2. Legacy flat fields: type.latin / type.cjk / type.display / type.mono
    title_weight = _parse_weight(type_spec.get("title_weight"))
    for key, rkey in (
        ("display", "display"),
        ("latin", "body"),
        ("cjk", "body"),
        ("mono", "mono"),
    ):
        for fam in _parse_family_list(type_spec.get(key)):
            record(fam, weight=title_weight if key == "display" else None, role_key=rkey)
            if title_weight is not None and key in {"latin", "cjk"}:
                weights_by_family[canonicalize_family(fam)].add(title_weight)

    return requested, weights_by_family, want_italic, role_primaries


def _scan_svg_font_usage(deck_dir: Path) -> tuple[list[tuple[str, str]], set[int], bool]:
    """Scan deck SVGs for referenced font families, numeric weights, and italic style."""
    svg_dir = deck_dir / "svg_output"
    if not svg_dir.is_dir():
        return [], set(), False
    requested: list[tuple[str, str]] = []
    seen_canon: set[str] = set()
    weights: set[int] = set()
    want_italic = False

    for svg_path in sorted(svg_dir.glob("*.svg")):
        try:
            text = svg_path.read_text(encoding="utf-8")
        except OSError:
            continue
        for match in re.finditer(r'font-family\s*=\s*"([^"]+)"', text):
            for raw_fam in _parse_family_list(match.group(1)):
                canon = canonicalize_family(raw_fam)
                if canon and canon not in seen_canon:
                    requested.append((raw_fam, canon))
                    seen_canon.add(canon)
        for match in re.finditer(r'font-weight\s*=\s*"([^"]+)"', text):
            w = _parse_weight(match.group(1))
            if w is not None:
                weights.add(w)
        if re.search(r'font-style\s*=\s*"italic"', text, flags=re.IGNORECASE):
            want_italic = True

    return requested, weights, want_italic


def _closest_weight_asset(
    family_assets: list[FontAsset],
    target_weight: int,
    style: str = "normal",
) -> FontAsset | None:
    styled = [a for a in family_assets if a.style == style]
    if not styled:
        return None
    for asset in styled:
        if asset.weight == target_weight:
            return asset
    # Snap 800 -> 900 (or 700) cleanly
    return min(styled, key=lambda a: abs(a.weight - target_weight))


def resolve(
    style: dict[str, Any] | Path | str | None,
    *,
    fonts_dir: Path | str | None = None,
    lock_path: Path | None = None,
    extra_families: list[str] | None = None,
    extra_weights: set[int] | None = None,
    include_italic: bool = False,
) -> FontResolution:
    """Resolve style ``type.roles`` and legacy ``type.latin``/``cjk`` to local TTF files.

    Accepts a style dict, a path to ``style.json``, or a deck directory containing
    ``style.json`` (and optional ``svg_output/*.svg``).
    """
    resolved_dir = default_fonts_dir(fonts_dir)
    catalog = _discover_local_catalog(resolved_dir, lock_path=lock_path)
    available = bool(catalog)

    deck_dir: Path | None = None
    style_dict: dict[str, Any] = {}
    if isinstance(style, (str, Path)):
        p = Path(style).expanduser().resolve()
        if p.is_dir():
            deck_dir = p
            style_file = p / "style.json"
            if style_file.is_file():
                try:
                    style_dict = json.loads(style_file.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    style_dict = {}
        elif p.is_file():
            try:
                style_dict = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                style_dict = {}
    elif isinstance(style, dict):
        style_dict = style

    requested, weights_by_family, want_italic, role_primaries = _extract_style_requests(
        style_dict
    )
    want_italic = want_italic or include_italic

    if deck_dir is not None:
        svg_fams, svg_weights, svg_italic = _scan_svg_font_usage(deck_dir)
        want_italic = want_italic or svg_italic
        for raw, canon in svg_fams:
            if all(c != canon for _, c in requested):
                requested.append((raw, canon))
            weights_by_family.setdefault(canon, {400, 700})
        if svg_weights:
            for canon in list(weights_by_family):
                weights_by_family[canon].update(svg_weights)

    for raw in extra_families or []:
        for fam in _parse_family_list(raw):
            canon = canonicalize_family(fam)
            if canon and all(c != canon for _, c in requested):
                requested.append((fam, canon))
            if canon:
                weights_by_family.setdefault(canon, {400, 700})

    if extra_weights:
        for canon in list(weights_by_family):
            weights_by_family[canon].update(extra_weights)

    by_family: dict[str, list[FontAsset]] = {}
    for asset in catalog:
        by_family.setdefault(asset.family, []).append(asset)

    selected: list[FontAsset] = []
    seen_paths: set[Path] = set()
    missing: list[str] = []
    resolved_latin: list[str] = []
    resolved_cjk: list[str] = []

    for raw_name, canon in requested:
        fam_assets = by_family.get(canon)
        if not fam_assets:
            if raw_name not in missing:
                missing.append(raw_name)
            continue
        if _is_cjk_family(canon):
            if canon not in resolved_cjk:
                resolved_cjk.append(canon)
        else:
            if canon not in resolved_latin:
                resolved_latin.append(canon)

        desired_weights = sorted(weights_by_family.get(canon, {400, 700}))
        for w in desired_weights:
            match = _closest_weight_asset(fam_assets, w, style="normal")
            if match is not None and match.path not in seen_paths:
                selected.append(
                    FontAsset(
                        family=match.family,
                        typeface=match.typeface,
                        slot=match.slot,
                        weight=match.weight,
                        style=match.style,
                        path=match.path,
                        script=match.script,
                        requested_family=raw_name,
                    )
                )
                seen_paths.add(match.path)
        if want_italic:
            it_match = _closest_weight_asset(fam_assets, 400, style="italic")
            if it_match is not None and it_match.path not in seen_paths:
                selected.append(
                    FontAsset(
                        family=it_match.family,
                        typeface=it_match.typeface,
                        slot=it_match.slot,
                        weight=it_match.weight,
                        style=it_match.style,
                        path=it_match.path,
                        script=it_match.script,
                        requested_family=raw_name,
                    )
                )
                seen_paths.add(it_match.path)

    latin_family = (
        role_primaries.get("body_latin")
        if role_primaries.get("body_latin") in resolved_latin
        else (resolved_latin[0] if resolved_latin else None)
    )
    cjk_family = (
        role_primaries.get("body_cjk")
        if role_primaries.get("body_cjk") in resolved_cjk
        else (resolved_cjk[0] if resolved_cjk else None)
    )
    heading_latin = (
        role_primaries.get("display_latin")
        or role_primaries.get("heading_latin")
        or latin_family
    )
    if heading_latin not in resolved_latin:
        heading_latin = latin_family
    heading_cjk = (
        role_primaries.get("display_cjk")
        or role_primaries.get("heading_cjk")
        or cjk_family
    )
    if heading_cjk not in resolved_cjk:
        heading_cjk = cjk_family

    return FontResolution(
        fonts_dir=resolved_dir,
        available=available,
        fonts=selected,
        latin_family=latin_family,
        cjk_family=cjk_family,
        heading_latin_family=heading_latin,
        heading_cjk_family=heading_cjk,
        requested_families=[raw for raw, _ in requested],
        missing_families=missing,
    )


def _quote_css_family(family: str) -> str:
    escaped = family.replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def build_font_face_css(
    deck_dir: Path | str | None = None,
    *,
    fonts_dir: Path | str | None = None,
    lock_path: Path | None = None,
) -> str:
    """Emit ``@font-face`` CSS with quoted family names and ``font-display: block``.

    Returns an empty string if the local font directory is missing or empty.
    """
    resolved_dir = default_fonts_dir(fonts_dir)
    catalog = _discover_local_catalog(resolved_dir, lock_path=lock_path)
    if not catalog:
        return ""

    # Emit rules for all available local fonts (Chrome fetches file:// lazily
    # only when a font-family/weight is actually matched in the SVG DOM).
    # Put deck-resolved families first for clarity.
    ordered_assets = list(catalog)
    if deck_dir is not None:
        res = resolve(deck_dir, fonts_dir=resolved_dir, lock_path=lock_path)
        if res.fonts:
            preferred = {a.path for a in res.fonts}
            ordered_assets = [a for a in catalog if a.path in preferred] + [
                a for a in catalog if a.path not in preferred
            ]

    rules: list[str] = []
    emitted_keys: set[tuple[str, int, str, Path]] = set()

    def add_rule(family_name: str, weight: int, style: str, font_path: Path) -> None:
        key = (family_name, weight, style, font_path)
        if key in emitted_keys:
            return
        emitted_keys.add(key)
        ext = font_path.suffix.lower()
        fmt = "opentype" if ext == ".otf" else "truetype"
        rules.append(
            "@font-face{"
            f"font-family:{_quote_css_family(family_name)};"
            f"font-style:{style};"
            f"font-weight:{weight};"
            "font-display:block;"
            f"src:url('{font_path.as_uri()}') format('{fmt}');"
            "}"
        )

    for asset in ordered_assets:
        add_rule(asset.family, asset.weight, asset.style, asset.path)
        # Also register Windows nameID=1 typeface (e.g. 'Noto Sans SC Black')
        if asset.typeface and asset.typeface != asset.family:
            add_rule(asset.typeface, 400, asset.style, asset.path)
            add_rule(asset.typeface, asset.weight, asset.style, asset.path)
        # Register canonical aliases (e.g. 'Source Han Sans SC' -> NotoSansSC-*.ttf)
        for alias in CANONICAL_CSS_ALIASES.get(asset.family, ()):
            add_rule(alias, asset.weight, asset.style, asset.path)

    return "\n".join(rules)


def build_embedded_font_css(
    deck_dir: Path | str,
    text: str,
    *,
    fonts_dir: Path | str | None = None,
) -> str:
    """``@font-face`` CSS with the deck's fonts inlined, cut down to the glyphs in ``text``.

    For pages that are opened elsewhere: no local paths, and the page stays small.
    Returns an empty string if the local font directory is missing or empty.
    """
    rules: list[str] = []
    for asset in resolve(deck_dir, fonts_dir=fonts_dir).fonts:
        data, outline, *_ = subset_font_bytes(asset.path, text)
        source = f"data:font/ttf;base64,{base64.b64encode(data).decode('ascii')}"
        fmt = "truetype" if outline.startswith("TTF") else "opentype"
        for family in (asset.family, *CANONICAL_CSS_ALIASES.get(asset.family, ())):
            rules.append(
                f"@font-face{{font-family:{_quote_css_family(family)};font-style:{asset.style};"
                f"font-weight:{asset.weight};font-display:block;src:url('{source}') format('{fmt}');}}"
            )
    return "\n".join(rules)


def extract_pptx_text(pptx_path: Path) -> str:
    """Extract all text from slide, notes and chart XML parts (including grouped shapes)."""
    chunks: list[str] = []
    with zipfile.ZipFile(pptx_path, "r") as zf:
        xml_parts = sorted(
            name
            for name in zf.namelist()
            if (
                (name.startswith("ppt/slides/slide") and name.endswith(".xml"))
                or (
                    name.startswith("ppt/notesSlides/notesSlide")
                    and name.endswith(".xml")
                )
                or re.fullmatch(r"ppt/charts/chart\d+\.xml", name)
            )
        )
        for name in xml_parts:
            root = _parse(zf.read(name))
            for elem in root.iter(f"{{{DML_NS}}}t"):
                if elem.text:
                    chunks.append(elem.text)
            if name.startswith("ppt/charts/"):
                # Category names, series names and the units inside number formats; plus the signs
                # and separators an edited value may need.
                chunks += [elem.text for elem in root.iter(f"{{{CHART_NS}}}v") if elem.text]
                chunks += [elem.get("formatCode", "") for elem in root.iter(f"{{{CHART_NS}}}numFmt")]
                chunks.append("+-−,.%")
    return "".join(chunks)


def subset_font_bytes(
    font_path: Path,
    text: str,
    *,
    keep_basic_ascii: bool = True,
) -> tuple[bytes, str, int, int, dict[str, Any]]:
    """Subset a static TTF/OTF to glyphs used in ``text``.

    Returns ``(sfnt_bytes, outline_format, glyphs_before, glyphs_after, meta)``.
    """
    from fontTools.subset import Options as SubsetOptions
    from fontTools.subset import Subsetter
    from fontTools.ttLib import TTFont

    tt = TTFont(font_path)
    outline_format = (
        "TTF(glyf)"
        if "glyf" in tt
        else ("OTF(CFF)" if "CFF " in tt else "OTHER")
    )
    glyphs_before = len(tt.getGlyphOrder())

    keep_text = text + (" 0123456789%.,:-/()" if keep_basic_ascii else " ")
    options = SubsetOptions()
    options.notdef_outline = True
    options.recommended_glyphs = True
    options.name_IDs = ["*"]
    options.name_legacy = True
    options.name_languages = ["*"]
    options.layout_features = ["kern", "liga", "tnum", "pnum", "ccmp", "locl"]
    options.drop_tables += ["DSIG"]

    subsetter = Subsetter(options=options)
    subsetter.populate(text=keep_text)
    subsetter.subset(tt)

    glyphs_after = len(tt.getGlyphOrder())
    buf = io.BytesIO()
    tt.save(buf)
    sfnt_bytes = buf.getvalue()
    tt.close()

    tt_sub = TTFont(io.BytesIO(sfnt_bytes))
    try:
        os2 = tt_sub["OS/2"] if "OS/2" in tt_sub else None
        head = tt_sub["head"]
        name_tbl = tt_sub["name"]

        if os2 is not None and getattr(os2, "panose", None) is not None:
            p = os2.panose
            panose_bytes = bytes(
                [
                    int(getattr(p, "bFamilyType", 0)) & 0xFF,
                    int(getattr(p, "bSerifStyle", 0)) & 0xFF,
                    int(getattr(p, "bWeight", 0)) & 0xFF,
                    int(getattr(p, "bProportion", 0)) & 0xFF,
                    int(getattr(p, "bContrast", 0)) & 0xFF,
                    int(getattr(p, "bStrokeVariation", 0)) & 0xFF,
                    int(getattr(p, "bArmStyle", 0)) & 0xFF,
                    int(getattr(p, "bLetterForm", 0)) & 0xFF,
                    int(getattr(p, "bMidline", 0)) & 0xFF,
                    int(getattr(p, "bXHeight", 0)) & 0xFF,
                ]
            )
        else:
            panose_bytes = bytes(10)

        meta: dict[str, Any] = {
            "panose": panose_bytes,
            "panose_hex": panose_bytes.hex().upper(),
            "italic": 1 if (os2 is not None and (os2.fsSelection & 0x01)) else 0,
            "weight": int(os2.usWeightClass) if os2 is not None else 400,
            "fsType": int(os2.fsType) if os2 is not None else 0,
            "ur1": int(getattr(os2, "ulUnicodeRange1", 0)) if os2 is not None else 0,
            "ur2": int(getattr(os2, "ulUnicodeRange2", 0)) if os2 is not None else 0,
            "ur3": int(getattr(os2, "ulUnicodeRange3", 0)) if os2 is not None else 0,
            "ur4": int(getattr(os2, "ulUnicodeRange4", 0)) if os2 is not None else 0,
            "cp1": int(getattr(os2, "ulCodePageRange1", 0)) if os2 is not None else 0,
            "cp2": int(getattr(os2, "ulCodePageRange2", 0)) if os2 is not None else 0,
            "checkSumAdjustment": int(head.checkSumAdjustment) & 0xFFFFFFFF,
            "family_name": name_tbl.getDebugName(1) or font_path.stem,
            "style_name": name_tbl.getDebugName(2) or "Regular",
            "version_name": name_tbl.getDebugName(5) or "Version 1.0",
            "full_name": name_tbl.getDebugName(4) or font_path.stem,
        }
    finally:
        tt_sub.close()

    return sfnt_bytes, outline_format, glyphs_before, glyphs_after, meta


def wrap_as_eot(
    sfnt_bytes: bytes,
    meta: dict[str, Any],
    *,
    is_subset: bool = True,
    charset: int = 0x01,
) -> bytes:
    """Wrap raw SFNT font bytes in an uncompressed W3C EOT 2.2 (0x00020002) header."""
    family_u16 = str(meta["family_name"]).encode("utf-16-le")
    style_u16 = str(meta["style_name"]).encode("utf-16-le")
    version_u16 = str(meta["version_name"]).encode("utf-16-le")
    full_u16 = str(meta["full_name"]).encode("utf-16-le")
    root_u16 = b""

    flags = EOT_FLAG_TTEMBED_SUBSET if is_subset else 0
    panose = bytes(meta["panose"])
    if len(panose) != 10:
        raise ValueError(f"PANOSE must be 10 bytes, got {len(panose)}")

    tail = bytearray()
    tail += struct.pack("<HH", 0, len(family_u16)) + family_u16
    tail += struct.pack("<HH", 0, len(style_u16)) + style_u16
    tail += struct.pack("<HH", 0, len(version_u16)) + version_u16
    tail += struct.pack("<HH", 0, len(full_u16)) + full_u16
    tail += struct.pack("<HH", 0, len(root_u16)) + root_u16
    root_cs = (sum(root_u16) ^ EOT_ROOTSTRING_CS_XORKEY) & 0xFFFFFFFF
    tail += struct.pack("<IIHHII", root_cs, 0, 0, 0, 0, 0)

    fixed_size = struct.calcsize(EOT_FIXED_FMT)
    eot_size = fixed_size + len(tail) + len(sfnt_bytes)

    fixed = struct.pack(
        EOT_FIXED_FMT,
        eot_size,
        len(sfnt_bytes),
        EOT_VERSION_22,
        flags,
        panose,
        charset & 0xFF,
        int(meta["italic"]) & 0xFF,
        int(meta["weight"]),
        int(meta["fsType"]),
        EOT_MAGIC,
        int(meta["ur1"]) & 0xFFFFFFFF,
        int(meta["ur2"]) & 0xFFFFFFFF,
        int(meta["ur3"]) & 0xFFFFFFFF,
        int(meta["ur4"]) & 0xFFFFFFFF,
        int(meta["cp1"]) & 0xFFFFFFFF,
        int(meta["cp2"]) & 0xFFFFFFFF,
        int(meta["checkSumAdjustment"]) & 0xFFFFFFFF,
        0,
        0,
        0,
        0,
    )
    return fixed + bytes(tail) + sfnt_bytes


def verify_eot_payload(eot_bytes: bytes) -> dict[str, Any]:
    """Parse an EOT 2.2 payload and reload its inner SFNT bytes with fontTools."""
    from fontTools.ttLib import TTFont

    if len(eot_bytes) < struct.calcsize(EOT_FIXED_FMT):
        raise ValueError("EOT payload shorter than fixed 80-byte header")

    (
        eot_size,
        font_data_size,
        version,
        flags,
        panose,
        charset,
        italic,
        weight,
        fs_type,
        magic,
        ur1,
        ur2,
        ur3,
        ur4,
        cp1,
        cp2,
        checksum_adj,
        _r1,
        _r2,
        _r3,
        _r4,
    ) = struct.unpack_from(EOT_FIXED_FMT, eot_bytes, 0)

    if eot_size != len(eot_bytes):
        raise ValueError(f"EOTSize mismatch: header={eot_size}, actual={len(eot_bytes)}")
    if magic != EOT_MAGIC:
        raise ValueError(f"Invalid EOT MagicNumber: {magic:#06x}")
    if version != EOT_VERSION_22:
        raise ValueError(f"Unexpected EOT version: {version:#010x}")

    offset = struct.calcsize(EOT_FIXED_FMT)
    names: list[str] = []
    for _ in range(5):
        pad, size = struct.unpack_from("<HH", eot_bytes, offset)
        if pad != 0:
            raise ValueError(f"Non-zero EOT string padding: {pad}")
        offset += 4
        raw = eot_bytes[offset : offset + size]
        names.append(raw.decode("utf-16-le"))
        offset += size

    root_bytes = names[4].encode("utf-16-le")
    root_cs, eudc_cp, pad6, sig_size = struct.unpack_from("<IIHH", eot_bytes, offset)
    offset += 12 + sig_size
    _eudc_flags, eudc_font_size = struct.unpack_from("<II", eot_bytes, offset)
    offset += 8 + eudc_font_size

    expected_cs = (sum(root_bytes) ^ EOT_ROOTSTRING_CS_XORKEY) & 0xFFFFFFFF
    if root_cs != expected_cs:
        raise ValueError(
            f"Invalid RootStringCheckSum: {root_cs:#010x} != {expected_cs:#010x}"
        )
    if pad6 != 0:
        raise ValueError(f"Non-zero Padding6: {pad6}")
    if offset + font_data_size != len(eot_bytes):
        raise ValueError(
            f"FontData offset mismatch: offset={offset}, font_data_size={font_data_size}, total={len(eot_bytes)}"
        )

    font_data = eot_bytes[offset : offset + font_data_size]
    tt = TTFont(io.BytesIO(font_data))
    try:
        glyph_count = len(tt.getGlyphOrder())
    finally:
        tt.close()

    return {
        "eot_size": eot_size,
        "font_data_size": font_data_size,
        "version": version,
        "flags": flags,
        "magic": magic,
        "charset": charset,
        "italic": italic,
        "weight": weight,
        "fsType": fs_type,
        "panose_hex": panose.hex().upper(),
        "family_name": names[0],
        "style_name": names[1],
        "version_name": names[2],
        "full_name": names[3],
        "root_string": names[4],
        "root_string_checksum": root_cs,
        "reloaded_glyphs": glyph_count,
    }


def _build_rewrite_maps(
    resolution: FontResolution,
) -> tuple[dict[str, str], dict[str, str]]:
    """Build casefolded rewrite maps for <a:latin>/<a:cs> and <a:ea> typefaces."""
    latin_map: dict[str, str] = {}
    ea_map: dict[str, str] = {}

    resolved_families = {asset.family for asset in resolution.fonts}

    # Always normalize aliases (e.g. Source Han Sans SC -> Noto Sans SC)
    for alias_key, canonical in FAMILY_ALIASES.items():
        if canonical in resolved_families:
            if _is_cjk_family(canonical):
                ea_map[alias_key] = canonical
            else:
                latin_map[alias_key] = canonical
    for family, stand_in in CJK_STAND_INS.items():
        if family in resolved_families:
            ea_map[stand_in.casefold()] = family
            # The engine files the face itself under latin, whatever name the page used.
            latin_map.update({alias: family for alias, name in FAMILY_ALIASES.items() if name == family})

    # Undo vendor/ppt-master FONT_FALLBACK_WIN substitutions
    has_sans_cjk = bool(resolved_families & SANS_CJK_FAMILIES)
    has_serif_cjk = bool(resolved_families & SERIF_CJK_FAMILIES)
    if has_sans_cjk:
        for engine_face in ("microsoft yahei", "pingfang sc", "hiragino sans", "hiragino sans gb", "stxihei"):
            ea_map[engine_face] = "Noto Sans SC"
    if has_serif_cjk:
        for engine_face in ("simsun", "songti sc", "stsong", "stzhongsong", "hiragino mincho pron"):
            ea_map[engine_face] = "Noto Serif SC"
    if has_serif_cjk and not has_sans_cjk:
        ea_map["microsoft yahei"] = "Noto Serif SC"
    elif has_sans_cjk and not has_serif_cjk:
        ea_map["simsun"] = "Noto Sans SC"
    elif resolution.cjk_family:
        ea_map.setdefault("microsoft yahei", resolution.cjk_family)
        ea_map.setdefault("simsun", resolution.cjk_family)

    has_sans_latin = bool(resolved_families & SANS_LATIN_FAMILIES)
    has_serif_latin = bool(resolved_families & SERIF_LATIN_FAMILIES)
    if has_sans_latin:
        for engine_face in ("segoe ui", "arial", "helvetica", "helvetica neue", "sf pro", "sf pro display", "sf pro text", "roboto"):
            latin_map[engine_face] = "Inter"
    if has_serif_latin:
        for engine_face in ("times new roman", "georgia", "cambria", "garamond"):
            latin_map[engine_face] = "Source Serif 4"
    if has_serif_latin and not has_sans_latin:
        for engine_face in ("segoe ui", "arial"):
            latin_map[engine_face] = "Source Serif 4"
    elif resolution.latin_family and not has_sans_latin and not has_serif_latin:
        latin_map.setdefault("segoe ui", resolution.latin_family)

    return latin_map, ea_map


def lost_cjk_stacks(stacks: list[str]) -> list[str]:
    """Font stacks whose Chinese would silently leave the export in another face.

    ``'Source Serif 4', 'LXGW WenKai Lite'`` loses the second name inside the engine; naming the
    stand-in right after it (``..., 'KaiTi'``) keeps it.
    """
    problems = []
    for stack in dict.fromkeys(stacks):
        names = _parse_family_list(stack)
        canon = [canonicalize_family(name) for name in names]
        first = next((i for i, name in enumerate(canon) if _is_cjk_family(name)), None)
        stand_in = CJK_STAND_INS.get(canon[first]) if first else None
        if stand_in and (names[first + 1 : first + 2] or [""])[0].casefold() != stand_in.casefold():
            problems.append(f"font stack {stack!r}: put '{stand_in}' right after {names[first]!r}, or its Chinese exports in another face")
    return problems


def _rewrite_theme_fonts(
    theme_xml: bytes,
    *,
    major_latin: str | None,
    minor_latin: str | None,
    major_ea: str | None,
    minor_ea: str | None,
    rename: Callable[[str, str], tuple[str, str]] | None = None,
) -> tuple[bytes, int]:
    """Update majorFont/minorFont latin & ea typefaces in ppt/theme/theme*.xml.

    Runs point at the theme fonts the engine picked from the pages. ``rename`` turns that pair back
    into the faces the pages asked for; a face it does not know falls back to style.json's. Writing
    style.json's body face over a page that sets its titles in the body slot changes every title.
    """
    if not any((major_latin, minor_latin, major_ea, minor_ea)):
        return theme_xml, 0
    root = _parse(theme_xml)
    changes = 0
    targets = (
        ("majorFont", major_latin or minor_latin, major_ea or minor_ea),
        ("minorFont", minor_latin or major_latin, minor_ea or major_ea),
    )
    for bucket, latin_face, ea_face in targets:
        node = root.find(f".//{{{DML_NS}}}{bucket}")
        if node is None:
            continue
        if rename is not None:
            picked = [node.find(f"{{{DML_NS}}}{tag}") for tag in ("latin", "ea")]
            page_latin, page_ea = rename(*("" if el is None else el.get("typeface", "") for el in picked))
            latin_face, ea_face = page_latin or latin_face, page_ea or ea_face
        if latin_face:
            for tag in ("latin", "cs"):
                el = node.find(f"{{{DML_NS}}}{tag}")
                if el is not None and el.attrib.get("typeface") != latin_face:
                    el.set("typeface", latin_face)
                    changes += 1
        if ea_face:
            el = node.find(f"{{{DML_NS}}}ea")
            if el is not None and el.attrib.get("typeface") != ea_face:
                el.set("typeface", ea_face)
                changes += 1
            for el in node.findall(f"{{{DML_NS}}}font"):
                if el.attrib.get("script") in {"Hans", "Hant", "Jpan", "Hang"}:
                    if el.attrib.get("typeface") != ea_face:
                        el.set("typeface", ea_face)
                        changes += 1
    if not changes:
        return theme_xml, 0
    return ET.tostring(root, encoding="utf-8", xml_declaration=True), changes


def _rewrite_slide_fonts(
    xml_bytes: bytes,
    latin_map: dict[str, str],
    ea_map: dict[str, str],
    own_cjk_faces: frozenset[str] = frozenset(),
) -> tuple[bytes, int]:
    """Rewrite explicit engine-substituted <a:latin>/<a:cs>/<a:ea> typefaces.

    A run whose latin face is in ``own_cjk_faces`` asked for that Chinese face, so its ea follows.
    """
    if not latin_map and not ea_map:
        return xml_bytes, 0
    root = _parse(xml_bytes)
    changes = 0
    for tag, mapping in (
        (f"{{{DML_NS}}}latin", latin_map),
        (f"{{{DML_NS}}}cs", latin_map),
        (f"{{{DML_NS}}}ea", ea_map),
    ):
        if not mapping:
            continue
        for elem in root.iter(tag):
            tf = elem.attrib.get("typeface", "")
            if not tf or tf.startswith("+"):
                continue
            replacement = mapping.get(tf.strip().casefold())
            if replacement and replacement != tf:
                elem.set("typeface", replacement)
                changes += 1
    for props in root.iter() if own_cjk_faces else ():
        latin, ea = props.find(f"{{{DML_NS}}}latin"), props.find(f"{{{DML_NS}}}ea")
        if latin is None or ea is None or latin.get("typeface") not in own_cjk_faces:
            continue
        if ea.get("typeface") != latin.get("typeface"):
            ea.set("typeface", latin.get("typeface"))
            changes += 1
    if not changes:
        return xml_bytes, 0
    return ET.tostring(root, encoding="utf-8", xml_declaration=True), changes


def _share_cjk_serif(entries: dict[str, bytes], fonts: list[FontAsset], before: dict[str, bytes]) -> int:
    """Let Noto Serif SC draw the figures and Latin letters beside it too, in place of Source Serif 4.

    PowerPoint does not always load an embedded face in time: a slide exported as a picture never has
    it, a slide in a show sometimes not, and its figures then come out in Arial. The same happens to a
    face PowerPoint embedded itself. Noto Serif SC comes with recent Windows, and its Latin glyphs are
    Source Serif's, only larger; so a run without Chinese in it is made smaller, to stay as wide as it
    was, and its box gets that much room on top, to keep the baseline. Its bold is thinner than Source
    Serif's, so such a run takes the Black where that is embedded too. Italics keep their face, there are none in Noto Serif SC. ``before`` holds the themes as they came
    in: where one named Noto Serif SC already, its runs have the right size. Returns how many places changed.
    """
    from fontTools.ttLib import TTFont

    old, new, heavy = "Source Serif 4", "Noto Serif SC", "Noto Serif SC Black"
    files = {(a.family, a.slot): a.path for a in fonts if a.typeface in (old, new)}
    files.update({(heavy, "regular"): a.path for a in fonts if a.typeface == heavy})
    if not all((face, "regular") in files for face in (old, new)):
        return 0
    widths: dict[tuple[str, str], dict[int, float]] = {}
    for key, path in files.items():
        with TTFont(path) as font:
            unit, advance = font["head"].unitsPerEm, font["hmtx"]
            widths[key] = {code: advance[glyph][0] / unit for code, glyph in font.getBestCmap().items() if code < 0x250}

    def refit(text: str, bold: bool) -> tuple[str, float]:
        """The face for this run and how much smaller it gets; ("", 1) leaves both as they are."""
        slot = "bold" if bold and all((face, "bold") in files for face in (old, new)) else "regular"
        face = heavy if bold and (heavy, "regular") in files else ""
        was, now = widths[old, slot], widths[(heavy, "regular") if face else (new, slot)]
        if not text.strip() or any(ord(c) not in was or ord(c) not in now for c in text):
            return "", 1.0
        return face, min(1.0, sum(was[ord(c)] for c in text) / max(sum(now[ord(c)] for c in text), 1e-6))

    def biggest(body: ET.Element) -> int:
        first = body.find(q("p"))
        sizes = [int(el.get("sz")) for el in first.iterfind(f"{q('r')}/{q('rPr')}") if el.get("sz")] if first is not None else []
        return max(sizes, default=0)

    q, changes = f"{{{DML_NS}}}".__add__, 0
    themed: set[str] = set()
    for name in entries:
        if not re.fullmatch(r"ppt/theme/theme\d+\.xml", name):
            continue
        root = _parse(entries[name])
        came, touched = _parse(before[name]), False
        for bucket, mark in (("majorFont", "+mj-lt"), ("minorFont", "+mn-lt")):
            latin = root.find(f".//{q(bucket)}/{q('latin')}")
            if latin is not None and latin.get("typeface") == old:
                latin.set("typeface", new)
                touched = True
                first = came.find(f".//{q(bucket)}/{q('latin')}")
                if first is None or first.get("typeface") != new:
                    changes += 1
                    if name == "ppt/theme/theme1.xml":
                        themed.add(mark)
        if touched:
            entries[name] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    for name in entries:
        if not re.fullmatch(r"ppt/(slides/slide|charts/chart)\d+\.xml", name):
            continue
        root = _parse(entries[name])
        here = 0
        said = {props: run.findtext(q("t")) or "" for run in root.iter(q("r")) if (props := run.find(q("rPr"))) is not None}
        bodies = [(body, biggest(body)) for body in root.iter(f"{{{PML_NS}}}txBody")]
        for props in root.iter():
            latin = props.find(q("latin"))
            if latin is None or latin.get("typeface") not in themed | {old}:
                continue
            if props.get("i") in ("1", "true"):
                if latin.get("typeface") == old:
                    continue
                latin.set("typeface", old)
            else:
                if latin.get("typeface") == old:
                    latin.set("typeface", new)
                if props in said and props.get("sz"):
                    face, ratio = refit(said[props], props.get("b") in ("1", "true"))
                    props.set("sz", str(round(int(props.get("sz")) * ratio)))
                    if face:  # the Black is a face of its own; bold on top would smear it
                        latin.set("typeface", face)
                        props.set("b", "0")
            here += 1
        for body, size in bodies:
            frame, lost = body.find(q("bodyPr")), size - biggest(body)
            if lost > 0 and frame is not None and frame.get("anchor", "t") == "t":
                # PowerPoint sets the first baseline 0.973 of the size below the top; 127 EMU = 1/100 pt
                frame.set("tIns", str(int(frame.get("tIns", 45720)) + round(lost * 127 * 0.973)))
        if here:
            entries[name] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            changes += here
    return changes


def _validate_vendor_embedded_fonts(pptx_path: Path) -> tuple[bool, list[str]]:
    """Verify PPTX embedded font parts against vendor/ppt-master contract (read-only)."""
    vendor_scripts = REPO_ROOT / "vendor" / "ppt-master" / "scripts"
    if not (vendor_scripts / "pptx_embedded_fonts.py").is_file():
        return False, []
    prev_dont_write = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    inserted = False
    if str(vendor_scripts) not in sys.path:
        sys.path.insert(0, str(vendor_scripts))
        inserted = True
    try:
        import pptx_embedded_fonts as pef

        with zipfile.ZipFile(pptx_path, "r") as zchk:
            p_root = _parse(zchk.read("ppt/presentation.xml"))
            r_root = _parse(zchk.read("ppt/_rels/presentation.xml.rels"))
            rels_map: dict[str, dict[str, Any]] = {}
            for rel in r_root:
                rid = rel.attrib.get("Id", "")
                target = rel.attrib.get("Target", "")
                if target and not target.startswith("ppt/"):
                    target = f"ppt/{target}"
                rels_map[rid] = {
                    "type": rel.attrib.get("Type", ""),
                    "target": target,
                    "external": rel.attrib.get("TargetMode") == "External",
                }
            bundle = pef.capture_embedded_fonts(p_root, rels_map, lambda p: zchk.read(p))
            if bundle is None:
                return False, []
            return True, list(pef.embedded_font_typefaces(bundle))
    finally:
        sys.dont_write_bytecode = prev_dont_write
        if inserted and str(vendor_scripts) in sys.path:
            sys.path.remove(str(vendor_scripts))


def write_font_bundle(
    assets: list[FontAsset],
    bundle_dir: Path,
    *,
    fonts_dir: Path,
    subset_text: str | None = None,
) -> dict[str, Any]:
    """Write ``exports/fonts/`` containing TTF files, ``OFL.txt``, and ``安装字体说明.md``."""
    bundle_dir.mkdir(parents=True, exist_ok=True)
    copied_files: list[dict[str, Any]] = []
    seen_names: set[str] = set()

    for asset in assets:
        if asset.path.name in seen_names:
            continue
        seen_names.add(asset.path.name)
        dest = bundle_dir / asset.path.name
        if subset_text is not None:
            sfnt_bytes, _, _, _, _ = subset_font_bytes(asset.path, subset_text)
            dest.write_bytes(sfnt_bytes)
        else:
            shutil.copy2(asset.path, dest)
        copied_files.append(
            {
                "file": dest.name,
                "family": asset.family,
                "typeface": asset.typeface,
                "weight": asset.weight,
                "style": asset.style,
                "bytes": dest.stat().st_size,
            }
        )

    ofl_src = fonts_dir / "OFL.txt"
    ofl_dest = bundle_dir / "OFL.txt"
    if ofl_src.is_file():
        shutil.copy2(ofl_src, ofl_dest)
    else:
        ofl_dest.write_text(OFL_LICENSE_TEXT, encoding="utf-8")

    rows = "\n".join(
        f"| `{item['file']}` | {item['family']} | {item['weight']} ({item['style']}) | SIL OFL 1.1 |"
        for item in copied_files
    )
    readme_text = (
        "# 随包字体安装说明\n\n"
        "本目录包含当前演示文稿所使用的开源字体文件（SIL Open Font License 1.1，可免费用于个人及商业演示）。\n\n"
        "## 为什么需要安装随包字体？\n\n"
        "- **Microsoft PowerPoint（Windows / macOS）**：导出的 `.pptx` 已内嵌 W3C EOT 2.2 字体子集，仅作播放展示时通常无需额外安装；但如果需要**继续编辑或输入新的汉字**，安装本目录的完整字体可避免新文字回退为系统默认字体。\n"
        "- **Apple Keynote**：Keynote 导入 `.pptx` 时不会读取内嵌字体，建议先安装本目录的字体后再打开文稿。\n\n"
        "## 本目录包含的字体\n\n"
        "| 文件名 | 字体家族 | 字重 / 样式 | 许可协议 |\n"
        "|---|---|---|---|\n"
        f"{rows}\n\n"
        "## 安装步骤\n\n"
        "### macOS\n"
        "1. 全选本目录中的所有 `.ttf` 文件（`Cmd + A`）。\n"
        "2. 双击任意选中的文件，在「字体册（Font Book）」中点击「安装」。\n"
        "3. 完全退出并重新打开 PowerPoint 或 Keynote。\n\n"
        "### Windows\n"
        "1. 全选本目录中的所有 `.ttf` 文件（`Ctrl + A`）。\n"
        "2. 右键选择「为所有用户安装（Install for all users）」。\n"
        "3. 重启 PowerPoint。\n\n"
        "## 开源许可\n\n"
        "全部字体均采用 SIL Open Font License 1.1 授权，完整许可文本见同目录下的 `OFL.txt`。\n"
    )
    readme_path = bundle_dir / "安装字体说明.md"
    readme_path.write_text(readme_text, encoding="utf-8")

    return {
        "bundle_dir": str(bundle_dir),
        "files": copied_files,
        "license_file": str(ofl_dest),
        "readme_file": str(readme_path),
    }


def embed_pptx(
    pptx_path: Path | str,
    *,
    deck_dir: Path | str | None = None,
    output_pptx: Path | str | None = None,
    fonts_dir: Path | str | None = None,
    lock_path: Path | None = None,
    bundle: bool = False,
    bundle_dir: Path | str | None = None,
    bundle_subset: bool = False,
    latin_family: str | None = None,
    cjk_family: str | None = None,
) -> dict[str, Any]:
    """Subset, EOT 2.2-wrap, and embed local fonts into a PPTX, rewriting theme/slide faces.

    Gracefully returns ``status="skipped"`` if ``.fonts/`` is missing or empty,
    if ``fontTools`` is unavailable, or if no local fonts match the deck.
    """
    src_pptx = Path(pptx_path).expanduser().resolve()
    if not src_pptx.is_file():
        raise FileNotFoundError(f"PPTX not found: {src_pptx}")

    dst_pptx = (
        Path(output_pptx).expanduser().resolve()
        if output_pptx is not None
        else src_pptx
    )
    deck = Path(deck_dir).expanduser().resolve() if deck_dir is not None else None
    resolved_dir = default_fonts_dir(fonts_dir)

    warnings_out: list[str] = []
    if not resolved_dir.is_dir() or not any(
        p.is_file() and p.suffix.lower() in {".ttf", ".otf"}
        for p in resolved_dir.iterdir()
    ):
        warning = (
            f"local fonts directory is missing or empty ({resolved_dir}); "
            "run scripts/fetch_fonts.py to enable font embedding"
        )
        warnings_out.append(warning)
        return {
            "status": "skipped",
            "reason": warning,
            "input_pptx": str(src_pptx),
            "output_pptx": str(dst_pptx),
            "warnings": warnings_out,
            "parts": [],
        }

    try:
        import fontTools  # noqa: F401
    except ImportError:
        warning = "fontTools is not installed; skipped PPTX font embedding"
        warnings_out.append(warning)
        return {
            "status": "skipped",
            "reason": warning,
            "input_pptx": str(src_pptx),
            "output_pptx": str(dst_pptx),
            "warnings": warnings_out,
            "parts": [],
        }

    extra_fams = [f for f in (latin_family, cjk_family) if f]
    resolution = resolve(
        deck if deck is not None else None,
        fonts_dir=resolved_dir,
        lock_path=lock_path,
        extra_families=extra_fams or None,
    )
    if latin_family:
        canon_l = canonicalize_family(latin_family)
        if canon_l:
            resolution.latin_family = canon_l
            resolution.heading_latin_family = canon_l
    if cjk_family:
        canon_c = canonicalize_family(cjk_family)
        if canon_c:
            resolution.cjk_family = canon_c
            resolution.heading_cjk_family = canon_c

    if not resolution.fonts:
        warning = (
            "no local OFL fonts matched style.json or SVGs "
            f"(requested={resolution.requested_families}, missing={resolution.missing_families})"
        )
        warnings_out.append(warning)
        return {
            "status": "skipped",
            "reason": warning,
            "input_pptx": str(src_pptx),
            "output_pptx": str(dst_pptx),
            "warnings": warnings_out,
            "resolution": resolution.to_dict(),
            "parts": [],
        }

    input_bytes = src_pptx.stat().st_size
    deck_text = extract_pptx_text(src_pptx)
    unique_chars = sorted(set(deck_text))
    cjk_count = sum(1 for ch in unique_chars if "\u4e00" <= ch <= "\u9fff")

    with zipfile.ZipFile(src_pptx, "r") as zin:
        entries = {name: zin.read(name) for name in zin.namelist()}

    themes = {name: data for name, data in entries.items() if name.startswith("ppt/theme/")}

    # 1. Rewrite engine-substituted theme & slide font names back to intended families
    latin_map, ea_map = _build_rewrite_maps(resolution)
    own_cjk_faces = frozenset(a.typeface for a in resolution.fonts if a.family in CJK_STAND_INS)
    if own_cjk_faces and deck is not None:
        stacks = [
            stack
            for page in sorted((deck / "svg_output").glob("*.svg"))
            for stack in re.findall(r'font-family\s*=\s*"([^"]+)"', page.read_text(encoding="utf-8"))
        ]
        warnings_out.extend(lost_cjk_stacks(stacks))
    theme_rewrites = 0
    slide_rewrites = 0

    from_pages = deck is not None and any((deck / "svg_output").glob("*.svg"))
    embedded_faces = {asset.family for asset in resolution.fonts} | own_cjk_faces

    def page_faces(latin: str, ea: str) -> tuple[str, str]:
        latin = latin_map.get(latin.strip().casefold(), latin)
        ea = latin if latin in own_cjk_faces else ea_map.get(ea.strip().casefold(), ea)
        return (latin if latin in embedded_faces else "", ea if ea in embedded_faces else "")

    for name in list(entries):
        if name.startswith("ppt/theme/theme") and name.endswith(".xml"):
            updated, count = _rewrite_theme_fonts(
                entries[name],
                major_latin=resolution.heading_latin_family,
                minor_latin=resolution.latin_family,
                major_ea=resolution.heading_cjk_family,
                minor_ea=resolution.cjk_family,
                rename=page_faces if from_pages else None,
            )
            entries[name] = updated
            theme_rewrites += count
        elif (
            (name.startswith("ppt/slides/slide") and name.endswith(".xml"))
            or (name.startswith("ppt/notesSlides/notesSlide") and name.endswith(".xml"))
            or (name.startswith("ppt/slideLayouts/slideLayout") and name.endswith(".xml"))
            or (name.startswith("ppt/slideMasters/slideMaster") and name.endswith(".xml"))
            or re.fullmatch(r"ppt/charts/chart\d+\.xml", name)
        ):
            updated, count = _rewrite_slide_fonts(entries[name], latin_map, ea_map, own_cjk_faces)
            entries[name] = updated
            slide_rewrites += count

    shared = _share_cjk_serif(entries, resolution.fonts, themes)

    pres_root = _parse(entries["ppt/presentation.xml"])
    rels_root = _parse(entries["ppt/_rels/presentation.xml.rels"])
    ct_root = _parse(entries["[Content_Types].xml"])

    # 2. Remove prior embedded font parts/rels for idempotency
    for rel in list(rels_root):
        if rel.attrib.get("Type") == FONT_REL_TYPE:
            rels_root.remove(rel)
    for name in list(entries):
        if name.startswith("ppt/fonts/") and name.lower().endswith(".fntdata"):
            del entries[name]

    existing_rids = [
        int(m.group(1))
        for rel in rels_root
        if (m := re.fullmatch(r"rId(\d+)", rel.attrib.get("Id", "")))
    ]
    next_rid = max(existing_rids, default=0) + 1

    # 3. Subset each font asset, wrap as W3C EOT 2.2, group by OOXML typeface
    by_typeface: dict[
        str, list[tuple[FontAsset, bytes, dict[str, Any], str, int, int, int]]
    ] = {}
    seen_typeface_slot: set[tuple[str, str]] = set()

    for asset in resolution.fonts:
        sfnt_bytes, outline_fmt, g_before, g_after, meta = subset_font_bytes(
            asset.path,
            deck_text,
        )
        # Prefer the asset's resolved typeface (consistent with nameID=1)
        tf_name = asset.typeface or str(meta["family_name"])
        slot = asset.slot
        if (tf_name, slot) in seen_typeface_slot:
            continue
        seen_typeface_slot.add((tf_name, slot))
        eot_bytes = wrap_as_eot(sfnt_bytes, meta, is_subset=True)
        verify_eot_payload(eot_bytes)
        by_typeface.setdefault(tf_name, []).append(
            (asset, eot_bytes, meta, outline_fmt, len(sfnt_bytes), g_before, g_after)
        )

    embedded_lst = ET.Element(f"{{{PML_NS}}}embeddedFontLst")
    reports: list[EmbeddedPartReport] = []
    font_index = 1

    for typeface, items in by_typeface.items():
        ef_elem = ET.SubElement(embedded_lst, f"{{{PML_NS}}}embeddedFont")
        first_meta = items[0][2]
        ET.SubElement(
            ef_elem,
            f"{{{PML_NS}}}font",
            {
                "typeface": typeface,
                "panose": str(first_meta["panose_hex"]),
                "pitchFamily": "34",
                "charset": "0",
            },
        )
        for asset, eot_bytes, _meta, outline_fmt, sub_len, g_before, g_after in items:
            part_filename = f"font{font_index}.fntdata"
            part_zip_path = f"ppt/fonts/{part_filename}"
            rid = f"rId{next_rid}"
            next_rid += 1
            font_index += 1

            entries[part_zip_path] = eot_bytes
            ET.SubElement(
                rels_root,
                f"{{{PKG_REL_NS}}}Relationship",
                {
                    "Id": rid,
                    "Type": FONT_REL_TYPE,
                    "Target": f"fonts/{part_filename}",
                },
            )
            ET.SubElement(
                ef_elem,
                f"{{{PML_NS}}}{asset.slot}",
                {f"{{{REL_NS}}}id": rid},
            )
            reports.append(
                EmbeddedPartReport(
                    typeface=typeface,
                    slot=asset.slot,
                    source_file=asset.path.name,
                    outline_format=outline_fmt,
                    source_bytes=asset.path.stat().st_size,
                    subset_font_bytes=sub_len,
                    eot_bytes=len(eot_bytes),
                    zip_compressed_bytes=0,
                    glyphs_before=g_before,
                    glyphs_after=g_after,
                    part_name=part_zip_path,
                    rel_id=rid,
                )
            )

    # 4. Update presentation attributes & insert p:embeddedFontLst before p:defaultTextStyle
    pres_root.set("embedTrueTypeFonts", "1")
    pres_root.set("saveSubsetFonts", "1")

    existing_ef = pres_root.find(f"{{{PML_NS}}}embeddedFontLst")
    if existing_ef is not None:
        idx = list(pres_root).index(existing_ef)
        pres_root.remove(existing_ef)
    else:
        dts = pres_root.find(f"{{{PML_NS}}}defaultTextStyle")
        idx = list(pres_root).index(dts) if dts is not None else len(pres_root)
    pres_root.insert(idx, embedded_lst)

    has_fntdata_ct = any(
        el.tag == f"{{{CT_NS}}}Default"
        and el.attrib.get("Extension", "").lower() == "fntdata"
        for el in ct_root
    )
    if not has_fntdata_ct:
        ET.SubElement(
            ct_root,
            f"{{{CT_NS}}}Default",
            {"Extension": "fntdata", "ContentType": FONT_CONTENT_TYPE},
        )

    entries["ppt/presentation.xml"] = ET.tostring(
        pres_root, encoding="utf-8", xml_declaration=True
    )
    entries["ppt/_rels/presentation.xml.rels"] = ET.tostring(
        rels_root, encoding="utf-8", xml_declaration=True
    )
    entries["[Content_Types].xml"] = ET.tostring(
        ct_root, encoding="utf-8", xml_declaration=True
    )

    # 5. Atomic write to output_pptx (safe for in-place updates)
    dst_pptx.parent.mkdir(parents=True, exist_ok=True)
    fd, raw_tmp = tempfile.mkstemp(
        prefix=".embed-fonts-",
        suffix=".pptx",
        dir=dst_pptx.parent,
    )
    os.close(fd)
    tmp_path = Path(raw_tmp)
    try:
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for name, data in entries.items():
                zout.writestr(name, data)

        # Validation pass 1: python-pptx re-open
        from pptx import Presentation

        prs = Presentation(str(tmp_path))
        reopened_slides = len(prs.slides)

        # Validation pass 2: XML parse every .xml / .rels + record compressed sizes
        compressed_sizes: dict[str, int] = {}
        with zipfile.ZipFile(tmp_path, "r") as zchk:
            for info in zchk.infolist():
                if info.filename.endswith((".xml", ".rels")):
                    _parse(zchk.read(info.filename))
                if info.filename.startswith("ppt/fonts/"):
                    compressed_sizes[info.filename] = info.compress_size

        # Validation pass 3: vendor/ppt-master capture_embedded_fonts() contract
        vendor_ok, vendor_typefaces = _validate_vendor_embedded_fonts(tmp_path)

        os.replace(tmp_path, dst_pptx)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise

    for r in reports:
        r.zip_compressed_bytes = compressed_sizes.get(r.part_name, 0)

    bundle_info: dict[str, Any] | None = None
    if bundle:
        target_bundle = (
            Path(bundle_dir).expanduser().resolve()
            if bundle_dir is not None
            else (deck / "exports" / "fonts" if deck is not None else dst_pptx.parent / "fonts")
        )
        bundle_info = write_font_bundle(
            resolution.fonts,
            target_bundle,
            fonts_dir=resolved_dir,
            subset_text=deck_text if bundle_subset else None,
        )

    output_bytes = dst_pptx.stat().st_size
    return {
        "status": "embedded",
        "input_pptx": str(src_pptx),
        "output_pptx": str(dst_pptx),
        "input_bytes": input_bytes,
        "output_bytes": output_bytes,
        "delta_bytes": output_bytes - input_bytes,
        "unique_chars": len(unique_chars),
        "unique_cjk_chars": cjk_count,
        "theme_rewrites": theme_rewrites,
        "slide_rewrites": slide_rewrites,
        "shared_serif_rewrites": shared,
        "python_pptx_reopened_slides": reopened_slides,
        "vendor_contract_ok": vendor_ok,
        "vendor_typefaces": vendor_typefaces,
        "warnings": warnings_out,
        "parts": [asdict(r) for r in reports],
        "bundle": bundle_info,
    }


def _cmd_resolve(args: argparse.Namespace) -> int:
    res = resolve(args.style_or_deck, fonts_dir=args.fonts_dir)
    if not res.available:
        print(
            f"WARNING: skipped font resolution — local fonts directory missing or empty: {res.fonts_dir}",
            file=sys.stderr,
        )
    if args.json:
        payload = res.to_dict()
        payload["status"] = "ok" if res.available else "skipped"
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        if not res.available:
            print("status: skipped")
            return 0
        print(f"Fonts dir: {res.fonts_dir}")
        print(f"Latin: {res.latin_family or '(none)'} | CJK: {res.cjk_family or '(none)'}")
        for asset in res.fonts:
            print(
                f"  - {asset.family} ({asset.weight} {asset.style}, slot={asset.slot}, "
                f"typeface={asset.typeface!r}) -> {asset.path.name}"
            )
        if res.missing_families:
            print(f"Missing: {', '.join(res.missing_families)}")
    return 0


def _cmd_embed(args: argparse.Namespace) -> int:
    report = embed_pptx(
        args.pptx,
        deck_dir=args.deck,
        output_pptx=args.output,
        fonts_dir=args.fonts_dir,
        bundle=args.bundle,
        bundle_dir=args.bundle_dir,
        bundle_subset=args.bundle_subset,
        latin_family=args.latin,
        cjk_family=args.cjk,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        if report["status"] == "skipped":
            print(f"WARNING: skipped — {report['reason']}", file=sys.stderr)
            print("RESULT: skipped")
            return 0
        print(
            f"Embedded {len(report['parts'])} font part(s) into {report['output_pptx']} "
            f"({report['input_bytes']} -> {report['output_bytes']} bytes, "
            f"+{report['delta_bytes']} bytes)"
        )
        print(
            f"Rewrites: theme={report['theme_rewrites']}, slides={report['slide_rewrites']} | "
            f"vendor_contract_ok={report['vendor_contract_ok']}"
        )
        if report.get("bundle"):
            b = report["bundle"]
            print(f"Bundled {len(b['files'])} TTF(s) + OFL.txt + 安装字体说明.md -> {b['bundle_dir']}")
    return 0


def _cmd_css(args: argparse.Namespace) -> int:
    css_text = build_font_face_css(args.deck_dir, fonts_dir=args.fonts_dir)
    if not css_text:
        resolved_dir = default_fonts_dir(args.fonts_dir)
        print(
            f"WARNING: skipped @font-face CSS — local fonts directory missing or empty: {resolved_dir}",
            file=sys.stderr,
        )
        return 0
    print(css_text)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Resolve, subset-embed (EOT 2.2), bundle, and emit CSS for local OFL fonts."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_resolve = sub.add_parser("resolve", help="Resolve style/deck font families to local TTFs")
    p_resolve.add_argument("style_or_deck", type=Path, help="Deck directory or style.json path")
    p_resolve.add_argument("--fonts-dir", type=Path, default=None)
    p_resolve.add_argument("--json", action="store_true")
    p_resolve.set_defaults(func=_cmd_resolve)

    p_embed = sub.add_parser("embed", help="Subset and embed local fonts into an exported PPTX")
    p_embed.add_argument("pptx", type=Path, help="Input PPTX path (updated in place unless -o is set)")
    p_embed.add_argument("--deck", type=Path, default=None, help="Deck directory containing style.json and svg_output/")
    p_embed.add_argument("-o", "--output", type=Path, default=None, help="Optional separate output PPTX path")
    p_embed.add_argument("--fonts-dir", type=Path, default=None)
    p_embed.add_argument("--bundle", action="store_true", help="Also write exports/fonts/ with TTFs, OFL.txt, and 安装字体说明.md")
    p_embed.add_argument("--bundle-dir", type=Path, default=None, help="Override bundle output directory")
    p_embed.add_argument("--bundle-subset", action="store_true", help="Write subset TTFs instead of full TTFs in bundle")
    p_embed.add_argument("--latin", default=None, help="Explicit Latin family override (e.g. 'Inter' or 'Source Serif 4')")
    p_embed.add_argument("--cjk", default=None, help="Explicit CJK family override (e.g. 'Noto Sans SC' or 'Noto Serif SC')")
    p_embed.add_argument("--json", action="store_true")
    p_embed.set_defaults(func=_cmd_embed)

    p_css = sub.add_parser("css", help="Emit @font-face CSS for headless Chrome snapshot rendering")
    p_css.add_argument("deck_dir", type=Path, nargs="?", default=None, help="Optional deck directory")
    p_css.add_argument("--fonts-dir", type=Path, default=None)
    p_css.set_defaults(func=_cmd_css)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
