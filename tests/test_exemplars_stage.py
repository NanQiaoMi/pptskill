"""Regression tests for the keynote-apple and cn-launch-stage exemplar library (T5a)."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = REPO_ROOT / "skill" / "deck-designer"
SCRIPTS_DIR = SKILL_DIR / "scripts"
EXEMPLARS_ROOT = SKILL_DIR / "references" / "exemplars"
PRESETS_DIR = SKILL_DIR / "references" / "style-presets"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import deck_lint  # noqa: E402
import visual_review  # noqa: E402

STYLES = ("keynote-apple", "cn-launch-stage")
ARCHETYPES = (
    "cover-hero",
    "section-break",
    "statement",
    "big-kpi",
    "split-media",
    "data-spotlight",
    "before-after",
    "closing-cta",
)
ARCHETYPE_ROLES = {
    "cover-hero": ("cover", "anchor"),
    "section-break": ("section", "anchor"),
    "statement": ("content", "anchor"),
    "big-kpi": ("content", "anchor"),
    "split-media": ("content", "breathing"),
    "data-spotlight": ("content", "breathing"),
    "before-after": ("content", "breathing"),
    "closing-cta": ("ending", "anchor"),
}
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
MAX_IMAGE_BYTES = 300 * 1024
MAX_IMAGE_EDGE = 1600
_XLINK_HREF = "{http://www.w3.org/1999/xlink}href"


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _extract_image_hrefs(svg_path: Path) -> list[str]:
    root = ET.parse(svg_path).getroot()
    hrefs: list[str] = []
    for elem in root.iter():
        if _local_name(elem.tag) == "image":
            href = (elem.get("href") or elem.get(_XLINK_HREF) or "").strip()
            if href:
                hrefs.append(href)
    return hrefs


def _build_temp_deck_from_exemplars(style_id: str, tmp_path: Path) -> Path:
    style_dir = EXEMPLARS_ROOT / style_id
    deck_dir = tmp_path / f"{style_id}-exemplars"
    svg_out = deck_dir / "svg_output"
    svg_out.mkdir(parents=True)

    preset_path = PRESETS_DIR / f"{style_id}.json"
    style_data = json.loads(preset_path.read_text(encoding="utf-8"))
    (deck_dir / "style.json").write_text(
        json.dumps(style_data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    images_src = style_dir / "images"
    if images_src.is_dir():
        shutil.copytree(images_src, svg_out / "images")
        shutil.copytree(images_src, deck_dir / "images")

    slides = []
    for idx, archetype in enumerate(ARCHETYPES, start=1):
        slide_id = f"{idx:02d}_{archetype}"
        src_svg = style_dir / f"{archetype}.svg"
        dst_svg = svg_out / f"{slide_id}.svg"
        shutil.copy2(src_svg, dst_svg)

        root = ET.parse(src_svg).getroot()
        role, density = ARCHETYPE_ROLES[archetype]

        units = []
        hero_assigned = False
        for child in root:
            if _local_name(child.tag) != "g":
                continue
            gid = child.get("id")
            if not gid:
                continue
            pptx_role = (child.get("data-pptx-role") or "").strip().casefold()
            if pptx_role in deck_lint.CHROME_ROLES:
                continue
            if not hero_assigned and gid in ("headline", "metric"):
                unit_role = "hero"
                hero_assigned = True
            else:
                unit_role = "secondary"
            units.append({"id": gid, "role": unit_role})

        if not hero_assigned and units:
            units[0]["role"] = "hero"

        images_meta = []
        for href in _extract_image_hrefs(src_svg):
            img_path = (style_dir / href).resolve()
            kind = "cutout" if img_path.suffix.lower() == ".png" else "photo"
            images_meta.append(
                {
                    "id": img_path.stem,
                    "role": "hero-cutout" if kind == "cutout" else "hero-visual",
                    "kind": kind,
                    "path": href,
                }
            )

        slides.append(
            {
                "id": slide_id,
                "role": role,
                "archetype": archetype,
                "message": f"{style_id} exemplar for {archetype}",
                "content": {},
                "hierarchy": [u["id"] for u in units] or ["headline"],
                "density": density,
                "images": images_meta,
                "motion": {
                    "units": units,
                    "transition": "section" if role == "section" else "default",
                },
            }
        )

    storyboard = {
        "deck": f"{style_id}-exemplars",
        "canvas": "ppt169",
        "language": "zh-CN",
        "motion_language": style_data.get("motion_language", "apple"),
        "slides": slides,
    }
    (deck_dir / "storyboard.json").write_text(
        json.dumps(storyboard, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return deck_dir


@pytest.mark.parametrize("style_id", STYLES)
def test_exemplar_bundle_completeness_and_png_dimensions(style_id: str) -> None:
    style_dir = EXEMPLARS_ROOT / style_id
    assert (style_dir / "README.md").is_file(), f"Missing README.md for {style_id}"

    for archetype in ARCHETYPES:
        svg_path = style_dir / f"{archetype}.svg"
        png_path = style_dir / f"{archetype}.png"
        md_path = style_dir / f"{archetype}.md"

        assert svg_path.is_file(), f"Missing SVG: {svg_path}"
        assert png_path.is_file(), f"Missing PNG: {png_path}"
        assert md_path.is_file(), f"Missing notes MD: {md_path}"

        note_lines = [
            line for line in md_path.read_text(encoding="utf-8").splitlines() if line.strip()
        ]
        assert len(note_lines) >= 6, f"Notes too brief in {md_path}"

        with Image.open(png_path) as img:
            assert img.size == (1280, 720), f"{png_path.name} is {img.size}, expected (1280, 720)"

        matched_path, matched_label = visual_review._find_exemplar(
            EXEMPLARS_ROOT, [style_id], archetype
        )
        assert matched_path == png_path
        assert matched_label == f"{style_id}/{archetype}"


@pytest.mark.parametrize("style_id", STYLES)
def test_exemplar_svg_contract_and_image_assets(style_id: str) -> None:
    style_dir = EXEMPLARS_ROOT / style_id
    referenced: set[Path] = set()

    for archetype in ARCHETYPES:
        svg_path = style_dir / f"{archetype}.svg"
        raw = svg_path.read_text(encoding="utf-8")
        assert "<style" not in raw.lower(), f"{svg_path.name} must not contain <style>"
        assert ' class="' not in raw, f"{svg_path.name} must not use class attributes"

        root = ET.parse(svg_path).getroot()
        assert root.get("viewBox") == "0 0 1280 720"

        for href in _extract_image_hrefs(svg_path):
            assert not href.startswith("/") and not href.startswith("http"), (
                f"{svg_path.name} must use relative image href, got {href!r}"
            )
            resolved = (style_dir / href).resolve()
            assert resolved.is_file(), f"Broken image href {href!r} in {svg_path.name}"
            assert style_dir.resolve() in resolved.parents
            referenced.add(resolved)

    images_dir = style_dir / "images"
    if images_dir.is_dir():
        for img_file in sorted(images_dir.iterdir()):
            if not img_file.is_file():
                continue
            size_bytes = img_file.stat().st_size
            assert size_bytes <= MAX_IMAGE_BYTES, (
                f"{img_file.name} is {size_bytes} bytes (> {MAX_IMAGE_BYTES})"
            )
            with Image.open(img_file) as img:
                assert max(img.size) <= MAX_IMAGE_EDGE, (
                    f"{img_file.name} dimensions {img.size} exceed {MAX_IMAGE_EDGE}px"
                )
                if img_file.suffix.lower() == ".png":
                    assert "A" in img.getbands(), (
                        f"PNG exemplar image {img_file.name} must have alpha (use JPEG for photos)"
                    )
            assert img_file.resolve() in referenced, (
                f"Unused image in {style_id}/images/: {img_file.name}"
            )


@pytest.mark.parametrize("style_id", STYLES)
def test_exemplars_pass_deck_lint_without_aesthetic_warnings(
    style_id: str, tmp_path: Path
) -> None:
    deck_dir = _build_temp_deck_from_exemplars(style_id, tmp_path)
    report = deck_lint.lint_deck(deck_dir)

    errors = [f for f in report.findings if f.severity == "error"]
    aesthetic_warnings = [
        f for f in report.findings if f.code in AESTHETIC_WARNING_CODES
    ]

    assert not errors, f"{style_id} exemplar lint errors: {[e.to_dict() for e in errors]}"
    assert not aesthetic_warnings, (
        f"{style_id} exemplar aesthetic warnings: "
        f"{[w.to_dict() for w in aesthetic_warnings]}"
    )
