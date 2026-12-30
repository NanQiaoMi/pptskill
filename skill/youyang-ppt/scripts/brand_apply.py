#!/usr/bin/env python3
"""Put a company's own colour, fonts and logo on a flagship style (M14 PR M).

    brand_apply.py extract <deck> <old.pptx>      # list what an old deck really uses; changes nothing else
    brand_apply.py apply <deck> --color "#0B5FFF" [--fonts "思源宋体"] [--logo a.png] [--logo-reverse b.png]
    brand_apply.py logo <deck> [--slides 01_cover] [--corner top-right] [--height 40]
    brand_apply.py check <deck>

What the user confirmed lives in ``brief.json`` → ``brand``. A style keeps its paper, ink, grid and rules;
only its accent changes. Where the brand colour is too weak for words on that paper, ``palette.accent_text``
holds a darker (or lighter) step of the same hue, and the colour itself is kept for areas.
Everything runs on this computer: the old deck is read, never uploaded.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import posixpath
import re
import shutil
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))

import chart_kit  # noqa: E402
import host  # noqa: E402
import style_registry  # noqa: E402

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
RELS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
HEX = re.compile(r"#[0-9A-Fa-f]{6}")
WORDS = 4.5  # contrast for words
STROKES = 3.0  # contrast for thin lines
MAX_PART = 80_000_000
LOGO_TYPES = {".png", ".jpg", ".jpeg"}
LOGO_ID = "brand-logo"
# Accents 1–6 of the themes Office ships with: nobody chose these.
OFFICE_ACCENTS = {
    "#4F81BD", "#C0504D", "#9BBB59", "#8064A2", "#4BACC6", "#F79646", "#5B9BD5", "#ED7D31", "#A5A5A5", "#FFC000",
    "#4472C4", "#70AD47", "#156082", "#E97132", "#196B24", "#0F9ED5", "#A02B93", "#4EA72E",
}
# How the presets call their own accent, so prose and image prompts follow the new colour.
ENGLISH_ACCENT = re.compile(r"\b(?:signal-red|tomato red|cyan-blue|terracotta|vermilion|coral|orange)\b")
CHINESE_ACCENT = re.compile(r"信号红|极光青|赤陶|珊瑚色|珊瑚|橙色|朱红|朱印|从蓝变红|一点红")
SERIF = re.compile(r"宋|明朝|song|serif|ming|times|georgia|garamond|didot|bodoni|baskerville|caslon|cambria", re.I)
SCRIPT = re.compile(r"楷|kai", re.I)


class BrandError(ValueError):
    """Something the user has to decide or replace; the message says what."""


# ---------------------------------------------------------------- colour


def _lab(color: str) -> tuple[float, float, float]:
    r, g, b = ((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in (v / 255 for v in chart_kit._rgb(color)))
    l, m, s = (
        x ** (1 / 3)
        for x in (
            0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b,
            0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b,
            0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b,
        )
    )
    return (
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    )


def distance(a: str, b: str) -> float:
    """How different two colours look (OKLab; about 0.02 is just visible)."""
    return math.dist(_lab(a), _lab(b))


def chroma(color: str) -> float:
    return math.hypot(*_lab(color)[1:])


def colour_name(color: str) -> str:
    """A plain English hue for image prompts."""
    light, a, b = _lab(color)
    hue = math.degrees(math.atan2(b, a)) % 360
    names = ((15, "pink"), (38, "red"), (75, "orange"), (115, "yellow"), (165, "green"), (215, "teal"), (285, "blue"), (325, "violet"), (345, "magenta"))
    name = next((n for end, n in names if hue < end), "pink")
    return f"{'deep ' if light < 0.45 else 'light ' if light > 0.85 else ''}{name}"


def _hex(value: str) -> str:
    value = value.strip().upper()
    value = value if value.startswith("#") else f"#{value}"
    if not re.fullmatch(r"#[0-9A-F]{6}", value):
        raise BrandError(f"颜色要写成 #RRGGBB：{value}")
    return value


def clash(style: dict[str, Any], color: str) -> str:
    """Why this brand colour cannot be the accent of this style; "" when it can."""
    palette = {key: str(value).upper() for key, value in style["palette"].items()}
    name = str(style.get("name") or style.get("preset"))
    if chart_kit.contrast(color, palette["bg"]) < 1.3:
        return f"{color} 在「{name}」的底色 {palette['bg']} 上几乎看不见；请换一个品牌色，或换一套底色不同的风格"
    if chroma(color) < 0.04:
        return f"{color} 接近黑白灰，当不了重点色；请从品牌色里另选一个有颜色的"
    if distance(color, palette["text"]) < 0.16:
        return f"{color} 和「{name}」的文字颜色 {palette['text']} 太像，重点会和正文分不开；请换一个品牌色或换一套风格"
    for key, label in (("surface", "大色块"), ("border", "第二种颜色")):
        other = palette.get(key, palette["bg"])
        if chroma(other) >= 0.08 and distance(color, other) < 0.2:
            return f"{color} 和「{name}」的{label} {other} 太像，两种含义会混在一起；请换一个品牌色或换一套风格"
    if style_registry.kit(style).chart.get("focus") == "overprint":
        both = chart_kit.overprint(palette["text"], color, palette["bg"])
        if min(chart_kit.contrast(color, both), chart_kit.contrast(palette["text"], both)) < 1.35:
            return f"{color} 和「{name}」的蓝墨叠印后分不出重叠的部分；请换一个品牌色或换一套风格"
    return ""


def _reword(style: dict[str, Any], old: str, new: str) -> None:
    """The style's own sentences name its accent by hue and by hex; both must follow."""
    def swap(text: str) -> str:
        text = re.sub(re.escape(old), new, text, flags=re.I)
        return CHINESE_ACCENT.sub(lambda m: "从蓝变成品牌色" if m[0] == "从蓝变红" else "品牌色", ENGLISH_ACCENT.sub(colour_name(new), text))

    for key in PROSE:
        if isinstance(style.get(key), str):
            style[key] = swap(style[key])
        elif isinstance(style.get(key), list):
            style[key] = [swap(item) for item in style[key]]


