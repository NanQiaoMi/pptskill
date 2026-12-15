from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

import visual_review

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "skill" / "deck-designer" / "scripts" / "visual_review.py"

BASE_STYLE = {
    "name": "暖色编辑",
    "preset": "warm-editorial",
    "engine": {"visual_style": "editorial", "mode": "narrative"},
    "palette": {
        "bg": "#F6F1EA",
        "text": "#1E1B18",
        "muted": "#635B54",
        "accent": "#B84A27",
        "surface": "#FFFDF9",
        "border": "#DFD7CC",
    },
    "type": {
        "latin": "Georgia",
        "cjk": "SimSun",
        "scale": 1.36,
        "body_px": 26,
    },
    "shape_language": "衬线大字、细分隔线、无圆角、无阴影",
    "image_direction": "暖调胶片质感静物摄影",
    "motion_language": "claude",
    "reference_images": [],
}

BASE_STORYBOARD = {
    "deck": "unit-test-deck",
    "canvas": "ppt169",
    "language": "zh-CN",
    "motion_language": "claude",
    "slides": [
        {
            "id": "01_cover",
            "role": "cover",
            "archetype": "cover-hero",
            "message": "第一页核心观点",
            "content": {"headline": "封面主标题", "subtitle": "副标题说明"},
            "hierarchy": ["headline", "subtitle"],
            "density": "anchor",
            "images": [],
            "motion": {
                "units": [
                    {"id": "headline", "role": "hero"},
                    {"id": "subtitle", "role": "secondary"},
                ],
                "transition": "default",
            },
        },
        {
            "id": "02_detail",
            "role": "content",
            "archetype": "split-media",
            "message": "第二页核心观点",
            "content": {"headline": "68%", "support": "具体数据支撑说明"},
            "hierarchy": ["headline", "support"],
            "density": "breathing",
            "images": [
                {
                    "id": "photo-1",
                    "role": "split-editorial-photo",
                    "aspect": "3:4",
                    "path": "images/photo-1.png",
                }
            ],
            "motion": {
                "units": [
                    {"id": "headline", "role": "hero"},
                    {"id": "support", "role": "secondary"},
                ],
                "transition": "default",
            },
        },
    ],
}


def _make_png(path: Path, size: tuple[int, int] = (320, 180), color: tuple[int, int, int] = (240, 235, 225)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format="PNG")
    return path


