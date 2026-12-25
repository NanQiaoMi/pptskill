"""M18: the typescale style: live words only, and the font size is the value."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import pytest
import size_shapes as ss
import style_recommend
import style_registry
import style_samples
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/typescale"
DECK = ROOT / "evals/m14/typescale/training/svg_output"
STYLE = style_registry.read_preset("typescale")
WHITE, YELLOW = "#FFFFFF", "#FFE11A"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
MEETING = [{"name": n, "value": v} for n, v in (("组长", 30), ("产品", 14), ("设计", 8), ("测试", 6), ("实习生", 5))]
BOX = [40, 40, 1200, 640]


def _wide(text: str) -> float:
    return sum(1.0 if ord(c) > 0x2E7F else 0.66 for c in text)


def _sizes(root: ET.Element) -> dict[str, float]:
    """Font size of each piece of text."""
    found = {}
    for text in root.iter(f"{SVG}text"):
        size = float(text.get("font-size"))
        parts = [(text.text, size), *((t.text, float(t.get("font-size") or size)) for t in text)]
        for words, one in parts:
            if words:
                found[words] = max(found.get(words, 0), one)
    return found


def _page(folder: Path, name: str) -> ET.Element:
    return ET.parse(folder / f"{name}.svg").getroot()


# ---------------------------------------------------------------- sizes


@pytest.mark.parametrize("way", ["row", "lead", "stairs"])
@pytest.mark.parametrize("values", [[30, 14, 8, 6], [47, 29, 21], [12, 2], [3, 9, 5]])
def test_font_sizes_compare_as_the_values(way: str, values: list[float]) -> None:
    texts = [f"词{i}" for i in range(len(values))]
    scale, words = ss.lay(values, texts, [f"{v} 票" for v in values], tuple(BOX), _wide, way=way)
    assert [w.word.size for w in words] == pytest.approx([v * scale for v in values])
    for w in words:  # everything stays inside, with room for the frame the engine measures
        for piece in (w.word, w.note):
            assert piece.x >= BOX[0] - 0.1 and piece.x + piece.size * _wide(piece.text) <= BOX[0] + BOX[2] + 0.1
        assert w.word.y - w.word.size * ss.FRAME_UP >= BOX[1] - 0.1 and w.word.y + w.word.size * ss.FRAME_DOWN <= BOX[1] + BOX[3] + 0.1


def test_the_material_writes_live_text_and_one_accent() -> None:
    group = ET.fromstring(texture_kit.render({"material": "size_words", "box": BOX, "unit": "分钟", "focus": "实习生", "way": "lead", "items": MEETING}, STYLE))
    texts = list(group.iter("text"))
    assert {e.tag for e in group.iter()} <= {"g", "text", "tspan"}
    size = {t.text: float(t.get("font-size")) for t in texts}
    assert size["组长"] / size["产品"] == pytest.approx(30 / 14, rel=0.005) and size["组长"] / size["实习生"] == pytest.approx(6, rel=0.005)
    assert [t.text for t in texts if t.get("fill") == YELLOW] == ["实习生"]


def test_a_shared_scale_lets_two_pages_compare() -> None:
    def size(value: float) -> float:
        raw = {"material": "size_words", "box": BOX, "scale": 20, "items": [{"name": "甲", "value": value}, {"name": "乙", "value": 2}]}
        return float(next(ET.fromstring(texture_kit.render(raw, STYLE)).iter("text")).get("font-size"))

    assert (size(20), size(10)) == (400, 200)


def test_a_wall_fills_its_width_and_the_lead_word_its_height() -> None:
    words = ss.wall(["先说", "下次周会", "从最安静的人开始"], (56, 44, 1168, 620), _wide, lead="你")
    lead, rows = words[0], words[1:]
    assert len({round(w.size * _wide(w.text)) for w in rows}) == 1
    assert rows[0].size > rows[1].size > rows[2].size
    assert lead.y == pytest.approx(rows[-1].y, abs=lead.size * 0.12)


@pytest.mark.parametrize("raw", [
    {"items": []}, {"items": MEETING[:1]}, {"items": MEETING + MEETING}, {"items": [{"name": "甲", "value": 0}, {"name": "乙", "value": 2}]},
    {"items": [{"name": "甲", "value": True}, {"name": "乙", "value": 2}]}, {"items": [{"value": 3}, {"name": "乙", "value": 2}]},
    {"items": [{"name": "甲", "value": 50}, {"name": "乙", "value": 48}]}, {"items": [{"name": "甲", "value": 90}, {"name": "乙", "value": 1}]},
    {"items": MEETING, "focus": "没有"}, {"items": MEETING, "way": "cloud"}, {"items": MEETING, "scale": 60}, {"items": MEETING, "box": [0, 0, 300, 100]},
    {"material": "word_wall", "rows": []}, {"material": "word_wall", "rows": "一行"}, {"material": "word_wall", "rows": ["甲乙", "丙丁戊"], "focus": "没有"},
])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError) as error:
        texture_kit.render({"material": "size_words", "box": BOX, **raw}, STYLE)
    assert re.search(r"[\u4e00-\u9fff]", str(error.value))


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_and_live_text_only() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = _page(PAGES, name)
        assert {e.tag.removeprefix(SVG) for e in root.iter()} <= {"svg", "g", "rect", "text", "tspan"}, name
        assert [r.get("id") for r in root.iter(f"{SVG}rect")] == ["bg"], name  # words only, not one shape
        assert not any(e.get("stroke") or e.get("opacity") or e.get("filter") for e in root.iter()), name
        assert {e.get("fill") for e in root.iter() if e.tag != f"{SVG}rect" and e.get("fill")} <= {WHITE, YELLOW}, name


def test_exemplar_sizes_are_the_minutes() -> None:
    size = _sizes(_page(PAGES, "data-spotlight"))
    minutes = {"组长": 30, "产品": 13, "设计": 8, "测试": 6, "实习生": 3}
    assert sum(minutes.values()) == 60
    assert {name: size[name] / 12 for name in minutes} == pytest.approx(minutes)
    interns = [float(t.get("font-size")) for t in _page(PAGES, "big-kpi").iter(f"{SVG}text") if t.text == "实习生"]
    assert max(interns) / min(interns) == 6
    size = _sizes(_page(PAGES, "two-column-compare"))
    assert size["大家"] / size["我"] == 3
    size = _sizes(_page(PAGES, "process-flow"))
    assert (size["3"], size["2"]) == (3 * size["1"], 2 * size["1"])


def test_big_words_press_an_edge_or_tower_over_the_rest() -> None:
    pressed = 0
    for name in ORDER:
        texts = sorted(_page(PAGES, name).iter(f"{SVG}text"), key=lambda t: -float(t.get("font-size")))
        first, size = texts[0], float(texts[0].get("font-size"))
        touches = not first.get("transform") and float(first.get("y")) - 0.86 * size <= 4 or bool(first.get("transform")) and 1280 + float(first.get("y")) - 0.88 * size <= 4
        pressed += touches
        # a page whose sizes are the values, a wall or a single line has its own reason
        assert touches or len(texts) == 1 or name in {"process-flow", "closing-cta"} or size >= 2 * float(texts[1].get("font-size")), name
    assert pressed >= 3


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        ids = [g.get("id") for g in _page(PAGES, name).findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "typescale", "canvas": "ppt169", "language": "zh-CN", "motion_language": "apple", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["谁在说话", "声屿 Aria", "六十分钟的周会里到底是谁一直在说而谁从来没有开口", "Who Really Talks in Your Weekly Meeting and Who Never Does"])
def test_cover_titles_are_whole_and_shrink_row_by_row(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_typescale_cover(STYLE, sample))
    rows = list(next(g for g in root.iter(f"{SVG}g") if g.get("id") == "headline").iter(f"{SVG}text"))
    assert "".join(t.text for t in rows).replace(" ", "") == title.replace(" ", "")
    sizes = [float(t.get("font-size")) for t in rows]
    assert 1 <= len(rows) <= 4 and sizes == sorted(sizes, reverse=True) and sizes[-1] >= 44
    for t, size in zip(rows, sizes):
        assert float(t.get("x")) + size * texture_kit._heavy_width(t.text) <= 1230
    assert float(rows[-1].get("y")) < 590  # clear of the subtitle


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "keynote", "topic": "年度用户投票结果"}, {"purpose": "case-study", "topic": "员工问卷与调研结果"}, {"purpose": "training", "topic": "会议里的话语权"}])
def test_recommended_for_votes_and_surveys(facts: dict) -> None:
    assert "typescale" in _rank(**facts)[:2]


def test_not_recommended_for_boards_or_lyrical_topics() -> None:
    assert "typescale" not in _rank(purpose="exec-report", topic="董事会季度复盘", data_density=80)[:5]
    assert "typescale" not in _rank(purpose="exec-report", topic="合规审计报告")[:5]
    assert "typescale" not in _rank(purpose="keynote", topic="诗歌与古镇文化", tone_text="克制 留白")[:5]


def test_neighbours_keep_their_topics() -> None:
    assert _rank(purpose="keynote", topic="一天的时间分配与作息")[0] == "ribbon"
    assert _rank(purpose="case-study", topic="跨部门审批流程优化")[0] == "metro"
    assert _rank(purpose="training", topic="设备安装操作指南", tone_text="步骤清楚")[0] == "clear-manual"


# ---------------------------------------------------------------- the training deck


def test_the_training_deck_keeps_its_scale_and_its_yellow() -> None:
    pages = {p.stem: ET.parse(p).getroot() for p in sorted(DECK.glob("*.svg"))}
    assert len(pages) == 10
    size = _sizes(pages["02_incidents"])
    assert size["47"] / size["29"] == pytest.approx(47 / 29, rel=0.005) and size["47"] / size["21"] == pytest.approx(47 / 21, rel=0.005)
    size = _sizes(pages["05_canary"])
    assert size["全"] == 2 * size["50"] == 20 * size["5%"]
    columns = [float(t.get("font-size")) for t in pages["04_five"].iter(f"{SVG}text") if len(list(t)) >= 3]
    assert len(columns) == 5 and len(set(columns)) == 1
    for name, root in pages.items():  # yellow is the way back, nothing else
        yellow = ["".join(e.itertext()) for e in root.iter() if e.get("fill") == YELLOW]
        assert all("退" in text or "回滚" in text for text in yellow), name
        assert not list(root.iter(f"{SVG}path")), name
