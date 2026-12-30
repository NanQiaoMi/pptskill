#!/usr/bin/env python3
"""Ways to picture what a page means (M13 PR U), run through ``engine.py suggest-ideas``.

The script reads each page's message and source text, finds the relation in it (a few drag down the
whole, one act reaches many, a step that cannot be undone, ...) and lists pictures that carry that
relation. It gives directions; the author writes the idea and the user picks.
See references/visual-ideas.md.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MAX_IDEAS = 3  # strong ideas per deck
REQUIRED = ("meaning", "image", "why")
_COUNT = re.compile(r"(?<![\d.])(\d{1,3}(?:,\d{3})+|\d+)\s*(人|家|名|位|台|件|单|个|次|户|所|城)(?!百分)")


@dataclass(frozen=True)
class Way:
    key: str
    relation: str
    cues: str  # regex over the page's message and source text
    image: str
    tool: str
    caution: str


WAYS: tuple[Way, ...] = (
    Way("drag", "少数拖累整体", r"拖累|拖慢|集中在|末位|吃掉|瓶颈|短板|卡在", "平整的线网被一处压塌，周围全跟着变形",
        "idea_kit.py field", "原文要说清是谁拖累了谁；只是占比小，用 crowd"),
    Way("reach", "一个动作影响很多人", r"抵达|发给|发送|转发|波及|覆盖|影响到|收到", "一个点放射到成百上千个点，一点就是一个",
        "idea_kit.py crowd（origin）", "点数必须等于原文数字"),
    Way("few", "多数里的少数", r"其中|只有|仅|末位|占比|分之", "一片灰点里亮出那几个",
        "idea_kit.py crowd（marked）", "两个数字要同一口径，原文都有"),
    Way("edge", "回头之前停一下", r"不可逆|无法撤回|来不及|停下来|停顿|多想|截止|最后机会|之前", "平行线走到边缘前断开一段，再落下去；空出来的地方放主角",
        "idea_kit.py edge", "空当是主角的位置，不要再塞说明"),
    Way("missing", "还差一点", r"还差|未达|没有达到|低于.{0,8}目标|缺少|尚未|未完成", "一个字缺了最后一笔，或一条线停在目标之前",
        "idea_kit.py unfinished", "缺笔的字不能直接改字，另留一个可编辑的标题"),
    Way("sink", "一边上升，一边下沉", r"下降|下滑|失血|流失|跌|萎缩", "两个词共用一条地平线：一个站在上面，一个沉下去半截",
        "大字加盖住字脚的色块（同 type_kit.py crop）", "只有一升一降时用；要比大小仍用图表"),
    Way("around", "阻力让人看见方向", r"摩擦|阻力|障碍|打磨|约束|限制", "线条绕过一个节点，绕行处最密",
        "idea_kit.py field（两个相反的 pulls），或手画", "节点就是原文说的那个阻力"),
    Way("ask", "两种说法，分量不同", r"而不是|不只是|胜过|不如|有用得多|比.{1,16}更", "弱的那句很小，强的那句占满画面",
        "type_kit.py contrast，或手排", "两句话都要是原文"),
    Way("gather", "很多来源汇成一个", r"汇总|汇到|统一|整合|打通|合并", "散开的线收成一束，落在同一点",
        "idea_kit.py crowd（origin）反向排，或手画", "来源的数量要对得上"),
    Way("layers", "时间一层层积累", r"积累|沉淀|坚持|传承|多年|\d+\s*年|[一二三四五六七八九十]+年", "年轮或层叠的线，一圈就是一年",
        "手画同心线", "圈数等于年数"),
    Way("portrait", "说话的人就是内容", r"师傅|老人|创始人|客户说|他说|她说|对我说", "人物或手的照片转成线纹，和纸面融在一起",
        "idea_kit.py linework", "只用用户提供或已获准的照片，不改变人物样貌"),
)
QUESTIONS = (
    "这页的意思换成一个动作，是什么？（压、拉、断、汇、漏、绕、停、缺）",
    "谁对谁做了这个动作？画面里要能分出这两样。",
    "把文案遮住，别人会猜成什么？猜偏了就换一个。",
)


def _page_text(slide: dict[str, Any], units: dict[str, dict[str, Any]]) -> str:
    return "\n".join([str(slide.get("message") or ""), *(str((units.get(str(u)) or {}).get("excerpt") or "")
                                                          for u in slide.get("content_units") or [])])


def suggest_page(slide: dict[str, Any], units: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    """Up to three ways whose relation the page's own words support, best first."""
    message, text = str(slide.get("message") or ""), _page_text(slide, units)
    counts = [(int(n.replace(",", "")), n + " " + unit) for n, unit in _COUNT.findall(text)]
    found = []
    for order, way in enumerate(WAYS):
        cues = [m.group(0) for m in re.finditer(way.cues, text)]
        if not cues:
            continue
        reason = "原文有“" + "”“".join(dict.fromkeys(cues[:3])) + "”"
        if way.key in ("reach", "few"):
            usable = sorted({c for c in counts if 20 <= c[0] <= 3000}, reverse=True)
            if not usable or (way.key == "few" and len(usable) < 2):
                continue
            reason += "，可数的有 " + "、".join(dict.fromkeys(c[1] for c in ((usable[0], usable[-1]) if way.key == "few" else usable[:2])))
        # What the headline itself says counts more than a word somewhere in the source.
        score = 2 * bool(re.search(way.cues, message)) + min(len(set(cues)), 3)
        found.append((-score, order, way, reason))
    return [
        {"key": way.key, "relation": way.relation, "image": way.image, "tool": way.tool, "caution": way.caution, "reason": reason}
        for _s, _o, way, reason in sorted(found, key=lambda item: item[:2])[:3]
    ]


