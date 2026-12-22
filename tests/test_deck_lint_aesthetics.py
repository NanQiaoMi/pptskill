from __future__ import annotations

import json
from pathlib import Path

import pytest

import deck_lint

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLES_DIR = REPO_ROOT / "samples"

BASE_STYLE = {
    "preset": "swiss-minimal",
    "engine": {"visual_style": "swiss-minimal", "mode": "pyramid"},
    "palette": {
        "bg": "#FAFAF7",
        "text": "#111111",
        "muted": "#575753",
        "accent": "#E4572E",
    },
    "type": {
        "latin": "Segoe UI",
        "cjk": "Microsoft YaHei",
        "scale": 1.333,
        "body_px": 24,
    },
    "shape_language": "直角、细线、无阴影",
    "image_direction": "高对比黑白摄影，留出左侧文字区",
    "motion_language": "apple",
    "reference_images": [],
}

SVG_OPEN = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" '
    'lang="zh-CN" data-pptx-page-role="{role}" '
    'font-family="{font_family}">'
)

# ---------------------------------------------------------------------------
# Good-example fixtures (must pass with 0 errors and 0 warnings)
# ---------------------------------------------------------------------------

GOOD_BIG_STATEMENT_SVG = (
    SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
    + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="96 180 1080 180">
    <text x="96" y="290" font-size="72" font-weight="700" fill="#111111">少即是多。</text>
  </g>
  <g id="support" data-pptx-bounds="96 390 780 120">
    <line x1="96" y1="398" x2="184" y2="398" stroke="#E4572E" stroke-width="3"/>
    <text x="96" y="452" font-size="26" fill="#575753">把每一页留给一个不可替代的判断，让留白承担结构。</text>
  </g>
  <g id="page-footer" data-pptx-role="footer" data-pptx-bounds="96 656 1088 32">
    <text x="96" y="680" font-size="13" fill="#575753">年度设计原则</text>
    <text x="1184" y="680" font-size="13" text-anchor="end" fill="#575753">01 / 02</text>
  </g>
</svg>
"""
)

GOOD_EDITORIAL_SPLIT_SVG = (
    SVG_OPEN.format(role="content", font_family="Georgia, SimSun")
    + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#F6F1EA"/>
  <g id="headline" data-pptx-bounds="84 140 540 160">
    <text x="84" y="216" font-size="52" font-weight="700" fill="#1E1B18">一页备忘录</text>
    <text x="84" y="280" font-size="52" font-weight="700" fill="#1E1B18">胜过十场同步会</text>
  </g>
  <g id="body" data-pptx-bounds="84 340 540 180">
    <line x1="84" y1="348" x2="580" y2="348" stroke="#DFD7CC" stroke-width="1"/>
    <text x="84" y="402" font-size="22" fill="#575753">安静阅读十二分钟，比三十分钟口头打断</text>
    <text x="84" y="438" font-size="22" fill="#575753">沉淀出更清晰、可追溯的团队决策。</text>
  </g>
  <g id="visual" data-pptx-bounds="700 72 496 560">
    <image href="../images/editorial.png" x="700" y="72" width="496" height="560" preserveAspectRatio="xMidYMid slice"/>
  </g>
  <g id="page-number" data-pptx-role="footer" data-pptx-bounds="84 656 1112 32">
    <text x="1196" y="680" font-size="12" text-anchor="end" fill="#635B54">02 / 02</text>
  </g>
</svg>
"""
)


def _slide_capsule(
    slide_id: str,
    role: str,
    archetype: str,
    unit_ids: list[str],
    density: str = "breathing",
) -> dict:
    units = [
        {"id": uid, "role": "hero" if idx == 0 else "secondary"}
        for idx, uid in enumerate(unit_ids)
    ]
    return {
        "id": slide_id,
        "role": role,
        "archetype": archetype,
        "message": f"Slide {slide_id} message",
        "content": {"headline": f"Headline {slide_id}"},
        "hierarchy": unit_ids,
        "density": density,
        "images": [],
        "motion": {"units": units, "transition": "default"},
        "notes": f"Notes for {slide_id}.",
    }