def _make_deck(
    tmp_path: Path,
    *,
    with_snapshots: bool = True,
    style: dict | None = BASE_STYLE,
    storyboard: dict | None = BASE_STORYBOARD,
    png_size: tuple[int, int] = (320, 180),
) -> Path:
    deck = tmp_path / "demo-deck"
    deck.mkdir(parents=True, exist_ok=True)
    if storyboard is not None:
        (deck / "storyboard.json").write_text(
            json.dumps(storyboard, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    if style is not None:
        (deck / "style.json").write_text(
            json.dumps(style, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    if with_snapshots:
        snaps = deck / "snapshots"
        snaps.mkdir(parents=True, exist_ok=True)
        _make_png(snaps / "01_cover.png", size=png_size, color=(246, 241, 234))
        _make_png(snaps / "02_detail.png", size=png_size, color=(238, 232, 224))
    return deck


def _make_slide_scores(
    score_map: int | dict[str, int] = 4,
    *,
    overall_note: str = "整体构图克制，层级清晰且无模板套框感。",
    rework: list[dict] | None = None,
) -> dict:
    scores = {}
    for spec in visual_review.DIMENSIONS:
        val = score_map if isinstance(score_map, int) else score_map[spec.key]
        scores[spec.key] = {
            "score": val,
            "observation": f"观察到 {spec.zh_name} 表现为：左上标题与正文左缘对齐于 x=80，比例稳定。",
        }
    return {
        "scores": scores,
        "overall_note": overall_note,
        "rework": list(rework) if rework is not None else [],
    }


def _make_payload(slide_entries: dict[str, dict], *, notes: str = "单元测试评审") -> dict:
    return {
        "reviewer": "test-agent",
        "notes": notes,
        "slides": slide_entries,
    }


def _run_cli(*args: str | Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *(str(a) for a in args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


# ---------------------------------------------------------------------------
# Packet generation tests
# ---------------------------------------------------------------------------


def test_packet_requires_snapshots(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path, with_snapshots=False)
    res = visual_review.build_review_packet(deck)
    assert not res.ok
    assert any("snapshot" in err.lower() for err in res.errors)

    proc = _run_cli("packet", deck)
    assert proc.returncode == 1
    assert "snapshot" in proc.stderr.lower()


def test_packet_without_exemplars_builds_solo_images_strip_and_markdown(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path, png_size=(320, 180))
    empty_exemplars = tmp_path / "no_exemplars"
    empty_exemplars.mkdir()

    res = visual_review.build_review_packet(deck, exemplars_dir=empty_exemplars)
    assert res.ok
    assert res.exemplars_matched == 0
    assert res.packet_md and res.packet_md.is_file()
    assert res.thumbnail_strip and res.thumbnail_strip.is_file()
    assert res.template_json and res.template_json.is_file()
    assert len(res.slide_images) == 2

    # Solo slide PNG should preserve width=320 and add 40px header
    with Image.open(deck / "validation" / "review_packet" / "01_cover.png") as img:
        assert img.size == (320, 220)

    # 25% strip for two 320x180 slides -> thumbnails 80x45 side-by-side
    with Image.open(res.thumbnail_strip) as strip:
        assert strip.width > 160
        assert strip.height > 80

    md_text = res.packet_md.read_text(encoding="utf-8")
    assert "01_cover" in md_text
    assert "02_detail" in md_text
    assert "cover-hero" in md_text
    assert "split-media" in md_text
    assert "第一页核心观点" in md_text
    assert "暖色编辑" in md_text
    assert "focal_hierarchy" in md_text
    assert "SaaS 仪表盘感" in md_text

    # Template JSON should list both slides and all 8 dimensions
    tpl = json.loads(res.template_json.read_text(encoding="utf-8"))
    assert set(tpl["slides"].keys()) == {"01_cover", "02_detail"}
    assert set(tpl["slides"]["01_cover"]["scores"].keys()) == set(visual_review.DIMENSION_KEYS)


def test_packet_with_exemplars_and_dna_doc(tmp_path: Path) -> None:
    dna_file = tmp_path / "warm-editorial-dna.md"
    dna_file.write_text(
        "# Warm Editorial DNA\n\n"
        "## 禁止清单 (Forbidden)\n"
        "- 禁止卡片套卡片与圆角药丸标签\n"
        "- 禁止重投影与霓虹渐变\n\n"
        "## 标志性手法 (Signature Moves)\n"
        "- 1px 细编辑分割线贯穿版面\n"
        "- 衬线大数字配合宽裕不对称留白\n",
        encoding="utf-8",
    )
    style = copy.deepcopy(BASE_STYLE)
    style["dna_doc"] = str(dna_file)
    deck = _make_deck(tmp_path, style=style, png_size=(320, 180))

    exemplars_dir = tmp_path / "exemplars"
    _make_png(
        exemplars_dir / "warm-editorial" / "cover-hero.png",
        size=(320, 180),
        color=(210, 195, 175),
    )

    res = visual_review.build_review_packet(deck, exemplars_dir=exemplars_dir)
    assert res.ok
    assert res.exemplars_matched == 1

    # 01_cover has matching exemplar -> side-by-side width = 320 + 24 + 320 = 664
    with Image.open(deck / "validation" / "review_packet" / "01_cover.png") as cmp_img:
        assert cmp_img.size == (664, 220)

    # 02_detail has no exemplar -> solo width = 320
    with Image.open(deck / "validation" / "review_packet" / "02_detail.png") as solo_img:
        assert solo_img.size == (320, 220)

    md_text = res.packet_md.read_text(encoding="utf-8")
    assert "禁止卡片套卡片与圆角药丸标签" in md_text
    assert "1px 细编辑分割线贯穿版面" in md_text
    assert "warm-editorial/cover-hero" in md_text


def test_packet_tolerates_missing_dna_doc_and_missing_style(tmp_path: Path) -> None:
    style = copy.deepcopy(BASE_STYLE)
    style["dna_doc"] = "references/nonexistent-dna.md"
    deck1 = _make_deck(tmp_path / "case1", style=style)
    res1 = visual_review.build_review_packet(deck1, exemplars_dir=tmp_path / "empty")
    assert res1.ok
    assert "not found" in res1.packet_md.read_text(encoding="utf-8")

    deck2 = _make_deck(tmp_path / "case2", style=None)
    res2 = visual_review.build_review_packet(deck2, exemplars_dir=tmp_path / "empty")
    assert res2.ok
    assert "未找到 `style.json`" in res2.packet_md.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Record validation error tests
# ---------------------------------------------------------------------------


def test_record_rejects_missing_or_placeholder_observation(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path)
    payload = _make_payload(
        {
            "01_cover": _make_slide_scores(4),
            "02_detail": _make_slide_scores(4),
        }
    )
    # Missing observation key
    del payload["slides"]["01_cover"]["scores"]["focal_hierarchy"]["observation"]
    # Blank/TODO observation
    payload["slides"]["02_detail"]["scores"]["color_restraint"]["observation"] = "TODO: fill later"

    scores_file = tmp_path / "bad_obs.json"
    scores_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    res = visual_review.record_review(deck, scores_file)
    assert not res.ok
    joined = "\n".join(res.errors)
    assert "observation" in joined
    assert not (deck / "validation" / "visual_review.json").exists()


@pytest.mark.parametrize("bad_score", [0, 6, -1, 3.5, True, "4"])
def test_record_rejects_out_of_range_or_non_int_score(tmp_path: Path, bad_score: object) -> None:
    deck = _make_deck(tmp_path)
    payload = _make_payload(
        {
            "01_cover": _make_slide_scores(4),
            "02_detail": _make_slide_scores(4),
        }
    )
    payload["slides"]["01_cover"]["scores"]["grid_alignment"]["score"] = bad_score
    scores_file = tmp_path / "bad_score.json"
    scores_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    res = visual_review.record_review(deck, scores_file)
    assert not res.ok
    assert res.errors


def test_record_rejects_unknown_and_missing_slides(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path)
    payload = _make_payload(
        {
            "01_cover": _make_slide_scores(4),
            "99_ghost": _make_slide_scores(4),
        }
    )
    scores_file = tmp_path / "unknown_slide.json"
    scores_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    res = visual_review.record_review(deck, scores_file)
    assert not res.ok
    joined = "\n".join(res.errors)
    assert "unknown slide id '99_ghost'" in joined
    assert "missing review entry for slide '02_detail'" in joined


def test_record_rejects_invalid_owning_layer(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path)
    payload = _make_payload(
        {
            "01_cover": _make_slide_scores(
                3,
                rework=[{"owning_layer": "vendor", "action": "不要碰 vendor"}],
            ),
            "02_detail": _make_slide_scores(4),
        }
    )
    scores_file = tmp_path / "bad_layer.json"
    scores_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    res = visual_review.record_review(deck, scores_file)
    assert not res.ok
    assert any("owning_layer" in err for err in res.errors)


# ---------------------------------------------------------------------------
# Threshold logic, round history, and check CLI exit codes
# ---------------------------------------------------------------------------


def test_threshold_fails_when_any_dimension_below_3_even_if_avg_high(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path)
    # 7 dims at 5 + 1 dim at 2 -> avg = 37/8 = 4.625 (>= 4.0), deck_avg = 4.81 (>= 4.2),
    # MUST FAIL because style_consistency = 2 < 3!
    scores_01 = {k: 5 for k in visual_review.DIMENSION_KEYS}
    scores_01["style_consistency"] = 2

    payload = _make_payload(
        {
            "01_cover": _make_slide_scores(
                scores_01,
                rework=[
                    {
                        "owning_layer": "style",
                        "dimension": "style_consistency",
                        "action": "移除卡片套卡片与药丸徽章，回归细分割线编辑语言。",
                    }
                ],
            ),
            "02_detail": _make_slide_scores(5),
        }
    )
    scores_file = tmp_path / "min_dim_fail.json"
    scores_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    rec = visual_review.record_review(deck, scores_file)
    assert rec.ok
    assert rec.evaluation is not None
    assert not rec.evaluation["passed"]
    assert rec.evaluation["deck_avg"] >= 4.2
    assert "style" in rec.evaluation["failing_by_layer"]
    assert rec.evaluation["failing_by_layer"]["style"][0]["slide_id"] == "01_cover"

    proc = _run_cli("check", deck)
    assert proc.returncode == 1
    assert "FAIL" in proc.stdout
    assert "[style]" in proc.stdout


def test_threshold_fails_when_deck_avg_below_4_2_even_if_all_pages_pass(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path)
    # Both pages score all 4s -> page_avg=4.0 (>=4.0), min=4 (>=3), but deck_avg=4.0 < 4.2 -> FAIL
    payload = _make_payload(
        {
            "01_cover": _make_slide_scores(4),
            "02_detail": _make_slide_scores(4),
        }
    )
    scores_file = tmp_path / "deck_avg_fail.json"
    scores_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    rec = visual_review.record_review(deck, scores_file)
    assert rec.ok
    passed, ev, _ = visual_review.check_review(deck)
    assert not passed
    assert ev["passing_slides"] == 2
    assert ev["failing_slides"] == 0
    assert ev["deck_avg"] == 4.0
    assert any("deck_avg" in r for r in ev["reasons"])
    # Fallback layer inference populates actionable items even when rework=[]
    assert ev["failing_by_layer"]


def test_threshold_passes_exact_boundary_and_keeps_round_history(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path)

    # Round 1: FAIL (page 1 avg=3.5, page 2 avg=3.75)
    r1_scores = {k: 4 for k in visual_review.DIMENSION_KEYS}
    r1_scores["whitespace_breathing"] = 2
    r1_scores["typography_craft"] = 2
    r1_payload = _make_payload(
        {
            "01_cover": _make_slide_scores(
                r1_scores,
                rework=[
                    {
                        "owning_layer": "authoring",
                        "dimension": "whitespace_breathing",
                        "action": "加大标题下方留白至 48px 并精简副标题行宽。",
                    }
                ],
            ),
            "02_detail": _make_slide_scores(
                {**{k: 4 for k in visual_review.DIMENSION_KEYS}, "image_integration": 2},
                rework=[
                    {
                        "owning_layer": "image",
                        "dimension": "image_integration",
                        "action": "重做配图边缘羽化并统一暖纸色调。",
                    }
                ],
            ),
        },
        notes="第一轮评审发现留白与图像融合短板",
    )
    r1_file = tmp_path / "r1.json"
    r1_file.write_text(json.dumps(r1_payload, ensure_ascii=False), encoding="utf-8")
    rec1 = _run_cli("record", deck, "--input", r1_file)
    assert rec1.returncode == 0

    chk1 = _run_cli("check", deck)
    assert chk1.returncode == 1
    assert "FAIL" in chk1.stdout
    assert "[authoring]" in chk1.stdout
    assert "[image]" in chk1.stdout

    # Round 2: PASS at exact boundary!
    # Slide 1: all 4s -> avg = 4.0 (exact page_avg threshold)
    # Slide 2: four 4s + four 5s -> avg = 4.5 -> deck_avg = 4.25 (>= 4.2)
    r2_s2 = {k: (5 if i < 4 else 4) for i, k in enumerate(visual_review.DIMENSION_KEYS)}
    r2_payload = _make_payload(
        {
            "01_cover": _make_slide_scores(4),
            "02_detail": _make_slide_scores(
                r2_s2,
                overall_note="68% 超大衬线数字与暖光书桌羽化图形成强烈杂志级张力，经得起专业评审。",
            ),
        },
        notes="第二轮返工后达标",
    )
    r2_file = tmp_path / "r2.json"
    r2_file.write_text(json.dumps(r2_payload, ensure_ascii=False), encoding="utf-8")
    rec2 = _run_cli("record", deck, "--input", r2_file)
    assert rec2.returncode == 0

    # History must keep both rounds with round numbers & timestamps
    stored = json.loads((deck / "validation" / "visual_review.json").read_text(encoding="utf-8"))
    assert len(stored["rounds"]) == 2
    assert stored["rounds"][0]["round"] == 1
    assert stored["rounds"][1]["round"] == 2
    assert stored["rounds"][0]["timestamp"].endswith("Z")
    assert stored["rounds"][1]["timestamp"].endswith("Z")
    assert stored["rounds"][0]["summary"]["status"] == "FAIL"
    assert stored["rounds"][1]["summary"]["status"] == "PASS"

    # Latest round check exits 0 and writes qa-report.md-compatible Markdown section
    md_out = deck / "validation" / "visual_review.md"
    chk2 = _run_cli("check", deck, "--md", md_out)
    assert chk2.returncode == 0
    assert "PASS" in chk2.stdout
    assert md_out.is_file()
    md_text = md_out.read_text(encoding="utf-8")
    assert "## Visual Review (Gate G4 — Round 2)" in md_text
    assert "### 3. Review Round History" in md_text
    assert "| 1 |" in md_text and "| 2 |" in md_text
    assert "视觉评审 **PASS**" in md_text

    # Inspecting --round 1 explicitly still returns FAIL (exit 1)
    chk_old = _run_cli("check", deck, "--round", "1")
    assert chk_old.returncode == 1
    assert "Round 1" in chk_old.stdout


def test_check_without_recorded_review_exits_1(tmp_path: Path) -> None:
    deck = _make_deck(tmp_path)
    proc = _run_cli("check", deck)
    assert proc.returncode == 1
    assert "FAIL" in proc.stdout


def test_web_article_scores_fixture_records_and_fails_honestly(tmp_path: Path) -> None:
    fixture = REPO_ROOT / "tests" / "fixtures" / "visual_review" / "web_article_scores.json"
    assert fixture.is_file()

    sample_storyboard = json.loads(
        (REPO_ROOT / "samples" / "web-article" / "storyboard.json").read_text(encoding="utf-8")
    )
    sample_style = json.loads(
        (REPO_ROOT / "samples" / "web-article" / "style.json").read_text(encoding="utf-8")
    )
    deck = tmp_path / "web-article-copy"
    deck.mkdir()
    (deck / "storyboard.json").write_text(
        json.dumps(sample_storyboard, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (deck / "style.json").write_text(
        json.dumps(sample_style, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    for slide in sample_storyboard["slides"]:
        _make_png(deck / "snapshots" / f"{slide['id']}.png")

    rec = visual_review.record_review(deck, fixture)
    assert rec.ok, rec.errors
    assert rec.round_number == 1

    passed, ev, _ = visual_review.check_review(deck)
    assert not passed
    assert ev["status"] == "FAIL"
    assert ev["deck_avg"] < 4.2
    assert "authoring" in ev["failing_by_layer"]
    assert "storyboard" in ev["failing_by_layer"]
    assert "style" in ev["failing_by_layer"]


def test_packet_renders_cjk_banner_with_cjk_font_not_tofu(tmp_path: Path) -> None:
    from PIL import ImageDraw, ImageFont

    font = visual_review._load_font(ImageFont, size=20)
    # Render two distinct CJK glyphs and verify their bitmaps differ (tofu boxes are identical)
    img_a = Image.new("L", (40, 40), 0)
    ImageDraw.Draw(img_a).text((4, 4), "发", fill=255, font=font)
    img_b = Image.new("L", (40, 40), 0)
    ImageDraw.Draw(img_b).text((4, 4), "布", fill=255, font=font)
    bytes_a = img_a.tobytes()
    bytes_b = img_b.tobytes()
    assert any(bytes_a) and any(bytes_b)
    assert bytes_a != bytes_b, "CJK characters rendered identically (tofu fallback detected)"

    cjk_sb = copy.deepcopy(BASE_STORYBOARD)
    cjk_sb["deck"] = "FlowOS 2027 发布会"
    deck = _make_deck(tmp_path, storyboard=cjk_sb, png_size=(320, 180))
    res = visual_review.build_review_packet(deck, exemplars_dir=tmp_path / "empty")
    assert res.ok, res.errors
    assert res.thumbnail_strip and res.thumbnail_strip.is_file()
    with Image.open(res.thumbnail_strip) as strip:
        # Top banner should contain bright rendered text pixels over dark header
        banner = strip.crop((0, 0, strip.width, 38)).convert("L")
        assert banner.getextrema()[1] > 180



_TOP_HEAVY_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 80 960 80">
    <text x="80" y="140" font-size="44" font-weight="700" fill="#111111">只占上半屏的内容页</text>
  </g>
  <g id="body" data-pptx-bounds="80 200 600 120">
    <text x="80" y="248" font-size="24" fill="#575753">下半屏是一整块没有意图的空洞。</text>
  </g>
</svg>
"""


@pytest.mark.parametrize("whitespace_score, ok", [(4, False), (3, True)])
def test_record_caps_whitespace_score_when_lint_finds_vertical_hole(
    tmp_path: Path, whitespace_score: int, ok: bool
) -> None:
    storyboard = copy.deepcopy(BASE_STORYBOARD)
    storyboard["slides"][1]["archetype"] = "three-pillar"
    deck = _make_deck(tmp_path, storyboard=storyboard)
    svg_dir = deck / "svg_output"
    svg_dir.mkdir()
    (svg_dir / "02_detail.svg").write_text(_TOP_HEAVY_SVG, encoding="utf-8")

    detail_scores = {spec.key: 5 for spec in visual_review.DIMENSIONS}
    detail_scores["whitespace_breathing"] = whitespace_score
    payload = _make_payload(
        {"01_cover": _make_slide_scores(5), "02_detail": _make_slide_scores(detail_scores)}
    )
    scores_file = tmp_path / "scores.json"
    scores_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    res = visual_review.record_review(deck, scores_file)
    assert res.ok is ok, res.errors
    if not ok:
        joined = "\n".join(res.errors)
        assert "02_detail" in joined and "CONTENT_VERTICAL_BALANCE" in joined
        assert "01_cover" not in joined
