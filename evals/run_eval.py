#!/usr/bin/env python3
"""M12 evaluation harness for deck-designer.

The harness scores a working deck produced from one of the cases in
``evals/cases/<id>/`` and aggregates the scores into a comparable report.  It is
pure measurement: it never writes outline / storyboard / SVG content itself.

Subcommands
-----------
``init <case>``      create ``work/eval-<case>/`` (engine init + ingest + brief.json)
``score <deck>``     compute metrics for a deck and write ``validation/eval_metrics.json``
``freeze <deck>``    copy the lightweight artifacts + metrics into a results dir
``report <dir>``     aggregate ``<dir>/<case>/metrics.json`` into summary.json + report.md
``compare <a> <b>``  print a Markdown table comparing two result dirs

Metrics are intentionally heuristic proxies (see ``evals/README.md``).  They are
computed identically for the baseline and for later M12 candidates, so the
*difference* is meaningful even where an absolute value is rough.
"""

from __future__ import annotations

import argparse
import json
import base64
import html
import math
import random
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
CASES_DIR = REPO_ROOT / "evals" / "cases"
SCRIPTS_DIR = REPO_ROOT / "skill" / "deck-designer" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

METRICS_VERSION = 1
HEADLINE_MAX_UNITS = 26
NUMERIC_ARCHETYPES = frozenset({"big-kpi", "data-spotlight"})
SEQUENCE_ARCHETYPES = frozenset({"timeline", "process-flow"})
FROZEN_FILES = ("brief.json", "outline.md", "style.json", "storyboard.json")
FROZEN_OPTIONAL = (
    "content_map.json",
    "snapshots/contact_sheet.png",
    "validation/visual_review.json",
    "validation/deck_lint.json",
)

_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_.])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s*(%|％)?")
_PAGE_NUMBER_RE = re.compile(r"\b\d{1,2}\s*/\s*\d{1,2}\b")
_CJK_RE = re.compile(r"[㐀-䶿一-鿿]")
_OUTLINE_PAGE_RE = re.compile(r"^##\s+(\d+)\s+(.+?)(?:\s*[｜|]\s*(anchor|breathing|dense))?\s*$")
_SVG_NS = "{http://www.w3.org/2000/svg}"
# storyboard keys that carry speaker / author prose rather than on-screen copy
_NON_SCREEN_KEYS = frozenset(
    {"notes", "id", "role", "archetype", "density", "motion", "hierarchy", "images",
     "morph_to_next", "transition", "prompt", "safe_zone", "kind", "src", "path"}
)


# --------------------------------------------------------------------------- utils


def _read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_case(case_id: str, cases_dir: Path = CASES_DIR) -> dict[str, Any]:
    case_dir = cases_dir / case_id
    meta = _read_json(case_dir / "case.json")
    meta["input_path"] = str(case_dir / "input.md")
    meta["input_text"] = (case_dir / "input.md").read_text(encoding="utf-8")
    return meta


def list_cases(cases_dir: Path = CASES_DIR) -> list[str]:
    return sorted(p.parent.name for p in cases_dir.glob("*/case.json"))


def _git_sha() -> str | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout.strip() or None


def cjk_units(text: str) -> float:
    """1 per CJK char, 1.5 per Latin/digit token (same convention as deck_lint)."""
    cjk = len(_CJK_RE.findall(text))
    rest = _CJK_RE.sub(" ", text)
    latin = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9.,%'’\-]*", rest))
    return cjk + 1.5 * latin


# ---------------------------------------------------------------------- numbers


def normalize_number(integer: str, fraction: str | None) -> str:
    integer = integer.replace(",", "").lstrip("0") or "0"
    fraction = (fraction or "").rstrip("0")
    return f"{integer}.{fraction}" if fraction else integer


def extract_numbers(text: str, *, significant_only: bool = False) -> list[str]:
    """Return normalized numeric tokens found in ``text``.

    ``significant_only`` drops tokens that are almost always layout ordinals
    rather than facts: page numbers (``02 / 08``), zero-padded indices (``01``)
    and bare single-digit integers.
    """
    text = _PAGE_NUMBER_RE.sub(" ", text.replace("，", ","))
    found: list[str] = []
    for match in _NUMBER_RE.finditer(text):
        integer, fraction, percent = match.group(1), match.group(2), match.group(3)
        if significant_only:
            raw_int = integer.replace(",", "")
            if not fraction and not percent:
                if len(raw_int) == 2 and raw_int.startswith("0"):
                    continue
                if len(raw_int) == 1:
                    continue
        found.append(normalize_number(integer, fraction))
    return found


