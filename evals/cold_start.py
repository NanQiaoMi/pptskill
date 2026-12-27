#!/usr/bin/env python3
"""Cold start check: what does the Skill give someone who starts from nothing?

``kit <case> --out DIR``            a folder outside the repository with only the material, the request and the Skill
``packet LABEL=DIR ... --out DIR``  pages of several decks without names or order, for a judge in another session
``tally DIR``                       put the labels back and write ``report.md`` with the acceptance limits

``packet`` writes two folders: ``judge/`` is all the judge may see, ``key.json`` stays outside it.
"""

from __future__ import annotations

import argparse
import html
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import run_eval

REPO_ROOT = run_eval.REPO_ROOT
TOOLS = ("vendor/ppt-master", ".venv", ".fonts")
PURPOSES = {
    "exec-report": "经营汇报", "keynote": "主题演讲", "training": "培训课程", "product-launch": "产品发布",
    "case-study": "客户案例", "status-briefing": "进展汇报", "pitch": "融资路演", "tech-talk": "技术分享",
}
FIRST_AVG, PILLAR_MIN, MAX_DROP, MAX_GAP = 4.4, 4.0, 0.1, 0.15
PILLARS = ("image_integration", "whitespace_breathing")


# ---------------------------------------------------------------- kit


TO_THE_END = """4. 所有页面第一次画完、机器检查也通过以后，**在开始视觉评审之前**，把 `work/deck/svg_output` 复制成 `work/deck/first_round/svg_output`，之后不再改动这份副本。
5. 接着照常评审、返工、导出。"""
TO_THE_STORYBOARD = """4. 这次**只做到分镜**：`content_map.json`、`outline.md`、`style.json`、`storyboard.json` 都写好，并通过 Skill 要求的校验。
5. 到此停下，不画页面，不做动画，不导出。"""


def request_text(case: dict[str, Any], *, until: str = "end") -> str:
    """The request in the words of a person, with the answers they would give in the interview."""
    b = case["brief"]
    keep = "\n".join(f"- {item}" for item in b["must_keep"])
    pages = b["slide_count"]
    return f"""# 请帮我做一份 PPT

材料是 `input.md`，请用 `skill/deck-designer/SKILL.md` 里的流程，{"从头做到分镜" if until == "storyboard" else "从头做到能交付的 `.pptx`"}。

- 标题：{b["title"]}
- 用途：{PURPOSES.get(b["purpose"], b["purpose"])}（`{b["purpose"]}`）
- 听众：{b["audience"]}
- 时长：{b["duration_min"]} 分钟，{pages["min"]}–{pages["max"]} 页
- 语气：{b["tone"]}
- 说明：{b.get("notes") or "无"}
- 没有品牌规范；播放软件是 PowerPoint 365；语言是中文。

一定要出现的内容：
{keep}

## 做的时候请注意

1. 我不在旁边。需要我确认的地方，请选你最推荐的方案继续，并在 `skill-feedback.md` 里记下选了什么、为什么。
2. 只使用这个文件夹里的东西：Skill 用这里的 `skill/`，不要用电脑上安装的同名 Skill，不要读文件夹以外的文件，也不要查找以前的稿子。不联网，不生成图片。
3. 作品放在 `work/deck/`。Python 用 `.venv/bin/python`；`skill/`、`vendor/`、`.venv/`、`.fonts/` 只读，不要修改。
{TO_THE_STORYBOARD if until == "storyboard" else TO_THE_END}
6. 全程在 `skill-feedback.md` 里如实记录：哪一步卡住了、哪里绕了路、哪些说明互相矛盾或找不到、你有没有违反 Skill 自己的要求。每条写明是哪个文件或命令。没有问题就写没有。
"""


def _clone(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "darwin" and subprocess.run(["cp", "-cR", str(src), str(dst)], capture_output=True, check=False).returncode == 0:
        return
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst, symlinks=True)


def _forget_repository(folder: Path) -> None:
    """Installed commands name the repository they came from, and would run its Python. `python` itself does not."""
    here = str(REPO_ROOT).encode()
    for path in folder.glob("*"):
        if path.is_file() and not path.is_symlink() and here in path.read_bytes():
            path.unlink()


