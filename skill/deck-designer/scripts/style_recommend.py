#!/usr/bin/env python3
"""Content-driven flagship style recommendation (M12.4).

Scores the four flagship Style DNAs from what the material actually is:
``brief.json`` (purpose, tone words, delivery mode) and the deck-level facts
of ``content_map.json`` (data density, quote ratio, tone, image availability).

The scoring is a plain, readable weight table (``RULES``) — no black box.
``references/style-presets/recommend.md`` documents the same table and a test
keeps the two in sync (``--table`` prints it).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

FLAGSHIPS = ("keynote-apple", "editorial-magazine", "swiss-data", "cn-launch-stage")
SHORT = {"keynote-apple": "KA", "editorial-magazine": "EM", "swiss-data": "SD", "cn-launch-stage": "CN"}


@dataclass(frozen=True)
class Facts:
    purpose: str = ""
    tone_text: str = ""
    delivery: str = "presenter"
    data_density: float | None = None
    quote_ratio: float | None = None
    image_availability: str | None = None


@dataclass(frozen=True)
class Rule:
    signal: str  # human-readable condition, shown in reasons and in recommend.md
    test: Callable[[Facts], bool]
    deltas: dict[str, float]


def _tone_has(*words: str) -> Callable[[Facts], bool]:
    return lambda f: any(word in f.tone_text for word in words)


def _density(low: float | None, high: float | None) -> Callable[[Facts], bool]:
    def test(f: Facts) -> bool:
        if f.data_density is None:
            return False
        return (low is None or f.data_density >= low) and (high is None or f.data_density < high)

    return test


RULES: tuple[Rule, ...] = (
    # --- purpose (brief.purpose)
    Rule("用途是经营复盘 / 进展汇报", lambda f: f.purpose in {"exec-report", "status-briefing"}, {"swiss-data": 3, "keynote-apple": 1}),
    Rule("用途是产品发布", lambda f: f.purpose == "product-launch", {"cn-launch-stage": 3, "keynote-apple": 2}),
    Rule("用途是主题演讲", lambda f: f.purpose == "keynote", {"editorial-magazine": 2, "keynote-apple": 2}),
    Rule("用途是培训课程", lambda f: f.purpose == "training", {"keynote-apple": 3, "swiss-data": 1}),
    Rule("用途是客户案例", lambda f: f.purpose == "case-study", {"editorial-magazine": 3, "swiss-data": 1}),
    Rule("用途是融资路演", lambda f: f.purpose == "pitch", {"keynote-apple": 2, "swiss-data": 1, "cn-launch-stage": 1}),
    Rule("用途是技术分享", lambda f: f.purpose == "tech-talk", {"swiss-data": 2, "keynote-apple": 2}),
    # --- content_map.deck.data_density (numbers per 1,000 source characters)
    Rule("数据密度高（每千字 ≥ 60 个数字）", _density(60, None), {"swiss-data": 3}),
    Rule("数据密度中（每千字 30–60 个数字）", _density(30, 60), {"swiss-data": 1.5}),
    Rule("几乎没有数字（每千字 < 10 个）", _density(None, 10), {"editorial-magazine": 1.5, "keynote-apple": 1, "swiss-data": -1}),
    # --- content_map.deck.quote_ratio
    Rule("引语占比 ≥ 10%", lambda f: (f.quote_ratio or 0) >= 0.1, {"editorial-magazine": 2}),
    # --- brief.delivery.mode
    Rule("阅读型交付（不上台讲）", lambda f: f.delivery == "reading", {"swiss-data": 1.5, "editorial-magazine": 1, "keynote-apple": -1, "cn-launch-stage": -1.5}),
    Rule("自动播放 / 视频", lambda f: f.delivery in {"self-running", "video"}, {"cn-launch-stage": 1, "keynote-apple": 1}),
    # --- tone words (brief.tone free text + content_map.deck.tone enum)
    Rule("语气：数据 / 结论 / 克制 / 严谨", _tone_has("数据", "结论", "克制", "严谨", "客观", "analytical", "sober"), {"swiss-data": 1.5}),
    Rule("语气：安静 / 思辨 / 留白 / 人情味", _tone_has("安静", "思辨", "留白", "人情味", "叙事", "reflective"), {"editorial-magazine": 1.5}),
    Rule("语气：温暖", _tone_has("温暖", "warm"), {"editorial-magazine": 1, "keynote-apple": 0.5}),
    Rule("语气：张力 / 震撼 / 舞台感", _tone_has("张力", "震撼", "舞台", "激动", "inspiring", "celebratory", "urgent"), {"cn-launch-stage": 2}),
    Rule("语气：简洁 / 步骤清楚 / 耐心", _tone_has("简洁", "步骤", "耐心", "可操作", "instructional"), {"keynote-apple": 1.5}),
    # --- content_map.deck.image_availability
    Rule("有原文图片或计划生图", lambda f: f.image_availability in {"source-images", "generate"}, {"editorial-magazine": 0.5, "cn-launch-stage": 0.5, "keynote-apple": 0.5}),
    Rule("无图可用", lambda f: f.image_availability == "none", {"swiss-data": 0.5}),
)

ONE_LINERS = {
    "keynote-apple": "浅色画廊舞台、一页一个想法，适合需要讲清楚步骤或产品的现场讲解",
    "editorial-magazine": "杂志式衬线排版与大留白，适合观点、叙事与带引语的长文",
    "swiss-data": "数据新闻式网格与直接标注图表，适合数字多、要下结论的汇报",
    "cn-launch-stage": "深色发布会舞台与受控光效，适合要制造张力的发布与路演",
}


@dataclass
class StyleScore:
    preset: str
    score: float
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"preset": self.preset, "score": round(self.score, 2), "reasons": self.reasons, "summary": ONE_LINERS[self.preset]}


def facts_from(brief: dict[str, Any] | None, content_map: dict[str, Any] | None) -> Facts:
    brief = brief or {}
    deck = (content_map or {}).get("deck") or {}
    tone_parts = [str(brief.get("tone") or "")]
    tone_parts.extend(str(t) for t in deck.get("tone") or [])
    delivery = (brief.get("delivery") or {}).get("mode") or "presenter"
    return Facts(
        purpose=str(brief.get("purpose") or ""),
        tone_text=" ".join(tone_parts),
        delivery=str(delivery),
        data_density=deck.get("data_density"),
        quote_ratio=deck.get("quote_ratio"),
        image_availability=deck.get("image_availability"),
    )


def recommend(facts: Facts) -> list[StyleScore]:
    scores = {name: StyleScore(name, 0.0) for name in FLAGSHIPS}
    for rule in RULES:
        if not rule.test(facts):
            continue
        for preset, delta in rule.deltas.items():
            scores[preset].score += delta
            sign = "+" if delta > 0 else ""
            scores[preset].reasons.append(f"{rule.signal}（{sign}{delta:g}）")
    order = {name: index for index, name in enumerate(FLAGSHIPS)}
    return sorted(scores.values(), key=lambda s: (-s.score, order[s.preset]))


def recommend_for_deck(deck: Path) -> list[StyleScore]:
    def read(name: str) -> dict[str, Any] | None:
        path = deck / name
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None

    return recommend(facts_from(read("brief.json"), read("content_map.json")))


def weight_table() -> str:
    head = "| 信号 | " + " | ".join(f"`{name}`" for name in FLAGSHIPS) + " |"
    rows = [head, "|---|" + "---|" * len(FLAGSHIPS)]
    for rule in RULES:
        cells = []
        for name in FLAGSHIPS:
            delta = rule.deltas.get(name)
            cells.append("" if delta is None else (f"+{delta:g}" if delta > 0 else f"{delta:g}"))
        rows.append(f"| {rule.signal} | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def render_markdown(scores: list[StyleScore]) -> str:
    lines = ["# 风格推荐（按内容打分）", "", "| 名次 | 风格 | 得分 | 为什么 |", "|---|---|---|---|"]
    for rank, item in enumerate(scores, 1):
        label = f"`{item.preset}`" + (" **推荐**" if rank == 1 else "")
        why = "；".join(item.reasons) or "没有命中的信号"
        lines.append(f"| {rank} | {label} | {item.score:g} | {ONE_LINERS[item.preset]}。{why} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rank the 4 flagship styles from brief.json + content_map.json")
    parser.add_argument("deck_dir", nargs="?", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--table", action="store_true", help="print the weight table (as in recommend.md)")
    args = parser.parse_args(argv)
    if args.table:
        print(weight_table())
        return 0
    if args.deck_dir is None:
        parser.error("deck_dir is required unless --table is used")
    scores = recommend_for_deck(args.deck_dir.expanduser().resolve())
    if args.json:
        print(json.dumps([s.to_dict() for s in scores], ensure_ascii=False, indent=2))
    else:
        print(render_markdown(scores))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