# ------------------------------------------------------------------- deck text


def _iter_strings(value: Any, *, skip_keys: frozenset[str]) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            if key in skip_keys:
                continue
            yield from _iter_strings(item, skip_keys=skip_keys)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_strings(item, skip_keys=skip_keys)


def storyboard_screen_text(slide: dict[str, Any]) -> str:
    return " ".join(_iter_strings(slide, skip_keys=_NON_SCREEN_KEYS))


def svg_visible_text(path: Path) -> str:
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return ""
    pieces = []
    for el in root.iter():
        if el.tag in (f"{_SVG_NS}text", "text"):
            pieces.append("".join(el.itertext()).strip())
    return " ".join(p for p in pieces if p)


def parse_outline_pages(text: str) -> list[dict[str, Any]]:
    pages = []
    for line in text.splitlines():
        match = _OUTLINE_PAGE_RE.match(line.strip())
        if match:
            pages.append(
                {"index": match.group(1), "title": match.group(2).strip(), "density": match.group(3)}
            )
    return pages


def _list_lengths(value: Any) -> list[int]:
    lengths: list[int] = []
    if isinstance(value, list):
        if len(value) >= 2:
            lengths.append(len(value))
        for item in value:
            lengths.extend(_list_lengths(item))
    elif isinstance(value, dict):
        for item in value.values():
            lengths.extend(_list_lengths(item))
    return lengths


def archetype_fit_flags(slide: dict[str, Any]) -> list[str]:
    """Cheap content-shape proxies for decks without content_units (pre-M12 baseline)."""
    archetype = str(slide.get("archetype") or "")
    content = slide.get("content")
    flags: list[str] = []
    screen = storyboard_screen_text({"content": content, "message": slide.get("message")})
    lengths = _list_lengths(content)
    if archetype in NUMERIC_ARCHETYPES and not extract_numbers(screen, significant_only=True):
        flags.append(f"{archetype}: no quantitative value on the page")
    if archetype == "three-pillar" and lengths and 3 not in lengths:
        flags.append(f"three-pillar: item lists have {sorted(set(lengths))} entries, not 3")
    if archetype in SEQUENCE_ARCHETYPES and (not lengths or max(lengths) < 3):
        flags.append(f"{archetype}: fewer than 3 ordered steps")
    return flags


# ------------------------------------------------------------------- metrics


def _bigrams(text: str) -> set[str]:
    grams: set[str] = set()
    for run in re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff]+", text):
        grams.update(a + b for a, b in zip(run, run[1:]))
    latin = {w.lower() for w in re.findall(r"[A-Za-z]{2,}", text)}
    return grams | latin


def must_keep_coverage(items: list[str], deck_text: str) -> dict[str, Any]:
    deck_numbers = set(extract_numbers(deck_text))
    deck_grams = _bigrams(deck_text)
    details = []
    for item in items:
        numbers = set(extract_numbers(item, significant_only=True))
        missing_numbers = sorted(numbers - deck_numbers)
        grams = _bigrams(item)
        overlap = (len(grams & deck_grams) / len(grams)) if grams else 1.0
        covered = not missing_numbers and overlap >= 0.5
        details.append(
            {
                "item": item,
                "covered": covered,
                "missing_numbers": missing_numbers,
                "text_overlap": round(overlap, 2),
            }
        )
    covered_count = sum(1 for d in details if d["covered"])
    return {
        "total": len(items),
        "covered": covered_count,
        "rate": round(covered_count / len(items), 3) if items else 1.0,
        "items": details,
    }


def number_trace(
    screen_by_slide: dict[str, str],
    source_text: str,
    derived_by_slide: dict[str, set[str]] | None = None,
) -> dict[str, Any]:
    """Numbers on screen that are neither in the source nor a declared `derived` value."""
    source_numbers = set(extract_numbers(source_text))
    derived_by_slide = derived_by_slide or {}
    total = 0
    untraced: list[dict[str, str]] = []
    for slide_id, text in screen_by_slide.items():
        for number in extract_numbers(text, significant_only=True):
            total += 1
            if number not in source_numbers and number not in derived_by_slide.get(slide_id, set()):
                untraced.append({"slide": slide_id, "number": number})
    traced = total - len(untraced)
    return {
        "total": total,
        "traced": traced,
        "rate": round(traced / total, 3) if total else 1.0,
        "untraced": untraced,
    }


