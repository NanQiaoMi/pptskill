from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import engine
import style_samples
from validate import validate_file, wcag_contrast_ratio

REPO_ROOT = Path(__file__).resolve().parents[1]
PRESET_DIR = REPO_ROOT / "skill" / "deck-designer" / "references" / "style-presets"
SAMPLES_SCRIPT = REPO_ROOT / "skill" / "deck-designer" / "scripts" / "style_samples.py"

PRESET_NAMES = (
    "swiss-minimal",
    "warm-editorial",
    "dark-tech",
    "soft-modern",
    "photo-magazine",
    "academic-clarity",
    "keynote-launch",
    "warm-humanist",
)

EXPECTED = {
    "swiss-minimal": {
        "visual_style": "swiss-minimal",
        "mode": "pyramid",
        "bg": "#FAFAF7",
        "text": "#111111",
        "muted": "#575753",
        "accent": "#E4572E",
        "surface": "#FFFFFF",
        "border": "#E2E2DC",
        "latin": "Segoe UI",
        "cjk": "Microsoft YaHei",
        "motion": "apple",
    },
    "warm-editorial": {
        "visual_style": "editorial",
        "mode": "narrative",
        "bg": "#F6F1EA",
        "text": "#1E1B18",
        "muted": "#635B54",
        "accent": "#B84A27",
        "surface": "#FFFDF9",
        "border": "#DFD7CC",
        "latin": "Georgia",
        "cjk": "SimSun",
        "motion": "claude",
    },
    "dark-tech": {
        "visual_style": "dark-tech",
        "mode": "showcase",
        "bg": "#0B0F17",
        "text": "#F1F5F9",
        "muted": "#94A3B8",
        "accent": "#38BDF8",
        "surface": "#151C2C",
        "border": "#263248",
        "latin": "Segoe UI",
        "cjk": "Microsoft YaHei",
        "motion": "apple",
    },
    "soft-modern": {
        "visual_style": "soft-rounded",
        "mode": "instructional",
        "bg": "#F8FAFC",
        "text": "#0F172A",
        "muted": "#526075",
        "accent": "#4F46E5",
        "surface": "#FFFFFF",
        "border": "#E2E8F0",
        "latin": "Calibri",
        "cjk": "Microsoft YaHei",
        "motion": "material",
    },
    "photo-magazine": {
        "visual_style": "photo-editorial",
        "mode": "showcase",
        "bg": "#121212",
        "text": "#FAFAFA",
        "muted": "#A3A3A3",
        "accent": "#F59E0B",
        "surface": "#1E1E1E",
        "border": "#333333",
        "latin": "Trebuchet MS",
        "cjk": "Microsoft YaHei",
        "motion": "apple",
    },
    "academic-clarity": {
        "visual_style": "data-journalism",
        "mode": "pyramid",
        "bg": "#FFFFFF",
        "text": "#1A202C",
        "muted": "#5A6577",
        "accent": "#1D4ED8",
        "surface": "#F8FAFC",
        "border": "#CBD5E1",
        "latin": "Cambria",
        "cjk": "SimSun",
        "motion": "claude",
    },
    "keynote-launch": {
        "visual_style": "glassmorphism",
        "mode": "showcase",
        "bg": "#09090B",
        "text": "#FAFAFA",
        "muted": "#A1A1AA",
        "accent": "#A855F7",
        "surface": "#18181B",
        "border": "#27272A",
        "latin": "Segoe UI",
        "cjk": "Microsoft YaHei",
        "motion": "apple",
    },
    "warm-humanist": {
        "visual_style": "ink-notes",
        "mode": "narrative",
        "bg": "#FAF6F0",
        "text": "#292524",
        "muted": "#68605B",
        "accent": "#C26D4A",
        "surface": "#FFFFFF",
        "border": "#E7DFD5",
        "latin": "Cambria",
        "cjk": "KaiTi",
        "motion": "claude",
    },
}

BRIEF = {
    "title": "让复杂的工作变简单",
    "purpose": "product-launch",
    "audience": "外部客户，非技术",
    "duration_min": 15,
    "slide_count": {"min": 8, "max": 12},
    "tone": "沉稳、有信心",
    "must_keep": ["90 分钟", "客户案例 A"],
    "brand": {"colors": ["#0A0A0A"], "fonts": [], "logo": None},
    "delivery": {"mode": "presenter", "software": "PowerPoint 365"},
    "language": "zh-CN",
}

