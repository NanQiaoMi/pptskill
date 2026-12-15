"""Unit and integration tests for M10 partial rework (--slides) support."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = (
    Path(__file__).resolve().parents[1] / "skill" / "deck-designer" / "scripts"
)
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import slide_selector  # noqa: E402


SLIDES = ["01_cover", "02_problem", "03_impact", "04_pillars", "05_closing"]


def test_resolve_slide_ids_supports_numbers_prefixes_ids_and_ranges() -> None:
    assert slide_selector.resolve_slide_ids(SLIDES, None) == SLIDES
    assert slide_selector.resolve_slide_ids(SLIDES, "3") == ["03_impact"]
    assert slide_selector.resolve_slide_ids(SLIDES, "03") == ["03_impact"]
    assert slide_selector.resolve_slide_ids(SLIDES, "03_impact.svg") == ["03_impact"]
    assert slide_selector.resolve_slide_ids(SLIDES, "04_pil") == ["04_pillars"]
    # Preserves deck order and deduplicates overlapping selectors
    assert slide_selector.resolve_slide_ids(
        SLIDES, "05_closing, 2-4, 03"
    ) == ["02_problem", "03_impact", "04_pillars", "05_closing"]
    assert slide_selector.resolve_slide_ids(
        SLIDES, ["4", "02_problem"]
    ) == ["02_problem", "04_pillars"]
    assert slide_selector.format_slide_scope(["03_impact"], 5) == "1/5 (03_impact)"


def test_resolve_slide_ids_rejects_invalid_and_ambiguous_selectors() -> None:
    with pytest.raises(ValueError, match="empty"):
        slide_selector.resolve_slide_ids(SLIDES, " , ")
    with pytest.raises(ValueError, match="out of bounds"):
        slide_selector.resolve_slide_ids(SLIDES, "6")
    with pytest.raises(ValueError, match="out of bounds"):
        slide_selector.resolve_slide_ids(SLIDES, "4-2")
    with pytest.raises(ValueError, match="unknown slide selector"):
        slide_selector.resolve_slide_ids(SLIDES, "nonexistent")
    with pytest.raises(ValueError, match="ambiguous"):
        slide_selector.resolve_slide_ids(["01_a", "01_b"], "01")