PROSE = ("shape_language", "image_direction", "cutout_direction", "signature_moves", "forbidden")


def _restore_words(style: dict[str, Any], before: str) -> None:
    """Undo an earlier recolouring. Sentences the user has edited since only get their colour value back."""
    current, preset = str(style["brand"]["color"]), {}
    if style.get("preset") in style_registry.flagships():
        preset = style_registry.read_preset(str(style["preset"]))
    for key in PROSE:
        reworded = {key: copy.deepcopy(preset[key])} if key in preset else {}
        _reword(reworded, before, current)
        if reworded and reworded[key] == style.get(key):
            style[key] = copy.deepcopy(preset[key])
        elif isinstance(style.get(key), str):
            style[key] = re.sub(re.escape(current), before, style[key], flags=re.I)


def shared_direction(text: str, style: dict[str, Any]) -> str:
    """The preset's direction for a set of pictures, with the brand colour in place of its own."""
    brand = style.get("brand")
    return ENGLISH_ACCENT.sub(colour_name(brand["color"]), text) if isinstance(brand, dict) and brand.get("color") else text


def wear(style: dict[str, Any], colors: list[str]) -> dict[str, Any]:
    """The first colour that works; a style that already has it as its own accent stays as designed."""
    color = pick(style, colors)
    own = str(_own_accent(style)["palette"]["accent"]).upper()
    if color == own and not (style.get("brand") or {}).get("color"):
        return copy.deepcopy(style)
    return recolour(style, color)


def recolour(style: dict[str, Any], color: str) -> dict[str, Any]:
    """A copy of the style with the brand colour as its accent. Can be repeated with another colour."""
    color = _hex(color)
    out = copy.deepcopy(style)
    palette = out["palette"]
    before = str((out.get("brand") or {}).get("replaced") or palette["accent"]).upper()
    if (out.get("brand") or {}).get("color"):
        _restore_words(out, before)
    palette["accent"] = before
    palette.pop("accent_text", None)
    if problem := clash(out, color):
        raise BrandError(problem)
    _reword(out, before, color)
    palette["accent"] = color
    if chart_kit.contrast(color, palette["bg"]) < WORDS:
        palette["accent_text"] = chart_kit.readable(color, palette["bg"], WORDS)
    on = max((str(palette["bg"]).upper(), str(palette["text"]).upper()), key=lambda c: chart_kit.contrast(c, color))
    if chart_kit.contrast(on, color) < STROKES:
        on = chart_kit.readable(on, color, WORDS)
    out["brand"] = {**(out.get("brand") or {}), "color": color, "replaced": before, "on_color": on}
    return out


def follow(svg: str, style: dict[str, Any]) -> str:
    """A sample page drawn for the preset: its accent, and the shades around it, move to the brand colour."""
    brand = style.get("brand") or {}
    if not brand.get("color") or not brand.get("replaced"):
        return svg
    old, new = str(brand["replaced"]), str(brand["color"])
    kept = {str(v).upper() for v in style["palette"].values()} | {h.upper() for h in HEX.findall(json.dumps(style_registry.kit(style).chart))}
    hue = lambda c: math.degrees(math.atan2(*reversed(_lab(c)[1:])))  # noqa: E731

    def move(match: re.Match[str]) -> str:
        color = match[0].upper()
        if color == old:
            return new
        if color in kept or chroma(color) < 0.1 or abs((hue(color) - hue(old) + 180) % 360 - 180) > 65:
            return match[0]
        light = chart_kit._luminance(color)
        end = "#000000" if light < chart_kit._luminance(new) else "#FFFFFF"
        return min((chart_kit._mix(new, end, i / 20) for i in range(21)), key=lambda c: abs(chart_kit._luminance(c) - light))

    return HEX.sub(move, svg)