OUTLINE = """# 让复杂的工作变简单

> 用更少的切换，把每次会议都带回决策。
> 用途：产品发布 ｜ 观众：外部客户 ｜ 时长：15 分钟 ｜ 目标页数：8–12
> 叙事框架：问题—洞察—方案—证据—行动 ｜ 语言：zh-CN

## 01 封面｜anchor

- 角色：cover
- 版式原型：cover-hero
- 核心观点：让会议回到决策
- 屏幕文字：
  - 标题：让复杂的工作变简单

## 02 问题｜dense

- 角色：content
- 版式原型：big-kpi
- 核心观点：每天 90 分钟浪费在切换工具

## 03 方案｜breathing

- 角色：content
- 版式原型：three-cards
- 核心观点：所有工作在一个入口完成

## 04 证据｜breathing

- 角色：content
- 版式原型：case-metric
- 核心观点：客户 30 天节省 12 小时
"""

CUSTOM_STYLE = {
    "name": "测试自定义风格",
    "description": "用于验证自定义 style JSON 路径",
    "preset": "custom-test",
    "engine": {"visual_style": "soft-rounded", "mode": "instructional"},
    "palette": {
        "bg": "#f8fafc",
        "text": "#0f172a",
        "muted": "#526075",
        "accent": "#4f46e5",
        "surface": "#ffffff",
        "border": "#e2e8f0",
    },
    "type": {
        "latin": "Calibri",
        "cjk": "Microsoft YaHei",
        "scale": 1.3,
        "body_px": 24,
    },
    "shape_language": "圆角卡片",
    "image_direction": "明亮产品截图",
    "motion_language": "material",
    "reference_images": [],
}


def write_json(path: Path, data) -> Path:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def build_deck(base: Path) -> Path:
    deck = base / "sample-deck"
    deck.mkdir()
    write_json(deck / "brief.json", BRIEF)
    (deck / "outline.md").write_text(OUTLINE, encoding="utf-8")
    return deck