def _max_run(values: list[str]) -> int:
    best = run = 0
    previous = None
    for value in values:
        run = run + 1 if value == previous else 1
        previous = value
        best = max(best, run)
    return best


def _lint_metrics(deck: Path) -> dict[str, Any] | None:
    if not any((deck / "svg_output").glob("*.svg")):
        return None
    import deck_lint  # noqa: PLC0415

    report = deck_lint.lint_deck(deck)
    return {
        "errors": report.summary.get("errors", 0),
        "warnings": report.summary.get("warnings", 0),
        "by_code": report.summary.get("by_code", {}),
    }


def _review_metrics(deck: Path) -> dict[str, Any] | None:
    if not (deck / "validation" / "visual_review.json").is_file():
        return None
    import visual_review  # noqa: PLC0415

    passed, evaluation, rounds = visual_review.check_review(deck)
    first = None
    if rounds:
        try:
            first_eval = visual_review.evaluate_round(rounds[0])
            first = first_eval.get("deck_avg")
        except Exception:  # noqa: BLE001 - optional detail only
            first = None
    return {
        "passed": passed,
        "deck_avg": evaluation.get("deck_avg"),
        "first_round_deck_avg": first,
        "rounds": len(rounds),
        "min_dimension_score": evaluation.get("min_dimension_score"),
    }


def score_deck(deck: Path, case: dict[str, Any]) -> dict[str, Any]:
    deck = deck.resolve()
    brief = case["brief"]
    storyboard_path = deck / "storyboard.json"
    outline_text = (deck / "outline.md").read_text(encoding="utf-8") if (deck / "outline.md").is_file() else ""
    storyboard = _read_json(storyboard_path) if storyboard_path.is_file() else {"slides": []}
    slides = [s for s in storyboard.get("slides", []) if isinstance(s, dict)]

    # what the audience sees: SVG text when drawn, otherwise storyboard screen copy
    svg_dir = deck / "svg_output"
    screen_by_slide: dict[str, str] = {}
    for slide in slides:
        slide_id = str(slide.get("id") or "")
        svg_path = svg_dir / f"{slide_id}.svg"
        screen_by_slide[slide_id] = (
            svg_visible_text(svg_path) if svg_path.is_file() else storyboard_screen_text(slide)
        )
    screen_source = "svg" if any((svg_dir / f"{sid}.svg").is_file() for sid in screen_by_slide) else "storyboard"

    deck_text = " ".join([*screen_by_slide.values(), *(storyboard_screen_text(s) for s in slides)])

    structure_errors: list[str] = []
    if storyboard_path.is_file():
        import validate  # noqa: PLC0415

        result = validate.validate_file(storyboard_path, "storyboard")
        structure_errors = list(result.errors)

    archetypes = [str(s.get("archetype") or "") for s in slides]
    densities = [str(s.get("density") or "") for s in slides]
    n = len(slides)
    slide_range = brief.get("slide_count") or {}
    outline_pages = parse_outline_pages(outline_text)
    long_titles = [p["title"] for p in outline_pages if cjk_units(p["title"]) > HEADLINE_MAX_UNITS]

    fit_flags = []
    units_by_id: dict[str, dict[str, Any]] = {}
    content_map_path = deck / "content_map.json"
    if content_map_path.is_file():
        units_by_id = {
            str(u.get("id")): u for u in _read_json(content_map_path).get("units", []) if isinstance(u, dict)
        }
    for slide in slides:
        if units_by_id and slide.get("content_units"):
            # M12.2: real content-shape rules once the slide references content units
            import archetype_fit  # noqa: PLC0415

            hard, _ = archetype_fit.check_slide(slide, units_by_id)
            flags = [f"{slide.get('archetype')}: {problem}" for problem in hard]
        else:
            flags = archetype_fit_flags(slide)
        for flag in flags:
            fit_flags.append({"slide": slide.get("id"), "flag": flag})

    distinct = len(set(archetypes))
    return {
        "metrics_version": METRICS_VERSION,
        "case": case["id"],
        "deck": deck.name,
        "pipeline_sha": _git_sha(),
        "style": (_read_json(deck / "style.json").get("name") if (deck / "style.json").is_file() else None),
        "structure": {
            "slide_count": n,
            "in_brief_range": bool(slide_range) and slide_range.get("min", 0) <= n <= slide_range.get("max", n),
            "storyboard_errors": len(structure_errors),
            "distinct_archetypes": distinct,
            "diversity_ratio": round(distinct / n, 2) if n else 0.0,
            "diversity_floor_met": distinct >= math.ceil(n / 2) if n >= 6 else True,
            "max_same_archetype_run": _max_run(archetypes),
            "density_counts": {d: densities.count(d) for d in ("anchor", "breathing", "dense")},
            "max_dense_run": max((len(r) for r in re.findall(r"(?:d)+", "".join("d" if d == "dense" else "x" for d in densities))), default=0),
            "headlines_over_limit": long_titles,
        },
        "content": {
            "screen_source": screen_source,
            "must_keep": must_keep_coverage(list(brief.get("must_keep") or []), deck_text),
            "number_trace": number_trace(
                screen_by_slide,
                case["input_text"],
                {
                    str(s.get("id")): {
                        normalize_number(*str(d.get("value", "")).lstrip("-").partition(".")[::2])
                        for d in s.get("derived") or []
                        if isinstance(d, dict) and d.get("value")
                    }
                    for s in slides
                },
            ),
            "archetype_fit_flags": fit_flags,
        },
        "lint": _lint_metrics(deck),
        "visual_review": _review_metrics(deck),
    }