def _own_accent(style: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(style)
    out["palette"]["accent"] = (style.get("brand") or {}).get("replaced") or style["palette"]["accent"]
    return out


def pick(style: dict[str, Any], colors: list[str]) -> str:
    """The first brand colour that works as this style's accent: many brands list black or grey first."""
    reasons = []
    for color in map(_hex, colors):
        if not (problem := clash(_own_accent(style), color)):
            return color
        reasons.append(problem)
    raise BrandError("；".join(reasons))


# ---------------------------------------------------------------- fonts


def _is_cjk(name: str) -> bool:
    import fonts  # noqa: PLC0415

    return bool(re.search(r"[\u3400-\u9fff]", name)) or fonts._is_cjk_family(fonts.canonicalize_family(name)) or bool(
        re.search(r"pingfang|simhei|dengxian|fangsong|heiti|songti|kaiti", name, re.I)
    )


def font_status(names: list[str], *, fonts_dir: Path | None = None) -> list[dict[str, Any]]:
    """For every brand font: can it travel inside the file? If not, what comes closest."""
    import fonts  # noqa: PLC0415

    local: dict[str, bool] = {}
    for asset in fonts._discover_local_catalog(fonts.default_fonts_dir(fonts_dir)):
        local[asset.family.casefold()] = local.get(asset.family.casefold(), True) and _may_embed(asset.path)
    out = []
    for name in names:
        family, cjk = fonts.canonicalize_family(name), _is_cjk(name)
        found = local.get(family.casefold())
        if cjk:
            closest = "霞鹜文楷" if SCRIPT.search(name) else "思源宋体" if SERIF.search(name) else "思源黑体"
        else:
            closest = "Source Serif 4" if SERIF.search(name) and not re.search(r"sans", name, re.I) else "Inter"
        out.append({
            "name": name, "family": family, "script": "cjk" if cjk else "latin", "embeddable": bool(found),
            **({} if found else {"closest": closest, "reason": "字体文件标明不允许嵌入" if found is False else "这里没有可嵌入的字体文件"}),
        })
    return out


def _may_embed(path: Path) -> bool:
    from fontTools.ttLib import TTFont  # noqa: PLC0415

    try:
        with TTFont(path, lazy=True) as font:
            return not int(font["OS/2"].fsType) & 0x0002
    except Exception:  # noqa: BLE001 - an unreadable font cannot be embedded either
        return False


def set_fonts(style: dict[str, Any], names: list[str], *, keep: bool = False, fonts_dir: Path | None = None) -> dict[str, Any]:
    """Use the brand fonts that can be embedded. The others are only listed, unless the user insists (``keep``)."""
    import fonts  # noqa: PLC0415

    out = copy.deepcopy(style)
    status = font_status(names, fonts_dir=fonts_dir)
    use = {}
    for item in status:
        if item["embeddable"] or keep:
            use.setdefault(item["script"], item["family"] if item["embeddable"] else item["name"])
    spec = out["type"]
    for script, family in use.items():
        spec[script] = family
    for role in (spec.get("roles") or {}).values():
        if isinstance(role, dict):
            parts = [p.strip() for p in str(role.get("family") or "").split(",") if p.strip()]
            latin = [p for p in parts if not _is_cjk(p)]
            cjk = [p for p in parts if _is_cjk(p)]
            latin = [use["latin"]] if "latin" in use else latin
            cjk = [use["cjk"]] if "cjk" in use else cjk
            role["family"] = ", ".join(dict.fromkeys([*latin, *cjk]))
    brand = dict(out.get("brand") or {})
    brand["fonts"] = [
        {"name": i["name"], "used": use.get(i["script"]) in (i["family"], i["name"]), "embedded": i["embeddable"]} for i in status
    ]
    out["brand"] = brand
    return out


def dress(style: dict[str, Any], brief: dict[str, Any] | None) -> tuple[dict[str, Any], list[str]]:
    """The style in the confirmed brand of the brief, and what could not be done (in plain words)."""
    brand = (brief or {}).get("brand") or {}
    notes: list[str] = []
    if brand.get("colors"):
        try:
            style = wear(style, brand["colors"])
        except BrandError as exc:
            notes.append(f"品牌色没有套上：{exc}")
    if brand.get("fonts"):
        style = set_fonts(style, [str(name) for name in brand["fonts"]])
        notes += [f"字体「{i['name']}」没有换上：{i['reason']}，最接近的是{i['closest']}" for i in font_status(brand["fonts"]) if not i["embeddable"]]
    return style, notes


# ---------------------------------------------------------------- an old deck


def _parts(archive: zipfile.ZipFile, part: str) -> dict[str, tuple[str, str]]:
    """Relationship id → (type, part name)."""
    folder, name = posixpath.split(part)
    path = f"{folder}/_rels/{name}.rels"
    if path not in archive.namelist():
        return {}
    out = {}
    for rel in _xml(archive, path).iter(f"{RELS}Relationship"):
        if rel.get("TargetMode") != "External":
            target = str(rel.get("Target"))
            target = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(folder, target))
            out[str(rel.get("Id"))] = (str(rel.get("Type")).rsplit("/", 1)[-1], target)
    return out


