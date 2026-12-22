#!/usr/bin/env python3
"""PR Q: decide which pages get generated images, and make sure generating them is possible and safe.

Used by ``image_pipeline.py`` (``doctor`` / ``suggest`` / ``fallback`` and the checks before
``generate``) and by ``deck_lint.py``. Nothing here calls an image model:

  probe_gateway   — is the image gateway reachable, authorised, and serving the wanted models?
  suggest_assets  — which slides deserve a photo or a transparent asset, how to place it, and why
  slot_problems   — slots that contradict the user's choice, lack a prompt, or quote the material
  drop_missing    — remove slots that could not be generated and record the reason in the storyboard

``brief.imagery`` holds the user's choice (``auto`` / ``photo-only`` / ``none``). Decks written
before that field existed keep their old behaviour.
"""

from __future__ import annotations

import json
import math
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

SECONDS_PER_IMAGE = 35  # measured on the local gateway for one 1K image
PROBE_TIMEOUT = 6.0
ORIGINAL_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp"})
ORIGINAL_MIN_EDGE = 1000  # below this a picture looks soft at half a slide on a projector
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})

# (max photos, max transparent assets) per deck; from each style DNA §6.
STYLE_BUDGETS: dict[str, tuple[int, int]] = {
    "cn-launch-stage": (2, 3),
    "keynote-apple": (2, 2),
    "editorial-magazine": (3, 2),
    "swiss-data": (2, 0),
}
DEFAULT_BUDGET = (2, 1)

# One shared look for every generated asset of a deck: material, light, camera.
SET_DIRECTIONS: dict[str, str] = {
    "cn-launch-stage": (
        "Shared set: dark anodized titanium and smoked optical glass, one razor-thin cool rim light "
        "from the upper right, slightly low three-quarter camera"
    ),
    "keynote-apple": (
        "Shared set: brushed anodized aluminum, optical white glass and matte ceramic, soft overhead "
        "diffused light with one gentle rim highlight, eye-level three-quarter camera"
    ),
    "editorial-magazine": (
        "Shared set: handmade paper, unglazed ceramic, linen and dried botanicals, warm late-afternoon "
        "window light from the left, calm eye-level camera"
    ),
    "swiss-data": (
        "Shared set: concrete, steel and white plaster in desaturated tones, hard natural daylight, "
        "straight frontal architectural camera"
    ),
}

# How well an archetype carries each kind; pages below 2 are never suggested.
PHOTO_FIT = {
    "cover-hero": 6, "split-media": 5, "full-bleed-overlay": 5, "editorial-spread": 4,
    "section-break": 2, "closing-cta": 2, "pull-quote": 2, "statement": 2,
}
SWISS_PHOTO_FIT = {"cover-hero": 6, "split-media": 4, "full-bleed-overlay": 4, "section-break": 2}
CUTOUT_FIT = {
    "closing-cta": 5, "split-media": 4, "cover-hero": 4, "statement": 3,
    "section-break": 3, "big-kpi": 3, "callout-focus": 2,
}
# These carriers already are the picture; an image next to them only competes.
CARRIERS_WITHOUT_IMAGE = frozenset({"chart", "diagram", "table", "icon-set"})

# "full-bleed" in the role also keeps select from feathering the edges into a dark frame.
PHOTO_LAYOUT: dict[str, tuple[str, str, str]] = {  # archetype: role, aspect, safe_zone
    "cover-hero": ("full-bleed-cover", "16:9", "left"),
    "full-bleed-overlay": ("full-bleed", "16:9", "left"),
    "split-media": ("split-visual", "4:3", "none"),
    "editorial-spread": ("editorial-visual", "3:4", "none"),
    "section-break": ("full-bleed", "16:9", "left"),
    "closing-cta": ("full-bleed-closing", "16:9", "left"),
    "pull-quote": ("portrait-visual", "3:4", "none"),
    "statement": ("full-bleed-mood", "16:9", "left"),
}
CUTOUT_PLACEMENT: dict[str, tuple[str, str, str]] = {  # archetype: role, note, asset_kit recipe
    "closing-cta": ("hero-cutout", "主角物件：放在文字对侧的留白里", "hero-object"),
    "split-media": ("hero-cutout", "主角物件：占据图文页的图片一侧", "hero-object"),
    "cover-hero": ("hero-cutout", "主角物件：放在标题对侧或下方的留白里", "hero-object"),
    "statement": ("accent-cutout", "角落点缀：约 1/4 出血到画布外", "corner-bleed"),
    "section-break": ("accent-cutout", "角落点缀：约 1/4 出血到画布外", "corner-bleed"),
    "big-kpi": ("accent-cutout", "主角物件：放在大数字对侧，体量不超过数字的三倍", "hero-object"),
    "callout-focus": ("accent-cutout", "角落点缀：避开重点句", "corner-bleed"),
}


