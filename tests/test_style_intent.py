"""M12 PR E: content-driven style recommendation and per-slide design intent."""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest

import content_analyze
import engine
import style_recommend
import style_samples
import validate
import visual_review
from test_visual_review import BASE_STORYBOARD, _make_deck, _make_payload, _make_slide_scores

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals" / "cases"

# The flagship each eval case was hand-styled with in the pre-M12 baseline.
BASELINE_STYLE = {
    "ops-review": "swiss-data",
    "essay": "editorial-magazine",
    "training": "clear-manual",  # keynote-apple until M14 added a style made for training
    "launch": "cn-launch-stage",
    "case-study": "editorial-magazine",
    "meeting-notes": "swiss-data",
}


def _case_deck(tmp_path: Path, case: str) -> Path:
    deck = tmp_path / case
    (deck / "sources").mkdir(parents=True)
    shutil.copy(EVALS / case / "input.md", deck / "sources" / "input.md")
    brief = json.loads((EVALS / case / "case.json").read_text(encoding="utf-8"))["brief"]
    (deck / "brief.json").write_text(json.dumps(brief, ensure_ascii=False), encoding="utf-8")
    cmap = content_analyze.build_content_map(deck, brief)
    (deck / "content_map.json").write_text(json.dumps(cmap, ensure_ascii=False), encoding="utf-8")
    return deck


# ---------------------------------------------------------------- style recommendation


@pytest.mark.parametrize("case, expected", sorted(BASELINE_STYLE.items()))
def test_recommendation_matches_baseline_choice(tmp_path: Path, case: str, expected: str) -> None:
    scores = style_recommend.recommend_for_deck(_case_deck(tmp_path, case))
    assert scores[0].preset == expected
    assert scores[0].reasons, "the winner must come with reasons"
    assert scores[0].score > scores[1].score


def test_recommendation_signals_move_the_ranking() -> None:
    facts = style_recommend.Facts(purpose="keynote", data_density=2.0, quote_ratio=0.2)
    assert style_recommend.recommend(facts)[0].preset == "editorial-magazine"
    dense = style_recommend.Facts(purpose="keynote", data_density=80.0, tone_text="数据说话")
    assert style_recommend.recommend(dense)[0].preset == "swiss-data"
    reading = style_recommend.recommend(style_recommend.Facts(purpose="product-launch", delivery="reading"))
    assert [s.preset for s in reading][-1] != "swiss-data"
    assert any("阅读型交付" in r for r in next(s for s in reading if s.preset == "cn-launch-stage").reasons)


def test_recommendation_without_inputs_is_stable() -> None:
    scores = style_recommend.recommend(style_recommend.facts_from(None, None))
    assert [s.preset for s in scores] == list(style_recommend.FLAGSHIPS)
    assert all(s.score == 0 for s in scores)


def test_rules_only_reference_flagships() -> None:
    for rule in style_recommend.RULES:
        assert set(rule.deltas) <= set(style_recommend.FLAGSHIPS), rule.signal


def test_recommend_md_matches_rule_table() -> None:
    doc = (ROOT / "skill/deck-designer/references/style-presets/recommend.md").read_text(encoding="utf-8")
    assert style_recommend.weight_table() in doc


def test_style_samples_default_to_recommended_top3(tmp_path: Path) -> None:
    deck = _case_deck(tmp_path, "essay")
    result = style_samples.generate_style_samples(deck)
    slugs = [c["slug"] for c in result["candidates"]]
    assert slugs[0] == "editorial-magazine" and len(slugs) == 3
    assert [c["recommendation"]["rank"] for c in result["candidates"]] == [1, 2, 3]
    manifest = json.loads((deck / "style_samples" / "candidates.json").read_text(encoding="utf-8"))
    assert len(manifest["recommendation"]) == len(style_recommend.FLAGSHIPS)
    html = (deck / "style_samples" / "index.html").read_text(encoding="utf-8")
    assert "★ 按内容推荐" in html and "引语占比" in html