def _xml(archive: zipfile.ZipFile, part: str) -> ET.Element:
    if archive.getinfo(part).file_size > MAX_PART:
        raise BrandError(f"这份 PPT 里的 {part} 太大，不读")
    data = archive.read(part)
    if b"<!DOCTYPE" in data[:2000] or b"<!ENTITY" in data:
        raise BrandError("这份 PPT 里有不该出现的内容（实体声明），不读")
    return ET.fromstring(data)


def _pictures(archive: zipfile.ZipFile, part: str, tree: ET.Element) -> list[tuple[str, tuple[int, int, int, int], bool]]:
    rels = _parts(archive, part)
    found = []
    for pic in tree.iter(f"{P}pic"):
        blip, frame = pic.find(f".//{A}blip"), pic.find(f"{P}spPr/{A}xfrm")
        target = rels.get(str(blip.get(f"{R}embed")) if blip is not None else "", ("", ""))[1]
        if target not in archive.namelist() or frame is None or frame.find(f"{A}ext") is None:
            continue
        off, ext = frame.find(f"{A}off"), frame.find(f"{A}ext")
        crop = pic.find(f"{P}blipFill/{A}srcRect")
        box = (int(off.get("x", 0)), int(off.get("y", 0)), int(ext.get("cx", 0)), int(ext.get("cy", 0)))
        found.append((target, box, crop is not None and any(int(v) for v in crop.attrib.values())))
    return found


