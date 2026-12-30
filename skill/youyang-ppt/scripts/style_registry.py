#!/usr/bin/env python3
"""The one list of flagship styles, and what each toolkit needs to know about them.

A flagship style is a preset JSON in ``references/style-presets/`` with ``tier: "flagship"`` and a
``kit`` block. The toolkits (charts, diagrams, type art, images, recommendation, samples) ask this
module instead of naming styles themselves, so adding a style means adding a file, not editing scripts.

``kit`` belongs to the preset. A deck's ``style.json`` only names its preset; any ``kit`` inside a
deck's own file is ignored. A style that is not a flagship gets the neutral defaults of ``Kit``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from functools import lru_cache
from pathlib import Path
from typing import Any

PRESET_DIR = Path(__file__).resolve().parent.parent / "references" / "style-presets"


class StyleRegistryError(ValueError):
    """A flagship preset is missing something the toolkits need; the message names the file."""


@dataclass(frozen=True)
class Kit:
    """See ``$defs/kit`` in ``schemas/style.schema.json`` for what every field means."""

    order: int = 0
    summary: str = ""
    chart: dict[str, Any] = field(default_factory=dict)
    diagram: dict[str, Any] = field(default_factory=dict)
    centered: bool = False
    vertical_titles: bool = True
    stage_titles: bool = False
    stage_light: bool = False
    icons: bool = True
    soft_image_edge: bool = True
    max_photos: int = 2
    max_cutouts: int = 1
    set_direction: str = ""
    photo_fit: dict[str, int] | None = None
    recommend: dict[str, float] = field(default_factory=dict)


NEUTRAL = Kit()
_FIELDS = frozenset(f.name for f in fields(Kit))


def read_preset(name: str) -> dict[str, Any]:
    """A preset as a deck would hold it: without the `kit` block."""
    style = json.loads((PRESET_DIR / f"{name}.json").read_text(encoding="utf-8"))
    style.pop("kit", None)
    return style


@lru_cache(maxsize=1)
def _kits() -> dict[str, Kit]:
    found: dict[str, Kit] = {}
    for path in sorted(PRESET_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("tier") != "flagship":
            continue
        raw = data.get("kit")
        if not isinstance(raw, dict) or not raw.get("order") or not raw.get("summary"):
            raise StyleRegistryError(f"{path.name}: a flagship style needs a `kit` with at least `order` and `summary`")
        if unknown := sorted(set(raw) - _FIELDS):
            raise StyleRegistryError(f"{path.name}: unknown `kit` fields: {', '.join(unknown)}")
        if data.get("preset") != path.stem:
            raise StyleRegistryError(f"{path.name}: `preset` must equal the file name")
        found[path.stem] = Kit(**raw)
    orders = [kit.order for kit in found.values()]
    if len(set(orders)) != len(orders):
        raise StyleRegistryError(f"two flagship styles share the same `kit.order`: {sorted(orders)}")
    return dict(sorted(found.items(), key=lambda item: item[1].order))


def flagships() -> tuple[str, ...]:
    """Flagship names in their fixed order (also the tie-break of the recommendation)."""
    return tuple(_kits())


def kit(style: dict[str, Any] | str | None) -> Kit:
    """The kit of a style dictionary or preset name; neutral defaults when it is not a flagship."""
    name = style.get("preset") if isinstance(style, dict) else style
    return _kits().get(str(name or "").strip().casefold(), NEUTRAL)
