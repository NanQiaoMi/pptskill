"""M19: the balance style: things hung from a beam, the area is the weight and the pivot is worked out."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import pytest
import hang_shapes as hs
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/balance"
CASE = ROOT / "evals/m14/balance/meeting-notes/svg_output"
STYLE = style_registry.read_preset("balance")
INK, HOT = "#13233F", "#CF2618"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


# ---------------------------------------------------------------- physics


def test_a_beam_held_at_its_pivot_lies_level() -> None:
    loads = [(100, 48), (520, 20), (800, 12), (1100, 6)]
    at = hs.pivot(loads)
    assert sum(w * (at - x) for x, w in loads) == pytest.approx(0, abs=1e-6)
    assert hs.tilt(loads, at) == pytest.approx(0, abs=1e-6)
    assert hs.tilt(loads, at - 50) > 0 > hs.tilt(loads, at + 50)


def test_the_tilt_follows_the_difference() -> None:
    assert hs.tilt([(1, 5)], 0) == hs.LIMIT and hs.tilt([(-1, 5)], 0) == -hs.LIMIT
    assert hs.tilt([(-1, 30), (1, 10)], 0) == -hs.LIMIT / 2 and hs.tilt([], 0) == 0
    assert hs.along((10, 20), 100, 0) == (110, 20)


def test_the_area_is_the_weight() -> None:
    assert (hs.radius(46, 7) / hs.radius(10, 7)) ** 2 == pytest.approx(4.6)
    for call in (lambda: hs.radius(0, 5), lambda: hs.pivot([]), lambda: hs.row([5, 5], 30, 10, 4), lambda: hs.curve([(0, 0)], 4), lambda: hs.sag(0, 10, 0, 12, 5)):
        with pytest.raises(hs.HangError):
            call()
    centres = hs.row([9, 4], 200, 10, 20)
    assert centres == [30, 180]


def test_a_rod_is_lowest_where_it_is_loaded() -> None:
    points = hs.sag(-20, 1300, 70, 430, 60)
    assert points[0][1] == points[-1][1] == 70
    assert abs(max(points, key=lambda p: p[1])[0] - 430) < 30


def test_moments_from_the_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    page = tmp_path / "p.svg"
    page.write_text('<svg xmlns="http://www.w3.org/2000/svg"><circle cx="100" cy="9" r="80"/><circle cx="500" cy="9" r="40"/><circle cx="180" cy="9" r="12"/></svg>', "utf-8")
    assert hs.main(["moments", str(page), "180"]) == 0 and "平" in capsys.readouterr().out
    assert hs.main(["moments", str(page), "300"]) == 0 and "往左倒" in capsys.readouterr().out
    assert hs.main([]) == 2


# ---------------------------------------------------------------- materials


SHARES = [{"name": "音乐学校", "value": 48}, {"name": "剧院", "value": 20}, {"name": "酒店", "value": 12}, {"name": "合唱团", "value": 6}]
SIDES = [{"name": "一家大客户", "items": [{"name": "音乐学校", "value": 30}]}, {"name": "三家小客户", "items": [{"name": "合唱团", "value": 9}, {"name": "咖啡馆", "value": 6}, {"name": "幼儿园", "value": 4}]}]


def _draw(**raw) -> str:
    return '<svg xmlns="http://www.w3.org/2000/svg">' + texture_kit.render({"box": [56, 100, 1168, 570], **raw}, STYLE) + "</svg>"


def _balls(svg: str) -> list[tuple[float, float, float, str]]:
    return [(float(c.get("cx")), float(c.get("cy")), float(c.get("r")), c.get("fill")) for c in ET.fromstring(svg).iter(f"{SVG}circle")]


@pytest.mark.parametrize("count", [2, 3, 4])
def test_mobile_is_in_balance_and_true_to_area(count: int) -> None:
    svg = _draw(material="mobile", unit="%", items=SHARES[:count])
    balls = _balls(svg)
    pin = next(b for b in balls if b[2] == 12)
    left, right = hs.moments(svg, pin[0])
    assert left == pytest.approx(right, rel=0.003)
    big = [b for b in balls if b[2] > 12]
    for ball, item in zip(big, SHARES):
        assert (ball[2] / big[0][2]) ** 2 == pytest.approx(item["value"] / 48, rel=0.01)
        assert ball[0] - ball[2] >= 55.9 and ball[0] + ball[2] <= 1224.1 and ball[1] + ball[2] <= 670
    assert [b[3] == HOT for b in big] == [True] + [False] * (count - 1)
    assert HOT not in _draw(material="mobile", focus="", items=SHARES[:count])


def test_counterweight_goes_down_on_the_heavier_side() -> None:
    for sides, sign in ((SIDES, 1), (SIDES[::-1], -1)):
        svg = _draw(material="counterweight", unit="%", focus="音乐学校", sides=sides)
        texts = ["".join(t.itertext()) for t in ET.fromstring(svg).iter(f"{SVG}text")]
        assert "一家大客户 30%" in texts and "三家小客户 19%" in texts
        balls = [b for b in _balls(svg) if b[2] != 13]
        left, right = min(balls), max(balls)
        top = [min(b[1] - b[2] for b in balls if (b[0] < 640) == side) for side in (True, False)]
        assert (top[0] - top[1]) * sign > 0 and left[0] < 640 < right[0]
    even = [{"name": "甲", "items": [{"name": "一", "value": 5}]}, {"name": "乙", "items": [{"name": "二", "value": 5}]}]
    assert len({round(b[1]) for b in _balls(_draw(material="counterweight", sides=even)) if b[2] != 13}) == 1


@pytest.mark.parametrize("raw", [
    {"material": "mobile", "items": SHARES[:1]}, {"material": "mobile", "items": SHARES, "focus": "没有这家"},
    {"material": "mobile", "items": [{"name": "甲", "value": 0}, {"name": "乙", "value": 1}]}, {"material": "mobile", "items": SHARES, "box": [0, 0, 260, 200]},
    {"material": "counterweight", "sides": SIDES[:1]}, {"material": "counterweight", "sides": [SIDES[0], {"name": "空", "items": []}]},
    {"material": "counterweight", "sides": SIDES, "focus": "没有这家"}, {"material": "counterweight", "sides": SIDES, "box": [0, 0, 500, 180]},
])
def test_what_cannot_be_hung_is_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError) as error:
        _draw(**raw)
    assert re.search(r"[\u4e00-\u9fff]", str(error.value))


# ---------------------------------------------------------------- exemplars and the case


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    hot = {}
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = ET.fromstring((PAGES / f"{name}.svg").read_text("utf-8"))
        assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 60
        assert not any(e.get("filter") or e.get("opacity") or e.get("stroke") for e in root.iter()), name
        hot[name] = any(e.get("fill") == HOT for e in root.iter())
        for text in root.iter(f"{SVG}text"):
            assert float(text.get("font-size")) >= 28 or text.get("font-size") == "22", name
    assert not hot["closing-cta"] and not hot["section-break"] and sum(hot.values()) == 6


def _pins(svg: str) -> list[float]:
    return [b[0] for b in _balls(svg) if 9 <= b[2] <= 13 and b[3] == INK]


def test_level_beams_are_in_balance() -> None:
    cover = (PAGES / "cover-hero.svg").read_text("utf-8")
    left, right = hs.moments(cover, _pins(cover)[0])
    assert left == pytest.approx(right, rel=0.003)
    closing = (PAGES / "closing-cta.svg").read_text("utf-8")
    outer, inner = _pins(closing)
    assert hs.moments(closing, outer)[0] == pytest.approx(hs.moments(closing, outer)[1], rel=0.003)
    small = [b for b in _balls(closing) if 30 < b[2] < 150]
    assert sum(b[0] - inner for b in small) == pytest.approx(0, abs=0.1) and len(small) == 3


def test_every_step_is_as_level_as_its_weights() -> None:
    svg = (PAGES / "process-flow.svg").read_text("utf-8")
    slopes = []
    for pin in _pins(svg):
        near = [b for b in _balls(svg) if b[2] > 30 and abs(b[0] - pin) < 100]
        left, right = (sum(b[2] ** 2 for b in near if (b[0] < pin) == side) for side in (True, False))
        tops = [min(b[1] - b[2] for b in near if (b[0] < pin) == side) for side in (True, False)]
        slopes.append(tops[0] - tops[1])
        assert math.degrees(math.asin((tops[0] - tops[1] - 0) / 160)) == pytest.approx(hs.LIMIT * (left - right) / (left + right), abs=2)
    assert slopes == sorted(slopes, reverse=True) and slopes[-1] == pytest.approx(0, abs=0.1)


@pytest.mark.parametrize("page, a, b, share", [("02_users", INK, HOT, 91 / 9), ("03_cause", INK, HOT, 11000 / 5400), ("06_sync", HOT, "#FFF6E4", 4.6)])
def test_circles_of_the_case_are_true_to_the_numbers(page: str, a: str, b: str, share: float) -> None:
    balls = [q for q in _balls((CASE / f"{page}.svg").read_text("utf-8")) if q[2] > 40]
    r = {color: next(q[2] for q in balls if q[3] == color) for color in (a, b)}
    assert (r[a] / r[b]) ** 2 == pytest.approx(share, rel=0.01)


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
    board = {"deck": "balance", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["慢一点的工具", "声屿 Aria", "急诊分诊", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help Early"])
def test_cover_titles_are_whole_and_clear_of_the_figure(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_balance_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()) != "副题")
    assert "".join(line.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", "")
    size = float(line.get("font-size"))
    assert all(text_width(part, size, bold=True) < 760 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_everywhere() -> None:
    palette = STYLE["palette"]
    assert contrast(palette["surface"], palette["accent"]) >= 4.5 and contrast(palette["accent_text"], palette["bg"]) >= 4.5
    for color in chart_kit.build_theme(STYLE).context_ramp:
        assert max(contrast(palette[k], color) for k in ("text", "bg")) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["客户集中度复盘", "单一供应商风险", "工作与生活的平衡", "过度依赖大渠道怎么办"])
def test_recommended_for_what_leans_on_one_thing(topic: str) -> None:
    assert _rank(purpose="exec-report", topic=topic)[0] == "balance"


def test_not_pushed_where_it_does_not_belong() -> None:
    for facts in ({"purpose": "training", "topic": "安装操作指南"}, {"purpose": "keynote", "topic": "非遗手艺"}, {"purpose": "product-launch", "topic": "新品发布"}):
        assert "balance" not in _rank(**facts)[:5]
    ranking = [s.preset for s in style_recommend.recommend_for_deck(ROOT / "evals/m14/stitch/meeting-notes")]
    assert ranking[0] == "swiss-data" and "balance" not in ranking[:3]