def extract(pptx: Path, out: Path) -> dict[str, Any]:
    """Theme colours and fonts, the colours and fonts really used, and repeated small pictures."""
    if not pptx.is_file():
        raise BrandError(f"找不到这份 PPT：{pptx}")
    try:
        archive = zipfile.ZipFile(pptx)
        names = set(archive.namelist())
        root = _xml(archive, "ppt/presentation.xml")
    except (zipfile.BadZipFile, KeyError) as exc:
        raise BrandError("打不开这份文件：要是没有密码的 .pptx（旧的 .ppt 请先另存为 .pptx）") from exc
    with archive:
        rels = _parts(archive, "ppt/presentation.xml")
        slides = [rels[s.get(f"{R}id")][1] for s in root.iter(f"{P}sldId") if s.get(f"{R}id") in rels]
        slides = [s for s in slides if s in names]
        size = root.find(f"{P}sldSz")
        area = int(size.get("cx", 1)) * int(size.get("cy", 1)) if size is not None else 1
        follow = lambda part, kind: next((t for k, t in _parts(archive, part).values() if k == kind and t in names), None)  # noqa: E731
        layouts = {s: follow(s, "slideLayout") for s in slides}
        masters = {s: follow(l, "slideMaster") if l else None for s, l in layouts.items()}
        usual = Counter(m for m in masters.values() if m).most_common(1)
        master = usual[0][0] if usual else next((t for k, t in rels.values() if k == "slideMaster" and t in names), None)
        if master is None:
            raise BrandError("这份 PPT 里没有母版，读不出主题")
        theme_part = follow(master, "theme")
        if theme_part is None:
            raise BrandError("这份 PPT 的母版没有主题，读不出颜色和字体")
        theme = _xml(archive, theme_part)
        colours: dict[str, str] = {}
        for slot in theme.find(f"{A}themeElements/{A}clrScheme"):
            value = slot[0].get("lastClr") or slot[0].get("val") if len(slot) else None
            if value and re.fullmatch(r"[0-9A-Fa-f]{6}", value):
                colours[slot.tag.removeprefix(A)] = f"#{value.upper()}"
        fonts: dict[str, str] = {}
        for kind in ("major", "minor"):
            for script in ("latin", "ea"):
                node = theme.find(f"{A}themeElements/{A}fontScheme/{A}{kind}Font/{A}{script}")
                if node is not None and node.get("typeface"):
                    fonts[f"{kind}_{script}"] = str(node.get("typeface"))
        mapping_node = _xml(archive, master).find(f"{P}clrMap")
        mapping = dict(mapping_node.attrib) if mapping_node is not None else {}
        aliases = {"+mj-lt": "major_latin", "+mn-lt": "minor_latin", "+mj-ea": "major_ea", "+mn-ea": "minor_ea"}

        used_colours: Counter[str] = Counter()
        used_fonts: Counter[str] = Counter()
        pictures: dict[str, dict[str, Any]] = {}

        def note(part: str, tree: ET.Element, place: str) -> None:
            for target, (_, _, w, h), crop in _pictures(archive, part, tree):
                entry = pictures.setdefault(target, {"places": set(), "slides": set(), "small": True, "crop": False, "ratio": w / h if h else 0})
                entry["places"].add(place)
                entry["slides"].update([part] if place == "slide" else [])
                entry["small"] &= w * h <= 0.12 * area
                entry["crop"] |= crop

        for part in slides:
            tree = _xml(archive, part)
            for shape in tree.iter(f"{P}sp"):  # what a shape would look like if nobody had coloured it
                for default in shape.findall(f"{P}style"):
                    shape.remove(default)
            for node in tree.iter(f"{A}srgbClr"):
                if re.fullmatch(r"[0-9A-Fa-f]{6}", str(node.get("val"))):
                    used_colours[f"#{node.get('val').upper()}"] += 1
            for node in tree.iter(f"{A}schemeClr"):
                key = mapping.get(str(node.get("val")), str(node.get("val")))
                if key in colours:
                    used_colours[colours[key]] += 1
            for tag in ("latin", "ea"):
                for node in tree.iter(f"{A}{tag}"):
                    face = str(node.get("typeface") or "")
                    face = fonts.get(aliases.get(face, ""), "") if face.startswith("+") else face
                    if face:
                        used_fonts[face] += 1
            note(part, tree, "slide")
        for place, part in {("layout", l) for l in layouts.values() if l} | {("master", m) for m in masters.values() if m} | {("master", master)}:
            note(part, _xml(archive, part), place)

        out.mkdir(parents=True, exist_ok=True)
        logos, seen = [], set()
        for target, entry in sorted(pictures.items()):
            often = len(entry["slides"]) >= max(3, len(slides) / 2)
            if not entry["small"] or not (often or entry["places"] & {"master", "layout"}):
                continue
            if archive.getinfo(target).file_size > MAX_PART:
                continue
            data = archive.read(target)
            digest = hashlib.sha256(data).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            suffix = Path(target).suffix.lower()
            file = out / f"logo-{len(logos) + 1}{suffix}"
            file.write_bytes(data)
            logos.append({
                "file": f"brand/{file.name}", "sha256": digest, "where": "母版" if entry["places"] & {"master", "layout"} else f"{len(entry['slides'])} 页重复出现",
                "usable": suffix in LOGO_TYPES, "cropped_in_deck": entry["crop"],
            })
    accents = {key: value for key, value in colours.items() if key.startswith("accent")}
    stock = set(accents.values()) <= OFFICE_ACCENTS
    ranked = [{"hex": c, "uses": n} for c, n in sorted(used_colours.items(), key=lambda i: (-i[1], list(colours.values()).index(i[0]) if i[0] in colours.values() else 99)) if chroma(c) >= 0.04]
    ranked += [{"hex": c, "uses": 0} for c in dict.fromkeys(accents.values()) if chroma(c) >= 0.04 and c not in used_colours and not stock]
    result = {
        "source": pptx.name, "slides": len(slides), "theme_colors": colours, "office_default_theme": stock,
        "candidates": ranked[:8], "theme_fonts": fonts, "used_fonts": [{"name": f, "uses": n} for f, n in used_fonts.most_common(8)], "logos": logos,
    }
    (out / "brand.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


# ---------------------------------------------------------------- logo


def _logo_image(path: Path) -> Any:
    from PIL import Image  # noqa: PLC0415

    if path.suffix.lower() not in LOGO_TYPES:
        raise BrandError(f"标志要用 PNG 或 JPG：{path.name}（EMF、WMF、SVG 请先导出成透明底 PNG）")
    if not path.is_file():
        raise BrandError(f"找不到标志文件：{path}")
    with Image.open(path) as image:
        return image.convert("RGBA")


def visible_share(logo: Any, ground: str) -> float:
    """How much of the logo can be told apart from the ground it stands on."""
    small = logo.copy()
    small.thumbnail((96, 96))
    seen = total = 0
    cache: dict[tuple[int, int, int], bool] = {}
    data = small.tobytes()
    for r, g, b, a in zip(data[::4], data[1::4], data[2::4], data[3::4]):
        if a < 128:
            continue
        key = (r // 8, g // 8, b // 8)
        if key not in cache:
            cache[key] = distance(f"#{r:02X}{g:02X}{b:02X}", ground) >= 0.18
        total += 1
        seen += cache[key]
    return seen / total if total else 0.0


def boxed(logo: Any, ground: str) -> bool:
    """An opaque logo that would bring its own coloured box onto the page."""
    w, h = logo.size
    corners = [logo.getpixel(p) for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))]
    if any(c[3] < 250 for c in corners):
        return False
    return any(distance("#{:02X}{:02X}{:02X}".format(*c[:3]), ground) > 0.03 for c in corners)