def _build_deck(
    tmp_path: Path,
    svgs: dict[str, str],
    slides: list[dict],
    *,
    style: dict | None = None,
) -> Path:
    deck = tmp_path / "deck"
    (deck / "svg_output").mkdir(parents=True, exist_ok=True)
    style_data = style if style is not None else BASE_STYLE
    (deck / "style.json").write_text(
        json.dumps(style_data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    board = {
        "deck": "aesthetics-test",
        "canvas": "ppt169",
        "language": "zh-CN",
        "motion_language": "apple",
        "slides": slides,
    }
    (deck / "storyboard.json").write_text(
        json.dumps(board, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    for filename, svg_text in svgs.items():
        (deck / "svg_output" / filename).write_text(svg_text, encoding="utf-8")
    return deck


def _by_code(report: deck_lint.LintReport, code: str) -> list[deck_lint.LintFinding]:
    return [finding for finding in report.findings if finding.code == code]


# ---------------------------------------------------------------------------
# 1. Good examples pass cleanly
# ---------------------------------------------------------------------------


def test_good_statement_and_editorial_split_pass_cleanly(tmp_path: Path) -> None:
    slides = [
        _slide_capsule("01_statement", "content", "statement", ["headline", "support"], "anchor"),
        _slide_capsule("02_editorial", "content", "split-media", ["headline", "body", "visual"], "breathing"),
    ]
    deck = _build_deck(
        tmp_path,
        {
            "01_statement.svg": GOOD_BIG_STATEMENT_SVG,
            "02_editorial.svg": GOOD_EDITORIAL_SPLIT_SVG,
        },
        slides,
    )
    report = deck_lint.lint_deck(deck)
    assert report.ok, [f.to_dict() for f in report.findings]
    assert report.findings == [], [f.to_dict() for f in report.findings]


# ---------------------------------------------------------------------------
# 2. MIN_FONT_SIZE (caption, body, ancestor, transform scale, footer exemption)
# ---------------------------------------------------------------------------


def test_min_font_size_flags_small_caption_ancestor_and_scaled_text(tmp_path: Path) -> None:
    svg = (
        SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
        + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 100 900 90">
    <text x="80" y="164" font-size="44" font-weight="700" fill="#111111">字号检查示例</text>
  </g>
  <g id="small_ancestor" font-size="13" data-pptx-bounds="80 220 500 60">
    <text x="80" y="250" fill="#111111">继承自父组的十三像素小字</text>
  </g>
  <g id="scaled_group" transform="translate(80 310) scale(0.5)" data-pptx-bounds="80 300 400 60">
    <text x="0" y="30" font-size="24" fill="#111111">缩放后仅十二像素</text>
  </g>
  <g id="body_copy" data-pptx-bounds="80 400 860 80">
    <text x="80" y="440" font-size="18" fill="#111111">这是一段十八像素的正文句子，长度足够被识别为正文段落。</text>
  </g>
  <g id="page-footer" data-pptx-bounds="80 656 1120 32">
    <text x="1180" y="680" font-size="12" text-anchor="end" fill="#575753">01 / 01</text>
  </g>
</svg>
"""
    )
    deck = _build_deck(
        tmp_path,
        {"01_slide.svg": svg},
        [_slide_capsule("01_slide", "content", "statement", ["headline", "small_ancestor", "scaled_group", "body_copy"])],
    )
    report = deck_lint.lint_deck(deck)
    matches = _by_code(report, "MIN_FONT_SIZE")
    kinds = {f.details.get("kind") for f in matches}
    assert "below_caption_min" in kinds
    assert "below_body_min" in kinds
    assert "below_footer_min" not in kinds
    caption_finding = next(f for f in matches if f.details.get("kind") == "below_caption_min")
    assert caption_finding.details["min_size_px"] == pytest.approx(12.0, abs=0.1)
    assert caption_finding.details["count"] == 2
    assert all(f.severity == "warning" and f.owning_layer == "svg" for f in matches)


def test_min_font_size_flags_footer_below_12px(tmp_path: Path) -> None:
    svg = GOOD_BIG_STATEMENT_SVG.replace('font-size="13"', 'font-size="10"')
    deck = _build_deck(
        tmp_path,
        {"01_statement.svg": svg},
        [_slide_capsule("01_statement", "content", "statement", ["headline", "support"])],
    )
    report = deck_lint.lint_deck(deck)
    matches = _by_code(report, "MIN_FONT_SIZE")
    assert any(f.details.get("kind") == "below_footer_min" for f in matches)


# ---------------------------------------------------------------------------
# 3. TEXT_BLOCK_COUNT (> 6 warn, > 9 error)
# ---------------------------------------------------------------------------


def _grid_text_blocks_svg(count: int) -> str:
    groups = []
    for idx in range(count):
        col = idx % 3
        row = idx // 3
        x = 80 + col * 380
        y = 100 + row * 150
        groups.append(
            f'  <g id="b{idx}" data-pptx-bounds="{x} {y} 320 90">'
            f'<text x="{x}" y="{y + 40}" font-size="22" fill="#111111">独立模块 {idx + 1}</text>'
            f"</g>"
        )
    return (
        SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
        + '\n  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>\n'
        + "\n".join(groups)
        + "\n</svg>\n"
    )


def test_text_block_count_warns_above_6_and_errors_above_9(tmp_path: Path) -> None:
    deck_warn = _build_deck(
        tmp_path / "warn",
        {"01_busy.svg": _grid_text_blocks_svg(7)},
        [_slide_capsule("01_busy", "content", "grid", [f"b{i}" for i in range(7)], "dense")],
    )
    report_warn = deck_lint.lint_deck(deck_warn)
    warn_matches = _by_code(report_warn, "TEXT_BLOCK_COUNT")
    assert len(warn_matches) == 1
    assert warn_matches[0].severity == "warning"
    assert warn_matches[0].owning_layer == "svg"
    assert warn_matches[0].details["block_count"] == 7

    deck_err = _build_deck(
        tmp_path / "err",
        {"01_crowded.svg": _grid_text_blocks_svg(10)},
        [_slide_capsule("01_crowded", "content", "grid", [f"b{i}" for i in range(10)], "dense")],
    )
    report_err = deck_lint.lint_deck(deck_err)
    err_matches = _by_code(report_err, "TEXT_BLOCK_COUNT")
    assert len(err_matches) == 1
    assert err_matches[0].severity == "error"
    assert not report_err.ok


# ---------------------------------------------------------------------------
# 4. CARD_COUNT & NESTED_CARD
# ---------------------------------------------------------------------------


def test_card_count_flags_more_than_3_container_rects(tmp_path: Path) -> None:
    cards = []
    for idx in range(4):
        x = 80 + idx * 280
        cards.append(
            f'  <g id="c{idx}" data-pptx-bounds="{x} 240 250 220">'
            f'<rect x="{x}" y="240" width="250" height="220" rx="12" fill="#FFFFFF" stroke="#DFD7CC"/>'
            f'<text x="{x + 24}" y="320" font-size="24" fill="#111111">卡片 {idx + 1}</text>'
            f"</g>"
        )
    svg = (
        SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
        + '\n  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>\n'
        + '  <g id="headline" data-pptx-bounds="80 80 800 80"><text x="80" y="140" font-size="44" fill="#111111">四张卡片</text></g>\n'
        + "\n".join(cards)
        + "\n</svg>\n"
    )
    deck = _build_deck(
        tmp_path,
        {"01_cards.svg": svg},
        [_slide_capsule("01_cards", "content", "grid", ["headline", "c0", "c1", "c2", "c3"])],
    )
    report = deck_lint.lint_deck(deck)
    matches = _by_code(report, "CARD_COUNT")
    assert len(matches) == 1
    assert matches[0].severity == "warning"
    assert matches[0].details["card_count"] == 4


def test_nested_card_warns_at_depth_2_and_errors_at_depth_3(tmp_path: Path) -> None:
    svg_depth2 = (
        SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
        + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="outer" data-pptx-bounds="80 120 600 420">
    <rect x="80" y="120" width="600" height="420" rx="16" fill="#FFFFFF" stroke="#DFD7CC"/>
    <text x="112" y="176" font-size="28" fill="#111111">外层容器</text>
    <rect x="112" y="240" width="520" height="240" rx="12" fill="#F2F0EA" stroke="#DFD7CC"/>
    <text x="140" y="310" font-size="22" fill="#111111">第二层嵌套卡片</text>
  </g>
</svg>
"""
    )
    deck2 = _build_deck(
        tmp_path / "d2",
        {"01_d2.svg": svg_depth2},
        [_slide_capsule("01_d2", "content", "statement", ["outer"])],
    )
    report2 = deck_lint.lint_deck(deck2)
    m2 = _by_code(report2, "NESTED_CARD")
    assert len(m2) == 1
    assert m2[0].severity == "warning"
    assert m2[0].details["max_depth"] == 2

    svg_depth3 = svg_depth2.replace(
        "</g>",
        '    <rect x="140" y="340" width="440" height="110" rx="10" fill="#FFFFFF" stroke="#DFD7CC"/>\n'
        '    <text x="164" y="404" font-size="20" fill="#111111">第三层深嵌套卡片</text>\n'
        "  </g>",
    )
    deck3 = _build_deck(
        tmp_path / "d3",
        {"01_d3.svg": svg_depth3},
        [_slide_capsule("01_d3", "content", "statement", ["outer"])],
    )
    report3 = deck_lint.lint_deck(deck3)
    m3 = _by_code(report3, "NESTED_CARD")
    assert len(m3) == 1
    assert m3[0].severity == "error"
    assert m3[0].details["max_depth"] == 3
    assert not report3.ok


# ---------------------------------------------------------------------------
# 5. PILL_TAG_COUNT
# ---------------------------------------------------------------------------


def test_pill_tag_count_warns_above_2(tmp_path: Path) -> None:
    svg = (
        SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
        + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 120 800 80">
    <text x="80" y="180" font-size="44" fill="#111111">过多胶囊标签</text>
  </g>
  <g id="tags" data-pptx-bounds="80 260 600 60">
    <rect x="80" y="264" width="100" height="32" rx="16" fill="#E7E5DC"/>
    <text x="130" y="286" font-size="16" text-anchor="middle" fill="#111111">标签一</text>
    <rect x="196" y="264" width="100" height="32" rx="16" fill="#E7E5DC"/>
    <text x="246" y="286" font-size="16" text-anchor="middle" fill="#111111">标签二</text>
    <rect x="312" y="264" width="100" height="32" rx="16" fill="#E7E5DC"/>
    <text x="362" y="286" font-size="16" text-anchor="middle" fill="#111111">标签三</text>
  </g>
</svg>
"""
    )
    deck = _build_deck(
        tmp_path,
        {"01_pills.svg": svg},
        [_slide_capsule("01_pills", "content", "statement", ["headline", "tags"])],
    )
    report = deck_lint.lint_deck(deck)
    matches = _by_code(report, "PILL_TAG_COUNT")
    assert len(matches) == 1
    assert matches[0].severity == "warning"
    assert matches[0].details["pill_count"] == 3


# ---------------------------------------------------------------------------
# 6. KICKER_REPETITION
# ---------------------------------------------------------------------------


def test_kicker_repetition_warns_above_30_percent(tmp_path: Path) -> None:
    def slide_with_kicker(kicker: str | None) -> str:
        kicker_xml = (
            f'  <g id="kicker" data-pptx-bounds="80 72 420 34">'
            f'<text x="80" y="96" font-size="16" fill="#575753">{kicker}</text></g>\n'
            if kicker
            else ""
        )
        return (
            SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
            + '\n  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>\n'
            + kicker_xml
            + '  <g id="headline" data-pptx-bounds="80 180 900 100"><text x="80" y="250" font-size="48" fill="#111111">主题观点</text></g>\n'
            + "</svg>\n"
        )

    slides = [
        _slide_capsule("01_a", "content", "statement", ["kicker", "headline"]),
        _slide_capsule("02_b", "content", "big-kpi", ["kicker", "headline"]),
        _slide_capsule("03_c", "content", "split-media", ["headline"]),
        _slide_capsule("04_d", "ending", "closing-cta", ["headline"]),
    ]
    svgs = {
        "01_a.svg": slide_with_kicker("PRODUCT LAUNCH / 2027"),
        "02_b.svg": slide_with_kicker("THE COST OF FRAGMENTATION"),
        "03_c.svg": slide_with_kicker(None),
        "04_d.svg": slide_with_kicker(None),
    }
    deck = _build_deck(tmp_path, svgs, slides)
    report = deck_lint.lint_deck(deck)
    matches = _by_code(report, "KICKER_REPETITION")
    assert len(matches) == 1
    assert matches[0].severity == "warning"
    assert matches[0].slide_id is None
    assert matches[0].details["count"] == 2
    assert matches[0].details["ratio"] == pytest.approx(0.5)


# ---------------------------------------------------------------------------
# 7. WHITESPACE_RATIO
# ---------------------------------------------------------------------------


def test_whitespace_ratio_warns_when_coverage_exceeds_65_percent(tmp_path: Path) -> None:
    svg = (
        SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
        + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="panel" data-pptx-bounds="72 60 1136 580">
    <rect x="72" y="60" width="1136" height="580" rx="8" fill="#FFFFFF" stroke="#DFD7CC"/>
    <text x="110" y="160" font-size="44" fill="#111111">整页被大色块塞满</text>
  </g>
</svg>
"""
    )
    deck = _build_deck(
        tmp_path,
        {"01_full.svg": svg},
        [_slide_capsule("01_full", "content", "statement", ["panel"])],
    )
    report = deck_lint.lint_deck(deck)
    matches = _by_code(report, "WHITESPACE_RATIO")
    assert len(matches) == 1
    assert matches[0].severity == "warning"
    assert matches[0].details["coverage"] > 0.65


# ---------------------------------------------------------------------------
# 8. ARCHETYPE_DIVERSITY (consecutive structural similarity + < ceil(n/2))
# ---------------------------------------------------------------------------


def test_archetype_diversity_flags_consecutive_similar_svgs_and_low_variety(
    tmp_path: Path,
) -> None:
    def three_card_svg(title: str) -> str:
        return (
            SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
            + f"""
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 80 900 80"><text x="80" y="140" font-size="44" fill="#111111">{title}</text></g>
  <g id="c1" data-pptx-bounds="80 220 340 240"><rect x="80" y="220" width="340" height="240" rx="8" fill="#FFFFFF" stroke="#DFD7CC"/><text x="108" y="300" font-size="24" fill="#111111">栏一</text></g>
  <g id="c2" data-pptx-bounds="460 220 340 240"><rect x="460" y="220" width="340" height="240" rx="8" fill="#FFFFFF" stroke="#DFD7CC"/><text x="488" y="300" font-size="24" fill="#111111">栏二</text></g>
  <g id="c3" data-pptx-bounds="840 220 340 240"><rect x="840" y="220" width="340" height="240" rx="8" fill="#FFFFFF" stroke="#DFD7CC"/><text x="868" y="300" font-size="24" fill="#111111">栏三</text></g>
</svg>
"""
        )

    # 6 slides alternating only 2 archetypes (< ceil(6/2) = 3), with 3 consecutive identical 3-card SVGs
    slides = [
        _slide_capsule("01_s1", "content", "three-pillar", ["headline", "c1", "c2", "c3"]),
        _slide_capsule("02_s2", "content", "process-flow", ["headline", "c1", "c2", "c3"]),
        _slide_capsule("03_s3", "content", "three-pillar", ["headline", "c1", "c2", "c3"]),
        _slide_capsule("04_s4", "content", "process-flow", ["headline", "support"]),
        _slide_capsule("05_s5", "content", "three-pillar", ["headline", "support"]),
        _slide_capsule("06_s6", "content", "process-flow", ["headline", "support"]),
    ]
    svgs = {
        "01_s1.svg": three_card_svg("第一页"),
        "02_s2.svg": three_card_svg("第二页"),
        "03_s3.svg": three_card_svg("第三页"),
        "04_s4.svg": GOOD_BIG_STATEMENT_SVG,
        "05_s5.svg": GOOD_BIG_STATEMENT_SVG,
        "06_s6.svg": GOOD_BIG_STATEMENT_SVG,
    }
    deck = _build_deck(tmp_path, svgs, slides)
    report = deck_lint.lint_deck(deck)
    matches = _by_code(report, "ARCHETYPE_DIVERSITY")
    kinds = {f.details.get("kind") for f in matches}
    assert "low_distinct_archetypes" in kinds
    assert "consecutive_similar_structure" in kinds
    assert all(f.severity == "warning" and f.owning_layer == "storyboard" for f in matches)


# ---------------------------------------------------------------------------
# 9. FONT_ROLE_MISMATCH
# ---------------------------------------------------------------------------


def test_font_role_mismatch_checks_type_roles_and_tolerates_absence(tmp_path: Path) -> None:
    svg_off_font = GOOD_BIG_STATEMENT_SVG.replace(
        'font-size="26"', 'font-size="26" font-family="Comic Sans MS"'
    )
    # Without type.roles -> tolerated, no FONT_ROLE_MISMATCH
    deck_no_roles = _build_deck(
        tmp_path / "no-roles",
        {"01_statement.svg": svg_off_font},
        [_slide_capsule("01_statement", "content", "statement", ["headline", "support"])],
    )
    assert _by_code(deck_lint.lint_deck(deck_no_roles), "FONT_ROLE_MISMATCH") == []

    # With type.roles -> off-role font warns, on-role font passes
    style_with_roles = json.loads(json.dumps(BASE_STYLE))
    style_with_roles["type"]["roles"] = {
        "display": {"family": "Segoe UI", "fallback": ["Microsoft YaHei"]},
        "body": {"family": "Microsoft YaHei", "fallback": ["Segoe UI"]},
    }
    deck_bad = _build_deck(
        tmp_path / "bad-font",
        {"01_statement.svg": svg_off_font},
        [_slide_capsule("01_statement", "content", "statement", ["headline", "support"])],
        style=style_with_roles,
    )
    matches = _by_code(deck_lint.lint_deck(deck_bad), "FONT_ROLE_MISMATCH")
    assert len(matches) == 1
    assert matches[0].severity == "warning"
    assert "Comic Sans MS" in matches[0].details["mismatched_families"]

    deck_good = _build_deck(
        tmp_path / "good-font",
        {"01_statement.svg": GOOD_BIG_STATEMENT_SVG},
        [_slide_capsule("01_statement", "content", "statement", ["headline", "support"])],
        style=style_with_roles,
    )
    assert _by_code(deck_lint.lint_deck(deck_good), "FONT_ROLE_MISMATCH") == []


# ---------------------------------------------------------------------------
# 10. PROGRESS_BAR_DECOR (outside vs inside chart group)
# ---------------------------------------------------------------------------


def test_progress_bar_decor_flags_non_chart_bars_and_ignores_chart_group(
    tmp_path: Path,
) -> None:
    svg_decor_bar = (
        SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
        + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 120 800 80"><text x="80" y="180" font-size="44" fill="#111111">核心指标</text></g>
  <g id="metric_card" data-pptx-bounds="80 240 420 180">
    <rect x="80" y="240" width="420" height="180" rx="12" fill="#FFFFFF" stroke="#DFD7CC"/>
    <text x="112" y="300" font-size="28" fill="#111111">-74% 耗时</text>
    <rect x="112" y="348" width="320" height="12" rx="6" fill="#E7E5DC"/>
    <rect x="112" y="348" width="240" height="12" rx="6" fill="#E4572E"/>
  </g>
</svg>
"""
    )
    deck_bad = _build_deck(
        tmp_path / "bad-bar",
        {"01_bar.svg": svg_decor_bar},
        [_slide_capsule("01_bar", "content", "big-kpi", ["headline", "metric_card"])],
    )
    matches = _by_code(deck_lint.lint_deck(deck_bad), "PROGRESS_BAR_DECOR")
    assert len(matches) == 1
    assert matches[0].severity == "warning"
    assert matches[0].details["count"] == 1

    # Inside a chart group -> exempt
    svg_chart_bar = svg_decor_bar.replace('id="metric_card"', 'id="latency-chart"')
    deck_chart = _build_deck(
        tmp_path / "chart-bar",
        {"01_bar.svg": svg_chart_bar},
        [_slide_capsule("01_bar", "content", "big-kpi", ["headline", "latency-chart"])],
    )
    assert _by_code(deck_lint.lint_deck(deck_chart), "PROGRESS_BAR_DECOR") == []


# ---------------------------------------------------------------------------
# 11. style.json lint_overrides and forbidden integration
# ---------------------------------------------------------------------------


def test_style_forbidden_and_lint_overrides_adjust_thresholds(tmp_path: Path) -> None:
    svg_one_card = (
        SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
        + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="card1" data-pptx-bounds="80 180 480 200">
    <rect x="80" y="180" width="480" height="200" rx="12" fill="#FFFFFF" stroke="#DFD7CC"/>
    <text x="112" y="280" font-size="28" fill="#111111">单张卡片</text>
  </g>
</svg>
"""
    )
    style_forbid = json.loads(json.dumps(BASE_STYLE))
    style_forbid["forbidden"] = ["cards"]
    deck_forbid = _build_deck(
        tmp_path / "forbid",
        {"01_c.svg": svg_one_card},
        [_slide_capsule("01_c", "content", "statement", ["card1"])],
        style=style_forbid,
    )
    assert len(_by_code(deck_lint.lint_deck(deck_forbid), "CARD_COUNT")) == 1

    # Deck-level lint_overrides takes precedence over forbidden
    style_override = json.loads(json.dumps(style_forbid))
    style_override["lint_overrides"] = {"max_cards_per_slide": 2}
    deck_override = _build_deck(
        tmp_path / "override",
        {"01_c.svg": svg_one_card},
        [_slide_capsule("01_c", "content", "statement", ["card1"])],
        style=style_override,
    )
    assert _by_code(deck_lint.lint_deck(deck_override), "CARD_COUNT") == []


# ---------------------------------------------------------------------------
# 12. Calibration against shipped samples
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sample_name", "expected_codes"),
    [
        (
            "product-launch",
            {
                "MIN_FONT_SIZE",
                "TEXT_BLOCK_COUNT",
                "CARD_COUNT",
                "NESTED_CARD",
                "PILL_TAG_COUNT",
                "KICKER_REPETITION",
                "WHITESPACE_RATIO",
                "PROGRESS_BAR_DECOR",
            },
        ),
        ("web-article", {"MIN_FONT_SIZE"}),
        ("pdf-report", {"MIN_FONT_SIZE", "KICKER_REPETITION", "PROGRESS_BAR_DECOR"}),
    ],
)
def test_shipped_samples_lint_without_errors_and_surface_aesthetic_warnings(
    sample_name: str,
    expected_codes: set[str],
) -> None:
    report = deck_lint.lint_deck(SAMPLES_DIR / sample_name)
    assert report.ok, [f.to_dict() for f in report.findings if f.severity == "error"]
    assert report.summary["errors"] == 0
    assert report.summary["warnings"] >= 2
    found_codes = {finding.code for finding in report.findings}
    assert expected_codes.issubset(found_codes), (expected_codes - found_codes, found_codes)


# ---------------------------------------------------------------------------
# 13. M9-T9 refinements: caption floor, content-only block count, hairline
#     rows, chart id detection, and CONTENT_VERTICAL_BALANCE
# ---------------------------------------------------------------------------


def test_min_font_size_uses_caption_floor_for_header_decoration_and_caption_ids(
    tmp_path: Path,
) -> None:
    svg = (
        SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
        + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="masthead" data-pptx-role="header" data-pptx-bounds="84 44 1112 32">
    <text x="84" y="68" font-size="16" fill="#575753">一、同步会议的隐性税与组织成本</text>
  </g>
  <g id="headline" data-pptx-bounds="84 120 960 80">
    <text x="84" y="180" font-size="44" font-weight="700" fill="#111111">长图注与报眉不再误报正文下限</text>
  </g>
  <g id="body" data-pptx-bounds="84 240 600 220">
    <text x="84" y="300" font-size="24" fill="#111111">正常正文保持二十四像素以上阅读舒适度，并稳妥延展至画布下半部。</text>
    <text x="84" y="480" font-size="24" fill="#111111">底部锚点行让页面上下视觉均衡。</text>
  </g>
  <g id="photo-caption" data-pptx-bounds="84 540 500 32">
    <text x="84" y="564" font-size="16" fill="#575753">图 01 · 书面思考与安静案头纪实摄影说明</text>
  </g>
  <g id="data-source" data-pptx-bounds="620 540 520 32">
    <text x="620" y="564" font-size="16" fill="#575753">资料来源：2026 异步协作调研样本一千二百份</text>
  </g>
  <g id="credit-decor" data-pptx-role="decoration" data-pptx-bounds="84 590 500 30">
    <text x="84" y="612" font-size="16" fill="#575753">摄影署名：独立编辑部工作室现场记录</text>
  </g>
</svg>
"""
    )
    deck = _build_deck(
        tmp_path / "ok",
        {"01_cap.svg": svg},
        [_slide_capsule("01_cap", "content", "split-media", ["headline", "body", "photo-caption", "data-source"])],
    )
    report = deck_lint.lint_deck(deck)
    assert _by_code(report, "MIN_FONT_SIZE") == [], [f.to_dict() for f in report.findings]

    # Below 16px inside header/caption MUST still trigger below_caption_min
    svg_too_small = svg.replace('font-size="16"', 'font-size="14"', 1)
    deck_small = _build_deck(
        tmp_path / "small",
        {"01_cap.svg": svg_too_small},
        [_slide_capsule("01_cap", "content", "split-media", ["headline", "body", "photo-caption", "data-source"])],
    )
    matches = _by_code(deck_lint.lint_deck(deck_small), "MIN_FONT_SIZE")
    assert any(f.details.get("kind") == "below_caption_min" for f in matches)


def test_text_block_count_excludes_chrome_and_accepts_editorial_three_row_hairline_list(
    tmp_path: Path,
) -> None:
    svg = (
        SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
        + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="masthead" data-pptx-role="header" data-pptx-bounds="84 44 1112 32">
    <text x="84" y="68" font-size="16" fill="#575753">专题 · 异步写作</text>
    <text x="1196" y="68" font-size="16" text-anchor="end" fill="#575753">2026 春季刊</text>
  </g>
  <g id="headline" data-pptx-bounds="84 100 1112 72">
    <text x="84" y="152" font-size="44" font-weight="700" fill="#111111">三条编辑部写作准则</text>
  </g>
  <g id="row-1" data-pptx-bounds="84 216 1112 96">
    <text x="84" y="264" font-size="36" font-weight="700" fill="#E4572E">01</text>
    <text x="180" y="264" font-size="26" font-weight="700" fill="#111111">会前先写一页备忘录</text>
    <text x="720" y="264" font-size="24" fill="#575753">把背景与取舍写清楚，避免口头重复。</text>
  </g>
  <g id="row-2" data-pptx-bounds="84 348 1112 96">
    <text x="84" y="396" font-size="36" font-weight="700" fill="#E4572E">02</text>
    <text x="180" y="396" font-size="26" font-weight="700" fill="#111111">前十二分钟静默批注</text>
    <text x="720" y="396" font-size="24" fill="#575753">所有人同步读完并留下书面问题。</text>
  </g>
  <g id="row-3" data-pptx-bounds="84 480 1112 96">
    <text x="84" y="528" font-size="36" font-weight="700" fill="#E4572E">03</text>
    <text x="180" y="528" font-size="26" font-weight="700" fill="#111111">结论沉淀为可追溯文档</text>
    <text x="720" y="528" font-size="24" fill="#575753">决策与依据同页留档，减少反复对齐。</text>
  </g>
  <g id="source" data-pptx-bounds="84 600 600 28">
    <text x="84" y="622" font-size="16" fill="#575753">资料来源：内部异步协作实践手册</text>
  </g>
  <g id="folio" data-pptx-role="decoration" data-pptx-bounds="84 656 1112 32">
    <text x="1196" y="680" font-size="14" text-anchor="end" fill="#575753">07 / 08</text>
  </g>
</svg>
"""
    )
    deck = _build_deck(
        tmp_path,
        {"01_rules.svg": svg},
        [_slide_capsule("01_rules", "content", "three-pillar", ["headline", "row-1", "row-2", "row-3"])],
    )
    report = deck_lint.lint_deck(deck)
    assert _by_code(report, "TEXT_BLOCK_COUNT") == [], [f.to_dict() for f in report.findings]
    assert _by_code(report, "MIN_FONT_SIZE") == [], [f.to_dict() for f in report.findings]
    assert _by_code(report, "CONTENT_VERTICAL_BALANCE") == [], [f.to_dict() for f in report.findings]


def test_progress_bar_decor_recognizes_chart_ids_without_data_pptx_role(tmp_path: Path) -> None:
    for chart_id in ("chart", "revenue-chart"):
        svg = (
            SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
            + f"""
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 88 800 80"><text x="80" y="148" font-size="44" fill="#111111">实测数据</text></g>
  <g id="{chart_id}" data-pptx-bounds="80 220 960 320">
    <rect x="80" y="260" width="520" height="16" fill="#E7E5DC"/>
    <rect x="80" y="260" width="380" height="16" fill="#E4572E"/>
    <rect x="80" y="480" width="520" height="16" fill="#E7E5DC"/>
    <rect x="80" y="480" width="240" height="16" fill="#575753"/>
  </g>
</svg>
"""
        )
        deck = _build_deck(
            tmp_path / chart_id,
            {"01_data.svg": svg},
            [_slide_capsule("01_data", "content", "data-spotlight", ["headline", chart_id])],
        )
        assert _by_code(deck_lint.lint_deck(deck), "PROGRESS_BAR_DECOR") == []


def test_content_vertical_balance_flags_top_heavy_non_statement_and_exempts_statement(
    tmp_path: Path,
) -> None:
    top_heavy_svg = (
        SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
        + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 80 960 80">
    <text x="80" y="140" font-size="44" font-weight="700" fill="#111111">三大核心支柱</text>
  </g>
  <g id="p1" data-pptx-bounds="80 200 320 140">
    <text x="80" y="248" font-size="26" font-weight="700" fill="#111111">支柱一</text>
    <text x="80" y="296" font-size="24" fill="#575753">全部内容挤在上半屏。</text>
  </g>
  <g id="p2" data-pptx-bounds="460 200 320 140">
    <text x="460" y="248" font-size="26" font-weight="700" fill="#111111">支柱二</text>
    <text x="460" y="296" font-size="24" fill="#575753">下半屏大片留白空洞。</text>
  </g>
  <g id="p3" data-pptx-bounds="840 200 320 140">
    <text x="840" y="248" font-size="26" font-weight="700" fill="#111111">支柱三</text>
    <text x="840" y="296" font-size="24" fill="#575753">缺少垂直居中与锚点。</text>
  </g>
</svg>
"""
    )
    deck_bad = _build_deck(
        tmp_path / "top-heavy",
        {"01_pillars.svg": top_heavy_svg},
        [_slide_capsule("01_pillars", "content", "three-pillar", ["headline", "p1", "p2", "p3"])],
    )
    matches = _by_code(deck_lint.lint_deck(deck_bad), "CONTENT_VERTICAL_BALANCE")
    assert len(matches) == 1
    assert matches[0].severity == "warning"
    assert matches[0].owning_layer == "svg"
    assert matches[0].details["top_band_ratio"] <= 0.55
    assert matches[0].details["bottom_empty_ratio"] >= 0.35

    # Statement archetype is exempt
    deck_stmt = _build_deck(
        tmp_path / "statement-exempt",
        {"01_stmt.svg": top_heavy_svg},
        [_slide_capsule("01_stmt", "content", "statement", ["headline", "p1", "p2", "p3"])],
    )
    assert _by_code(deck_lint.lint_deck(deck_stmt), "CONTENT_VERTICAL_BALANCE") == []


def _three_pillar_svg(pillar_title_y: int, body_y: int, extra: str = "") -> str:
    pillars = "".join(
        f"""
  <g id="p{i}" data-pptx-bounds="{x} {pillar_title_y - 40} 320 {body_y - pillar_title_y + 60}">
    <text x="{x}" y="{pillar_title_y}" font-size="28" font-weight="700" fill="#111111">支柱{i}</text>
    <text x="{x}" y="{body_y}" font-size="24" fill="#575753">短正文说明。</text>
  </g>"""
        for i, x in ((1, 80), (2, 460), (3, 840))
    )
    return (
        SVG_OPEN.format(role="content", font_family="Segoe UI, Microsoft YaHei")
        + """
  <rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>
  <g id="headline" data-pptx-bounds="80 80 960 80">
    <text x="80" y="140" font-size="44" font-weight="700" fill="#111111">三大核心支柱</text>
  </g>"""
        + pillars
        + extra
        + "\n</svg>\n"
    )


def test_content_vertical_balance_flags_moderate_bottom_hole(tmp_path: Path) -> None:
    # Content ends around 65% of the safe area: the old 55%/35% gate missed this
    # (FlowOS 05 in the M9 cold start), the calibrated 75%/27% gate catches it.
    deck = _build_deck(
        tmp_path / "bottom-hole",
        {"01_pillars.svg": _three_pillar_svg(380, 480)},
        [_slide_capsule("01_pillars", "content", "three-pillar", ["headline", "p1", "p2", "p3"])],
    )
    matches = _by_code(deck_lint.lint_deck(deck), "CONTENT_VERTICAL_BALANCE")
    kinds = {m.details["kind"] for m in matches}
    assert "bottom_empty" in kinds, [m.to_dict() for m in matches]
    bottom = next(m for m in matches if m.details["kind"] == "bottom_empty")
    assert 0.27 <= bottom.details["bottom_empty_ratio"] < 0.35


def test_content_vertical_balance_flags_internal_gap(tmp_path: Path) -> None:
    # Title on top, pillars right below, a lone anchor line far down: the page
    # reaches the bottom, but a band of empty canvas splits it in two (FlowOS 07).
    anchor = """
  <g id="takeaway" data-pptx-bounds="80 560 1120 40">
    <text x="80" y="590" font-size="24" font-weight="700" fill="#111111">从试点开始。</text>
  </g>"""
    deck = _build_deck(
        tmp_path / "gap",
        {"01_pillars.svg": _three_pillar_svg(240, 300, anchor)},
        [
            _slide_capsule(
                "01_pillars", "content", "three-pillar", ["headline", "p1", "p2", "p3", "takeaway"]
            )
        ],
    )
    matches = _by_code(deck_lint.lint_deck(deck), "CONTENT_VERTICAL_BALANCE")
    assert [m.details["kind"] for m in matches] == ["internal_gap"], [m.to_dict() for m in matches]
    assert matches[0].details["gap_ratio"] >= 0.19


def test_content_vertical_balance_accepts_balanced_three_pillar(tmp_path: Path) -> None:
    anchor = """
  <g id="takeaway" data-pptx-bounds="80 500 1120 40">
    <text x="80" y="530" font-size="24" font-weight="700" fill="#111111">三件事做到，会议就能少一半。</text>
  </g>"""
    deck = _build_deck(
        tmp_path / "balanced",
        {"01_pillars.svg": _three_pillar_svg(280, 400, anchor)},
        [
            _slide_capsule(
                "01_pillars", "content", "three-pillar", ["headline", "p1", "p2", "p3", "takeaway"]
            )
        ],
    )
    assert _by_code(deck_lint.lint_deck(deck), "CONTENT_VERTICAL_BALANCE") == []


EXEMPLARS_DIR = REPO_ROOT / "skill" / "deck-designer" / "references" / "exemplars"


@pytest.mark.parametrize(
    "svg_path",
    sorted(EXEMPLARS_DIR.glob("*/*.svg")),
    ids=lambda p: f"{p.parent.name}/{p.stem}",
)
def test_flagship_exemplars_pass_vertical_balance(svg_path: Path) -> None:
    """The thresholds are calibrated on the exemplars: none of them may trip the rule."""
    import xml.etree.ElementTree as ET

    root = ET.parse(svg_path).getroot()
    text_layouts, rects, canvas = deck_lint._collect_slide_geometry(root)
    findings: list[deck_lint.LintFinding] = []
    deck_lint._check_content_vertical_balance(
        root,
        {"id": svg_path.stem, "archetype": svg_path.stem.split("--")[0]},
        text_layouts,
        rects,
        canvas,
        dict(deck_lint.DEFAULT_LINT_CONFIG),
        None,
        findings,
    )
    assert findings == [], [f.to_dict() for f in findings]


@pytest.mark.parametrize("sample_name", ["flowos-stage", "async-essay"])
def test_flagship_samples_lint_fully_clean(sample_name: str) -> None:
    """Flagship-style samples (M11) are the quality bar: zero errors and zero warnings."""
    report = deck_lint.lint_deck(SAMPLES_DIR / sample_name)
    assert report.findings == [], [f.to_dict() for f in report.findings]
