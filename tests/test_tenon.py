"""M23: the tenon style: a piece is as long as its number, and red is only where two parts meet."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import pytest
import style_recommend
import style_registry
import style_samples
import tenon_shapes as tn
import texture_kit
from chart_kit import contrast
from house_shapes import area
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/tenon"
CASE = ROOT / "evals/m14/tenon/training/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/tenon.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
REDS = {tn.RED, *(tn.mix(tn.RED, tn.INK, k) for k in (0.12, 0.18, 0.30, 0.35, 0.38, 0.42, 0.45))}


def _fronts(t: tn.Timber) -> list[float]:
    return [abs(area(p)) for color, p in t.shapes if color == tn.FRONT]


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("lengths", [(4, 6, 14, 6), (5, 5), (9, 1, 3), (1, 1, 1, 1, 1)])
@pytest.mark.parametrize("gap", [0.0, 0.8])
def test_the_front_of_a_piece_is_as_large_as_its_number(lengths: tuple[float, ...], gap: float) -> None:
    t = tn.Timber(100, 100, 30, tn.FLAT)
    under = tn.chain(t, lengths, 2.0, 1.5, gap=gap)
    fronts = _fronts(t)
    assert len(under) == len(fronts) == len(lengths)
    assert [f / fronts[0] for f in fronts] == pytest.approx([v / lengths[0] for v in lengths])
    assert [x for x, _ in under] == sorted(x for x, _ in under)


@pytest.mark.parametrize("lengths", [(4, 6, 14, 6), (5, 5)])
def test_red_is_where_pieces_meet(lengths: tuple[float, ...]) -> None:
    t = tn.Timber(100, 100, 30, tn.FLAT)
    tn.chain(t, lengths, 2.0, 1.5, gap=0.8)
    assert sum(color in REDS for color, _ in t.shapes) == 3 * (len(lengths) - 1)  # two risers and a step for each joint


def test_a_tenon_shows_less_the_further_it_is_in() -> None:
    def seen(share: float) -> float:
        t = tn.Timber(0, 0, 30)
        tn.joint(t, share)
        return sum(abs(area(p)) for color, p in t.shapes if color == tn.mix(tn.RED, tn.INK, 0.12))

    out = [seen(s) for s in (0, 0.25, 0.5, 0.75, 1)]
    assert [v / out[0] for v in out] == pytest.approx([1, 0.75, 0.5, 0.25, 0])


def test_a_misfit_is_taller_than_its_mortise_and_has_not_gone_in() -> None:
    t = tn.Timber(0, 0, 30)
    tn.joint(t, 0, misfit=True)
    hole = next(p for color, p in t.shapes if color == tn.mix(tn.RED, tn.INK, 0.45))
    tongue = next(p for color, p in t.shapes if color == tn.mix(tn.RED, tn.INK, 0.12))
    rise = lambda p: max(abs(b[1] - a[1]) for a, b in zip(p, p[1:]) if abs(b[0] - a[0]) < 1e-6)  # noqa: E731
    assert rise(tongue) > rise(hole) * 1.2


@pytest.mark.parametrize(("done", "count"), [(36, 36), (0, 36), (20, 31)])
def test_every_peg_and_every_hole_is_there(done: int, count: int) -> None:
    t = tn.Timber(0, 0, 30)
    tn.pegs(t, 9, 4, done, count)
    colors = [color for color, _ in t.shapes]
    assert colors.count(tn.RED) == done and colors.count(tn.mix(tn.END, tn.INK, 0.55)) == count - done


def test_the_bracket_has_nine_parts(monkeypatch: pytest.MonkeyPatch) -> None:
    made = []
    for name in ("arm", "bearing"):
        draw = getattr(tn, name)
        monkeypatch.setattr(tn, name, lambda *a, _draw=draw, **k: (made.append(1), _draw(*a, **k)))
    tn.bracket(tn.Timber(0, 0, 20))
    assert len(made) + 1 == 9  # and the post


def test_a_stool_without_its_leg_shows_the_open_hole() -> None:
    whole, short = tn.Timber(0, 0, 30), tn.Timber(0, 0, 30)
    tn.stool(whole)
    tn.stool(short, whole=False)
    hole = tn.mix(tn.END, tn.INK, 0.7)
    assert [sum(c == hole for c, _ in t.shapes) for t in (whole, short)] == [0, 1]
    assert len(short.shapes) < len(whole.shapes)


def test_the_same_part_is_the_same_every_time() -> None:
    a, b = tn.Timber(5, 6, 20), tn.Timber(5, 6, 20)
    tn.bracket(a, apart=False)
    tn.bracket(b, apart=False)
    assert a.paths() == b.paths()


@pytest.mark.parametrize("draw", [
    lambda t: tn.chain(t, (), 2, 1), lambda t: tn.chain(t, (3, 0), 2, 1), lambda t: tn.chain(t, (3, 1), 2, 1, lap=1), lambda t: tn.joint(t, 1.2),
    lambda t: tn.pegs(t, 3, 3, 10), lambda t: tn.pegs(t, 3, 3, 1, 10), lambda t: tn.arm(t, "x", 4, 1, 0, slot="side"), lambda t: t.solid([(0, 0), (0, 1), (1, 1)], "x", 0, 1),
])
def test_impossible_parts_are_explained(draw) -> None:
    with pytest.raises(tn.TenonError, match=r"[\u4e00-\u9fff]"):
        draw(tn.Timber(0, 0, 30))


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _words(svg: str) -> list[ET.Element]:
    return list(ET.fromstring(svg).iter("text"))


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}段", "value": v} for i, v in enumerate(values, 1)]


@pytest.mark.parametrize("values", [(4, 6, 14, 6), (820, 350), (5, 5, 5, 5, 5)])
def test_beam_pieces_share_one_scale(values: tuple[float, ...], monkeypatch: pytest.MonkeyPatch) -> None:
    seen, draw = [], tn.chain
    monkeypatch.setattr(tn, "chain", lambda t, lengths, *a, **k: (seen.append(lengths), draw(t, lengths, *a, **k))[1])
    words = _words(_render(material="beam", unit="天", focus="第1段", items=_items(*values)))
    (lengths,), n = seen, len(values)
    assert [v / lengths[0] for v in lengths] == pytest.approx([v / values[0] for v in values])
    assert [w.text for w in words] == [t for i, v in enumerate(values, 1) for t in (f"{v} 天", f"第{i}段")]
    assert [w.get("fill") for w in words].count(STYLE["palette"]["accent"]) == 1
    spans = sorted((float(w.get("x")) - text_width(w.text, float(w.get("font-size")), bold=True) / 2, float(w.get("x")) + text_width(w.text, float(w.get("font-size")), bold=True) / 2) for w in words[::2])
    assert len(spans) == n and spans[0][0] >= 40 and spans[-1][1] <= 1240 and all(a[1] < b[0] for a, b in zip(spans, spans[1:]))


def test_fit_goes_in_as_far_as_its_number(monkeypatch: pytest.MonkeyPatch) -> None:
    seen, draw = [], tn.joint
    monkeypatch.setattr(tn, "joint", lambda t, share, **k: (seen.append((share, t.unit)), draw(t, share, **k)))
    words = _words(_render(material="fit", items=_items(5, 50, 100)))
    assert [s for s, _ in seen] == [0.05, 0.5, 1.0] and len({u for _, u in seen}) == 1
    assert [w.text for w in words] == ["5%", "第1段", "50%", "第2段", "100%", "第3段"]


@pytest.mark.parametrize(("count", "done"), [(1, 1), (7, 3), (36, 30), (31, 0), (60, 60)])
def test_as_many_pegs_as_asked(count: int, done: int, monkeypatch: pytest.MonkeyPatch) -> None:
    seen, draw = [], tn.pegs
    monkeypatch.setattr(tn, "pegs", lambda t, c, r, d, n, **k: (seen.append((c, r, d, n)), draw(t, c, r, d, n, **k), seen.append(t.bounds())))
    _render(material="pegs", count=count, done=done)
    (columns, rows, *numbers), (x, y, w, h) = seen
    assert numbers == [done, count] and columns * rows >= count
    assert x >= 39 and y >= 39 and x + w <= 1241 and y + h <= 661


@pytest.mark.parametrize("raw", [
    {"material": "beam"}, {"material": "beam", "items": _items(3)}, {"material": "beam", "items": _items(3, 0)}, {"material": "beam", "items": _items(99, 1)}, {"material": "beam", "items": _items(1, 1, 1, 1, 1, 1)},
    {"material": "beam", "items": _items(3, 2), "box": [0, 0, 500, 120]}, {"material": "beam", "items": [{"name": "一个长得没有办法放下去的名字还要更长一些", "value": 1}, {"name": "二", "value": 4}]},
    {"material": "fit"}, {"material": "fit", "items": _items(101)}, {"material": "fit", "items": _items(1, 2, 3, 4)}, {"material": "fit", "items": _items(5), "box": [0, 0, 100, 300]},
    {"material": "pegs"}, {"material": "pegs", "count": 0}, {"material": "pegs", "count": 61}, {"material": "pegs", "count": True}, {"material": "pegs", "count": 5, "done": 6}, {"material": "pegs", "count": 60, "box": [0, 0, 200, 120]},
])
def test_impossible_materials_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


# ---------------------------------------------------------------- exemplars and the case


def test_exemplars_are_complete() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_pages_are_flat_and_can_be_projected(page: Path) -> None:
    source = page.read_text("utf-8")
    root = ET.fromstring(source)
    assert len(source.encode()) <= 480_000
    assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 300
    assert not any(e.tag.removeprefix(SVG) in {"filter", "image", "clipPath", "radialGradient", "linearGradient"} for e in root.iter())
    assert all(float(t.get("font-size")) >= 22 for t in root.iter(f"{SVG}text"))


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
    board = {"deck": "tenon", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["严丝合缝", "声屿 Aria", "急诊分诊", "推到底以前，先对准", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help"])
def test_cover_titles_are_whole_and_clear_of_the_timber(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_tenon_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 560 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_paper_and_walnut() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors["bg"]) >= 4.5 for c in ("text", "muted", "accent"))
    assert contrast(colors["text"], colors["surface"]) >= 7 and contrast("#F6EDDC", tn.WALNUT) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["九个人的分工与协作", "两个系统的对接与联调", "木匠师傅的榫卯课", "跨部门交接怎么不掉球"])
def test_recommended_for_parts_that_have_to_fit(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "tenon"


def test_does_not_push_others_aside() -> None:
    assert style_registry.flagships()[38] == "tenon"
    for topic, first in (("旧书装帧铺的一年", "marble"), ("一船货的出海记账", "surge"), ("一窑青花瓷", "porcelain"), ("森林与湿地的一年", "qinglv"), ("一栋老楼的用电账本", "cutaway"), ("珠宝工坊的一年", "nacre"), ("预算构成与募资进度", "glass"), ("跨部门协作怎么提速", "metro")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "tenon" not in _rank(**facts)[:5]