def headline(metrics: dict[str, Any]) -> dict[str, Any]:
    """Flatten the comparable top-line numbers of one case."""
    s, c = metrics["structure"], metrics["content"]
    lint, review = metrics.get("lint"), metrics.get("visual_review")
    return {
        "case": metrics["case"],
        "style": metrics.get("style"),
        "slides": s["slide_count"],
        "diversity": s["diversity_ratio"],
        "must_keep_rate": c["must_keep"]["rate"],
        "number_trace_rate": c["number_trace"]["rate"],
        "untraced_numbers": len(c["number_trace"]["untraced"]),
        "fit_flags": len(c["archetype_fit_flags"]),
        "long_headlines": len(s["headlines_over_limit"]),
        "lint_errors": lint["errors"] if lint else None,
        "lint_warnings": lint["warnings"] if lint else None,
        "review_deck_avg": review["deck_avg"] if review else None,
        "review_rounds": review["rounds"] if review else None,
    }


# ------------------------------------------------------------------ commands


def cmd_init(args: argparse.Namespace) -> int:
    case = load_case(args.case)
    deck = Path(args.work or REPO_ROOT / "work" / f"eval-{args.case}").resolve()
    py = sys.executable
    engine = SCRIPTS_DIR / "engine.py"
    if not deck.exists():
        subprocess.run([py, str(engine), "init", str(deck), "--format", "ppt169"], check=True)
    subprocess.run(
        [py, str(engine), "ingest", str(deck), case["input_path"], "--no-images"], check=True
    )
    _write_json(deck / "brief.json", case["brief"])
    print(deck)
    return 0


def cmd_score(args: argparse.Namespace) -> int:
    deck = Path(args.deck).resolve()
    case_id = args.case or deck.name.removeprefix("eval-")
    metrics = score_deck(deck, load_case(case_id))
    _write_json(deck / "validation" / "eval_metrics.json", metrics)
    print(json.dumps(metrics if args.json else headline(metrics), ensure_ascii=False, indent=2))
    return 0


def cmd_freeze(args: argparse.Namespace) -> int:
    deck = Path(args.deck).resolve()
    case_id = args.case or deck.name.removeprefix("eval-")
    out = Path(args.out).resolve() / case_id
    out.mkdir(parents=True, exist_ok=True)
    for name in FROZEN_FILES:
        if (deck / name).is_file():
            shutil.copy2(deck / name, out / name)
    for rel in FROZEN_OPTIONAL:
        src = deck / rel
        if src.is_file():
            shutil.copy2(src, out / Path(rel).name)
    svgs = sorted((deck / "svg_output").glob("*.svg"))
    if svgs:
        (out / "svg_output").mkdir(exist_ok=True)
        for svg in svgs:
            shutil.copy2(svg, out / "svg_output" / svg.name)
    _write_json(out / "metrics.json", score_deck(deck, load_case(case_id)))
    print(out)
    return 0


def _load_results(root: Path) -> list[dict[str, Any]]:
    return [_read_json(p) for p in sorted(root.glob("*/metrics.json"))]