def test_style_samples_without_brief_keep_default_triplet(tmp_path: Path) -> None:
    deck = tmp_path / "bare"
    deck.mkdir()
    (deck / "outline.md").write_text("# 标题\n\n## 01 封面\n\n- 角色：cover\n", encoding="utf-8")
    result = style_samples.generate_style_samples(deck)
    assert [c["slug"] for c in result["candidates"]] == list(style_samples.DEFAULT_PRESETS)
    assert all("recommendation" not in c for c in result["candidates"])


def test_explicit_presets_override_recommendation(tmp_path: Path) -> None:
    deck = _case_deck(tmp_path, "essay")
    result = style_samples.generate_style_samples(deck, candidates="swiss-data")
    assert [c["slug"] for c in result["candidates"]] == ["swiss-data"]


def test_style_samples_recommend_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    deck = _case_deck(tmp_path, "ops-review")
    assert style_samples.main([str(deck), "--recommend", "--json"]) == 0
    ranking = json.loads(capsys.readouterr().out)
    assert ranking[0]["preset"] == "swiss-data" and ranking[0]["summary"]
    assert not (deck / "style_samples").exists(), "--recommend must not generate samples"


# ---------------------------------------------------------------- design intent: schema + validate + brief


def _intent_slide(**intent) -> dict:
    slide = copy.deepcopy(BASE_STORYBOARD["slides"][1])
    slide["copy"] = {"headline": "第二页核心观点", "hero": "68%"}
    slide["design_intent"] = {
        "focal": "68%",
        "feeling": "震撼",
        "reading_path": "hero→headline→support",
        "whitespace": "generous",
        **intent,
    }
    return slide


def _board(slide: dict) -> dict:
    board = copy.deepcopy(BASE_STORYBOARD)
    board["slides"][1] = slide
    return board


def test_design_intent_schema_and_density_rule() -> None:
    assert validate.validate_data("storyboard", _board(_intent_slide())).errors == []
    bad_feeling = validate.validate_data("storyboard", _board(_intent_slide(feeling="酷")))
    assert bad_feeling.errors
    bad_path = validate.validate_data("storyboard", _board(_intent_slide(reading_path="hero")))
    assert bad_path.errors
    dense = _intent_slide(whitespace="generous")
    dense["density"] = "dense"
    result = validate.validate_data("storyboard", _board(dense))
    assert any("contradicts density" in e for e in result.errors)


def test_design_intent_focal_should_be_hero() -> None:
    result = validate.validate_data("storyboard", _board(_intent_slide(focal="一张产品图")))
    assert result.errors == []
    assert any("design_intent.focal" in w for w in result.warnings)


def test_authoring_brief_lists_intent_and_means() -> None:
    text = "\n".join(engine._copy_spec_lines(_intent_slide()))
    assert "**震撼**" in text and "hero→headline→support" in text
    assert engine.FEELING_MEANS["震撼"] in text


def test_every_feeling_has_means_and_is_documented() -> None:
    schema = json.loads((ROOT / "skill/deck-designer/schemas/storyboard.schema.json").read_text(encoding="utf-8"))
    feelings = schema["$defs"]["slide"]["properties"]["design_intent"]["properties"]["feeling"]["enum"]
    assert set(feelings) == set(engine.FEELING_MEANS)
    rules = (ROOT / "skill/deck-designer/references/design-rules.md").read_text(encoding="utf-8")
    for feeling, means in engine.FEELING_MEANS.items():
        assert f"| {feeling} | {means} |" in rules


# ---------------------------------------------------------------- design intent: review


def _intent_deck(tmp_path: Path) -> Path:
    return _make_deck(tmp_path, storyboard=_board(_intent_slide()))


def test_packet_shows_intent_and_template_asks_for_it(tmp_path: Path) -> None:
    deck = _intent_deck(tmp_path)
    res = visual_review.build_review_packet(deck)
    assert res.ok
    packet = res.packet_md.read_text(encoding="utf-8")
    assert "设计意图" in packet and "「震撼」" in packet
    template = json.loads(res.template_json.read_text(encoding="utf-8"))
    assert "intent" in template["slides"]["02_detail"]
    assert "intent" not in template["slides"]["01_cover"]


