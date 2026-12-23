#!/usr/bin/env python3
"""One key page, two or three compositions, the user picks (M13 PR L).

Run through ``engine.py page-variants``:

  (no flag)  choose pages and compositions; write variants/<slide>/brief.md for the author
  --ideas F  compare 2-3 visual ideas instead: F is {"<slide>": [{meaning, image, why, ...}, ...]}
  --render   check the drafts, render them and build variants/index.html to compare them
  --choose   move the chosen draft to svg_output/, note its composition, archive the others

Everything lives in <deck>/variants/. Export only reads svg_output/, so drafts never ship.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

import asset_plan
import composition
import deck_lint
import engine
import page_visuals
import snapshot
import visual_idea
from slide_selector import resolve_slide_ids

LETTERS = "ABC"
CORE_PAGES = 2
PLAN = "plan.json"
RENDERERS = 3  # one Chrome each
_LOCAL_FILE = re.compile(r"""href=["']\.\./([^"'#?]+)["']""")
_NUMBER = re.compile(r"\d[\d,.]*%?")


def _read(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _board(deck: Path) -> dict[str, Any]:
    board = _read(deck / "storyboard.json")
    if not board.get("slides"):
        raise ValueError(f"No readable storyboard.json with slides in {deck}")
    return board


def _units(deck: Path) -> dict[str, dict[str, Any]]:
    return {str(u.get("id")): u for u in _read(deck / "content_map.json").get("units") or [] if isinstance(u, dict)}


def _page_units(slide: dict[str, Any], units: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    return [units[str(u)] for u in slide.get("content_units") or [] if str(u) in units]


# ------------------------------------------------------------------ choosing pages and compositions


def key_pages(slides: list[dict[str, Any]], units: dict[str, dict[str, Any]]) -> list[str]:
    """The cover and the pages that carry the most core content."""
    usable = [s for s in slides if s.get("archetype") in composition.CATALOG]
    covers = [s["id"] for s in usable if s.get("role") == "cover"][:1]
    core = [
        (-sum(u.get("weight") == "core" for u in _page_units(s, units)), i, s["id"])
        for i, s in enumerate(usable)
        if s.get("role") == "content"
    ]
    chosen = {*covers, *(slide_id for _, _, slide_id in sorted(core)[:CORE_PAGES])}
    return [s["id"] for s in slides if s["id"] in chosen]


def pick_compositions(
    slides: list[dict[str, Any]], index: int, units: dict[str, dict[str, Any]], style: dict[str, Any], count: int
) -> list[tuple[composition.Composition, str]]:
    """The page's present composition first, then the best others that its material allows."""
    slide = slides[index]
    archetype = str(slide["archetype"])
    recent = [
        (str(s.get("archetype")), composition.get(str(s.get("archetype")), str(s.get("composition") or "")))
        for s in slides[max(0, index - 2) : index]
    ]
    has_photo = any((i.get("kind") or "photo") == "photo" for i in slide.get("images") or [])
    left_aligned = str(style.get("preset") or "") not in composition.CENTERED_STYLES
    present = str(slide.get("composition") or "")
    out, needs_picture = [], []
    for comp, why in composition.ranking(archetype, _page_units(slide, units), style, recent):
        if comp.id != present and comp.centered and left_aligned:
            continue
        if comp.id != present and "media" in comp.zones and not has_photo:
            needs_picture.append((comp, f"{why}；本页没有照片，画面区改放矢量图或大字"))
            continue
        out.append((comp, why))
    if len(out) < 2:
        out += needs_picture
    out.sort(key=lambda item: item[0].id != present)  # stable: keeps the ranking for the rest
    return out[:count]


# ------------------------------------------------------------------ prepare


