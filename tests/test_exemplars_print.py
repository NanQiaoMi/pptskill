"""Tests for T5b print-inspired exemplar libraries: editorial-magazine and swiss-data."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skill" / "deck-designer"
SCRIPTS_DIR = SKILL_DIR / "scripts"
EXEMPLARS_DIR = SKILL_DIR / "references" / "exemplars"
PRESETS_DIR = SKILL_DIR / "references" / "style-presets"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import deck_lint  # noqa: E402

MAX_IMAGE_BYTES = 300 * 1024
MAX_IMAGE_EDGE = 1600
XLINK_HREF = "{http://www.w3.org/1999/xlink}href"

AESTHETIC_WARNING_CODES = frozenset(
    {
        "MIN_FONT_SIZE",
        "CARD_COUNT",
        "NESTED_CARD",
        "PILL_TAG_COUNT",
        "KICKER_REPETITION",
        "PROGRESS_BAR_DECOR",
        "TEXT_BLOCK_COUNT",
        "WHITESPACE_RATIO",
        "FONT_ROLE_MISMATCH",
    }
)

LEAKED_SPEC_PHRASES = (
    "单页字数上限",
    "12 COLS",
    "ZERO SHADOWS",
    "0px RX",
    "DIRECT LABELS ONLY",
)

STYLE_ARCHETYPES: dict[str, tuple[tuple[str, str, str], ...]] = {
    "editorial-magazine": (
        ("cover-hero", "cover", "anchor"),
        ("editorial-spread", "content", "breathing"),
        ("pull-quote", "content", "breathing"),
        ("split-media", "content", "breathing"),
        ("full-bleed-overlay", "content", "anchor"),
        ("statement", "content", "anchor"),
        ("timeline", "content", "breathing"),
        ("closing-cta", "ending", "anchor"),
    ),
    "swiss-data": (
        ("cover-hero", "cover", "anchor"),
        ("big-kpi", "content", "anchor"),
        ("data-spotlight", "content", "breathing"),
        ("two-column-compare", "content", "breathing"),
        ("table-matrix", "content", "dense"),
        ("diagram-topology", "content", "breathing"),
        ("timeline", "content", "breathing"),
        ("summary-takeaways", "ending", "breathing"),
    ),
}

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


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _direct_motion_units(svg_path: Path) -> list[dict[str, str]]:
    root = ET.parse(svg_path).getroot()
    units: list[dict[str, str]] = []
    hero_assigned = False
    for child in root:
        if _local_name(child.tag) != "g":
            continue
        gid = child.get("id")
        if not gid:
            continue
        role_attr = (child.get("data-pptx-role") or "").strip().casefold()
        if role_attr in CHROME_ROLES:
            continue
        if not hero_assigned:
            units.append({"id": gid, "role": "hero"})
            hero_assigned = True
        else:
            units.append({"id": gid, "role": "secondary"})
    return units


@pytest.mark.parametrize("style_id", tuple(STYLE_ARCHETYPES))
def test_exemplar_files_and_png_dimensions(style_id: str) -> None:
    style_dir = EXEMPLARS_DIR / style_id
    assert (style_dir / "README.md").is_file(), f"Missing README.md for {style_id}"

    for archetype, _role, _density in STYLE_ARCHETYPES[style_id]:
        svg_path = style_dir / f"{archetype}.svg"
        png_path = style_dir / f"{archetype}.png"
        md_path = style_dir / f"{archetype}.md"

        assert svg_path.is_file(), f"Missing SVG: {svg_path}"
        assert png_path.is_file(), f"Missing PNG: {png_path}"
        assert md_path.is_file(), f"Missing notes MD: {md_path}"

        md_lines = [
            line for line in md_path.read_text(encoding="utf-8").splitlines() if line.strip()
        ]
        assert len(md_lines) >= 6, f"{md_path} is too short ({len(md_lines)} non-empty lines)"

        with Image.open(png_path) as img:
            assert img.size == (1280, 720), f"{png_path} size is {img.size}, expected (1280, 720)"


@pytest.mark.parametrize("style_id", tuple(STYLE_ARCHETYPES))
def test_exemplar_svg_contract_and_images(style_id: str) -> None:
    style_dir = EXEMPLARS_DIR / style_id
    images_dir = style_dir / "images"
    assert images_dir.is_dir(), f"Missing images/ directory for {style_id}"

    for image_file in images_dir.iterdir():
        if not image_file.is_file():
            continue
        size_bytes = image_file.stat().st_size
        assert size_bytes <= MAX_IMAGE_BYTES, (
            f"{image_file.name} is {size_bytes / 1024:.1f} KB (limit 300 KB)"
        )
        with Image.open(image_file) as img:
            assert max(img.size) <= MAX_IMAGE_EDGE, (
                f"{image_file.name} dimension {img.size} exceeds {MAX_IMAGE_EDGE}px"
            )

    referenced: set[Path] = set()
    for archetype, _role, _density in STYLE_ARCHETYPES[style_id]:
        svg_path = style_dir / f"{archetype}.svg"
        raw = svg_path.read_text(encoding="utf-8")
        for forbidden_phrase in LEAKED_SPEC_PHRASES:
            assert forbidden_phrase not in raw, (
                f"Leaked design-spec phrase {forbidden_phrase!r} in {svg_path.name}"
            )

        root = ET.parse(svg_path).getroot()
        assert root.get("viewBox") == "0 0 1280 720"

        for elem in root.iter():
            tag = _local_name(elem.tag)
            assert tag != "style", f"Forbidden <style> tag in {svg_path.name}"
            assert elem.get("class") is None, f"Forbidden class attribute in {svg_path.name}"
            if tag == "image":
                href = elem.get("href") or elem.get(XLINK_HREF) or ""
                assert href and not href.startswith(("http://", "https://", "/")), (
                    f"Image href must be relative in {svg_path.name}: {href!r}"
                )
                resolved = (style_dir / href).resolve()
                assert resolved.is_file(), (
                    f"Broken image href {href!r} in {svg_path.name} -> {resolved}"
                )
                assert resolved.stat().st_size <= MAX_IMAGE_BYTES
                referenced.add(resolved)

    assert referenced, f"Expected at least one referenced image for {style_id}"


@pytest.mark.parametrize("style_id", tuple(STYLE_ARCHETYPES))
def test_exemplar_deck_lint_clean(style_id: str, tmp_path: Path) -> None:
    style_dir = EXEMPLARS_DIR / style_id
    preset_path = PRESETS_DIR / f"{style_id}.json"
    style_data = json.loads(preset_path.read_text(encoding="utf-8"))

    deck_dir = tmp_path / f"{style_id}-exemplars"
    svg_out = deck_dir / "svg_output"
    svg_out.mkdir(parents=True)

    shutil.copy2(preset_path, deck_dir / "style.json")
    if (style_dir / "images").is_dir():
        shutil.copytree(style_dir / "images", svg_out / "images")

    slides: list[dict[str, object]] = []
    for index, (archetype, role, density) in enumerate(STYLE_ARCHETYPES[style_id], start=1):
        slide_id = f"{index:02d}_{archetype}"
        src_svg = style_dir / f"{archetype}.svg"
        shutil.copy2(src_svg, svg_out / f"{slide_id}.svg")
        units = _direct_motion_units(src_svg)
        slides.append(
            {
                "id": slide_id,
                "role": role,
                "archetype": archetype,
                "message": f"{style_id} exemplar {archetype}",
                "content": {},
                "hierarchy": [u["id"] for u in units],
                "density": density,
                "images": [],
                "motion": {"units": units, "transition": "default"},
            }
        )

    storyboard = {
        "deck": f"{style_id}-exemplars",
        "canvas": "ppt169",
        "language": "zh-CN",
        "motion_language": style_data["motion_language"],
        "slides": slides,
    }
    (deck_dir / "storyboard.json").write_text(
        json.dumps(storyboard, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    report = deck_lint.lint_deck(deck_dir)
    errors = [f for f in report.findings if f.severity == "error"]
    aesthetic_warnings = [
        f for f in report.findings if f.code in AESTHETIC_WARNING_CODES
    ]
    assert not errors, f"deck_lint errors for {style_id}: {[e.to_dict() for e in errors]}"
    assert not aesthetic_warnings, (
        f"Aesthetic warnings for {style_id}: {[w.to_dict() for w in aesthetic_warnings]}"
    )
