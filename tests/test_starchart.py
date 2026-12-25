"""M20: the starchart style: one star is one thing, a line is a real tie, a lit area is a share."""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import pytest
import sky_shapes as sk
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/starchart"
CASE = ROOT / "evals/m14/starchart/essay/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/starchart.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
MONTHS = [{"name": f"{i} 月", "value": v} for i, v in enumerate((1, 2, 4, 7, 12, 20), 1)]
FOLK = [{"name": "甲", "at": [0, 0]}, {"name": "乙", "at": [0.5, 0.5]}, {"name": "丙", "at": [1, 0]}]
TIES = [["甲", "乙"], ["乙", "丙"]]


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("share", [0.05, 0.18, 0.5, 0.71, 0.93, 1])
def test_the_lit_part_of_a_moon_is_the_share(share: float) -> None:
    lit, whole = abs(sk.area(sk.moon(400, 300, 100, share))), abs(sk.area(sk.circle(400, 300, 100)))
    assert lit / whole == pytest.approx(share, abs=0.004)


def test_every_period_has_its_own_stars_and_none_touch() -> None:
    box, counts = (100.0, 100.0, 1000.0, 400.0), [1, 2, 4, 7, 12, 20]
    points = sk.galaxy(counts, box, 4, 30)
    wide = box[2] / len(counts)
    assert [sum(box[0] + wide * i <= x < box[0] + wide * (i + 1) for x, _ in points) for i in range(len(counts))] == counts
    assert min(math.dist(a, b) for i, a in enumerate(points) for b in points[:i]) > 20
    assert points == sk.galaxy(counts, box, 4, 30)


def test_too_many_stars_are_explained() -> None:
    with pytest.raises(sk.SkyError, match=r"[\u4e00-\u9fff]"):
        sk.galaxy([200, 201], (0.0, 0.0, 1000.0, 400.0), 1, 12)


def test_dust_stays_out_of_the_words() -> None:
    dim, bright = sk.dust(200, 5, clear=lambda x, y: x < 600)
    starts = [float(part.split()[0]) for part in (dim + bright).split("M")[1:]]
    assert len(starts) > 50 and min(starts) > 590


def test_count_from_the_command_line(capsys: pytest.CaptureFixture[str]) -> None:
    assert sk.main(["count", str(PAGES / "data-spotlight.svg")]) == 0
    assert "96 颗星" in capsys.readouterr().out


# ---------------------------------------------------------------- materials


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render({"id": "texture-diagram", "box": [320, 90, 860, 560], **raw}, STYLE))


def _stars(root: ET.Element, color: str) -> int:
    """A star is drawn as two overlapping four-pointed shapes."""
    return sum(p.get("d").count("M") for p in root.iter("path") if p.get("fill") == color) // 2


def test_galaxy_has_one_star_for_each() -> None:
    group = _render(material="galaxy", items=MONTHS, first="第一位")
    assert (_stars(group, STYLE["palette"]["text"]), _stars(group, STYLE["palette"]["accent"])) == (45, 1)
    assert {"第一位", "1 月", "6 月"} <= {"".join(t.itertext()) for t in group.iter("text")}


def test_constellation_draws_only_the_given_ties() -> None:
    group = _render(material="constellation", items=FOLK, links=TIES, focus="乙")
    lines = next(p for p in group.iter("path") if p.get("stroke") == STYLE["palette"]["text"])
    assert lines.get("d").count("M") == len(TIES)
    assert (_stars(group, STYLE["palette"]["text"]), _stars(group, STYLE["palette"]["accent"])) == (2, 1)
    assert {"".join(t.itertext()) for t in group.iter("text")} == {"甲", "乙", "丙"}


def test_moons_are_lit_by_their_value() -> None:
    group = _render(material="moons", items=[{"name": "春", "value": 23}, {"name": "秋", "value": 81}], focus="秋")
    discs = [sk.area(p.get("d")) for p in group.iter("path") if p.get("fill") == STYLE["palette"]["surface"]]
    for color, disc, value in ((STYLE["palette"]["text"], discs[0], 0.23), (STYLE["palette"]["accent"], discs[1], 0.81)):
        lit = next(sk.area(p.get("d")) for p in group.iter("path") if p.get("fill") == color)
        assert abs(lit / disc) == pytest.approx(value, abs=0.005)


@pytest.mark.parametrize("raw", [
    {"material": "galaxy"}, {"material": "galaxy", "items": MONTHS[:1]}, {"material": "galaxy", "items": [{"name": "甲", "value": 300}, {"name": "乙", "value": 200}]},
    {"material": "galaxy", "items": MONTHS, "show": [9]}, {"material": "galaxy", "items": MONTHS, "box": [0, 0, 300, 200]},
    {"material": "constellation"}, {"material": "constellation", "items": FOLK}, {"material": "constellation", "items": FOLK, "links": TIES[:1]},
    {"material": "constellation", "items": FOLK, "links": [["甲", "丁"]]}, {"material": "constellation", "items": FOLK, "links": TIES, "focus": "丁"},
    {"material": "constellation", "items": [*FOLK[:2], {"name": "丙", "at": [0.5, 0.51]}], "links": TIES}, {"material": "constellation", "items": [*FOLK[:2], {"name": "丙", "at": [2, 0]}], "links": TIES},
    {"material": "moons"}, {"material": "moons", "items": [{"name": "甲", "value": 120}]}, {"material": "moons", "items": [{"name": "甲", "value": 0}]},
    {"material": "moons", "items": MONTHS, "box": [0, 0, 300, 200]}, {"material": "moons", "items": MONTHS, "focus": "十三月"},
])
def test_impossible_skies_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


# ---------------------------------------------------------------- exemplars and the case


def test_exemplars_are_complete_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_pages_are_flat_and_can_be_projected(page: Path) -> None:
    source = page.read_text("utf-8")
    root = ET.fromstring(source)
    assert len(source.encode()) <= 900_000
    assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 60
    assert not any(e.tag.removeprefix(SVG) in {"filter", "image", "radialGradient", "linearGradient"} for e in root.iter())
    assert all(float(e.get("stroke-width")) >= 0.9 for e in root.iter() if e.get("stroke") and e.get("stroke") != "none")
    assert all(float(t.get("font-size")) >= 22 for t in root.iter(f"{SVG}text"))


def test_counted_pages_hold_as_many_stars_as_they_say() -> None:
    def total(page: Path) -> int:
        return sum(sk.count(page.read_text("utf-8")).values())

    assert total(PAGES / "data-spotlight.svg") == 96
    assert total(CASE / "07_people.svg") == 1200


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        ids = [g.get("id") for g in ET.parse(PAGES / f"{name}.svg").getroot().findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "starchart", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一家茶铺的十二年", "声屿 Aria", "急诊分诊", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help Early"])
def test_cover_titles_are_whole_and_clear_of_the_chart(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_starchart_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) < 556 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_the_night() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors["bg"]) >= 4.5 for c in ("text", "muted", "accent", "border"))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["观星社的一年", "客人都是转介绍来的", "一个学科的知识脉络", "校友网络这十年"])
def test_recommended_for_ties_and_sky(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "starchart"


def test_does_not_push_others_aside() -> None:
    assert style_registry.flagships()[32] == "starchart"
    for topic, first in (("工厂六十周年纪念", "woodcut"), ("百年老字号的信用", "guilloche"), ("山村图书馆的一年", "paperlight")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "training", "topic": "安装操作指南"}, {"purpose": "tech-talk", "topic": "数据库架构"}, {"purpose": "exec-report", "topic": "季度经营复盘"}):
        assert "starchart" not in _rank(**facts)[:5]