def prepare(deck: Path, slides_spec: str | None, count: int) -> dict[str, Any]:
    board, style, units = _board(deck), _read(deck / "style.json"), _units(deck)
    slides = board["slides"]
    ids = [str(s["id"]) for s in slides]
    chosen = resolve_slide_ids(ids, slides_spec) if slides_spec else key_pages(slides, units)
    if not chosen:
        raise ValueError("没有适合出多稿的页面；用 --slides 指定，原型须是：" + "、".join(composition.CATALOG))
    pages, skipped = [], []
    for slide_id in chosen:
        index = ids.index(slide_id)
        slide = slides[index]
        picks = pick_compositions(slides, index, units, style, count) if slide["archetype"] in composition.CATALOG else []
        if len(picks) < 2:
            skipped.append({"slide_id": slide_id, "reason": f"{slide['archetype']} 没有两种可用的构图"})
            continue
        folder = deck / "variants" / slide_id
        folder.mkdir(parents=True, exist_ok=True)
        page = {
            "slide_id": slide_id,
            "message": str(slide.get("message") or ""),
            "drafts": [
                {"letter": letter, "composition": comp.id, "name": comp.name, "why": why, "file": f"{slide_id}/{comp.id}.svg"}
                for letter, (comp, why) in zip(LETTERS, picks)
            ],
        }
        present = deck / "svg_output" / f"{slide_id}.svg"
        first = deck / "variants" / page["drafts"][0]["file"]
        if slide.get("composition") == picks[0][0].id and present.is_file() and not first.exists():
            shutil.copy2(present, first)
        exemplars = engine.DEFAULT_EXEMPLARS_DIR.resolve()
        names = engine._style_id_candidates(style)
        lines = [
            f"# {slide_id}：同一份文案，{len(picks)} 种构图",
            "",
            f"- 这页要说：{page['message']}",
            "- 内容、文案、字体、颜色和元素 id 以 `authoring-prompt.md` 中这一页的要求为准；这里只换构图。",
            f"- 每稿用同样的标题、数字和元素 id：{'、'.join('`' + str(u['id']) + '`' for u in slide['motion'].get('units', []))}。",
            "- 图片路径写法与 `svg_output/` 里的页面相同（`../images/...`），选定后会原样移过去。",
            "- 各稿的重心、标题位置和比例要一眼看得出不同；只换颜色或挪几十像素会被要求重画。",
        ]
        for draft, (comp, why) in zip(page["drafts"], picks):
            lines += ["", f"## {draft['letter']} · {comp.name}", "", f"- 画到：`variants/{draft['file']}`", f"- 理由：{why}"]
            lines += composition.spec_lines({**slide, "composition": comp.id}, style)
            bundle = engine._find_exemplar_bundle(exemplars, names, str(slide["archetype"]), comp.id)
            if bundle and bundle.get("png"):
                same = bundle["archetype"] == f"{slide['archetype']}--{comp.id}" or (
                    bundle["archetype"] == slide["archetype"] and composition.is_default(str(slide["archetype"]), comp.id)
                )
                lines.append(f"- 先看范例：`{bundle['png']}`" + ("" if same else "（构图不同，只参考完成度）"))
        (folder / "brief.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        pages.append(page)
    if pages:
        _merge_plan(deck, pages, ids)
    return {"ok": bool(pages), "pages": pages, "skipped": skipped}


def prepare_ideas(deck: Path, source: Path) -> dict[str, Any]:
    """The same page drawn from two or three different ideas (PR U)."""
    slides = _board(deck)["slides"]
    ids = [str(s["id"]) for s in slides]
    wanted = _read(source)
    if not wanted:
        raise ValueError(f"{source} 里没有立意；格式是 {{\"页面\": [{{\"meaning\": …, \"image\": …, \"why\": …}}, …]}}")
    pages = []
    for ref, ideas in wanted.items():
        found = resolve_slide_ids(ids, ref)
        if len(found) != 1:
            raise ValueError(f"{ref!r} 要正好指定一页")
        slide_id = found[0]
        slide = slides[ids.index(slide_id)]
        if not isinstance(ideas, list) or not 2 <= len(ideas) <= len(LETTERS):
            raise ValueError(f"{slide_id} 要写 2–3 个立意")
        if not isinstance(slide.get("design_intent"), dict):
            raise ValueError(f"{slide_id} 还没有 design_intent，先在分镜里写好焦点和感受")
        drafts = []
        for letter, idea in zip(LETTERS, ideas):
            wrong = visual_idea.problems(idea, slide)
            comp = idea.get("composition") if isinstance(idea, dict) else None
            if comp and composition.get(str(slide.get("archetype")), str(comp)) is None:
                wrong.append(f"{slide.get('archetype')} 没有构图 {comp}")
            if wrong:
                raise ValueError(f"{slide_id} 的立意 {letter}：" + "；".join(wrong))
            drafts.append({
                "letter": letter, "composition": comp or slide.get("composition"), "name": idea["meaning"], "why": idea["image"],
                "idea": {k: v for k, v in idea.items() if k != "composition"}, "file": f"{slide_id}/idea-{letter.lower()}.svg",
            })
        folder = deck / "variants" / slide_id
        folder.mkdir(parents=True, exist_ok=True)
        lines = [
            f"# {slide_id}：同一句话，{len(drafts)} 个立意", "", f"- 这页要说：{slide.get('message') or ''}",
            "- 标题、主角和数字不变；说明文字可以随画面增减，但只能用原文有的内容。",
            f"- 每稿用同样的元素 id：{'、'.join('`' + str(u['id']) + '`' for u in slide['motion'].get('units', []))}。",
            "- 先画画面，再放文字。画完把 72px 以下的字全遮住看一遍：对比页会给出这张图。",
        ]
        for d in drafts:
            lines += ["", f"## {d['letter']} · {d['name']}", "", f"- 画到：`variants/{d['file']}`", f"- 画面：{d['why']}",
                      f"- 怎么对应：{d['idea']['why']}"]
        (folder / "brief.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        pages.append({"slide_id": slide_id, "message": str(slide.get("message") or ""), "drafts": drafts})
    _merge_plan(deck, pages, ids)
    return {"ok": True, "pages": pages, "skipped": []}


def _merge_plan(deck: Path, pages: list[dict[str, Any]], ids: list[str]) -> None:
    plan = _read(deck / "variants" / PLAN)
    new = {p["slide_id"] for p in pages}
    kept = [p for p in plan.get("pages") or [] if p["slide_id"] not in new]
    merged = sorted([*kept, *pages], key=lambda p: ids.index(p["slide_id"]) if p["slide_id"] in ids else len(ids))
    _write(deck / "variants" / PLAN, {"pages": merged})


# ------------------------------------------------------------------ check and compare


def _copy(root: ET.Element) -> tuple[Counter[str], set[str]]:
    """The page's characters and figures, whatever their order; header and footer left out."""
    lines = []
    for child in root:
        if (child.get("data-pptx-role") or "") in {"footer", "header", "page-number", "chrome", "background"}:
            continue
        lines += ["".join(node.itertext()) for node in child.iter() if node.tag.rsplit("}", 1)[-1] == "text"]
    text = " ".join(lines)
    return Counter("".join(text.split())), {n.rstrip(".,") for n in _NUMBER.findall(text)}


def _copy_difference(first: tuple[Counter[str], set[str]], later: tuple[Counter[str], set[str]]) -> str:
    parts = []
    if first[1] != later[1]:
        parts.append("数字 " + "、".join(sorted(first[1] ^ later[1])[:6]))
    for label, gap in (("少了", first[0] - later[0]), ("多了", later[0] - first[0])):
        if gap:
            parts.append(f"{label}“{''.join(gap.elements())[:12]}”")
    return "；".join(parts)


def _apply(slide: dict[str, Any], draft: dict[str, Any]) -> dict[str, Any]:
    """The storyboard page as this draft would leave it."""
    page = dict(slide)
    if draft.get("composition"):
        page["composition"] = draft["composition"]
    if draft.get("idea"):
        page["design_intent"] = {**(slide.get("design_intent") or {}), "visual_idea": draft["idea"]}
    return page


def _missing_copy(slide: dict[str, Any], root: ET.Element) -> list[str]:
    """Headline and hero must survive a change of picture; labels may come and go."""
    text = "".join("".join(t.itertext()) for t in root.iter() if t.tag.rsplit("}", 1)[-1] == "text")
    text = "".join(text.split())
    copy = slide.get("copy") or {}
    wanted = [copy.get("headline") or (slide.get("content") or {}).get("headline"), copy.get("hero")]
    return [str(w) for w in wanted if w and "".join(str(w).split()) not in text]


def _without_copy(root: ET.Element) -> str:
    """The page with everything but its display type removed: does the picture speak alone?"""
    bare = ET.fromstring(ET.tostring(root))

    def strip(parent: ET.Element, inherited: float) -> None:
        for child in list(parent):
            size = float(re.sub(r"[^\d.]", "", child.get("font-size") or "") or inherited)
            if child.tag.rsplit("}", 1)[-1] == "text":
                if max([size, *(float(re.sub(r"[^\d.]", "", s.get("font-size") or "") or 0) for s in child)]) < 72:
                    parent.remove(child)
            else:
                strip(child, size)

    strip(bare, 16.0)
    ET.register_namespace("", "http://www.w3.org/2000/svg")  # the page is inlined in HTML, which knows no ns0: prefix
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    return ET.tostring(bare, encoding="unicode")


def _draft_deck(deck: Path, target: Path, board: dict[str, Any], slide_id: str, draft: dict[str, Any]) -> None:
    """A one-page deck holding this draft, so the usual checks and renderer apply unchanged."""
    (target / "svg_output").mkdir(parents=True)
    slide = next(s for s in board["slides"] if s["id"] == slide_id)
    motion = {k: v for k, v in slide["motion"].items() if k != "morph_to_next"}
    page = {**_apply(slide, draft), "motion": motion}
    _write(target / "storyboard.json", {**board, "slides": [page]})
    for name in ("style.json", "content_map.json", "brief.json"):
        if (deck / name).is_file():
            shutil.copy2(deck / name, target / name)
    if (deck / "sources").is_dir():
        (target / "sources").symlink_to(deck / "sources", target_is_directory=True)
    source = deck / "variants" / draft["file"]
    # Copied, not linked: the engine refuses pictures that resolve outside the deck.
    names = set(_LOCAL_FILE.findall(source.read_text(encoding="utf-8")))
    declared = (asset_plan.image_file(deck, image) for image in slide.get("images") or [])
    names |= {path.relative_to(deck).as_posix() for path in declared if path.is_relative_to(deck)}
    for name in names:
        original = (deck / name).resolve()
        if original.is_file() and original.is_relative_to(deck):
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, target / name)
    shutil.copy2(source, target / "svg_output" / f"{slide_id}.svg")


def _select(plan: dict[str, Any], spec: str | None) -> list[dict[str, Any]]:
    pages = plan.get("pages") or []
    if not pages:
        raise ValueError("还没有多稿计划，先运行 engine.py page-variants <deck>")
    wanted = set(resolve_slide_ids([p["slide_id"] for p in pages], spec)) if spec else None
    return [p for p in pages if wanted is None or p["slide_id"] in wanted]


def _check_draft(
    deck: Path, board: dict[str, Any], slide: dict[str, Any], draft: dict[str, Any], *, shoot: bool
) -> ET.Element | None:
    """Problems of one draft on its own; returns its SVG root when there is one."""
    draft.update(problems=[], notes=[], png=None, bare=None)
    path = deck / "variants" / draft["file"]
    if not path.is_file():
        draft["problems"].append(f"还没有画：variants/{draft['file']}")
        return None
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        draft["problems"].append(f"SVG 无法解析：{exc}")
        return None
    present = {child.get("id") for child in root}
    unit_ids = [str(u["id"]) for u in slide["motion"].get("units", []) if u.get("role") != "decor"]
    missing = [u for u in unit_ids if u not in present]
    if missing:
        draft["problems"].append("缺少元素：" + "、".join(missing))
    if draft.get("idea"):
        gone = _missing_copy(slide, root)
        if gone:
            draft["problems"].append("标题或主角不见了：" + "、".join(gone))
    with tempfile.TemporaryDirectory(prefix="deck-variant-") as folder:
        single = Path(folder) / "deck"
        _draft_deck(deck, single, board, slide["id"], draft)
        for finding in deck_lint.lint_deck(single, include_deck_rules=False).findings:
            if finding.severity in ("error", "warning"):
                draft["problems" if finding.severity == "error" else "notes"].append(f"{finding.code}：{finding.message}")
        gate = engine.quality_check(single)
        if not gate["ok"]:
            blocking = (_read(Path(gate["report"])).get("categories") or {}).get("blocking") or {}
            texts = [str(issue.get("message")) for issue in blocking.get("issues") or []]
            draft["problems"] += [f"导出会失败：{text}" for text in texts or [gate["stderr"].strip()[-300:]]]
        if shoot:
            shot = snapshot.render_snapshots(single)
            if shot.images:
                target = path.with_suffix(".png")
                shutil.copy2(shot.images[0], target)
                draft["png"] = f"{slide['id']}/{target.name}"
            else:
                draft["problems"].append("无法截图：" + "；".join(shot.errors))
            if draft.get("idea") and shot.images:
                (single / "svg_output" / f"{slide['id']}.svg").write_text(_without_copy(root), encoding="utf-8")
                bare = snapshot.render_snapshots(single)
                if bare.images:
                    target = path.with_name(f"{path.stem}-bare.png")
                    shutil.copy2(bare.images[0], target)
                    draft["bare"] = f"{slide['id']}/{target.name}"
    return root


def check_pages(deck: Path, pages: list[dict[str, Any]], *, shoot: bool) -> None:
    """Fill each draft with ``problems`` (must be fixed), ``notes`` and, if asked, ``png``."""
    board = _board(deck)
    slides = {s["id"]: s for s in board["slides"]}
    gone = [p["slide_id"] for p in pages if p["slide_id"] not in slides]
    if gone:
        raise ValueError(f"storyboard.json 里已经没有 {'、'.join(gone)}，请重新运行 page-variants")
    limit = float(deck_lint.DEFAULT_LINT_CONFIG["layout_repeat_similarity"])
    jobs = [(page, draft) for page in pages for draft in page["drafts"]]
    with ThreadPoolExecutor(RENDERERS) as pool:
        roots = list(
            pool.map(lambda job: _check_draft(deck, board, slides[job[0]["slide_id"]], job[1], shoot=shoot), jobs)
        )
    for page in pages:
        drawn = [(d, root) for (p, d), root in zip(jobs, roots) if p is page and root is not None]
        for i, (later, root) in enumerate(drawn):
            for earlier, other in drawn[:i]:
                alike = page_visuals.layout_similarity(
                    page_visuals.layout_signature(other), page_visuals.layout_signature(root)
                )
                if alike >= limit:
                    later["problems"].append(
                        f"和 {earlier['letter']} 太像（相似度 {alike:.2f}，上限 {limit:g}），请重画"
                    )
            difference = _copy_difference(_copy(drawn[0][1]), _copy(root)) if i and not later.get("idea") else ""
            if difference:
                later["problems"].append(f"文案和 {drawn[0][0]['letter']} 不一致：{difference}；多稿只换构图，不换内容")


def render(deck: Path, spec: str | None) -> dict[str, Any]:
    pages = _select(_read(deck / "variants" / PLAN), spec)
    check_pages(deck, pages, shoot=True)
    index = deck / "variants" / "index.html"
    index.write_text(_compare_html(deck, pages), encoding="utf-8")
    ok = not any(d["problems"] for p in pages for d in p["drafts"])
    return {"ok": ok, "index": str(index), "pages": pages}


def _bare_html(draft: dict[str, Any]) -> str:
    if not draft.get("bare"):
        return ""
    src = html.escape(draft["bare"])
    return f'<details><summary>遮住文案看</summary><img src="{src}" alt="{draft["letter"]} 稿去掉小字后的画面"></details>'


def _compare_html(deck: Path, pages: list[dict[str, Any]]) -> str:
    e = html.escape
    sections = []
    for page in pages:
        cards = []
        for draft in page["drafts"]:
            picture = (
                f'<a href="{e(draft["png"])}"><img src="{e(draft["png"])}" alt="{draft["letter"]}：{e(draft["name"])}"></a>'
                if draft["png"]
                else '<div class="empty">还没有画面</div>'
            )
            problems = "".join(f"<li>{e(p)}</li>" for p in draft["problems"])
            cards.append(
                f'<figure>{picture}<figcaption><b>{draft["letter"]}</b><span>{e(draft["name"])}</span>'
                f'<p>{e(draft["why"])}</p>{_bare_html(draft)}{f"<ul>{problems}</ul>" if problems else ""}</figcaption></figure>'
            )
        number = page["slide_id"].split("_", 1)[0]
        sections.append(
            f'<section><h2><span>第 {e(number)} 页</span>{e(page["message"])}</h2>'
            f'<div class="row">{"".join(cards)}</div></section>'
        )
    first = pages[0]["slide_id"].split("_", 1)[0]
    intro = "同一页的标题和主角不变，每稿用不同的画面来说。" if any(
        d.get("idea") for p in pages for d in p["drafts"]
    ) else "同一页的文字和数字完全一样，只有摆法不同。"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>每页选一稿 · {e(deck.name)}</title>
<style>
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 40px clamp(20px, 4vw, 64px) 64px; background: #ececee; color: #1b1b1d; font: 16px/1.6 -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif; }}
h1 {{ margin: 0; font-size: 28px; line-height: 1.3; }}
header p {{ margin: 8px 0 0; color: #55555b; max-width: 44em; }}
section {{ margin-top: 48px; }}
h2 {{ margin: 0 0 16px; font-size: 20px; font-weight: 600; }}
h2 span {{ margin-right: 12px; color: #55555b; font-weight: 400; }}
.row {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 24px; }}
figure {{ margin: 0; }}
img, .empty {{ display: block; width: 100%; aspect-ratio: 16 / 9; background: #dcdce0; }}
.empty {{ display: grid; place-items: center; color: #55555b; }}
a:focus-visible {{ outline: 3px solid #0a5bd3; outline-offset: 3px; }}
figcaption {{ display: grid; grid-template-columns: auto 1fr; column-gap: 12px; align-items: baseline; padding-top: 12px; }}
figcaption b {{ font-size: 28px; line-height: 1; }}
figcaption span {{ font-size: 18px; font-weight: 600; }}
figcaption details {{ grid-column: 2; margin-top: 8px; }}
summary {{ cursor: pointer; color: #0a5bd3; }}
summary:focus-visible {{ outline: 3px solid #0a5bd3; outline-offset: 3px; }}
details img {{ margin-top: 8px; }}
figcaption p, figcaption ul {{ grid-column: 2; margin: 2px 0 0; color: #55555b; }}
figcaption ul {{ padding-left: 1.1em; color: #a32018; }}
</style>
</head>
<body>
<header>
<h1>每页选一稿</h1>
<p>{intro}点图可以放大。选好后告诉我页码和字母，例如“{e(first)} 选 B”；都不满意就说哪里不对，我重画。</p>
</header>
{"".join(sections)}
</body>
</html>
"""


# ------------------------------------------------------------------ choose


def choose(deck: Path, picks: list[str]) -> dict[str, Any]:
    plan = _read(deck / "variants" / PLAN)
    pages = _select(plan, None)
    ids = [p["slide_id"] for p in pages]
    decisions: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for pick in picks:
        slide_ref, _, answer = pick.partition("=")
        answer = answer.strip()
        found = resolve_slide_ids(ids, slide_ref)
        if len(found) != 1:
            raise ValueError(f"{pick!r} 要正好指定一页")
        page = pages[ids.index(found[0])]
        if any(p is page for p, _ in decisions):
            raise ValueError(f"{found[0]} 选了两次")
        draft = next((d for d in page["drafts"] if answer.upper() == d["letter"] or (answer == d["composition"] and not d.get("idea"))), None)
        if draft is None:
            raise ValueError(f"{found[0]} 没有 {answer!r}；可选：" + "、".join(d["letter"] for d in page["drafts"]))
        decisions.append((page, draft))
    check_pages(deck, [page for page, _ in decisions], shoot=False)
    for page, draft in decisions:
        if draft["problems"]:
            raise ValueError(f"{page['slide_id']} 的 {draft['letter']} 稿要先改好：" + "；".join(draft["problems"]))

    board = _board(deck)
    done = []
    for page, draft in decisions:
        slide_id = page["slide_id"]
        archive = deck / "variants" / "archive" / f"{slide_id}-{datetime.now():%Y%m%d-%H%M%S-%f}"
        archive.mkdir(parents=True)
        present = deck / "svg_output" / f"{slide_id}.svg"
        if present.is_file():
            shutil.copy2(present, archive / "previous.svg")
        present.parent.mkdir(exist_ok=True)
        shutil.copy2(deck / "variants" / draft["file"], present)
        for item in (deck / "variants" / slide_id).iterdir():
            shutil.move(str(item), archive / item.name)
        (deck / "variants" / slide_id).rmdir()
        slide = next(s for s in board["slides"] if s["id"] == slide_id)
        slide.update(_apply(slide, draft))
        pages.remove(page)
        done.append(
            {"slide_id": slide_id, "letter": draft["letter"], "composition": draft["composition"], "name": draft["name"],
             "archive": archive.relative_to(deck).as_posix(), "notes": draft["notes"]}
        )
    _write(deck / "storyboard.json", board)
    _write(deck / "variants" / PLAN, {"pages": pages, "chosen": [*(plan.get("chosen") or []), *done]})
    (deck / "variants" / "index.html").unlink(missing_ok=True)  # it shows drafts that have moved
    return {"ok": True, "chosen": done, "undecided": [p["slide_id"] for p in pages]}


# ------------------------------------------------------------------ command


def run(args: argparse.Namespace) -> int:
    deck = Path(args.deck_dir).expanduser().resolve()
    if args.choose:
        result = choose(deck, args.choose)
    elif args.ideas:
        result = prepare_ideas(deck, args.ideas.expanduser())
    elif args.render:
        result = render(deck, args.slides)
    else:
        result = prepare(deck, args.slides, args.count)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 1
    if args.choose:
        for item in result["chosen"]:
            print(f"{item['slide_id']}：用 {item['letter']}（{item['name']}），其余稿件在 {item['archive']}/")
            for text in item["notes"]:
                print(f"  提醒：{text}")
        if result["undecided"]:
            print("还没选：" + "、".join(result["undecided"]))
        return 0
    for page in result["pages"]:
        print(f"{page['slide_id']}：{page['message']}")
        for draft in page["drafts"]:
            print(f"  {draft['letter']} {draft['name']}{'' if draft.get('idea') else '（' + draft['composition'] + '）'} — {draft['why']}")
            for text in draft.get("problems", []):
                print(f"    要改：{text}")
            for text in draft.get("notes", []):
                print(f"    提醒：{text}")
        if not args.render:
            print(f"  画法见 variants/{page['slide_id']}/brief.md")
    for item in result.get("skipped", []):
        print(f"跳过 {item['slide_id']}：{item['reason']}")
    if args.render:
        print(f"对比页：{result['index']}")
    return 0 if result["ok"] else 1