def problems(idea: Any, slide: dict[str, Any]) -> list[str]:
    """What stops this from being a usable idea for the page."""
    if not isinstance(idea, dict):
        return ["立意要写成 {meaning, image, why}"]
    out = [f"缺少 `{key}`" for key in REQUIRED if not isinstance(idea.get(key), str) or not idea[key].strip()]
    unit = idea.get("source_unit")
    if unit is not None and unit not in (slide.get("content_units") or []):
        out.append(f"source_unit {unit} 不在这页的 content_units 里")
    extra = set(idea) - {*REQUIRED, "source_unit", "composition"}
    if extra:
        out.append("不认识的字段：" + "、".join(sorted(map(str, extra))))
    return out


def run(args: Any) -> int:
    import page_variants  # noqa: PLC0415 - heavy
    from slide_selector import resolve_slide_ids  # noqa: PLC0415

    deck = Path(args.deck_dir).expanduser().resolve()
    slides, units = page_variants._board(deck)["slides"], page_variants._units(deck)
    ids = [str(s["id"]) for s in slides]
    chosen = resolve_slide_ids(ids, args.slides) if args.slides else page_variants.key_pages(slides, units) or ids[:1]
    pages = [
        {"slide_id": s["id"], "message": str(s.get("message") or ""), "ways": suggest_page(s, units)}
        for s in slides if s["id"] in chosen
    ]
    if args.json:
        print(json.dumps({"pages": pages, "questions": QUESTIONS}, ensure_ascii=False, indent=2))
        return 0
    for page in pages:
        print(f"\n{page['slide_id']}：{page['message']}")
        for way in page["ways"]:
            print(f"  - {way['relation']}：{way['image']}\n    依据：{way['reason']}；画法：{way['tool']}；注意：{way['caution']}")
        if not page["ways"]:
            print("  - 没有匹配的关系，按下面三问自己想：")
            for question in QUESTIONS:
                print(f"    · {question}")
    print(f"\n以上只是方向。每套最多 {MAX_IDEAS} 页用强立意；写法和正反例见 references/visual-ideas.md")
    return 0