def build_kit(case_id: str, out: Path, *, tools: tuple[str, ...] = TOOLS, until: str = "end") -> Path:
    case = run_eval.load_case(case_id)
    out = out.resolve()
    if out == REPO_ROOT or REPO_ROOT in out.parents:
        raise SystemExit("the kit must be outside the repository: old decks and notes would be in reach")
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty")
    out.mkdir(parents=True, exist_ok=True)
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "skill/deck-designer", "fonts.lock.json"],
        cwd=REPO_ROOT, capture_output=True, text=True, check=True,
    ).stdout.split("\0")
    for name in filter(None, listed):
        if (REPO_ROOT / name).is_file():
            (out / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO_ROOT / name, out / name)
    for name in tools:
        _clone(REPO_ROOT / name, out / name)
    _forget_repository(out / ".venv" / "bin")
    (out / "work").mkdir()
    shutil.copy2(case["input_path"], out / "input.md")
    (out / "TASK.md").write_text(request_text(case, until=until), encoding="utf-8")
    return out


def cmd_kit(args: argparse.Namespace) -> int:
    print(build_kit(args.case, Path(args.out), until=args.until))
    return 0


# ---------------------------------------------------------------- packet


JUDGE = """# 给 PPT 打分

`decks/` 里每个文件夹是一份 PPT，文件夹名是随机的，和好坏、先后无关。请不要猜它们的来历，也不要读这个文件夹以外的文件。

1. 先看 `overview.png`，再逐页看 `01.png`、`02.png`……**先只凭画面判断**，再读页面上的字。
2. 按 `rubric.md` 的 8 个维度给每页打 1–5 的整数分。3 分是规矩但平庸，5 分是可以收进范本的水平。拿不准时给低的一档。
3. 每一页都填 `scores.json`：`scores` 是 8 个分数；`best` 写画面上最好的一处，`worst` 写最差的一处，都要是看得见的事实。
4. 每一份看完后，在 `verdict` 里用一句话写：这份能不能直接拿去用，为什么。
5. 只改 `scores.json`。
"""


def _svg_dir(source: Path) -> Path:
    for rel in ("first_round/svg_output", "svg_output"):
        if any((source / rel).glob("*.svg")):
            return source / rel
    raise SystemExit(f"no pages in {source}")


def missing_images(source: Path) -> list[str]:
    """Pictures the pages point to that are not there: a broken-image icon would be scored as bad design."""
    pages = _svg_dir(source)
    links = {href for page in pages.glob("*.svg") for href in re.findall(r"""href=["']([^"'#][^"']*)""", page.read_text("utf-8"))}
    found = {href for href in links if (source / "svg_output" / href).is_file()}
    return sorted(href for href in links - found if not re.match(r"data:|https?:", href))


def _render(source: Path, target: Path) -> int:
    """PNG pages called 01.png, 02.png ...: file names from the deck would give it away."""
    import snapshot  # noqa: PLC0415

    if missing := missing_images(source):
        raise SystemExit(f"{source}: pictures are missing: {', '.join(missing)}")
    with tempfile.TemporaryDirectory(prefix="judge-") as tmp:
        deck = Path(tmp) / "deck"
        shutil.copytree(_svg_dir(source), deck / "svg_output")
        (deck / "svg_output").chmod(0o755)  # the kept first round may be read-only; the snapshot writes beside the pages
        if (source / "images").is_dir():
            shutil.copytree(source / "images", deck / "images")
        for name in ("style.json", "storyboard.json"):
            if (source / name).is_file():
                shutil.copy2(source / name, deck / name)
        result = snapshot.render_snapshots(deck, contact_sheet=True)
        if not result.ok:
            raise SystemExit(f"{source}: " + "; ".join(result.errors))
        target.mkdir(parents=True)
        for number, image in enumerate(sorted(result.images), 1):
            shutil.copy2(image, target / f"{number:02d}.png")
        _overview(sorted(target.glob("*.png")), target / "overview.png")
        return len(result.images)


