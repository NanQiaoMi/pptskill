#!/usr/bin/env python3
"""Generate the G3 browser preview for a deck's motion and Morph sidecar.

The preview deliberately has no external dependencies: every slide SVG is
inlined, every CSS/JS asset is embedded, and all SVG ids are prefixed per
slide so duplicate ``id="bg"`` / ``id="headline"`` values across slides never
collide in the DOM.

Python API:

    from preview_motion import build_motion_preview
    build_motion_preview(deck_dir)

CLI:

    python preview_motion.py <deck_dir> [-o preview/index.html]
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET


class MotionPreviewError(RuntimeError):
    """Raised when the preview cannot be built from the deck files."""


_ID_ATTR_RE = re.compile(
    r"""(?<![\w:-])(id\s*=\s*)(["'])([^"']+)\2"""
)
_URL_REF_RE = re.compile(r"""url\(\s*#([^)\s]+)\s*\)""")
_HREF_REF_RE = re.compile(
    r"""(\b(?:xlink:)?href\s*=\s*)(["'])#([^"']+)\2"""
)
_ARIA_REF_RE = re.compile(
    r"""(\b(?:aria-labelledby|aria-describedby)\s*=\s*)(["'])([^"']+)\2"""
)
_RELATIVE_HREF_RE = re.compile(
    r"""(\b(?:xlink:)?href\s*=\s*)(["'])((?!#|/|data:|https?://|\.\.?/)[^"']+)\2"""
)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise MotionPreviewError(f"required JSON file is missing: {path}") from exc
    except OSError as exc:
        raise MotionPreviewError(f"cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise MotionPreviewError(
            f"{path}: invalid JSON at line {exc.lineno} column {exc.colno}: "
            f"{exc.msg}"
        ) from exc
    if not isinstance(data, dict):
        raise MotionPreviewError(f"{path} must contain a JSON object")
    return data


def _optional_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        return _read_json(path)
    except MotionPreviewError:
        return None


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _direct_root_group_ids(svg_text: str, path: Path) -> list[str]:
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError as exc:
        raise MotionPreviewError(f"cannot parse {path}: {exc}") from exc
    return [
        child.get("id")
        for child in root
        if _local_name(child.tag) == "g" and child.get("id")
    ]


def _prefix_svg_ids(svg_text: str, prefix: str, path: Path) -> tuple[str, dict[str, str]]:
    """Prefix every SVG id and rewrite internal url(#...)/href references."""

    counts: dict[str, int] = {}
    id_map: dict[str, str] = {}

    def replace_id(match: re.Match[str]) -> str:
        original = match.group(3)
        count = counts.get(original, 0)
        counts[original] = count + 1
        if count:
            raise MotionPreviewError(
                f"{path.name}: duplicate SVG id {original!r}; ids must be unique "
                "inside one slide"
            )
        replacement = f"{prefix}{original}"
        id_map[original] = replacement
        return f"{match.group(1)}{match.group(2)}{replacement}{match.group(2)}"

    prefixed = _ID_ATTR_RE.sub(replace_id, svg_text)

    def replace_url(match: re.Match[str]) -> str:
        original = match.group(1)
        replacement = id_map.get(original)
        return f"url(#{replacement})" if replacement else match.group(0)

    prefixed = _URL_REF_RE.sub(replace_url, prefixed)

    def replace_href(match: re.Match[str]) -> str:
        original = match.group(3)
        replacement = id_map.get(original)
        if replacement is None:
            return match.group(0)
        return f"{match.group(1)}{match.group(2)}#{replacement}{match.group(2)}"

    prefixed = _HREF_REF_RE.sub(replace_href, prefixed)

    def replace_aria(match: re.Match[str]) -> str:
        tokens = match.group(3).split()
        mapped = " ".join(id_map.get(token, token) for token in tokens)
        return f"{match.group(1)}{match.group(2)}{mapped}{match.group(2)}"

    prefixed = _ARIA_REF_RE.sub(replace_aria, prefixed)

    # The preview lives one directory below the deck root. Re-point local
    # image/asset references so inline SVGs keep showing their imagery.
    def replace_relative(match: re.Match[str]) -> str:
        return f"{match.group(1)}{match.group(2)}../{match.group(3)}{match.group(2)}"

    prefixed = _RELATIVE_HREF_RE.sub(replace_relative, prefixed)
    return prefixed, id_map


def _annotate_direct_groups(
    svg_text: str,
    id_map: dict[str, str],
    direct_ids: list[str],
) -> str:
    origin_by_prefixed = {
        id_map[original]: original
        for original in direct_ids
        if original in id_map
    }
    group_tag_re = re.compile(r"<g\b([^>]*)>")

    def add_attrs(match: re.Match[str]) -> str:
        attributes = match.group(1)
        id_match = re.search(r"""\bid\s*=\s*(["'])(.*?)\1""", attributes)
        if id_match is None:
            return match.group(0)
        prefixed_id = id_match.group(2)
        original = origin_by_prefixed.get(prefixed_id)
        if original is None:
            return match.group(0)
        escaped = html.escape(original, quote=True)
        extra = f' data-group-id="{escaped}" data-orig-id="{escaped}"'
        return f"<g{extra}{attributes}>"

    return group_tag_re.sub(add_attrs, svg_text)


def _inline_svg(svg_path: Path, index: int) -> str:
    try:
        svg_text = svg_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise MotionPreviewError(f"cannot read {svg_path}: {exc}") from exc
    direct_ids = _direct_root_group_ids(svg_text, svg_path)
    svg_text, id_map = _prefix_svg_ids(svg_text, f"s{index + 1}-", svg_path)
    svg_text = _annotate_direct_groups(svg_text, id_map, direct_ids)
    slide_id = html.escape(svg_path.stem, quote=True)
    return re.sub(
        r"<svg\b",
        f'<svg data-slide-id="{slide_id}"',
        svg_text,
        count=1,
    )


def _rows_for(slide_config: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    groups = slide_config.get("groups")
    if not isinstance(groups, dict):
        return rows
    for group_id, group_config in groups.items():
        if not isinstance(group_config, dict):
            continue
        entries = group_config.get("effects")
        if not isinstance(entries, list):
            entries = [group_config]
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            row = dict(entry)
            row["group"] = str(group_id)
            rows.append(row)

    def order_key(row: dict[str, Any]) -> tuple[int, int]:
        order = row.get("order")
        if isinstance(order, int) and not isinstance(order, bool) and order > 0:
            return (order, 0)
        return (10**9, rows.index(row))

    rows.sort(key=order_key)
    return rows


def _morph_pairs_for(
    slide_id: str,
    slide_config: dict[str, Any],
    previous_slide_id: str | None,
) -> list[dict[str, str]]:
    morph = slide_config.get("morph")
    if not isinstance(morph, dict):
        return []
    from_slide = morph.get("from")
    if not isinstance(from_slide, str) or not from_slide:
        from_slide = previous_slide_id or ""
    pairs = morph.get("pairs")
    if not isinstance(pairs, dict):
        return []
    resolved: list[dict[str, str]] = []
    for key, pair in pairs.items():
        if not isinstance(pair, dict):
            continue
        source = pair.get("from")
        target = pair.get("to")
        if not isinstance(source, str) or not isinstance(target, str):
            continue
        resolved.append(
            {
                "key": str(key),
                "from": source,
                "to": target,
                "from_slide": str(from_slide),
                "to_slide": slide_id,
            }
        )
    return resolved


def _transition_for(
    slide_config: dict[str, Any],
    animations: dict[str, Any],
) -> dict[str, Any]:
    transition = slide_config.get("transition")
    if isinstance(transition, dict):
        return transition
    defaults = animations.get("defaults")
    if isinstance(defaults, dict):
        default_transition = defaults.get("transition")
        if isinstance(default_transition, dict):
            return default_transition
    return {"effect": "fade", "duration": 0.4}


def _number(value: Any, default: float, *, minimum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        number = default
    else:
        number = float(value)
    if minimum is not None and number < minimum:
        number = minimum
    return number


def _format_seconds(value: Any, default: float = 0.0) -> str:
    return f"{_number(value, default):.2f}"


def _compact_number(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return ""
    return f"{float(value):g}"


# What the page below can imitate. Anything else plays as a plain fade and is labelled.
PREVIEWED_EFFECTS = frozenset({
    "none", "entrance_appear", "entrance_fade", "entrance_faded_zoom", "entrance_zoom", "entrance_rise_up",
    "entrance_ascend", "entrance_descend", "entrance_float", "entrance_wipe", "emphasis_grow_shrink",
})
PREVIEWED_TRANSITIONS = frozenset({"none", "fade", "push", "wipe", "reveal", "morph"})
NOT_PREVIEWED = '<span class="tag" title="以 PowerPoint 实际播放为准">预演看不出这种效果</span>'


def _row_summary(row: dict[str, Any]) -> str:
    delay = _format_seconds(row.get("delay"), 0.0)
    duration = _format_seconds(row.get("duration"), 0.4)
    effect = str(row.get("effect") or "none")
    group = str(row.get("group") or "?")
    easing: list[str] = []
    accelerate = _compact_number(row.get("accelerate"))
    decelerate = _compact_number(row.get("decelerate"))
    if accelerate:
        easing.append(f"accel {accelerate}")
    if decelerate:
        easing.append(f"decel {decelerate}")
    if not easing:
        easing.append("linear")
    return (
        f"{delay}s · {group} · {effect} · {duration}s · "
        + " · ".join(easing)
    )


def _escape(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _collect_findings(node: Any, found: list[dict[str, Any]]) -> None:
    if isinstance(node, dict):
        if (
            ("code" in node or "message" in node)
            and ("severity" in node or "slide_id" in node)
        ):
            found.append(node)
        for value in node.values():
            _collect_findings(value, found)
    elif isinstance(node, list):
        for value in node:
            _collect_findings(value, found)


def _load_lint(
    deck_dir: Path,
) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    path = deck_dir / "validation" / "deck_lint.json"
    if not path.is_file():
        return {}, []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}, []
    raw: list[dict[str, Any]] = []
    _collect_findings(data, raw)
    by_slide: dict[str, list[dict[str, Any]]] = defaultdict(list)
    deckwide: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()
    for finding in raw:
        severity = str(finding.get("severity") or "info")
        code = str(finding.get("code") or "FINDING")
        message = str(finding.get("message") or "")
        slide_id = finding.get("slide_id")
        key = (str(slide_id), severity, code, message)
        if key in seen:
            continue
        seen.add(key)
        normalized = {
            "severity": severity,
            "code": code,
            "message": message,
            "slide_id": str(slide_id) if isinstance(slide_id, str) else None,
        }
        if isinstance(slide_id, str) and slide_id:
            by_slide[slide_id].append(normalized)
        else:
            deckwide.append(normalized)
    return dict(by_slide), deckwide


def _finding_html(finding: dict[str, Any]) -> str:
    severity = str(finding.get("severity") or "info").lower()
    css = (
        "error"
        if severity == "error"
        else "warning"
        if severity == "warning"
        else "info"
    )
    code = _escape(finding.get("code") or "FINDING")
    message = _escape(finding.get("message") or "")
    return (
        f'<div class="lint-finding"><span class="lint-pill {css}">'
        f"{_escape(severity)}</span><code>{code}</code>"
        f'<span class="lint-message">{message}</span></div>'
    )


def _timeline_rows_html(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return '<li class="tl-empty">此页没有入场动画（静态页）</li>'
    pieces: list[str] = []
    for row in rows:
        summary = _escape(_row_summary(row))
        effect = _escape(row.get("effect") or "none")
        group = _escape(row.get("group") or "?")
        trigger = _escape(row.get("trigger") or "after-previous")
        order = row.get("order")
        order_text = f"order {order}" if isinstance(order, int) else "order —"
        pieces.append(
            '<li class="tl-row" data-group="'
            + group
            + '" data-effect="'
            + effect
            + '"><div class="tl-line"><code class="tl-text">'
            + summary
            + '</code><span class="tl-tags"><span class="tag">'
            + trigger
            + "</span><span class=\"tag\">"
            + _escape(order_text)
            + "</span>"
            + ("" if str(row.get("effect") or "none") in PREVIEWED_EFFECTS else NOT_PREVIEWED)
            + "</span></div></li>"
        )
    return "\n".join(pieces)


def _morph_rows_html(pairs: list[dict[str, str]]) -> str:
    if not pairs:
        return ""
    rows = []
    for pair in pairs:
        label = (
            f"!!{pair['key']}: {pair['from_slide']}#{pair['from']} → "
            f"{pair['to_slide']}#{pair['to']}"
        )
        rows.append(
            '<div class="morph-row" data-pair-key="'
            + _escape(pair["key"])
            + '" data-from="'
            + _escape(pair["from"])
            + '" data-to="'
            + _escape(pair["to"])
            + '"><span class="pill morph">Morph</span><code>'
            + _escape(label)
            + "</code></div>"
        )
    return '<div class="morph-list"><div class="side-heading">Morph pairs</div>' + "".join(rows) + "</div>"


def _transition_html(transition: dict[str, Any], previous_slide_id: str | None, why: str = "") -> str:
    effect = _escape(transition.get("effect") or "fade")
    duration = _format_seconds(transition.get("duration"), 0.4)
    source = (
        f'<span class="muted">from {_escape(previous_slide_id)}</span>'
        if previous_slide_id
        else ""
    )
    direction = (transition.get("effect_options") or {}).get("direction")
    if direction:
        source = f'<span class="muted">{_escape(direction)}</span>' + source
    if str(transition.get("effect") or "fade") not in PREVIEWED_TRANSITIONS:
        source += NOT_PREVIEWED
    if why:
        source += f'<span class="muted">{_escape(why)}</span>'
    return (
        '<div class="transition-row"><span class="side-label">Transition</span>'
        f'<span class="pill effect">{effect}</span><code>{duration}s</code>'
        f"{source}</div>"
    )


def _meta_html(
    storyboard_slide: dict[str, Any] | None,
    findings: list[dict[str, Any]],
) -> str:
    storyboard_slide = storyboard_slide or {}
    archetype = _escape(storyboard_slide.get("archetype") or "—")
    density = _escape(storyboard_slide.get("density") or "—")
    message = _escape(storyboard_slide.get("message") or "—")
    notes = _escape(storyboard_slide.get("notes") or "—")
    lint = "".join(_finding_html(finding) for finding in findings)
    if not lint:
        lint = '<span class="meta-empty">暂无 deck_lint 结果</span>'
    return (
        '<footer class="slide-meta">'
        '<div class="meta-box"><span class="meta-label">Archetype</span>'
        f'<span class="meta-value">{archetype}</span></div>'
        '<div class="meta-box"><span class="meta-label">Density</span>'
        f'<span class="meta-value">{density}</span></div>'
        '<div class="meta-box wide"><span class="meta-label">Message</span>'
        f'<span class="meta-value">{message}</span></div>'
        '<div class="meta-box wide"><span class="meta-label">Speaker notes</span>'
        f'<span class="meta-value notes">{notes}</span></div>'
        '<div class="meta-box wide"><span class="meta-label">Deck lint</span>'
        f'<div class="lint-list">{lint}</div></div>'
        "</footer>"
    )


def _slide_card_html(
    *,
    index: int,
    slide_id: str,
    svg_html: str,
    slide_config: dict[str, Any],
    transition: dict[str, Any],
    rows: list[dict[str, Any]],
    morph_pairs: list[dict[str, str]],
    storyboard_slide: dict[str, Any] | None,
    findings: list[dict[str, Any]],
    previous_slide_id: str | None,
) -> str:
    message = (
        str(storyboard_slide.get("message"))
        if isinstance(storyboard_slide, dict) and storyboard_slide.get("message")
        else slide_id
    )
    role = (
        str(storyboard_slide.get("role"))
        if isinstance(storyboard_slide, dict) and storyboard_slide.get("role")
        else "—"
    )
    archetype = (
        str(storyboard_slide.get("archetype"))
        if isinstance(storyboard_slide, dict) and storyboard_slide.get("archetype")
        else "—"
    )
    morph_button = ""
    if morph_pairs:
        morph_button = (
            f'<button class="morph" data-action="morph" data-index="{index}">'
            "Preview Morph Transition</button>"
        )
    transition_source = previous_slide_id if index > 0 else None
    why = str(((storyboard_slide or {}).get("motion") or {}).get("why") or "")
    return (
        f'<article class="slide-card" data-slide-index="{index}" '
        f'data-slide-id="{_escape(slide_id)}" '
        f'id="slide-card-{_escape(slide_id)}">'
        '<header class="slide-head"><div class="slide-ident">'
        f'<span class="slide-number">{index + 1:02d}</span><div>'
        f'<h2>{_escape(message)}</h2>'
        f'<div class="slide-sub">{_escape(slide_id)} · {_escape(role)} · '
        f"{_escape(archetype)}</div></div></div>"
        '<div class="actions">'
        f'<button class="primary" data-action="play" data-index="{index}">'
        "Play Entrance</button>"
        f'<button data-action="reset" data-index="{index}">Reset</button>'
        f"{morph_button}</div></header>"
        '<div class="slide-body"><div class="stage-wrap">'
        f'<div class="stage" data-stage-index="{index}">{svg_html}'
        '<div class="morph-host"></div></div>'
        f"{_transition_html(transition, transition_source, why)}</div>"
        '<aside class="timeline"><div class="timeline-head"><h3>Timeline</h3>'
        '<span class="muted">resolved rows</span></div>'
        f'<ol class="tl-list">{_timeline_rows_html(rows)}</ol>'
        f"{_morph_rows_html(morph_pairs)}</aside></div>"
        f"{_meta_html(storyboard_slide, findings)}"
        "</article>"
    )


def _json_for_script(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def _data_payload(
    slides: list[dict[str, Any]],
) -> dict[str, Any]:
    return {"slides": slides}


_PAGE_TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__DECK_NAME__ · Motion Preview</title>
<style>
__DECK_FONTS__
  :root {
    color-scheme: dark;
    --bg: #080a0d;
    --panel: #10141a;
    --panel-2: #151a22;
    --line: rgba(255, 255, 255, 0.09);
    --line-strong: rgba(255, 255, 255, 0.18);
    --text: #edf2f8;
    --muted: #8e9aac;
    --accent: #7fe3c4;
    --accent-2: #f4c97a;
    --danger: #ff8f9c;
    --mono: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
    --sans: ui-sans-serif, -apple-system, "Segoe UI", Roboto, "Helvetica Neue",
      Arial, "Microsoft YaHei", "PingFang SC", sans-serif;
  }
  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; }
  body {
    margin: 0;
    background:
      radial-gradient(1100px 520px at 82% -8%, rgba(127, 227, 196, 0.12), transparent 62%),
      radial-gradient(900px 500px at 8% 8%, rgba(244, 201, 122, 0.07), transparent 60%),
      var(--bg);
    color: var(--text);
    font-family: var(--sans);
    -webkit-font-smoothing: antialiased;
  }
  button {
    font: inherit;
    color: inherit;
    border: 1px solid var(--line-strong);
    background: rgba(255, 255, 255, 0.04);
    border-radius: 999px;
    padding: 8px 13px;
    cursor: pointer;
    transition: background 160ms ease, border-color 160ms ease,
      transform 160ms ease;
  }
  button:hover { background: rgba(255, 255, 255, 0.09); border-color: rgba(255, 255, 255, 0.32); }
  button:active { transform: translateY(1px); }
  button.primary {
    background: var(--accent);
    color: #07120e;
    border-color: transparent;
    font-weight: 700;
  }
  button.primary:hover { background: #9ff0d8; }
  button.morph { border-color: rgba(127, 227, 196, 0.4); color: var(--accent); }
  button:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
  code { font-family: var(--mono); }
  .topbar {
    position: sticky;
    top: 0;
    z-index: 40;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    gap: 20px;
    align-items: center;
    padding: 14px 28px;
    background: rgba(8, 10, 13, 0.82);
    border-bottom: 1px solid var(--line);
    backdrop-filter: blur(18px);
  }
  .eyebrow {
    color: var(--accent);
    font-size: 11px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    font-weight: 700;
  }
  .brand h1 { margin: 3px 0 0; font-size: 21px; letter-spacing: -0.02em; }
  .summary { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .badge, .pill, .tag, .lint-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    border: 1px solid var(--line);
    border-radius: 999px;
    padding: 3px 9px;
    font-size: 11px;
    line-height: 1.5;
    white-space: nowrap;
  }
  .badge { background: rgba(255, 255, 255, 0.04); color: var(--muted); }
  .badge.motion { color: var(--accent); border-color: rgba(127, 227, 196, 0.35); background: rgba(127, 227, 196, 0.08); }
  .badge.lint-error, .lint-pill.error { color: var(--danger); border-color: rgba(255, 143, 156, 0.35); background: rgba(255, 143, 156, 0.08); }
  .badge.lint-warning, .lint-pill.warning { color: var(--accent-2); border-color: rgba(244, 201, 122, 0.35); background: rgba(244, 201, 122, 0.08); }
  .lint-pill.info { color: #a9c8ff; border-color: rgba(169, 200, 255, 0.3); background: rgba(169, 200, 255, 0.08); }
  .controls { display: flex; gap: 8px; flex-wrap: wrap; }
  .deck { width: min(1480px, calc(100% - 40px)); margin: 22px auto 0; }
  .deck-note {
    display: flex;
    justify-content: space-between;
    gap: 18px;
    align-items: center;
    margin: 0 0 18px;
    padding: 11px 15px;
    border: 1px solid var(--line);
    border-radius: 13px;
    color: var(--muted);
    font-size: 12.5px;
    background: rgba(255, 255, 255, 0.025);
  }
  .deck-note strong { color: var(--text); font-weight: 600; }
  .slide-card {
    scroll-margin-top: 92px;
    margin: 0 0 22px;
    border: 1px solid var(--line);
    border-radius: 18px;
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
    box-shadow: 0 22px 70px rgba(0, 0, 0, 0.35);
    overflow: hidden;
    transition: border-color 180ms ease, box-shadow 180ms ease;
  }
  .slide-card.is-active, .slide-card:focus-within {
    border-color: rgba(127, 227, 196, 0.42);
    box-shadow: 0 24px 80px rgba(0, 0, 0, 0.45), 0 0 0 1px rgba(127, 227, 196, 0.14) inset;
  }
  .slide-head {
    display: flex;
    justify-content: space-between;
    gap: 18px;
    align-items: center;
    padding: 16px 18px;
    border-bottom: 1px solid var(--line);
    background: rgba(255, 255, 255, 0.018);
  }
  .slide-ident { display: flex; align-items: center; gap: 13px; min-width: 0; }
  .slide-number {
    display: grid;
    place-items: center;
    width: 36px;
    height: 36px;
    flex: 0 0 36px;
    border-radius: 10px;
    border: 1px solid var(--line-strong);
    color: var(--accent);
    font-family: var(--mono);
    font-size: 12px;
    background: rgba(0, 0, 0, 0.22);
  }
  .slide-ident h2 {
    margin: 0;
    font-size: 17px;
    letter-spacing: -0.01em;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .slide-sub { margin-top: 3px; color: var(--muted); font-size: 11.5px; }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; justify-content: flex-end; }
  .slide-body {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 340px;
    gap: 0;
  }
  .stage-wrap {
    padding: 18px;
    min-width: 0;
    background:
      radial-gradient(700px 300px at 50% 0%, rgba(127, 227, 196, 0.05), transparent 70%),
      #0a0d12;
  }
  .stage {
    position: relative;
    width: 100%;
    aspect-ratio: 16 / 9;
    overflow: hidden;
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.15);
    background: #0c1016;
    box-shadow: 0 16px 50px rgba(0, 0, 0, 0.45);
    transform-origin: center center;
  }
  .stage > svg {
    position: relative;
    z-index: 1;
    display: block;
    width: 100%;
    height: 100%;
  }
  .morph-host {
    position: absolute;
    inset: 0;
    z-index: 5;
    pointer-events: none;
  }
  .stage > .ghost {
    position: absolute;
    inset: 0;
    z-index: 0;
  }
  .morph-layer {
    position: absolute;
    inset: 0;
    pointer-events: none;
    will-change: transform, opacity;
    transform-origin: 0 0;
  }
  .transition-row {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 12px;
    color: var(--muted);
    font-size: 12px;
  }
  .side-label, .side-heading {
    color: var(--muted);
    font-size: 10.5px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    font-weight: 700;
  }
  .timeline {
    border-left: 1px solid var(--line);
    padding: 17px 17px 18px;
    background: rgba(0, 0, 0, 0.14);
    min-width: 0;
  }
  .timeline-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10px;
    margin-bottom: 12px;
  }
  .timeline-head h3 { margin: 0; font-size: 14px; }
  .muted { color: var(--muted); font-size: 11.5px; }
  .tl-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
  .tl-row {
    padding: 9px 10px;
    border: 1px solid var(--line);
    border-radius: 9px;
    background: rgba(255, 255, 255, 0.025);
  }
  .tl-line { display: grid; gap: 6px; }
  .tl-text {
    color: #d9e6f4;
    font-size: 11.5px;
    line-height: 1.5;
    white-space: normal;
    overflow-wrap: anywhere;
  }
  .tl-tags { display: flex; flex-wrap: wrap; gap: 5px; }
  .tag { color: var(--muted); padding: 1px 7px; font-size: 10px; }
  .tl-empty { color: var(--muted); font-size: 12px; padding: 10px 0; }
  .morph-list { margin-top: 16px; display: grid; gap: 8px; }
  .morph-row {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    flex-wrap: wrap;
    padding: 8px 9px;
    border: 1px solid rgba(127, 227, 196, 0.22);
    border-radius: 9px;
    background: rgba(127, 227, 196, 0.05);
  }
  .morph-row code { font-size: 10.5px; color: var(--accent); overflow-wrap: anywhere; }
  .pill.morph { color: var(--accent); border-color: rgba(127, 227, 196, 0.35); background: rgba(127, 227, 196, 0.1); }
  .pill.effect { color: var(--accent-2); border-color: rgba(244, 201, 122, 0.3); background: rgba(244, 201, 122, 0.08); }
  .slide-meta {
    display: grid;
    grid-template-columns: 160px 120px minmax(0, 1fr) minmax(0, 1.25fr) minmax(0, 1fr);
    gap: 1px;
    border-top: 1px solid var(--line);
    background: var(--line);
  }
  .meta-box {
    display: grid;
    align-content: start;
    gap: 5px;
    padding: 12px 14px;
    background: var(--panel);
    min-width: 0;
  }
  .meta-label {
    color: var(--muted);
    font-size: 10px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    font-weight: 700;
  }
  .meta-value { font-size: 12.5px; line-height: 1.55; overflow-wrap: anywhere; }
  .meta-value.notes { white-space: pre-wrap; color: #c7d2e0; }
  .lint-list { display: grid; gap: 5px; }
  .lint-finding { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px; font-size: 11px; line-height: 1.45; }
  .lint-finding code { color: var(--accent-2); font-size: 10.5px; }
  .lint-message { color: var(--muted); }
  .meta-empty { color: var(--muted); font-size: 11.5px; }
  .page-foot {
    width: min(1480px, calc(100% - 40px));
    margin: 0 auto;
    padding: 4px 0 34px;
    color: var(--muted);
    font-size: 11.5px;
  }
  @media (max-width: 1120px) {
    .topbar { grid-template-columns: 1fr; gap: 10px; }
    .summary, .controls { justify-content: flex-start; }
    .slide-body { grid-template-columns: 1fr; }
    .timeline { border-left: 0; border-top: 1px solid var(--line); }
    .slide-meta { grid-template-columns: 1fr 1fr; }
  }
  @media (max-width: 700px) {
    .deck, .page-foot { width: calc(100% - 20px); }
    .topbar { padding: 12px 14px; }
    .slide-head { flex-direction: column; align-items: flex-start; }
    .actions { justify-content: flex-start; }
    .slide-meta { grid-template-columns: 1fr; }
    .deck-note { flex-direction: column; align-items: flex-start; }
  }
  @media (prefers-reduced-motion: reduce) {
    html { scroll-behavior: auto; }
    .slide-card, button { transition: none; }
  }
</style>
</head>
<body>
<header class="topbar" data-motion="__MOTION__">
  <div class="brand">
    <div class="eyebrow">deck-designer · G3 motion review</div>
    <h1>__DECK_NAME__</h1>
  </div>
  <div class="summary">
    <span class="badge motion">motion · __MOTION__</span>
    <span class="badge">__SLIDE_COUNT__ slides</span>
    __LINT_SUMMARY__
  </div>
  <div class="controls">
    <button class="primary" data-action="play-all">Play Full Deck</button>
    <button data-action="reset-all">Reset All</button>
  </div>
</header>
<main class="deck">
  <div class="deck-note">
    <span><strong>浏览器审片近似。</strong> 入场、转场与 Morph 用 Web Animations API 近似模拟；最终请以 PowerPoint 365 的实际播放为准。</span>
    <span>点击每页 <strong>Play Entrance</strong> 看单页节奏，<strong>Preview Morph Transition</strong> 检查共享元素是否真的连续。</span>
  </div>
  __SLIDES_HTML__
</main>
<footer class="page-foot">
  Generated from <code>animations.json</code> + <code>svg_output/*.svg</code> by <code>preview_motion.py</code>.
</footer>
<script type="application/json" id="deck-data">__DECK_DATA__</script>
<script>
(() => {
  "use strict";

  const DATA = JSON.parse(document.getElementById("deck-data").textContent);
  const slideOf = (index) => document.querySelector(`[data-slide-index="${index}"]`);
  const stageOf = (index) => document.querySelector(`[data-stage-index="${index}"]`);
  const stageSvg = (index) => {
    const stage = stageOf(index);
    return stage ? stage.querySelector("svg:not(.ghost)") : null;
  };

  let runToken = 0;

  const wait = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));
  const clamp01 = (value) => {
    const number = Number(value);
    return Number.isFinite(number) ? Math.max(0, Math.min(1, number)) : 0;
  };

  function findGroup(index, groupId) {
    const page = stageSvg(index);  // not the leaving page or a Morph layer
    if (!page) return null;
    for (const element of page.querySelectorAll("[data-group-id]")) {
      if (element.getAttribute("data-group-id") === groupId) return element;
    }
    return null;
  }

  function cancelAnimationsIn(root) {
    for (const animation of document.getAnimations()) {
      const target = animation.effect && animation.effect.target;
      if (target && root.contains(target)) animation.cancel();
    }
  }

  function clearMorphHost(index) {
    const stage = stageOf(index);
    const host = stage && stage.querySelector(".morph-host");
    if (host) host.replaceChildren();
  }

  function cancelSlide(index) {
    const stage = stageOf(index);
    if (!stage) return;
    clearMorphHost(index);
    for (const ghost of stage.querySelectorAll(".ghost")) ghost.remove();
    cancelAnimationsIn(stage);
  }

  function scrollToSlide(index) {
    const card = slideOf(index);
    if (!card) return;
    card.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function easingFor(row) {
    const accelerate = clamp01(row.accelerate || 0);
    const decelerate = clamp01(row.decelerate || 0);
    if (accelerate === 0 && decelerate === 0) return "linear";
    return `cubic-bezier(${accelerate}, 0, ${Math.max(0, 1 - decelerate)}, 1)`;
  }

  function transitionEasing(transition) {
    const effect = (transition && transition.effect) || "fade";
    if (effect === "push") return "cubic-bezier(0.2, 0.8, 0.2, 1)";
    if (effect === "morph") return "cubic-bezier(0.2, 0, 0.2, 1)";
    return "ease-out";
  }

  const ENTRANCE_TRANSFORMS = {
    entrance_faded_zoom: ["scale(0.95)", "scale(1)"],
    entrance_zoom: ["scale(0.88)", "scale(1)"],
    entrance_rise_up: ["translateY(28px)", "translateY(0px)"],
    entrance_ascend: ["translateY(24px)", "translateY(0px)"],
    entrance_descend: ["translateY(-20px)", "translateY(0px)"],
    entrance_float: ["translateY(16px)", "translateY(0px)"],
    entrance_fly: ["translate(-36px, 12px)", "translate(0px, 0px)"],
    entrance_glide: ["translateX(-28px)", "translateX(0px)"],
    entrance_fade: ["none", "none"],
  };

  // `direction` is where the motion travels: "right" starts at the left edge.
  const HIDDEN = {
    right: "inset(0 100% 0 0)",
    left: "inset(0 0 0 100%)",
    up: "inset(100% 0 0 0)",
    down: "inset(0 0 100% 0)",
  };
  const OFFSET = {
    right: "translateX(-100%)",
    left: "translateX(100%)",
    up: "translateY(100%)",
    down: "translateY(-100%)",
  };
  const EXIT = {
    right: "translateX(100%)",
    left: "translateX(-100%)",
    up: "translateY(-100%)",
    down: "translateY(100%)",
  };

  function entranceFrames(row) {
    const effect = row.effect;
    const options = row.effect_options || {};
    if (effect === "emphasis_grow_shrink") {
      return [{ transform: "scale(1)" }, { transform: `scale(${Number(options.size || 100) / 100})` }];
    }
    if (effect === "entrance_appear") {
      return [{ opacity: 0 }, { opacity: 1 }];
    }
    if (effect === "entrance_wipe" || effect === "wipe") {
      return [
        { opacity: 1, clipPath: HIDDEN[options.direction || "down"] },
        { opacity: 1, clipPath: "inset(0 0 0 0)" },
      ];
    }
    const transforms = ENTRANCE_TRANSFORMS[effect] || ["translateY(10px)", "translateY(0px)"];
    return [
      { opacity: 0, transform: transforms[0] },
      { opacity: 1, transform: transforms[1] },
    ];
  }

  function transitionFrames(transition) {
    const effect = (transition && transition.effect) || "fade";
    if (effect === "none") return null;
    const direction = (transition.effect_options || {}).direction || "right";
    if (effect === "push") {
      return [{ transform: OFFSET[direction] }, { transform: "translate(0px, 0px)" }];
    }
    if (effect === "wipe") {
      return [{ clipPath: HIDDEN[direction] }, { clipPath: "inset(0 0 0 0)" }];
    }
    if (effect === "reveal") {
      return [
        { opacity: 0, transform: direction === "left" ? "translateX(5%)" : "translateX(-5%)" },
        { opacity: 1, transform: "translateX(0)" },
      ];
    }
    if (effect === "morph") {
      return [
        { opacity: 0.3, transform: "scale(1.01)" },
        { opacity: 1, transform: "scale(1)" },
      ];
    }
    return [{ opacity: 0 }, { opacity: 1 }];
  }

  // The page that is leaving, kept underneath the new one while the transition runs.
  function addGhost(index, movedGroups = []) {
    const ghost = stageSvg(index - 1).cloneNode(true);
    ghost.classList.add("ghost");
    reprefixSvgIds(ghost, `ghost-${index}-`);
    for (const child of ghost.children) {
      if (movedGroups.includes(child.getAttribute("data-group-id"))) child.style.display = "none";
    }
    stageOf(index).prepend(ghost);
    return ghost;
  }

  async function playEntrance(index, options = {}) {
    const token = runToken;
    cancelSlide(index);
    if (options.scroll !== false) scrollToSlide(index);
    const slide = DATA.slides[index];
    if (!slide) return false;
    const stage = stageOf(index);
    if (!stage) return false;
    const transition = slide.transition || { effect: "fade", duration: 0.4 };
    let baseMs = 0;
    if (options.transition !== false && transition.effect !== "none") {
      const frames = transitionFrames(transition);
      const duration = Math.max(120, Number(transition.duration || 0.4) * 1000);
      const previous = index > 0 ? stageSvg(index - 1) : null;
      if (previous) {
        const ghost = addGhost(index);
        const leaving = transition.effect === "push"
          ? [{ transform: "none" }, { transform: EXIT[(transition.effect_options || {}).direction || "right"] }]
          : [{ opacity: 1 }, { opacity: 1 }];
        ghost.animate(leaving, { duration, easing: transitionEasing(transition), fill: "both" })
          .finished.then(() => ghost.remove(), () => ghost.remove());
      }
      baseMs = duration;
      if (frames) {
        stage.querySelector("svg:not(.ghost)").animate(frames, {
          duration,
          easing: transitionEasing(transition),
          fill: "both",
        });
      }
    }

    let endMs = baseMs;
    const rows = [...(slide.rows || [])].sort((left, right) => (left.order || 0) - (right.order || 0));
    for (const row of rows) {
      const el = findGroup(index, row.group);
      if (!el) {
        console.warn("preview: missing group", slide.id, row.group);
        continue;
      }
      const delay = baseMs + Math.max(0, Number(row.delay || 0) * 1000);
      const duration = Math.max(80, Number(row.duration || 0.4) * 1000);
      if (!el.hasAttribute("transform")) {
        el.style.transformBox = "fill-box";
        el.style.transformOrigin = "center";
      }
      const isEntrance = String(row.effect).startsWith("entrance");
      el.animate(entranceFrames(row), {
        duration,
        delay,
        easing: easingFor(row),
        // Later effects must not override the entrance before they start.
        fill: isEntrance ? "both" : "forwards",
      });
      endMs = Math.max(endMs, delay + duration);
    }

    // Give the declared zero-delay rows a frame to register, then wait for
    // the latest effect to finish before resolving the play sequence.
    await wait(Math.max(0, endMs));
    return token === runToken;
  }

  function resetSlide(index) {
    cancelSlide(index);
    const card = slideOf(index);
    if (card) card.classList.remove("is-active");
  }

  function resetAll() {
    runToken += 1;
    for (const slide of DATA.slides) resetSlide(slide.index);
  }

  async function playFullDeck() {
    resetAll();
    const token = runToken;
    for (const slide of DATA.slides) {
      if (token !== runToken) return;
      const card = slideOf(slide.index);
      document.querySelectorAll(".slide-card.is-active").forEach((element) => {
        element.classList.remove("is-active");
      });
      if (card) card.classList.add("is-active");
      const morphs = Boolean(slide.morph && slide.morph.pairs.length);
      if (morphs) await previewMorph(slide.index);
      if (token !== runToken) return;
      const completed = await playEntrance(slide.index, {
        scroll: !morphs,
        transition: !morphs,
      });
      if (!completed || token !== runToken) return;
      await wait(220);
    }
  }

  function parseBounds(group) {
    // What is really drawn: a number often sits in a much wider zone, and scaling zones would
    // squeeze it. getBBox ignores the group's own transform, so then fall back to the zone.
    if (!group.hasAttribute("transform")) {
      try {
        const box = group.getBBox();
        if (box && box.width > 0 && box.height > 0) {
          return { x: box.x, y: box.y, width: box.width, height: box.height };
        }
      } catch (error) {
        console.warn("preview: getBBox failed", error);
      }
    }
    const raw = group.getAttribute("data-pptx-bounds");
    if (raw) {
      const parts = raw.trim().split(/\s+/).map(Number);
      if (
        parts.length === 4 &&
        parts.every((value) => Number.isFinite(value)) &&
        parts[2] > 0 &&
        parts[3] > 0
      ) {
        return { x: parts[0], y: parts[1], width: parts[2], height: parts[3] };
      }
    }
    return null;
  }

  function viewBoxOf(svg) {
    const live = svg.viewBox && svg.viewBox.baseVal;
    if (live && live.width > 0 && live.height > 0) return live;
    const parts = (svg.getAttribute("viewBox") || "0 0 1280 720")
      .trim()
      .split(/\s+/)
      .map(Number);
    return {
      x: Number.isFinite(parts[0]) ? parts[0] : 0,
      y: Number.isFinite(parts[1]) ? parts[1] : 0,
      width: Number.isFinite(parts[2]) && parts[2] > 0 ? parts[2] : 1280,
      height: Number.isFinite(parts[3]) && parts[3] > 0 ? parts[3] : 720,
    };
  }

  function groupFractions(index, groupId) {
    const group = findGroup(index, groupId);
    const svg = stageSvg(index);
    if (!group || !svg) return null;
    const bounds = parseBounds(group);
    if (!bounds) return null;
    const viewBox = viewBoxOf(svg);
    return {
      fx: (bounds.x - viewBox.x) / viewBox.width,
      fy: (bounds.y - viewBox.y) / viewBox.height,
      fw: bounds.width / viewBox.width,
      fh: bounds.height / viewBox.height,
    };
  }

  function fractionToStage(fraction, stage) {
    const rect = stage.getBoundingClientRect();
    return {
      x: fraction.fx * rect.width,
      y: fraction.fy * rect.height,
      width: fraction.fw * rect.width,
      height: fraction.fh * rect.height,
    };
  }

  function reprefixSvgIds(root, prefix) {
    const idMap = new Map();
    const nodes = [root, ...root.querySelectorAll("[id]")];
    for (const node of nodes) {
      if (!node.id) continue;
      const original = node.id;
      let next = prefix + original;
      let suffix = 2;
      while (document.getElementById(next)) {
        next = `${prefix}${original}-${suffix}`;
        suffix += 1;
      }
      idMap.set(original, next);
      node.id = next;
    }

    const all = [root, ...root.querySelectorAll("*")];
    for (const node of all) {
      for (const attribute of Array.from(node.attributes)) {
        if (attribute.name === "id") continue;
        let value = attribute.value;
        if (!value) continue;
        let changed = false;
        if (value.includes("url(#")) {
          value = value.replace(/url\(\s*#([^)\s]+)\s*\)/g, (match, id) => {
            if (!idMap.has(id)) return match;
            changed = true;
            return `url(#${idMap.get(id)})`;
          });
        }
        if (value.startsWith("#") && idMap.has(value.slice(1))) {
          value = `#${idMap.get(value.slice(1))}`;
          changed = true;
        }
        if (attribute.name === "aria-labelledby" || attribute.name === "aria-describedby") {
          const mapped = value.split(/\s+/).map((token) => idMap.get(token) || token).join(" ");
          if (mapped !== value) {
            value = mapped;
            changed = true;
          }
        }
        if (attribute.name === "begin" || attribute.name === "end") {
          const mapped = value.replace(
            /([A-Za-z_][\w:-]*)(?=\.(?:begin|end|click|mouseover|mouseout|repeat)\b)/g,
            (token) => idMap.get(token) || token,
          );
          if (mapped !== value) {
            value = mapped;
            changed = true;
          }
        }
        if (changed) node.setAttribute(attribute.name, value);
      }
    }
    return idMap;
  }

  async function previewMorph(index) {
    const token = runToken;
    cancelSlide(index);
    const slide = DATA.slides[index];
    if (!slide || !slide.morph || !slide.morph.pairs.length) return;
    scrollToSlide(index);
    const stage = stageOf(index);
    const host = stage && stage.querySelector(".morph-host");
    if (!stage || !host) return;
    const duration = Math.max(
      360,
      Number(
        (slide.transition && slide.transition.duration) ||
          slide.morph.duration ||
          0.8,
      ) * 1000,
    );
    const layers = [];
    const hiddenTargets = [];

    for (const pair of slide.morph.pairs) {
      const sourceGroup = findGroup(index - 1, pair.from);
      const targetGroup = findGroup(index, pair.to);
      if (!sourceGroup || !targetGroup) {
        console.warn("preview: Morph endpoint missing", pair);
        continue;
      }
      const sourceFractions = groupFractions(index - 1, pair.from);
      const targetFractions = groupFractions(index, pair.to);
      if (!sourceFractions || !targetFractions) continue;
      const sourceBounds = fractionToStage(sourceFractions, stage);
      const targetBounds = fractionToStage(targetFractions, stage);
      if (sourceBounds.width <= 0 || sourceBounds.height <= 0) continue;

      const sourceSvg =
        (sourceGroup.ownerSVGElement || sourceGroup.closest("svg"));
      if (!sourceSvg) continue;
      const layer = document.createElement("div");
      layer.className = "morph-layer";
      const clone = sourceSvg.cloneNode(true);
      const safeKey = String(pair.key).replace(/[^A-Za-z0-9_-]/g, "-");
      reprefixSvgIds(clone, `morph-${index}-${safeKey}-`);
      for (const child of Array.from(clone.children)) {
        const tag = child.tagName.toLowerCase();
        if (["defs", "title", "desc", "metadata", "style"].includes(tag)) {
          continue;
        }
        if (child.getAttribute("data-group-id") !== pair.from) {
          child.style.display = "none";
        }
      }
      clone.style.cssText =
        "position:absolute;inset:0;width:100%;height:100%;display:block;";
      layer.appendChild(clone);
      host.appendChild(layer);

      hiddenTargets.push(
        targetGroup.animate(
          [
            { opacity: 0, offset: 0 },
            { opacity: 0, offset: 0.72 },
            { opacity: 1, offset: 1 },
          ],
          { duration, easing: "linear", fill: "both" },
        ),
      );

      const scaleX = targetBounds.width / sourceBounds.width;
      const scaleY = targetBounds.height / sourceBounds.height;
      const translateX = targetBounds.x - scaleX * sourceBounds.x;
      const translateY = targetBounds.y - scaleY * sourceBounds.y;
      layer.animate(
        [
          { transform: "translate(0px, 0px) scale(1, 1)", opacity: 1, offset: 0 },
          {
            transform: `translate(${translateX}px, ${translateY}px) scale(${scaleX}, ${scaleY})`,
            opacity: 1,
            offset: 0.84,
          },
          {
            transform: `translate(${translateX}px, ${translateY}px) scale(${scaleX}, ${scaleY})`,
            opacity: 0,
            offset: 1,
          },
        ],
        {
          duration,
          easing: "cubic-bezier(0.2, 0, 0.2, 1)",
          fill: "both",
        },
      );
      layers.push(layer);
    }

    // Objects with their own entrance are not on the page yet while the Morph runs.
    for (const row of slide.rows || []) {
      const el = findGroup(index, row.group);
      if (el && String(row.effect).startsWith("entrance")) {
        hiddenTargets.push(el.animate([{ opacity: 0 }, { opacity: 0 }], { duration, fill: "both" }));
      }
    }

    if (!layers.length) {
      console.warn("preview: no usable Morph pairs on", slide.id);
      return;
    }

    const destinationSvg = stageSvg(index);
    const ghost = addGhost(index, slide.morph.pairs.map((pair) => pair.from));
    let destinationFade = null;
    if (destinationSvg) {
      destinationFade = destinationSvg.animate(
        [{ opacity: 0 }, { opacity: 1 }],
        { duration, easing: "ease-out", fill: "both" },
      );
    }

    await wait(duration);
    if (token !== runToken) return;
    for (const layer of layers) layer.remove();
    ghost.remove();
    for (const animation of hiddenTargets) animation.cancel();
    if (destinationFade) destinationFade.cancel();
  }

  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-action]");
    if (!button) return;
    const action = button.getAttribute("data-action");
    const index = Number(button.getAttribute("data-index"));
    if (action === "play") {
      playEntrance(index);
    } else if (action === "reset") {
      resetSlide(index);
    } else if (action === "morph") {
      previewMorph(index);
    } else if (action === "play-all") {
      playFullDeck();
    } else if (action === "reset-all") {
      resetAll();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      resetAll();
      for (const slide of DATA.slides) clearMorphHost(slide.index);
    }
  });
})();
</script>
</body>
</html>
"""


def _deck_font_css(deck: Path, svg_files: list[Path]) -> str:
    """The deck's own fonts, inlined: widths and line shapes in the preview match the slides."""
    script_dir = str(Path(__file__).resolve().parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    try:
        import fonts  # noqa: PLC0415 - needs fontTools, which the preview can do without

        text = "".join(sorted({c for p in svg_files for c in "".join(ET.parse(p).getroot().itertext())}))
        return fonts.build_embedded_font_css(deck, text)
    except Exception as exc:  # noqa: BLE001 - a preview with fallback fonts still shows the motion
        print(f"WARNING: preview uses system fonts: {exc}", file=sys.stderr)
        return ""


def build_motion_preview(
    deck_dir: Path | str,
    *,
    output_path: Path | str | None = None,
) -> Path:
    """Build a self-contained motion/Morph review page for one deck."""

    deck = Path(deck_dir).expanduser().resolve()
    if not deck.is_dir():
        raise MotionPreviewError(f"deck directory does not exist: {deck}")
    svg_dir = deck / "svg_output"
    svg_files = sorted(svg_dir.glob("*.svg")) if svg_dir.is_dir() else []
    if not svg_files:
        raise MotionPreviewError(
            f"no SVGs found in {svg_dir}; author the slide pages first"
        )
    animations_path = deck / "animations.json"
    if not animations_path.is_file():
        raise MotionPreviewError(
            f"animations.json is missing from {deck}; run motion_compile.py first"
        )
    animations = _read_json(animations_path)
    storyboard = _optional_json(deck / "storyboard.json")
    style = _optional_json(deck / "style.json")
    lint_by_slide, deckwide_lint = _load_lint(deck)

    animation_slides = animations.get("slides")
    if not isinstance(animation_slides, dict):
        animation_slides = {}
    storyboard_slides: dict[str, dict[str, Any]] = {}
    if isinstance(storyboard, dict):
        for slide in storyboard.get("slides", []):
            if isinstance(slide, dict) and isinstance(slide.get("id"), str):
                storyboard_slides[slide["id"]] = slide

    deck_name = (
        str(storyboard.get("deck"))
        if isinstance(storyboard, dict) and storyboard.get("deck")
        else deck.name
    )
    motion_language = ""
    if isinstance(storyboard, dict) and storyboard.get("motion_language"):
        motion_language = str(storyboard["motion_language"])
    elif isinstance(style, dict) and style.get("motion_language"):
        motion_language = str(style["motion_language"])
    if not motion_language:
        motion_language = "custom"

    slide_ids = [path.stem for path in svg_files]
    slides_html: list[str] = []
    js_slides: list[dict[str, Any]] = []
    for index, svg_path in enumerate(svg_files):
        slide_id = svg_path.stem
        slide_config = animation_slides.get(slide_id)
        if not isinstance(slide_config, dict):
            slide_config = {}
        transition = _transition_for(slide_config, animations)
        rows = _rows_for(slide_config)
        previous_slide_id = slide_ids[index - 1] if index > 0 else None
        morph_pairs = _morph_pairs_for(slide_id, slide_config, previous_slide_id)
        storyboard_slide = storyboard_slides.get(slide_id)
        findings = lint_by_slide.get(slide_id, [])
        svg_html = _inline_svg(svg_path, index)
        slides_html.append(
            _slide_card_html(
                index=index,
                slide_id=slide_id,
                svg_html=svg_html,
                slide_config=slide_config,
                transition=transition,
                rows=rows,
                morph_pairs=morph_pairs,
                storyboard_slide=storyboard_slide,
                findings=findings,
                previous_slide_id=previous_slide_id,
            )
        )

        js_rows = []
        for row in rows:
            js_rows.append(
                {
                    "group": str(row.get("group") or ""),
                    "effect": str(row.get("effect") or "none"),
                    "duration": _number(row.get("duration"), 0.4),
                    "delay": _number(row.get("delay"), 0.0),
                    "accelerate": _number(row.get("accelerate"), 0.0),
                    "decelerate": _number(row.get("decelerate"), 0.0),
                    "trigger": str(row.get("trigger") or "after-previous"),
                    "order": (
                        row.get("order")
                        if isinstance(row.get("order"), int)
                        and not isinstance(row.get("order"), bool)
                        else None
                    ),
                    "effect_options": (
                        row.get("effect_options")
                        if isinstance(row.get("effect_options"), dict)
                        else {}
                    ),
                }
            )
        morph_js = None
        if morph_pairs:
            morph_js = {
                "duration": _number(
                    (slide_config.get("morph") or {}).get("duration"),
                    _number(transition.get("duration"), 0.8),
                ),
                "pairs": morph_pairs,
            }
        js_slides.append(
            {
                "index": index,
                "id": slide_id,
                "transition": transition,
                "rows": js_rows,
                "morph": morph_js,
            }
        )

    lint_summary = ""
    if deckwide_lint:
        error_count = sum(
            1 for finding in deckwide_lint if finding["severity"] == "error"
        )
        warning_count = sum(
            1 for finding in deckwide_lint if finding["severity"] == "warning"
        )
        css = "lint-error" if error_count else "lint-warning"
        lint_summary = (
            f'<span class="badge {css}">{error_count} errors · '
            f"{warning_count} warnings</span>"
        )
    elif lint_by_slide:
        all_findings = [
            finding for findings in lint_by_slide.values() for finding in findings
        ]
        error_count = sum(
            1 for finding in all_findings if finding["severity"] == "error"
        )
        warning_count = sum(
            1 for finding in all_findings if finding["severity"] == "warning"
        )
        css = "lint-error" if error_count else "lint-warning"
        lint_summary = (
            f'<span class="badge {css}">lint · {error_count} errors · '
            f"{warning_count} warnings</span>"
        )

    page = (
        _PAGE_TEMPLATE.replace("__DECK_NAME__", _escape(deck_name))
        .replace("__DECK_FONTS__", _deck_font_css(deck, svg_files))
        .replace("__MOTION__", _escape(motion_language))
        .replace("__SLIDE_COUNT__", str(len(svg_files)))
        .replace("__LINT_SUMMARY__", lint_summary)
        .replace("__SLIDES_HTML__", "\n".join(slides_html))
        .replace("__DECK_DATA__", _json_for_script(_data_payload(js_slides)))
    )

    destination = (
        Path(output_path).expanduser()
        if output_path is not None
        else deck / "preview" / "index.html"
    )
    if not destination.is_absolute():
        destination = (Path.cwd() / destination).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(page, encoding="utf-8")
    return destination


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate the G3 motion and Morph browser preview."
    )
    parser.add_argument("deck_dir", help="Deck directory")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output HTML path; default <deck>/preview/index.html",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        output = build_motion_preview(args.deck_dir, output_path=args.output)
    except (MotionPreviewError, OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Motion preview written: {output}")
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