def _flat(region: Any) -> str | None:
    """The colour of an empty region; None when anything is drawn there."""
    if any(high - low > 6 for low, high in region.getextrema()):
        return None
    return "#{:02X}{:02X}{:02X}".format(*region.resize((1, 1)).getpixel((0, 0)))


def place_logo(deck: Path, slides: list[str] | None = None, *, corner: str = "auto", height: float = 40.0) -> list[dict[str, Any]]:
    """Stand the confirmed logo, untouched, in an empty corner. Default: first and last page."""
    import snapshot  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415

    brand, style = _json(deck / "brief.json").get("brand") or {}, _json(deck / "style.json")
    if not brand.get("logo"):
        raise BrandError("brief.json 里还没有确认过标志；先运行 apply --logo <文件>")
    files = [deck / brand["logo"]] + ([deck / brand["logo_reverse"]] if brand.get("logo_reverse") else [])
    logos = [(path, _logo_image(path)) for path in files]
    pages = sorted((deck / "svg_output").glob("*.svg"))
    if not pages:
        raise BrandError("还没有画好的页面")
    if slides:
        chosen = [p for p in pages if p.stem in slides or p.stem.split("_")[0] in slides]
        if len(chosen) != len(set(slides)):
            raise BrandError(f"有页面找不到：{'、'.join(slides)}")
    else:
        chosen = list(dict.fromkeys([pages[0], pages[-1]]))
    grid = style.get("grid") or {}
    mx, my = float(grid.get("margin_x", 72)), float(grid.get("margin_y", 56))
    corners = ("top-right", "bottom-right", "bottom-left", "top-left")
    if corner != "auto" and corner not in corners:
        raise BrandError(f"corner 要是 {'、'.join(corners)} 之一")
    texts = {page: _without_logo(page.read_text(encoding="utf-8")) for page in chosen}
    done, writes = [], {}
    with tempfile.TemporaryDirectory(prefix="brand-") as tmp:
        shadow = Path(tmp)
        (shadow / "svg_output").mkdir()
        for name in ("images", "icons", "style.json"):
            if (deck / name).exists():
                host.link_or_copy(deck / name, shadow / name)
        for page, text in texts.items():
            (shadow / "svg_output" / page.name).write_text(text, encoding="utf-8")
        shots = snapshot.render_snapshots(shadow)
        if not shots.ok:
            raise BrandError("截图没有成功，没法确认哪个角是空的：" + "；".join(shots.errors))
        for page, text in texts.items():
            with Image.open(shadow / "snapshots" / f"{page.stem}.png") as shot:
                picture = shot.convert("RGB")
            why = []
            for spot in corners if corner == "auto" else (corner,):
                placed = None
                for path, logo in logos:
                    ratio = logo.width / logo.height
                    w, h = min(height * ratio, 240.0), min(height, 240.0 / ratio)
                    x = 1280 - mx - w if "right" in spot else mx
                    y = my if "top" in spot else 720 - my - h
                    room = h / 2
                    scale = picture.width / 1280
                    ground = _flat(picture.crop(tuple(round(v * scale) for v in (max(0, x - room), max(0, y - room), min(1280, x + w + room), min(720, y + h + room)))))
                    if ground is None:
                        why.append(f"{spot} 有内容")
                        break
                    if boxed(logo, ground):
                        why.append(f"{path.name} 自带底色块，放在 {ground} 上会露出方框，请给透明底的版本")
                    elif visible_share(logo, ground) < 0.75:
                        why.append(f"{path.name} 在 {ground} 上看不清" + ("" if len(files) > 1 else "，请给一个反白版本（apply --logo-reverse）"))
                    else:
                        placed = (path, x, y, w, h, spot)
                        break
                if placed:
                    break
            else:
                raise BrandError(f"{page.stem} 放不下标志：{'；'.join(dict.fromkeys(why))}")
            path, x, y, w, h, spot = placed
            block = (
                f'<g id="{LOGO_ID}" data-pptx-role="logo" data-pptx-bounds="{_num(x)} {_num(y)} {_num(w)} {_num(h)}">\n'
                f'    <image href="../images/{path.name}" x="{_num(x)}" y="{_num(y)}" width="{_num(w)}" height="{_num(h)}" preserveAspectRatio="xMidYMid meet"/>\n  </g>'
            )
            cut = text.rindex("</svg")
            writes[page] = f"{text[:cut].rstrip()}\n  {block}\n{text[cut:]}"
            done.append({"slide": page.stem, "file": path.name, "corner": spot, "size": [round(w, 1), round(h, 1)]})
    for page, text in writes.items():  # all pages or none
        page.write_text(text, encoding="utf-8")
    return done