def _overview(pages: list[Path], out: Path, columns: int = 3, width: int = 480) -> None:
    """The usual contact sheet prints file names under the pages; this one shows the pages only."""
    from PIL import Image  # noqa: PLC0415

    height, gap = width * 9 // 16, 12
    rows = -(-len(pages) // columns)
    sheet = Image.new("RGB", (columns * (width + gap) + gap, rows * (height + gap) + gap), "#808080")
    for i, page in enumerate(pages):
        with Image.open(page) as image:
            sheet.paste(image.convert("RGB").resize((width, height), Image.LANCZOS),
                        (gap + i % columns * (width + gap), gap + i // columns * (height + gap)))
    sheet.save(out)


def _dimensions() -> tuple[str, ...]:
    import visual_review  # noqa: PLC0415

    return visual_review.DIMENSION_KEYS


def _sources(pairs: list[str]) -> list[tuple[str, str, Path]]:
    """``label=dir``: a results folder with one folder per case, or ``label:case=dir`` for one deck."""
    found = []
    for pair in pairs:
        label, sep, raw = pair.partition("=")
        if not sep:
            raise SystemExit(f"{pair!r}: write LABEL=DIR or LABEL:CASE=DIR")
        label, _, case_id = label.partition(":")
        root = Path(raw).resolve()
        if case_id:
            if case_id not in run_eval.list_cases():
                raise SystemExit(f"{pair!r}: unknown case {case_id!r}")
            found.append((label, case_id, root))
        else:
            found += [(label, c, root / c) for c in run_eval.list_cases() if any((root / c / "svg_output").glob("*.svg"))]
    if not found:
        raise SystemExit("no deck with pages in any of these folders")
    doubles = {(label, c) for label, c, _ in found if sum((label, c) == (a, b) for a, b, _ in found) > 1}
    if doubles:
        raise SystemExit(f"given twice: {sorted(doubles)}")
    return found


def cmd_packet(args: argparse.Namespace) -> int:
    out = Path(args.out).resolve()
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty")
    decks = _sources(args.decks)
    if args.cases:
        decks = [d for d in decks if d[1] in args.cases]
    rng = random.Random(args.seed) if args.seed is not None else random.SystemRandom()
    rng.shuffle(decks)
    names = [f"{n:03d}" for n in rng.sample(range(100, 1000), len(decks))]
    judge, key, template = out / "judge", {}, {}
    for name, (label, case_id, source) in zip(names, decks):
        pages = _render(source, judge / "decks" / name)
        key[name] = {"label": label, "case": case_id, "source": str(source)}
        template[name] = {
            "verdict": "",
            "pages": {f"{n:02d}": {"scores": dict.fromkeys(_dimensions()), "best": "", "worst": ""} for n in range(1, pages + 1)},
        }
    shutil.copy2(run_eval.SCRIPTS_DIR.parent / "references" / "visual-review.md", judge / "rubric.md")
    (judge / "README.md").write_text(JUDGE, encoding="utf-8")
    run_eval._write_json(judge / "scores.json", dict(sorted(template.items())))
    run_eval._write_json(out / "key.json", key)
    print(judge)
    return 0


# ---------------------------------------------------------------- tally


def read_scores(folder: Path) -> dict[tuple[str, str], dict[str, Any]]:
    """(label, case) -> average, average of each dimension, verdict. Every page must be filled in."""
    key, filled = run_eval._read_json(folder / "key.json"), run_eval._read_json(folder / "judge" / "scores.json")
    if set(key) != set(filled):
        raise SystemExit(f"scores.json and key.json name different decks: {sorted(set(key) ^ set(filled))}")
    problems, result = [], {}
    for name, deck in filled.items():
        expected = {p.stem for p in (folder / "judge" / "decks" / name).glob("[0-9]*.png")}
        if set(deck["pages"]) != expected:
            problems.append(f"{name}: pages {sorted(set(deck['pages']) ^ expected)} do not match the pictures")
        for number, page in deck["pages"].items():
            wrong = [d for d in _dimensions() if type(page["scores"].get(d)) is not int or not 1 <= page["scores"][d] <= 5]
            if wrong:
                problems.append(f"{name}/{number}: no whole number from 1 to 5 for {', '.join(wrong)}")
            if not page.get("best", "").strip() or not page.get("worst", "").strip():
                problems.append(f"{name}/{number}: best and worst must say what is seen")
        if problems:
            continue
        dims = {d: sum(p["scores"][d] for p in deck["pages"].values()) / len(deck["pages"]) for d in _dimensions()}
        result[key[name]["label"], key[name]["case"]] = {
            "avg": sum(dims.values()) / len(dims), "dims": dims, "verdict": deck.get("verdict", ""),
            "worst": {n: p["worst"] for n, p in deck["pages"].items()}, "source": key[name]["source"],
        }
    if problems:
        raise SystemExit("\n".join(problems))
    return result


def limits(scores: dict[tuple[str, str], dict[str, Any]], cold: str, old: str, best: str) -> list[tuple[str, str, str, bool | None]]:
    """(case, what, found, reached) for every case the cold start drew; None when there is nothing to compare."""
    rows: list[tuple[str, str, str, bool | None]] = []
    near = 1e-9
    for (label, case_id), found in sorted(scores.items()):
        if label != cold:
            continue
        rows.append((case_id, f"首轮均分 ≥ {FIRST_AVG}", f"{found['avg']:.2f}", found["avg"] >= FIRST_AVG - near))
        for dim in PILLARS:
            rows.append((case_id, f"`{dim}` ≥ {PILLAR_MIN}", f"{found['dims'][dim]:.2f}", found["dims"][dim] >= PILLAR_MIN - near))
        before = scores.get((old, case_id))
        if before:
            drop, dim = max((before["dims"][d] - v, d) for d, v in found["dims"].items())
            rows.append((case_id, f"任一维度较 {old} 不降超过 {MAX_DROP}", f"`{dim}` {-drop:+.2f}", drop <= MAX_DROP + near))
        else:
            rows.append((case_id, f"任一维度较 {old} 不降超过 {MAX_DROP}", "没有旧画面", None))
        by_hand = scores.get((best, case_id))
        gap = by_hand["avg"] - found["avg"] if by_hand else None
        rows.append((case_id, f"比 {best} 低不超过 {MAX_GAP}", "没有可比画面" if gap is None else f"{-gap:+.2f}",
                     None if gap is None else gap <= MAX_GAP + near))
        facts = _facts(Path(found["source"]), case_id)
        rows.append((case_id, "编造数字、遗漏必留事实、lint 错误为 0", facts or "0", None if facts == "没有分镜" else not facts))
    return rows


def _facts(deck: Path, case_id: str) -> str:
    if not (deck / "storyboard.json").is_file():
        return "没有分镜"
    metrics = run_eval.score_deck(deck, run_eval.load_case(case_id))
    content, lint = metrics["content"], metrics.get("lint") or {}
    missing = [i["item"] for i in content["must_keep"]["items"] if not i["covered"]]
    found = [f"数字 {u['number']}（{u['slide']}）" for u in content["number_trace"]["untraced"]] + [f"缺：{m}" for m in missing]
    return "；".join(found + ([f"lint 错误 {lint['errors']}"] if lint.get("errors") else []))


def cmd_tally(args: argparse.Namespace) -> int:
    folder = Path(args.dir).resolve()
    scores = read_scores(folder)
    labels = list(dict.fromkeys([args.old, args.best, args.cold, *sorted(label for label, _ in scores)]))
    labels = [x for x in labels if any(label == x for label, _ in scores)]
    if args.cold not in labels:
        raise SystemExit(f"no deck is labelled {args.cold!r}; labels: {', '.join(labels)}")
    lines = ["# 冷启动对比", "", "打分的人不知道每份的来历。分数是首轮，未返工。", "", "## 验收", "", "| 材料 | 要求 | 结果 | 达标 |", "|---|---|---|---|"]
    word = {True: "是", False: "**否**", None: "—"}
    rows = limits(scores, args.cold, args.old, args.best)
    lines += [f"| {c} | {what} | {found.replace('|', '/')} | {word[ok]} |" for c, what, found, ok in rows]
    for case_id in sorted({c for _, c in scores}):
        have = [x for x in labels if (x, case_id) in scores]
        lines += ["", f"## {case_id}", "", "| 维度 | " + " | ".join(have) + " |", "|---|" + "---|" * len(have)]
        lines += [f"| `{d}` | " + " | ".join(f"{scores[x, case_id]['dims'][d]:.2f}" for x in have) + " |" for d in _dimensions()]
        lines.append("| **均分** | " + " | ".join(f"**{scores[x, case_id]['avg']:.2f}**" for x in have) + " |")
        lines += ["", *(f"- {x}：{html.escape(scores[x, case_id]['verdict'].strip() or '（没有写结论）', quote=False)}" for x in have)]
    (folder / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    run_eval._write_json(folder / "tally.json", {f"{label}/{c}": v for (label, c), v in sorted(scores.items())})
    print("\n".join(lines[6:8 + len(rows)]))
    return 0 if all(ok is not False for *_, ok in rows) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("kit", help="material, request and Skill in a folder of their own")
    p.add_argument("case", choices=run_eval.list_cases())
    p.add_argument("--until", choices=("end", "storyboard"), default="end", help="storyboard: stop before any page is drawn")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_kit)
    p = sub.add_parser("packet", help="nameless pages for the judge")
    p.add_argument("decks", nargs="+", metavar="LABEL=DIR")
    p.add_argument("--out", required=True)
    p.add_argument("--cases", nargs="+", choices=run_eval.list_cases())
    p.add_argument("--seed", type=int, help="fix names and order (tests only)")
    p.set_defaults(func=cmd_packet)
    p = sub.add_parser("tally", help="labels back on, limits checked; exit 1 when one is missed")
    p.add_argument("dir")
    p.add_argument("--cold", default="冷启动")
    p.add_argument("--old", default="PR-F")
    p.add_argument("--best", default="检查点")
    p.set_defaults(func=cmd_tally)
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