# ------------------------------------------------------------------ deck files


def _load(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def imagery_mode(deck: Path) -> str | None:
    """The user's image choice, or None for decks written before the field existed."""
    mode = _load(deck / "brief.json").get("imagery")
    return mode if mode in ("auto", "photo-only", "none") else None


def set_direction(storyboard: dict[str, Any]) -> str:
    imagery = storyboard.get("imagery")
    return str(imagery.get("set_direction") or "").strip() if isinstance(imagery, dict) else ""


def shared_direction(storyboard: dict[str, Any], style: dict[str, Any]) -> str:
    """The deck's own direction, else the style's: hand-written slots still get one material and light."""
    return set_direction(storyboard) or SET_DIRECTIONS.get(str(style.get("preset") or ""), "")


def image_file(deck: Path, image: dict[str, Any]) -> Path:
    """Where the selected file of a slot is (or will be) stored."""
    if image.get("path"):
        return deck / str(image["path"])
    suffix = "png" if image.get("kind") == "cutout" else "jpg"
    return deck / "images" / f"{image.get('reuse_of') or image.get('id')}.{suffix}"


# ------------------------------------------------------------------ gateway probe


@dataclass
class GatewayReport:
    ok: bool
    base_url: str
    backend: str
    checks: list[dict[str, Any]] = field(default_factory=list)

    def add(self, name: str, ok: bool | None, message: str, fix: str = "") -> None:
        """ok=None means "could not be verified", which does not block generation."""
        self.checks.append({"name": name, "ok": ok, "message": message, "fix": fix})
        if ok is False:
            self.ok = False

    def problem(self) -> str:
        return "；".join(
            c["message"] + (f"（{c['fix']}）" if c["fix"] else "") for c in self.checks if c["ok"] is False
        )

    def to_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "backend": self.backend, "base_url": self.base_url, "checks": self.checks}


def _public_url(url: str) -> str:
    """The address without user info or query, which may carry credentials."""
    parts = urlsplit(url)
    host = parts.hostname or ""
    if ":" in host:
        host = f"[{host}]"
    try:
        port = f":{parts.port}" if parts.port else ""
    except ValueError:
        port = ""
    return urlunsplit((parts.scheme, host + port, parts.path, "", ""))


def _open(request: urllib.request.Request, timeout: float) -> bytes:
    host = urlsplit(request.full_url).hostname
    handlers = [urllib.request.ProxyHandler({})] if host in LOCAL_HOSTS else []
    with urllib.request.build_opener(*handlers).open(request, timeout=timeout) as response:
        return response.read()


def probe_gateway(gateway: dict[str, Any], *, disabled: bool = False) -> GatewayReport:
    """Check configuration, reachability, authorisation and models without generating anything."""
    url = str(gateway["base_url"]).rstrip("/")
    report = GatewayReport(ok=True, base_url=_public_url(url), backend=str(gateway["backend"]))
    if disabled:
        report.add("config", False, "配置里写了 IMAGE_BACKEND=none，生图被关闭", "删掉这一行或改成 openai")
        return report
    if report.backend != "openai":
        report.add("reachable", None, f"后端 {report.backend} 没有免费的体检接口，生成时才知道是否可用")
        return report
    if urlsplit(url).scheme not in ("http", "https"):
        report.add("config", False, "OPENAI_BASE_URL 不是 http(s) 地址", "写成 http://主机:端口/v1")
        return report

    request = urllib.request.Request(f"{url}/models", headers={"Authorization": f"Bearer {gateway['api_key']}"})
    try:
        body = _open(request, PROBE_TIMEOUT)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            report.add("auth", False, f"网关拒绝了密钥（HTTP {exc.code}）", "检查 OPENAI_API_KEY")
        elif exc.code in (404, 405):
            report.add("models", None, "网关在线，但不提供模型列表，无法提前确认模型是否存在")
        else:
            report.add("reachable", False, f"网关返回 HTTP {exc.code}", "查看网关日志或稍后再试")
        return report
    except (OSError, ValueError) as exc:
        reason = getattr(exc, "reason", None) or exc
        report.add("reachable", False, f"连不上生图网关 {report.base_url}：{reason}", "启动网关，或改 OPENAI_BASE_URL")
        return report
    report.add("reachable", True, f"网关在线：{report.base_url}")

    try:
        listed = json.loads(body)["data"]
        models = {str(m["id"]) for m in listed}
    except (ValueError, KeyError, TypeError):
        report.add("models", None, "模型列表格式不认识，无法提前确认模型是否存在")
        return report
    offered = ", ".join(sorted(m for m in models if "image" in m.lower())[:8]) or "没有名字含 image 的模型"
    for label, key, variable in (("照片", "model", "OPENAI_MODEL"), ("透明素材", "cutout_model", "DECK_CUTOUT_MODEL")):
        name = str(gateway[key])
        if name in models:
            report.add(key, True, f"{label}模型可用：{name}")
        else:
            report.add(key, False, f"网关没有{label}模型 {name}", f"改 {variable}；网关提供：{offered}")
    return report