def _record(tmp_path: Path, deck: Path, detail: dict) -> visual_review.RecordResult:
    payload = _make_payload({"01_cover": _make_slide_scores(5), "02_detail": detail})
    scores_file = tmp_path / "scores.json"
    scores_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return visual_review.record_review(deck, scores_file)


def test_record_requires_intent_check_when_declared(tmp_path: Path) -> None:
    deck = _intent_deck(tmp_path)
    res = _record(tmp_path, deck, _make_slide_scores(5))
    assert not res.ok and any("add intent.met" in e for e in res.errors)


@pytest.mark.parametrize("met, focal, ok", [(True, 5, True), (False, 4, False), (False, 3, True)])
def test_unmet_intent_caps_focal_hierarchy(tmp_path: Path, met: bool, focal: int, ok: bool) -> None:
    deck = _intent_deck(tmp_path)
    scores = {spec.key: 5 for spec in visual_review.DIMENSIONS}
    scores["focal_hierarchy"] = focal
    detail = _make_slide_scores(scores)
    detail["intent"] = {"met": met, "observation": "68% 用 160px 独占左半屏，周围留白约 45%，一眼先看到它。"}
    res = _record(tmp_path, deck, detail)
    assert res.ok is ok, res.errors
    if not ok:
        assert any("intent.met is false" in e for e in res.errors)


@pytest.mark.parametrize("conveyed, image, ok", [(True, 5, True), (False, 4, False), (False, 3, True), (None, 3, False)])
def test_picture_that_does_not_say_its_idea_caps_image_score(
    tmp_path: Path, conveyed: bool | None, image: int, ok: bool
) -> None:
    deck = _intent_deck(tmp_path)
    board = json.loads((deck / "storyboard.json").read_text(encoding="utf-8"))
    slide = next(s for s in board["slides"] if s["id"] == "02_detail")
    slide["design_intent"]["visual_idea"] = {"meaning": "少数拖累整体", "image": "线网被压塌", "why": "塌处就是那几家"}
    (deck / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), encoding="utf-8")
    packet = visual_review.build_review_packet(deck)
    assert "少数拖累整体" in packet.packet_md.read_text(encoding="utf-8")
    template = json.loads(packet.template_json.read_text(encoding="utf-8"))
    assert template["slides"]["02_detail"]["intent"]["idea_conveyed"] is False

    detail = _make_slide_scores({**{spec.key: 5 for spec in visual_review.DIMENSIONS}, "image_integration": image})
    detail["intent"] = {"met": True, "observation": "线网在右侧三分之一处明显塌陷，其余线条跟着下沉。"}
    if conveyed is not None:
        detail["intent"]["idea_conveyed"] = conveyed
    res = _record(tmp_path, deck, detail)
    assert res.ok is ok, res.errors
    if ok:
        record = json.loads((deck / "validation" / "visual_review.json").read_text(encoding="utf-8"))
        assert record["rounds"][-1]["slides"]["02_detail"]["intent"]["idea_conveyed"] is conveyed


def test_intent_placeholder_rejected(tmp_path: Path) -> None:
    deck = _intent_deck(tmp_path)
    detail = _make_slide_scores(4)
    detail["intent"] = {"met": True, "observation": "TODO: 写出事实"}
    res = _record(tmp_path, deck, detail)
    assert not res.ok and any("intent.observation" in e for e in res.errors)


def test_recorded_round_keeps_intent(tmp_path: Path) -> None:
    deck = _intent_deck(tmp_path)
    detail = _make_slide_scores(4)
    detail["intent"] = {"met": True, "observation": "68% 是全页最大元素，留白充足，达成震撼感。"}
    res = _record(tmp_path, deck, detail)
    assert res.ok, res.errors
    record = json.loads((deck / "validation" / "visual_review.json").read_text(encoding="utf-8"))
    last = record["rounds"][-1]["slides"]["02_detail"]
    assert last["intent"]["met"] is True
