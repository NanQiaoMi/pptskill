#!/usr/bin/env python3
"""PR S: choose page transitions from how neighbouring pages relate, and check the exported motion.

    motion_plan.py suggest <deck> [--write]     # propose a transition, a reason and Morph pairs
    motion_plan.py verify <deck> [--pptx FILE]  # compare the exported PPTX with animations.json

`suggest --write` fills only slides that still have `motion.transition: "default"` and no
`motion.why`; anything you decided yourself stays.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import asset_kit  # noqa: E402
import asset_plan  # noqa: E402

RELATIONS = {
    "default": "同一话题继续，淡入",
    "advance": "步骤或时间推进，同方向推入",
    "section": "换章，用该风格的章节切换",
    "continuity": "同一对象延续，Morph",
}
MAX_STRONG_RUN = 2
_CN = {c: i for i, c in enumerate("一二三四五六七八九十", 1)}
_STEP_RE = re.compile(
    r"第\s*([一二三四五六七八九十]|\d{1,2})\s*(步|阶段|周|季度|个月|年|天)|(步骤|阶段|step|phase)\s*([一二三四五六七八九十]|\d{1,2})", re.I
)
_YEAR_RE = re.compile(r"(?<!\d)((?:19|20)\d\d)\s*年")
_QUARTER_RE = re.compile(r"\bQ([1-4])\b", re.I)
_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?\s*[%％]?")
_TURNS = {"紧张": {"释然", "温暖", "震撼"}, "好奇": {"释然", "震撼"}, "释然": {"震撼"}}


@dataclass
class Suggestion:
    slide_id: str
    transition: str
    why: str
    # Group ids of (previous slide, this slide) and the shared key.
    pair: tuple[str, str, str] | None = None
    is_asset: bool = False


@dataclass
class MotionPlan:
    suggestions: list[Suggestion] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _title(slide: dict[str, Any]) -> str:
    copy = slide.get("copy") or {}
    return " ".join(str(t) for t in (copy.get("headline"), slide.get("message")) if t)


def step_marker(text: str) -> tuple[str, int] | None:
    """("步", 2) for “第二步”, ("年", 2025) for “2025 年”, ("季度", 3) for “Q3”."""
    if found := _STEP_RE.search(text):
        raw, unit = (found.group(1), found.group(2)) if found.group(1) else (found.group(4), found.group(3).lower())
        return unit, _CN.get(raw) or int(raw)
    quarters = {int(q) for q in _QUARTER_RE.findall(text)}
    if quarters:  # “Q3 没完成，Q4 停开新店” compares two quarters; it is not a step of its own
        return ("季度", quarters.pop()) if len(quarters) == 1 else None
    if found := _YEAR_RE.search(text):
        return "年", int(found.group(1))
    return None


def _shared_asset(before: dict[str, Any], after: dict[str, Any]) -> str | None:
    def assets(slide: dict[str, Any]) -> list[str]:
        return [asset_kit.group_id_for(i) for i in slide.get("images") or [] if i.get("kind") == "cutout"]

    return next((a for a in assets(after) if a in assets(before)), None)


def _number_group(deck: Path, slide: dict[str, Any], number: str) -> str | None:
    """The motion unit on the drawn page that is mostly this number."""
    path = deck / "svg_output" / f"{slide['id']}.svg"
    if not path.is_file():
        return None
    units = {u.get("id") for u in (slide.get("motion") or {}).get("units") or []}
    for group in ET.parse(path).getroot():
        text = re.sub(r"\s", "", "".join(group.itertext()))
        if group.get("id") in units and number in text and len(number) >= 0.5 * len(text):
            return str(group.get("id"))
    return None


def _shared_number(deck: Path, before: dict[str, Any], after: dict[str, Any]) -> tuple[str, str, str] | None:
    hero = str((before.get("copy") or {}).get("hero") or "")
    for raw in _NUMBER_RE.findall(hero):
        number = re.sub(r"\s", "", raw)
        source, target = _number_group(deck, before, number), _number_group(deck, after, number)
        if len(number) >= 2 and source and target:
            return source, target, number
    return None


def _relation(deck: Path, before: dict[str, Any], after: dict[str, Any]) -> Suggestion:
    slide_id = str(after["id"])
    if asset := _shared_asset(before, after):
        return Suggestion(slide_id, "continuity", "两页用同一件素材，让它从上一页移到这里", (asset, asset, asset), True)
    if after.get("role") == "section" or after.get("archetype") == "section-break":
        return Suggestion(slide_id, "section", "新的一章从这页开始")
    if number := _shared_number(deck, before, after):
        source, target, value = number
        return Suggestion(slide_id, "continuity", f"{value} 从上一页的主角变成这页的依据", (source, target, "hero-number"))
    first, second = step_marker(_title(before)), step_marker(_title(after))
    if before.get("role") != "cover" and first and second and first[0] == second[0] and second[1] > first[1]:
        return Suggestion(slide_id, "advance", f"从{first[1]}到{second[1]}（{first[0]}），内容向前推进")
    if before.get("archetype") == after.get("archetype") and after.get("archetype") in ("timeline", "process-flow"):
        return Suggestion(slide_id, "advance", "两页是同一条流程的前后段")
    feelings = [str((s.get("design_intent") or {}).get("feeling") or "") for s in (before, after)]
    # The page after the cover starts the talk; nothing has turned yet.
    if before.get("role") != "cover" and feelings[1] in _TURNS.get(feelings[0], ()):
        return Suggestion(slide_id, "section", f"情绪从{feelings[0]}转到{feelings[1]}，故事在这里转折")
    return Suggestion(slide_id, "default", "同一话题继续")


def suggest(deck_dir: Path | str) -> MotionPlan:
    deck = Path(deck_dir).resolve()
    slides = asset_plan._load(deck / "storyboard.json").get("slides") or []
    if not slides:
        raise ValueError(f"No readable storyboard.json with slides in {deck}")
    plan = MotionPlan()
    run = 0
    for before, after in zip(slides, slides[1:]):
        item = _relation(deck, before, after)
        if item.transition in ("section", "continuity"):
            run += 1
            if run > MAX_STRONG_RUN:
                plan.notes.append(f"{item.slide_id}：本可用 {item.transition}，但前面已连续 {MAX_STRONG_RUN} 页强切换，改为淡入")
                item = Suggestion(item.slide_id, "default", "前面连续强切换，这页放缓")
                run = 0
        else:
            run = 0
        plan.suggestions.append(item)
    software = str((asset_plan._load(deck / "brief.json").get("delivery") or {}).get("software") or "PowerPoint")
    if not software.casefold().startswith("powerpoint"):
        plan.notes.append(f"交付软件是 {software}：Morph 会退回淡入，推入和章节切换未经真机确认")
    if not any(s.transition == "continuity" for s in plan.suggestions):
        plan.notes.append("没有找到真实的延续对象，这份 deck 可以不用 Morph；若有核心数字或主角素材会再次出现，可手动写 morph_to_next")
    return plan


def _add_unit(slide: dict[str, Any], unit_id: str, role: str) -> None:
    units = slide["motion"]["units"]
    if all(u.get("id") != unit_id for u in units):
        units.append({"id": unit_id, "role": role})


def write(deck_dir: Path | str, plan: MotionPlan) -> int:
    """Write the suggestions into the storyboard; also let hero assets enter the page."""
    path = Path(deck_dir).resolve() / "storyboard.json"
    board = asset_plan._load(path)
    slides = board["slides"]
    positions = {str(s["id"]): i for i, s in enumerate(slides)}
    written = 0
    for item in plan.suggestions:
        index = positions[item.slide_id]
        slide, before = slides[index], slides[index - 1]
        motion = slide["motion"]
        if motion.get("why") or motion.get("transition") != "default" or before.get("morph_to_next"):
            continue
        motion["transition"], motion["why"] = item.transition, item.why
        written += 1
        if item.pair:
            source, target, key = item.pair
            if item.is_asset:
                _add_unit(before, source, "visual" if _is_hero_asset(before) else "decor")
                _add_unit(slide, target, "decor")
            before["morph_to_next"] = {source: {"key": key, "to": target}}
    for slide in slides:
        for image in slide.get("images") or []:
            if image.get("kind") == "cutout" and _is_hero_asset(slide):
                _add_unit(slide, asset_kit.group_id_for(image), "visual")
    path.write_text(json.dumps(board, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return written


def _is_hero_asset(slide: dict[str, Any]) -> bool:
    return any(
        i.get("kind") == "cutout" and asset_kit.recipe_for(slide, i) == "hero-object" for i in slide.get("images") or []
    )


# ------------------------------------------------------------------ reading an export back

_P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
_P14 = "{http://schemas.microsoft.com/office/powerpoint/2010/main}"
_DIRECTIONS = {"left": "l", "right": "r", "up": "u", "down": "d"}


def _local(tag: Any) -> str:
    return str(tag).rsplit("}", 1)[-1]


def _read_slide(root: Any) -> tuple[dict[str, Any], list[tuple[str, int, str, float]]]:
    """(transition, animation rows as (shape name, preset id, preset class, delay))."""
    transition: dict[str, Any] = {"effect": "none"}
    found = next(root.iter(f"{_P}transition"), None)  # the first one is the full version, before any fallback
    if found is not None:
        effect = next((c for c in found if _local(c.tag) not in ("sndAc", "extLst")), None)
        transition = {
            "effect": _local(effect.tag) if effect is not None else "none",
            "direction": effect.get("dir") if effect is not None else None,
            "duration": int(found.get(f"{_P14}dur") or 0) / 1000,
        }
    names = {e.get("id"): e.get("name") for e in root.iter(f"{_P}cNvPr")}
    rows = []
    for node in root.iter(f"{_P}cTn"):
        if node.get("presetClass"):
            target = next(node.iter(f"{_P}spTgt"), None)
            start = node.find(f"{_P}stCondLst/{_P}cond")
            rows.append((
                str(names.get(target.get("spid")) if target is not None else ""), int(node.get("presetID") or 0),
                str(node.get("presetClass")), int((start.get("delay") if start is not None else 0) or 0) / 1000,
            ))
    return transition, rows


def _presets() -> dict[str, int]:
    import engine  # noqa: PLC0415

    data = json.loads((engine.find_engine_dir() / "scripts" / "pptx_animation_presets.json").read_text("utf-8"))
    return {e["key"]: int(e["preset_id"]) for e in data["effects"]}


def verify(deck_dir: Path | str, pptx: Path | str | None = None) -> list[str]:
    """Differences between animations.json and what the PPTX really contains; empty = identical."""
    from pptx import Presentation  # noqa: PLC0415

    deck = Path(deck_dir).resolve()
    animations = asset_plan._load(deck / "animations.json")
    slides = asset_plan._load(deck / "storyboard.json").get("slides") or []
    if pptx is None:
        candidates = sorted(
            # The editable-chart copy has its own animation plan: its charts enter as one object.
            (p for p in (deck / "exports").glob("*.pptx") if not p.stem.endswith("_native_charts")),
            key=lambda p: p.stat().st_mtime,
        )
        if not candidates:
            raise ValueError(f"no PPTX in {deck / 'exports'}; run engine.py export first")
        pptx = candidates[-1]
    exported = list(Presentation(str(pptx)).slides)
    if len(exported) != len(slides):
        return [f"the PPTX has {len(exported)} slides, the storyboard {len(slides)}"]
    presets, problems = _presets(), []
    for slide, page in zip(slides, exported):
        slide_id = str(slide["id"])
        config = animations.get("slides", {}).get(slide_id, {})
        want = config.get("transition") or {}
        got, rows = _read_slide(page._element)
        if want.get("effect") != got["effect"]:
            problems.append(f"{slide_id}: transition is {got['effect']}, planned {want.get('effect')}")
        elif want.get("effect") != "none":
            direction = (want.get("effect_options") or {}).get("direction")
            # `reveal` leaves its default direction (left) unwritten.
            if direction and (got["direction"] or "l") != _DIRECTIONS.get(direction, direction):
                problems.append(f"{slide_id}: transition direction is {got['direction']}, planned {direction}")
            if abs(got["duration"] - float(want.get("duration", 0))) > 0.011:
                problems.append(f"{slide_id}: transition lasts {got['duration']}s, planned {want.get('duration')}s")
        pairs = (config.get("morph") or {}).get("pairs", {})
        shape_names = {e.get("name") for e in page._element.iter(f"{_P}cNvPr")}
        for key in pairs:
            if f"!!{key}" not in shape_names:
                problems.append(f"{slide_id}: Morph object !!{key} is missing")
        planned = sorted(
            ((group, row) for group, value in (config.get("groups") or {}).items() for row in value["effects"]),
            key=lambda item: item[1]["order"],
        )
        if len(planned) != len(rows):
            problems.append(f"{slide_id}: {len(rows)} animations, planned {len(planned)}")
            continue
        for (group, row), (name, preset, kind, delay) in zip(planned, rows):
            wanted_kind = {"entrance": "entr", "emphasis": "emph", "path": "path", "exit": "exit"}[row["effect"].split("_")[0]]
            same_name = name == group or name.startswith("!!")
            if not same_name or preset != presets.get(row["effect"]) or kind != wanted_kind or abs(delay - row["delay"]) > 0.0011:
                problems.append(f"{slide_id}: found {name} {kind}/{preset} at {delay}s, planned {group} {row['effect']} at {row['delay']}s")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    sug = commands.add_parser("suggest", help="Propose transitions from page relations")
    sug.add_argument("deck_dir")
    sug.add_argument("--write", action="store_true", help="Fill undecided slides in storyboard.json")
    sug.add_argument("--json", action="store_true")
    ver = commands.add_parser("verify", help="Compare the exported PPTX with animations.json")
    ver.add_argument("deck_dir")
    ver.add_argument("--pptx", default=None)
    args = parser.parse_args(argv)
    try:
        if args.command == "verify":
            problems = verify(args.deck_dir, args.pptx)
            for problem in problems:
                print(f"ERROR {problem}", file=sys.stderr)
            if not problems:
                print("导出的切换、Morph 与动画和计划一致")
            return 1 if problems else 0
        plan = suggest(args.deck_dir)
        written = write(args.deck_dir, plan) if args.write else 0
        if args.json:
            print(json.dumps({**asdict(plan), "written": written}, ensure_ascii=False, indent=2))
            return 0
        for item in plan.suggestions:
            pair = f" | {item.pair[0]} → {item.pair[1]}" if item.pair else ""
            print(f"{item.slide_id} | {RELATIONS[item.transition]} | {item.why}{pair}")
        for note in plan.notes:
            print(f"说明：{note}")
        if args.write:
            print(f"已写入 {written} 页")
    except (OSError, ValueError, KeyError, ET.ParseError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