# ------------------------------------------------------------------ suggestions


@dataclass
class AssetSuggestion:
    slide_id: str
    kind: str
    entry: dict[str, Any]
    placement: str
    reason: str
    idea_from: str

    def to_dict(self) -> dict[str, Any]:
        return dict(vars(self))


@dataclass
class AssetPlan:
    mode: str
    set_direction: str
    suggestions: list[AssetSuggestion] = field(default_factory=list)
    existing: int = 0
    note: str = ""
    originals: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "set_direction": self.set_direction,
            "existing": self.existing,
            "note": self.note,
            "originals": self.originals,
            "suggestions": [s.to_dict() for s in self.suggestions],
        }


def estimate_seconds(images: int, concurrency: int) -> int:
    return math.ceil(images / max(1, concurrency)) * SECONDS_PER_IMAGE


def _fit(slide: dict[str, Any], kind: str, preset: str, shapes: set[str]) -> int:
    carrier = str((slide.get("visual") or {}).get("carrier") or "")
    if carrier in CARRIERS_WITHOUT_IMAGE:
        return 0
    archetype = str(slide.get("archetype"))
    if kind == "cutout":
        return 0 if slide.get("density") == "dense" else CUTOUT_FIT.get(archetype, 0)
    base = (SWISS_PHOTO_FIT if preset == "swiss-data" else PHOTO_FIT).get(archetype, 0)
    if carrier == "image":
        base += 4
    if "case" in shapes:
        base += 2
    return base


def find_originals(deck: Path) -> list[dict[str, Any]]:
    """Pictures that came with the user's material and are large enough to fill part of a slide."""
    from PIL import Image  # noqa: PLC0415

    found = []
    for path in sorted((deck / "sources").rglob("*")):
        if path.suffix.lower() not in ORIGINAL_SUFFIXES:
            continue
        try:
            with Image.open(path) as image:
                size = image.size
        except (OSError, ValueError):
            continue
        if max(size) >= ORIGINAL_MIN_EDGE:
            found.append({"path": path.relative_to(deck).as_posix(), "width": size[0], "height": size[1]})
    return found


