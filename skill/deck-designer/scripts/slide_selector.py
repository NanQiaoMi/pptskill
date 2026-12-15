#!/usr/bin/env python3
"""Shared slide-selection helper for M10 partial rework across scripts."""

from __future__ import annotations

import re
from collections.abc import Sequence

_RANGE_RE = re.compile(r"^(\d+)-(\d+)$")


def _tokenize_spec(spec: str | Sequence[str]) -> list[str]:
    if isinstance(spec, str):
        tokens = [tok for tok in re.split(r"[\s,]+", spec.strip()) if tok]
    elif isinstance(spec, Sequence):
        tokens: list[str] = []
        for item in spec:
            item_str = str(item).strip()
            if item_str:
                tokens.extend(tok for tok in re.split(r"[\s,]+", item_str) if tok)
    else:
        raise ValueError(f"unsupported slide selector type: {type(spec).__name__}")

    if not tokens:
        raise ValueError("slide selector cannot be empty")
    return tokens


def resolve_slide_ids(
    available_ids: Sequence[str],
    spec: str | Sequence[str] | None,
) -> list[str]:
    """Resolve a --slides specification into ordered, deduplicated slide IDs.

    Supported token forms (comma/whitespace separated or sequence):
      - Exact slide ID (with optional trailing ``.svg``), e.g. ``03_impact``
      - 1-based page number or zero-padded prefix, e.g. ``3`` or ``03``
      - Inclusive 1-based range, e.g. ``2-4`` or ``02-04``
      - Unique ID prefix, e.g. ``03_imp``
    """
    ordered = [str(sid) for sid in available_ids]
    if spec is None:
        return list(ordered)

    tokens = _tokenize_spec(spec)
    if not ordered:
        raise ValueError("no slides available to match selector")

    available_hint = ", ".join(ordered)
    chosen: set[str] = set()

    for raw_token in tokens:
        token = raw_token[:-4] if raw_token.lower().endswith(".svg") else raw_token
        if not token:
            raise ValueError(f"invalid slide selector {raw_token!r}")

        range_match = _RANGE_RE.fullmatch(token)
        if range_match:
            start = int(range_match.group(1))
            end = int(range_match.group(2))
            if start < 1 or end < start or end > len(ordered):
                raise ValueError(
                    f"slide range {raw_token!r} out of bounds "
                    f"(valid 1-{len(ordered)}; available: {available_hint})"
                )
            chosen.update(ordered[start - 1 : end])
            continue

        if token in ordered:
            chosen.add(token)
            continue

        if token.isdigit():
            num = int(token)
            prefix2 = f"{num:02d}_"
            prefix_raw = f"{token}_"
            matches = [
                sid
                for sid in ordered
                if sid == token or sid.startswith(prefix2) or sid.startswith(prefix_raw)
            ]
            if len(matches) == 1:
                chosen.add(matches[0])
                continue
            if len(matches) > 1:
                raise ValueError(
                    f"ambiguous slide selector {raw_token!r} matches "
                    f"{', '.join(matches)}"
                )
            if 1 <= num <= len(ordered):
                chosen.add(ordered[num - 1])
                continue
            raise ValueError(
                f"slide number {raw_token!r} out of bounds "
                f"(valid 1-{len(ordered)}; available: {available_hint})"
            )

        prefix_matches = [sid for sid in ordered if sid.startswith(token)]
        if len(prefix_matches) == 1:
            chosen.add(prefix_matches[0])
            continue
        if len(prefix_matches) > 1:
            raise ValueError(
                f"ambiguous slide prefix {raw_token!r} matches "
                f"{', '.join(prefix_matches)}"
            )

        raise ValueError(
            f"unknown slide selector {raw_token!r}; available slides: {available_hint}"
        )

    return [sid for sid in ordered if sid in chosen]


def format_slide_scope(selected_ids: Sequence[str], total_count: int) -> str:
    """Format a concise human-readable summary of selected slides."""
    items = [str(sid) for sid in selected_ids]
    if not items:
        return f"0/{total_count}"
    return f"{len(items)}/{total_count} ({', '.join(items)})"