def run_cli(*arguments: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-B", str(SAMPLES_SCRIPT), *arguments],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )


@pytest.mark.parametrize("name", PRESET_NAMES)
def test_preset_files_exist_and_validate_cleanly(name: str):
    path = PRESET_DIR / f"{name}.json"
    assert path.is_file(), name
    result = validate_file(path, "style")
    assert result.ok is True, result.errors
    assert result.errors == []
    assert result.warnings == []


@pytest.mark.parametrize("name", PRESET_NAMES)
def test_preset_matches_curated_contract(name: str):
    data = json.loads((PRESET_DIR / f"{name}.json").read_text(encoding="utf-8"))
    expected = EXPECTED[name]
    assert data["preset"] == name
    assert data["engine"]["visual_style"] == expected["visual_style"]
    assert data["engine"]["mode"] == expected["mode"]
    for key in ("bg", "text", "muted", "accent", "surface", "border"):
        assert data["palette"][key] == expected[key]
    assert data["type"]["latin"] == expected["latin"]
    assert data["type"]["cjk"] == expected["cjk"]
    assert data["motion_language"] == expected["motion"]
    assert data["reference_images"] == []
    assert 1.1 <= data["type"]["scale"] <= 1.8
    assert 14 <= data["type"]["body_px"] <= 36


def test_preset_readme_documents_extraction_rules():
    readme = (PRESET_DIR / "README.md").read_text(encoding="utf-8")
    assert "参考图提取规范" in readme
    assert "text" in readme and "4.5:1" in readme
    for name in PRESET_NAMES:
        assert f"{name}.json" in readme


def test_list_presets_and_load_preset():
    names = style_samples.list_presets()
    assert tuple(names) == PRESET_NAMES
    style = style_samples.load_preset("swiss-minimal")
    assert style["preset"] == "swiss-minimal"
    assert style_samples.load_preset(PRESET_DIR / "dark-tech.json")["preset"] == "dark-tech"
    with pytest.raises(style_samples.StyleSampleError):
        style_samples.load_preset("does-not-exist")


def test_list_presets_cli():
    result = run_cli("--list-presets")
    assert result.returncode == 0, result.stderr
    for name in PRESET_NAMES:
        assert name in result.stdout
    payload = json.loads(run_cli("--list-presets", "--json").stdout)
    assert payload["ok"] is True
    assert [item["name"] for item in payload["presets"]] == list(PRESET_NAMES)


def test_generate_samples_api_extracts_content_and_passes_engine(tmp_path):
    deck = build_deck(tmp_path)
    result = style_samples.generate_style_samples(deck)

    assert result["ok"] is True
    assert len(result["candidates"]) == 3
    assert result["sample"]["title"] == "让复杂的工作变简单"
    assert result["sample"]["subtitle"] == "用更少的切换，把每次会议都带回决策。"
    assert result["sample"]["kicker"] == "产品发布"
    assert result["sample"]["points"] == [
        "让会议回到决策",
        "每天 90 分钟浪费在切换工具",
        "所有工作在一个入口完成",
    ]

    index = deck / "style_samples" / "index.html"
    html = index.read_text(encoding="utf-8")
    assert html.count("<svg") == 6
    for candidate in result["candidates"]:
        assert candidate["slug"] in html
        assert candidate["preset"] in html
        cover = Path(candidate["cover"])
        content = Path(candidate["content"])
        assert cover.is_file() and content.is_file()
        cover_svg = cover.read_text(encoding="utf-8")
        content_svg = content.read_text(encoding="utf-8")
        assert 'viewBox="0 0 1280 720"' in cover_svg
        assert 'data-pptx-page-role="cover"' in cover_svg
        assert 'data-pptx-page-role="content"' in content_svg
        assert '<rect id="bg" data-pptx-role="background"' in cover_svg
        assert 'data-pptx-bounds="' in cover_svg
        for svg in (cover_svg, content_svg):
            for color in re.findall(r"#[0-9A-Fa-f]{6}", svg):
                assert color == color.upper(), f"lowercase hex color: {color}"
        candidate_dir = cover.parents[1]
        quality = engine.quality_check(candidate_dir, stage="final")
        assert quality["ok"], quality["stdout"] + quality["stderr"]

    swiss_ratio = wcag_contrast_ratio("#111111", "#FAFAF7")
    assert f"{swiss_ratio:.2f}:1" in html
    assert "WCAG Contrast" in html
    assert "Typography Scale" in html
    assert "visual_style" in html
    assert "motion_language" in html
    assert "--select" in html


def test_cli_generates_and_selects_valid_style(tmp_path):
    deck = build_deck(tmp_path)
    result = run_cli(
        str(deck),
        "--presets",
        "swiss-minimal,warm-editorial,dark-tech",
        "--select",
        "2",
        "--json",
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert len(payload["candidates"]) == 3
    assert payload["selection"]["slug"] == "warm-editorial"
    style_path = deck / "style.json"
    assert style_path.is_file()
    validation = validate_file(style_path, "style")
    assert validation.ok is True
    assert validation.errors == []
    assert validation.warnings == []
    style = json.loads(style_path.read_text(encoding="utf-8"))
    assert style["preset"] == "warm-editorial"
    assert style["engine"]["visual_style"] == "editorial"
    html = (deck / "style_samples" / "index.html").read_text(encoding="utf-8")
    assert "SELECTED" in html


def test_select_after_generation_without_regenerating(tmp_path):
    deck = build_deck(tmp_path)
    first = style_samples.generate_style_samples(deck)
    assert first["ok"] is True
    result = run_cli(str(deck), "--select", "dark-tech", "--json")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["selection"]["slug"] == "dark-tech"
    style = json.loads((deck / "style.json").read_text(encoding="utf-8"))
    assert style["preset"] == "dark-tech"
    assert (deck / "style_samples" / "swiss-minimal" / "svg_output" / "01_cover.svg").is_file()


def test_custom_style_path_candidate(tmp_path):
    deck = build_deck(tmp_path)
    custom_path = write_json(tmp_path / "my-style.json", CUSTOM_STYLE)
    result = style_samples.generate_style_samples(
        deck,
        candidates=[custom_path, "dark-tech"],
    )
    assert result["ok"] is True
    slugs = [candidate["slug"] for candidate in result["candidates"]]
    assert slugs == ["custom-test", "dark-tech"]
    custom_svg = Path(result["candidates"][0]["cover"]).read_text(encoding="utf-8")
    assert 'font-family="Calibri, Microsoft YaHei"' in custom_svg
    selection = style_samples.select_style(deck, "custom-test")
    assert selection["ok"] is True
    style = json.loads((deck / "style.json").read_text(encoding="utf-8"))
    assert style["palette"]["bg"] == "#F8FAFC"


def test_generation_accepts_english_brief_and_override_points(tmp_path):
    deck = tmp_path / "english-deck"
    deck.mkdir()
    brief = dict(BRIEF)
    brief.update(
        {
            "title": "A clearer way to decide",
            "audience": "Executive buyers",
            "tone": "Calm and confident",
            "language": "en-US",
        }
    )
    write_json(deck / "brief.json", brief)
    result = style_samples.generate_style_samples(
        deck,
        candidates=("swiss-minimal",),
        points="One clear entry point|Fewer meetings|Reusable records",
    )
    assert result["sample"]["language"] == "en-US"
    assert result["sample"]["content_heading"] == "Three key takeaways"
    assert result["sample"]["points"] == [
        "One clear entry point",
        "Fewer meetings",
        "Reusable records",
    ]
    assert result["candidates"][0]["slug"] == "swiss-minimal"