def _fmt(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


COLUMNS = (
    ("case", "案例"), ("style", "风格"), ("slides", "页数"), ("diversity", "原型多样性"),
    ("must_keep_rate", "must_keep 覆盖"), ("number_trace_rate", "数字可追溯"),
    ("untraced_numbers", "未追溯数字"), ("fit_flags", "版式不合身"),
    ("long_headlines", "超长标题"), ("lint_errors", "lint 错"), ("lint_warnings", "lint 警"),
    ("review_deck_avg", "评审均分"), ("review_rounds", "评审轮次"),
)


def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [headline(m) for m in results]

    def mean(key: str) -> float | None:
        vals = [r[key] for r in rows if isinstance(r.get(key), (int, float))]
        return round(sum(vals) / len(vals), 3) if vals else None

    return {
        "cases": rows,
        "aggregate": {
            "cases": len(rows),
            "must_keep_rate": mean("must_keep_rate"),
            "number_trace_rate": mean("number_trace_rate"),
            "untraced_numbers": sum(r["untraced_numbers"] for r in rows),
            "fit_flags": sum(r["fit_flags"] for r in rows),
            "long_headlines": sum(r["long_headlines"] for r in rows),
            "review_deck_avg": mean("review_deck_avg"),
        },
    }


def render_table(rows: list[dict[str, Any]]) -> list[str]:
    lines = ["| " + " | ".join(label for _, label in COLUMNS) + " |",
             "|" + "---|" * len(COLUMNS)]
    for row in rows:
        lines.append("| " + " | ".join(_fmt(row.get(key)) for key, _ in COLUMNS) + " |")
    return lines


def cmd_report(args: argparse.Namespace) -> int:
    root = Path(args.dir).resolve()
    results = _load_results(root)
    summary = summarize(results)
    _write_json(root / "summary.json", summary)
    lines = [f"# 评测汇总：{root.name}", "", *render_table(summary["cases"]), "", "## 汇总", ""]
    for key, value in summary["aggregate"].items():
        lines.append(f"- `{key}`: {_fmt(value)}")
    lines += ["", "## 逐案明细", ""]
    for metrics in results:
        c = metrics["content"]
        lines.append(f"### {metrics['case']}")
        missing = [d for d in c["must_keep"]["items"] if not d["covered"]]
        lines.append(f"- 未覆盖 must_keep：{len(missing)}")
        for d in missing:
            lines.append(f"  - {d['item']}（缺数字 {d['missing_numbers'] or '无'}，文字重合 {d['text_overlap']}）")
        untraced = c["number_trace"]["untraced"]
        lines.append(
            "- 原文找不到的数字："
            + (", ".join(f"{u['slide']}:{u['number']}" for u in untraced) if untraced else "无")
        )
        lines.append(
            "- 版式不合身："
            + ("; ".join(f"{f['slide']} {f['flag']}" for f in c["archetype_fit_flags"]) or "无")
        )
        lines.append("")
    (root / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(render_table(summary["cases"])))
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    base = {m["case"]: headline(m) for m in _load_results(Path(args.baseline))}
    cand = {m["case"]: headline(m) for m in _load_results(Path(args.candidate))}
    keys = [k for k, _ in COLUMNS if k not in ("case", "style")]
    lines = ["| 案例 | 指标 | 基线 | 新版 |", "|---|---|---|---|"]
    for case_id in sorted(set(base) | set(cand)):
        for key in keys:
            b, c = base.get(case_id, {}).get(key), cand.get(case_id, {}).get(key)
            if b != c:
                lines.append(f"| {case_id} | {key} | {_fmt(b)} | {_fmt(c)} |")
    print("\n".join(lines))
    return 0


_BLIND_CSS = """
body{margin:0;background:#f3f3f1;color:#1a1a1a;font:16px/1.6 system-ui,"PingFang SC","Microsoft YaHei",sans-serif}
main{max-width:1500px;margin:0 auto;padding:32px 24px 120px}h1{font-size:28px;margin:0 0 8px}h2{margin:48px 0 4px;font-size:22px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:20px}.side{background:#fff;border:2px solid #ddd;border-radius:8px;padding:16px}
.side:has(input:checked){border-color:#1257c4}.side img{width:100%;display:block}label{font-weight:700;display:block;margin-bottom:12px;cursor:pointer}
ol{margin:0;padding-left:28px}li{margin:0 0 14px}li p{margin:2px 0;color:#555;font-size:14px}
#bar{position:fixed;inset:auto 0 0 0;background:#1a1a1a;color:#fff;padding:14px 24px;font-size:18px}#bar output{user-select:all;font-weight:700}
@media(max-width:800px){.pair{grid-template-columns:1fr}}
"""


def _blind_side(case_dir: Path) -> str:
    """Render one unlabeled candidate: contact sheet if both sides have one, else page copy."""
    data = _read_json(case_dir / "storyboard.json")
    items = []
    for slide in data.get("slides", []):
        texts = list(_iter_strings(slide.get("content", {}), skip_keys=_NON_SCREEN_KEYS))
        head, rest = (texts[0], texts[1:]) if texts else (slide.get("message", ""), [])
        items.append(
            f"<li><b>{html.escape(head)}</b>" + "".join(f"<p>{html.escape(x)}</p>" for x in rest) + "</li>"
        )
    return f"<ol>{''.join(items)}</ol>"


def cmd_blind(args: argparse.Namespace) -> int:
    """Write an unlabeled A/B page; the answer key goes to a separate file, never to stdout."""
    base, cand = Path(args.baseline).resolve(), Path(args.candidate).resolve()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed) if args.seed is not None else random.SystemRandom()
    ids = sorted({p.parent.name for p in base.glob("*/storyboard.json")}
                 & {p.parent.name for p in cand.glob("*/storyboard.json")})
    if args.visual_only:
        ids = [i for i in ids if all((d / i / "contact_sheet.png").is_file() for d in (base, cand))]
    if not ids:
        raise SystemExit("no case exists in both results dirs")
    ids.sort(key=lambda i: not (base / i / "contact_sheet.png").is_file())
    key: dict[str, dict[str, str]] = {}
    body = []
    for number, case_id in enumerate(ids, 1):
        sides = [("baseline", base / case_id), ("candidate", cand / case_id)]
        rng.shuffle(sides)
        key[case_id] = {"A": sides[0][0], "B": sides[1][0]}
        visual = all((d / "contact_sheet.png").is_file() for _, d in sides)
        body.append(f"<h2>{number}. {html.escape(case_id)}</h2><p>"
                    + ("整套画面，按观感选。" if visual else "只有逐页文案（没有画面），按内容取舍与表达选。")
                    + '</p><div class="pair">')
        for letter, (_, d) in zip("AB", sides):
            if visual:
                raw = base64.b64encode((d / "contact_sheet.png").read_bytes()).decode()
                inner = f'<img alt="{case_id} {letter}" src="data:image/png;base64,{raw}">'
            else:
                inner = _blind_side(d)
            body.append(f'<div class="side"><label><input type="radio" name="{case_id}" value="{letter}"> '
                        f"选 {letter}</label>{inner}</div>")
        body.append("</div>")
    script = ("document.addEventListener('change',()=>{const p=[...document.querySelectorAll('input:checked')]"
              ".map(i=>i.name+'='+i.value);document.querySelector('output').textContent=p.join(' ')})")
    (out / "blind.html").write_text(
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>新旧盲选</title>'
        f"<style>{_BLIND_CSS}</style><main><h1>每组选你更想拿去用的一份</h1>"
        "<p>左右顺序随机，不标新旧。选完把底部那行文字发给 Claude。</p>"
        f'{"".join(body)}</main><div id="bar">我的选择：<output></output></div><script>{script}</script></html>\n',
        encoding="utf-8",
    )
    _write_json(out / "blind_key.json", key)
    print(out / "blind.html")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="create work/eval-<case>/ with sources and brief.json")
    p.add_argument("case", choices=list_cases())
    p.add_argument("--work", help="deck directory (default work/eval-<case>)")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("score", help="score one deck")
    p.add_argument("deck")
    p.add_argument("--case", help="case id (default: deck dir name without 'eval-')")
    p.add_argument("--json", action="store_true", help="print full metrics")
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("freeze", help="copy artifacts + metrics into a results dir")
    p.add_argument("deck")
    p.add_argument("--case")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_freeze)

    p = sub.add_parser("report", help="aggregate a results dir")
    p.add_argument("dir")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("compare", help="compare two results dirs")
    p.add_argument("baseline")
    p.add_argument("candidate")
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("blind", help="write an unlabeled A/B page + separate answer key")
    p.add_argument("baseline")
    p.add_argument("candidate")
    p.add_argument("--out", required=True)
    p.add_argument("--seed", type=int, help="fix the left/right order (tests only)")
    p.add_argument("--visual-only", action="store_true", help="skip cases that were not rendered on both sides")
    p.set_defaults(func=cmd_blind)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