def suggest_assets(deck_dir: Path | str) -> AssetPlan:
    """Rank slides by how much an image helps, within the style's budget and the user's choice."""
    deck = Path(deck_dir).resolve()
    board = _load(deck / "storyboard.json")
    slides = [s for s in board.get("slides") or [] if isinstance(s, dict)]
    if not slides:
        raise ValueError(f"No readable storyboard.json with slides in {deck}")
    preset = str(_load(deck / "style.json").get("preset") or "")
    units = {
        str(u.get("id")): str(u.get("shape"))
        for u in _load(deck / "content_map.json").get("units") or []
        if isinstance(u, dict)
    }
    mode = imagery_mode(deck) or "auto"
    plan = AssetPlan(mode=mode, set_direction=set_direction(board) or SET_DIRECTIONS.get(preset, ""))
    plan.originals = find_originals(deck)
    if mode == "none":
        plan.note = "用户选择不要生图。"
        return plan

    used = [i for s in slides for i in s.get("images") or [] if isinstance(i, dict) and not i.get("reuse_of")]
    plan.existing = len(used)
    taken = {str(s.get("id")) for s in slides if s.get("images")}
    ids = {str(i.get("id")) for i in used}
    max_photo, max_cutout = STYLE_BUDGETS.get(preset, DEFAULT_BUDGET)
    if mode == "photo-only":
        max_cutout = 0
    # Never more than half the pages, so images stay the exception that marks key pages.
    room = max(1, len(slides) // 2) - len(used)
    picked: list[tuple[int, AssetSuggestion]] = []
    for kind, limit in (("photo", max_photo), ("cutout", max_cutout)):
        quota = limit - sum(1 for i in used if (i.get("kind") or "photo") == kind)
        ranked = []
        for index, slide in enumerate(slides):
            shapes = {units.get(str(u), "") for u in slide.get("content_units") or []}
            score = _fit(slide, kind, preset, shapes)
            if score >= 2 and str(slide.get("id")) not in taken:
                ranked.append((-score, index, slide))
        for _, index, slide in sorted(ranked, key=lambda r: r[:2])[: max(0, min(quota, room))]:
            slide_id, archetype = str(slide["id"]), str(slide.get("archetype"))
            image_id = f"{slide_id.replace('_', '-')}-{kind}"
            if image_id in ids:
                continue
            if kind == "photo":
                role, aspect, safe = PHOTO_LAYOUT.get(archetype, ("hero-visual", "4:3", "none"))
                if preset == "cn-launch-stage" and archetype in ("cover-hero", "closing-cta"):
                    safe = "top"  # centred stage titles sit in the upper two thirds
                purpose = "定下整份 deck 的气氛" if archetype == "cover-hero" else "让观众看到这页说的场景"
                entry = {"id": image_id, "role": role, "kind": kind, "aspect": aspect, "safe_zone": safe}
                placement = "铺满画布，文字压在安全区" if safe != "none" else "占一侧画面，不压文字"
            else:
                role, placement, recipe = CUTOUT_PLACEMENT[archetype]
                purpose = "用一个物件承接这页的意思" if role == "hero-cutout" else "给纯文字页加一个记忆点"
                entry = {"id": image_id, "role": role, "kind": kind, "aspect": "1:1", "placement": recipe}
            entry["purpose"] = purpose
            picked.append((index, AssetSuggestion(
                slide_id=slide_id, kind=kind, entry=entry, placement=placement,
                reason=f"{archetype} 页适合{'照片' if kind == 'photo' else '透明素材'}",
                idea_from=str(slide.get("message") or ""),
            )))
            taken.add(slide_id)
            room -= 1
    carried = _carry_suggestion(slides, picked, taken)
    if carried:
        picked.append(carried)
    plan.suggestions = [s for _, s in sorted(picked, key=lambda p: p[0])]
    if not plan.suggestions and not used:
        plan.note = "没有适合放图的页面：把原因写进 storyboard.json 的 imagery.none_reason。"
    elif max_cutout == 0 and mode == "auto":
        plan.note = f"{preset} 的风格规范不用装饰性透明素材，只建议照片。"
    return plan


def _carry_suggestion(
    slides: list[dict[str, Any]], picked: list[tuple[int, AssetSuggestion]], taken: set[str]
) -> tuple[int, AssetSuggestion] | None:
    """Let one asset return, small, on the page right after it: a thread through the deck at no extra cost."""
    if any(i.get("reuse_of") for s in slides for i in s.get("images") or []):
        return None
    for index, source in sorted((p for p in picked if p[1].kind == "cutout"), key=lambda p: p[0]):
        following = slides[index + 1] if index + 1 < len(slides) else None
        if not following or str(following["id"]) in taken or following.get("density") == "dense":
            continue
        if str((following.get("visual") or {}).get("carrier") or "") in CARRIERS_WITHOUT_IMAGE:
            continue
        slide_id = str(following["id"])
        entry = {
            "id": f"{slide_id.replace('_', '-')}-carry", "role": "carried-cutout", "kind": "cutout",
            "reuse_of": source.entry["id"], "placement": "carry", "purpose": "让上一页的物件延续到这页，串起两页",
        }
        return index + 1, AssetSuggestion(
            slide_id=slide_id, kind="cutout", entry=entry, placement="跨页延续：缩小后放在页边",
            reason="紧跟在素材页后面，复用同一件素材，不用另外生成", idea_from=str(following.get("message") or ""),
        )
    return None


def write_suggestions(deck_dir: Path | str, plan: AssetPlan) -> int:
    """Add the suggested slots, without prompts, to storyboard.json. The prompts are written by hand."""
    path = Path(deck_dir).resolve() / "storyboard.json"
    board = _load(path)
    by_id = {s.slide_id: s for s in plan.suggestions}
    for slide in board.get("slides") or []:
        if slide.get("id") in by_id:
            slide.setdefault("images", []).append(dict(by_id[slide["id"]].entry))
    if by_id:
        imagery = board.setdefault("imagery", {})
        imagery.pop("none_reason", None)
        if plan.set_direction:
            imagery.setdefault("set_direction", plan.set_direction)
        _save(path, board)
    return len(by_id)


def _save(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ checks before sending

_NUMBER_RE = re.compile(r"(?<![\w#.])\d+(?:[.,]\d+)*(?!\s?(?:mm|cm|°|k\b|degrees?\b|:\d|x\d))(?![\d.,]*\d)", re.I)
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]{4,}")
_LATIN_RE = re.compile(r"[A-Za-z][A-Za-z0-9]{2,}")


def _grams(text: str) -> set[str]:
    return {run[i : i + 4] for run in _CJK_RUN_RE.findall(text) for i in range(len(run) - 3)}


@dataclass
class MaterialTerms:
    """What must not leave the machine inside an image prompt."""

    numbers: set[str]
    names: set[str]
    grams: set[str]

    def found_in(self, text: str) -> list[str]:
        hits = [n for n in _NUMBER_RE.findall(text) if n in self.numbers]
        hits += [w for w in _LATIN_RE.findall(text) if w.lower() in self.names]
        hits += sorted(_grams(text) & self.grams)
        return list(dict.fromkeys(hits))


def material_terms(deck: Path) -> MaterialTerms:
    brief, board = _load(deck / "brief.json"), _load(deck / "storyboard.json")
    slides = [s for s in board.get("slides") or [] if isinstance(s, dict)]
    short = [str(brief.get("title") or ""), str(board.get("deck") or ""), *map(str, brief.get("must_keep") or [])]
    short += [str(s.get("message") or "") for s in slides]
    long = [p.read_text(encoding="utf-8", errors="replace") for p in sorted((deck / "sources").glob("*.md"))]
    numbers = {n for t in short + long for n in re.findall(r"\d+(?:[.,]\d+)*", t) if len(n) >= 2}
    # Product-like spellings (FlowOS, GPT4, ACME); in a Chinese text also any capitalised word.
    chinese = str(brief.get("language") or "").lower().startswith("zh")
    names = {
        w.lower()
        for t in short
        for w in _LATIN_RE.findall(t)
        if re.search(r"[A-Z]", w[1:]) or re.search(r"\d", w) or (chinese and w[0].isupper() and len(w) >= 4)
    }
    return MaterialTerms(numbers, names, {g for t in short + long for g in _grams(t)})


def slot_problems(deck_dir: Path | str) -> list[tuple[str, str]]:
    """(image id, problem) for every slot that must not be sent to the gateway as it is."""
    deck = Path(deck_dir).resolve()
    board = _load(deck / "storyboard.json")
    mode, terms = imagery_mode(deck), material_terms(deck)
    out: list[tuple[str, str]] = []
    shared = terms.found_in(set_direction(board))
    if shared:
        out.append(("imagery.set_direction", f"含有材料内容 {', '.join(shared[:5])}；只写材质、光线和机位"))
    for slide in board.get("slides") or []:
        for image in slide.get("images") or []:
            image_id, prompt = str(image.get("id")), str(image.get("prompt") or "").strip()
            if image.get("original"):
                continue  # the user's own picture: nothing is generated, so nothing is sent out
            if mode == "none":
                out.append((image_id, "用户选择了不要生图"))
            elif mode == "photo-only" and image.get("kind") == "cutout":
                out.append((image_id, "用户只要照片，这是透明素材"))
            elif image.get("reuse_of"):
                continue  # shows a file that is generated for another slot
            elif not prompt:
                out.append((image_id, "还没有写 prompt（空着会把本页文案发给生图模型）"))
            else:
                hits = terms.found_in(f"{prompt} {image.get('role') or ''}")
                if hits:
                    out.append((image_id, f"提示词含有材料内容 {', '.join(hits[:5])}；改成只写物体、材质和光线"))
    return out


# ------------------------------------------------------------------ fallback


def drop_missing(deck_dir: Path | str, reason: str) -> dict[str, Any]:
    """Remove slots whose file does not exist and record why, so the deck can go on without them."""
    deck = Path(deck_dir).resolve()
    path = deck / "storyboard.json"
    board = _load(path)
    if not board.get("slides"):
        raise ValueError(f"No readable storyboard.json with slides in {deck}")
    reason = reason.strip()
    if not reason:
        raise ValueError("fallback needs --reason: it is shown to the user in the QA report")
    dropped, replan, left = [], [], 0
    for slide in board["slides"]:
        keep = []
        for image in slide.get("images") or []:
            if image_file(deck, image).is_file():
                keep.append(image)
            else:
                dropped.append({"slide_id": slide["id"], "image_id": image["id"], "reason": reason})
        slide["images"] = keep
        left += len(keep)
        if not keep and (slide.get("visual") or {}).get("carrier") == "image":
            replan.append(slide["id"])
    if dropped:
        imagery = board.setdefault("imagery", {})
        imagery["dropped"] = [*(imagery.get("dropped") or []), *dropped]
        if not left:
            imagery["none_reason"] = reason
        _save(path, board)
    return {"ok": True, "dropped": dropped, "remaining": left, "replan_visual": replan}