def _num(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _without_logo(svg: str) -> str:
    return re.sub(rf'\s*<g id="{LOGO_ID}"[^>]*>.*?</g>', "", svg, flags=re.S)


# ---------------------------------------------------------------- deck


def _json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise BrandError(f"找不到 {path.name}") from exc
    except json.JSONDecodeError as exc:
        raise BrandError(f"{path.name} 不是有效的 JSON：{exc}") from exc
    return data


def _write(path: Path, data: dict[str, Any], kind: str) -> None:
    import validate  # noqa: PLC0415

    result = validate.validate_data(kind, data)
    if not result.ok:
        raise BrandError(f"{path.name} 不合规，没有写入：{'；'.join(result.errors)}")
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def apply(
    deck: Path, *, colors: list[str] | None = None, fonts: list[str] | None = None, logo: Path | None = None,
    logo_reverse: Path | None = None, keep_fonts: bool = False, fonts_dir: Path | None = None,
) -> dict[str, Any]:
    """Write what the user confirmed into ``brief.json`` and, once a style is chosen, into ``style.json``."""
    brief = _json(deck / "brief.json")
    brand = {"colors": [], "fonts": [], "logo": None, **(brief.get("brand") or {})}
    if colors:
        brand["colors"] = [_hex(c) for c in colors]
    if fonts:
        brand["fonts"] = fonts
    copies = []
    for key, source, name in (("logo", logo, "brand-logo"), ("logo_reverse", logo_reverse, "brand-logo-reverse")):
        if source:
            source = source if source.is_absolute() or source.is_file() else deck / source
            _logo_image(source)
            target = deck / "images" / f"{name}{source.suffix.lower()}"
            copies.append((source, target))
            brand[key] = f"images/{target.name}"
    brief["brand"] = brand
    report: dict[str, Any] = {"brand": brand, "fonts": font_status(brand["fonts"], fonts_dir=fonts_dir), "style": None}
    style_path, style = deck / "style.json", None
    if style_path.is_file():
        style = _json(style_path)
        if brand["colors"]:
            style = wear(style, brand["colors"])
        if brand["fonts"]:
            style = set_fonts(style, brand["fonts"], keep=keep_fonts, fonts_dir=fonts_dir)
    # nothing is written until everything has been accepted
    _write(deck / "brief.json", brief, "brief")
    if style is not None:
        _write(style_path, style, "style")
        report["style"] = {"palette": style["palette"], "brand": style.get("brand")}
    for source, target in copies:
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.resolve() != target.resolve():
            shutil.copyfile(source, target)
    return report


def findings(deck: Path) -> list[dict[str, str]]:
    """What breaks the brand on the pages drawn so far."""
    try:
        style, brief = _json(deck / "style.json"), _json(deck / "brief.json")
    except BrandError:
        return []
    out: list[dict[str, str]] = []
    wanted, brand = brief.get("brand") or {}, style.get("brand") or {}
    named = [str(c).upper() for c in wanted.get("colors") or []]
    in_use = str((style.get("palette") or {}).get("accent") or "").upper() in named
    if named and not in_use and not all(clash(_own_accent(style), c) for c in named):
        out.append({"slide": "", "code": "BRAND_COLOR_MISSING", "layer": "style",
                    "message": f"brief.json 里确认的品牌色 {'、'.join(named)} 没有用在 style.json 里；运行 brand_apply.py apply，或在 brief.json 里去掉它"})
    old = str(brand.get("replaced") or "").upper()
    logos = {Path(str(wanted[k])).name: deck / str(wanted[k]) for k in ("logo", "logo_reverse") if wanted.get(k)}
    kept = {str(v).upper() for v in style.get("palette", {}).values()}
    for page in sorted((deck / "svg_output").glob("*.svg")):
        text = page.read_text(encoding="utf-8")
        if old and old not in kept and old in {h.upper() for h in HEX.findall(text)}:
            out.append({"slide": page.stem, "code": "BRAND_OLD_ACCENT", "layer": "svg",
                        "message": f"{page.stem} 还在用这套风格原来的强调色 {old}；改成品牌色 {brand.get('color')}"})
        for image in _images(text):
            file = logos.get(Path(str(image.get("href") or "")).name)
            if file is None or not file.is_file():
                continue
            logo = _logo_image(file)
            try:
                w, h = float(image.get("width", 0)), float(image.get("height", 0))
            except ValueError:
                continue
            stretched = str(image.get("preserveAspectRatio") or "").startswith("none") and h and abs(w / h / (logo.width / logo.height) - 1) > 0.02
            cut = "slice" in str(image.get("preserveAspectRatio") or "") or image.get("clip-path")
            if stretched or cut:
                out.append({"slide": page.stem, "code": "BRAND_LOGO_CHANGED", "layer": "svg",
                            "message": f"{page.stem} 的标志被{'拉伸' if stretched else '裁切'}了；只能等比缩放，用 brand_apply.py logo 重放"})
    return out


def _images(svg: str) -> list[ET.Element]:
    try:
        return [e for e in ET.fromstring(svg).iter() if e.tag.rsplit("}")[-1] == "image"]
    except ET.ParseError:
        return []


# ---------------------------------------------------------------- command line


def _show_extract(data: dict[str, Any]) -> str:
    lines = [f"来源：{data['source']}（{data['slides']} 页）", "", "颜色（按页面里实际用到的次数）："]
    lines += [f"  {c['hex']}  {str(c['uses']) + ' 处' if c['uses'] else '只在主题里'}" for c in data["candidates"]] or ["  没有找到黑白灰以外的颜色"]
    if data["office_default_theme"]:
        lines.append("  注意：主题色是 Office 自带的默认配色，不代表品牌")
    names = list(dict.fromkeys([f["name"] for f in data["used_fonts"]] + list(data["theme_fonts"].values())))
    lines += ["", "字体："]
    lines += [f"  {i['name']}：" + ("可以嵌入" if i["embeddable"] else f"{i['reason']}，最接近的是{i['closest']}") for i in font_status(names)] or ["  主题里没有写"]
    lines += ["", "可能是标志的图片："]
    lines += [f"  {l['file']}（{l['where']}）" + ("" if l["usable"] else "：这种格式不能直接用，请给透明底 PNG") + ("；旧 PPT 里被裁切过，这里是原图" if l["cropped_in_deck"] else "") for l in data["logos"]] or ["  没有找到"]
    return "\n".join([*lines, "", "请用户确认主色、字体和标志，再运行 apply。文件只在本机读取，没有上传。"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("extract", help="list the colours, fonts and logos of an old .pptx into <deck>/brand/")
    p.add_argument("deck", type=Path)
    p.add_argument("pptx", type=Path)
    p = sub.add_parser("apply", help="write the confirmed brand into brief.json and style.json")
    p.add_argument("deck", type=Path)
    p.add_argument("--color", action="append", help="#RRGGBB, repeatable; the first one becomes the accent")
    p.add_argument("--fonts", help="comma-separated brand fonts")
    p.add_argument("--keep-fonts", action="store_true", help="use fonts that cannot be embedded: they change on computers without them")
    p.add_argument("--logo", type=Path)
    p.add_argument("--logo-reverse", type=Path, help="the light version, for dark pages")
    p = sub.add_parser("logo", help="stand the logo in an empty corner (default: first and last page)")
    p.add_argument("deck", type=Path)
    p.add_argument("--slides", help="comma-separated slide ids")
    p.add_argument("--corner", default="auto")
    p.add_argument("--height", type=float, default=40.0)
    p = sub.add_parser("check", help="old accent left on a page, stretched logo, brand not applied")
    p.add_argument("deck", type=Path)
    for command in sub.choices.values():
        command.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    deck = args.deck.expanduser().resolve()
    split = lambda text: [t.strip() for t in re.split(r"[,，]", text or "") if t.strip()]  # noqa: E731
    try:
        if args.command == "extract":
            data: Any = extract(args.pptx.expanduser().resolve(), deck / "brand")
            text = _show_extract(data)
        elif args.command == "apply":
            data = apply(deck, colors=args.color, fonts=split(args.fonts), logo=args.logo, logo_reverse=args.logo_reverse, keep_fonts=args.keep_fonts)
            style = data["style"]
            lines = ["已写入 brief.json"]
            if style:
                palette = style["palette"]
                lines.append(f"强调色：{palette['accent']}" + (f"；文字和细线用 {palette['accent_text']}（同一色相，看得清）" if palette.get("accent_text") else "，文字也能直接用"))
            else:
                lines.append("还没有选风格：样稿会直接用品牌色画")
            for i in data["fonts"]:
                note = "已换上" if i["embeddable"] else "照用，但没装它的电脑上会变样" if args.keep_fonts else "没有换上"
                lines.append(f"字体「{i['name']}」：{note}" + ("" if i["embeddable"] else f"。{i['reason']}；最接近的是{i['closest']}，要用就写进 --fonts"))
            text = "\n".join(lines)
        elif args.command == "logo":
            data = place_logo(deck, split(args.slides) or None, corner=args.corner, height=args.height)
            text = "\n".join(f"{d['slide']}：{d['file']} 放在 {d['corner']}，{d['size'][0]:g}×{d['size'][1]:g}" for d in data)
        else:
            data = findings(deck)
            text = "\n".join(f"{f['code']} {f['message']}" for f in data) or "品牌检查通过"
    except BrandError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False) if args.json else f"ERROR: {exc}", file=sys.stdout if args.json else sys.stderr)
        return 1
    print(json.dumps(data, ensure_ascii=False, indent=2) if args.json else text)
    return 1 if args.command == "check" and data else 0


if __name__ == "__main__":
    host.use_utf8_stdio()
    raise SystemExit(main())
