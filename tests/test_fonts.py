from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from pptx import Presentation

import fonts
import snapshot

REPO_ROOT = Path(__file__).resolve().parents[1]
FONTS_SCRIPT = REPO_ROOT / "skill" / "deck-designer" / "scripts" / "fonts.py"
FETCH_SCRIPT = REPO_ROOT / "scripts" / "fetch_fonts.py"
LOCK_FILE = REPO_ROOT / "fonts.lock.json"

FIXTURE_CHARS = (
    " ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    "0123456789%.,:-/()!?"
    "把创造流接回来测试未用字排版本地嵌入"
)


def build_fixture_ttf(
    dest: Path,
    *,
    family_name: str,
    style_name: str = "Regular",
    weight: int = 400,
    italic: bool = False,
    chars: str = FIXTURE_CHARS,
    advance: int = 600,
) -> Path:
    """Create a tiny valid TrueType (glyf) fixture font offline via fontTools."""
    unique_chars = sorted(set(chars))
    glyph_names = [".notdef"]
    cmap: dict[int, str] = {}
    for ch in unique_chars:
        cp = ord(ch)
        gname = "space" if cp == 0x20 else f"uni{cp:04X}"
        glyph_names.append(gname)
        cmap[cp] = gname

    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(glyph_names)
    fb.setupCharacterMap(cmap)

    glyf_table = {}
    metrics = {}
    for gname in glyph_names:
        pen = TTGlyphPen(None)
        if gname != "space":
            pen.moveTo((60, 0))
            pen.lineTo((60, 700))
            pen.lineTo((540, 700))
            pen.lineTo((540, 0))
            pen.closePath()
        glyf_table[gname] = pen.glyph()
        metrics[gname] = (advance, 60 if gname != "space" else 0)

    fb.setupGlyf(glyf_table)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    full_name = family_name if style_name == "Regular" else f"{family_name} {style_name}"
    ps_name = full_name.replace(" ", "-")
    fb.setupNameTable(
        {
            "familyName": family_name,
            "styleName": style_name,
            "uniqueFontIdentifier": f"1.000;FIXT;{ps_name}",
            "fullName": full_name,
            "version": "Version 1.000",
            "psName": ps_name,
        }
    )
    fs_selection = 0
    if italic:
        fs_selection |= 0x01
    if weight >= 700:
        fs_selection |= 0x20
    if not italic and weight < 700:
        fs_selection |= 0x40
    fb.setupOS2(
        sTypoAscender=800,
        sTypoDescender=-200,
        usWinAscent=800,
        usWinDescent=200,
        usWeightClass=weight,
        fsType=0,
        fsSelection=fs_selection,
    )
    mac_style = (0x01 if weight >= 700 else 0) | (0x02 if italic else 0)
    fb.font["head"].macStyle = mac_style
    fb.setupPost()

    dest.parent.mkdir(parents=True, exist_ok=True)
    fb.save(str(dest))
    return dest


def create_fixture_fonts_dir(root: Path) -> Path:
    fdir = root / "fixture-fonts"
    fdir.mkdir(parents=True, exist_ok=True)
    build_fixture_ttf(fdir / "Inter-Regular.ttf", family_name="Inter", style_name="Regular", weight=400)
    build_fixture_ttf(fdir / "Inter-Medium.ttf", family_name="Inter Medium", style_name="Regular", weight=500)
    build_fixture_ttf(fdir / "Inter-Bold.ttf", family_name="Inter", style_name="Bold", weight=700)
    build_fixture_ttf(fdir / "Inter-Black.ttf", family_name="Inter Black", style_name="Regular", weight=900)
    build_fixture_ttf(fdir / "SourceSerif4-Regular.ttf", family_name="Source Serif 4", style_name="Regular", weight=400)
    build_fixture_ttf(fdir / "SourceSerif4-Semibold.ttf", family_name="Source Serif 4 Semibold", style_name="Regular", weight=600)
    build_fixture_ttf(fdir / "SourceSerif4-Bold.ttf", family_name="Source Serif 4", style_name="Bold", weight=700)
    build_fixture_ttf(fdir / "SourceSerif4-It.ttf", family_name="Source Serif 4", style_name="Italic", weight=400, italic=True)
    build_fixture_ttf(fdir / "NotoSansSC-Regular.ttf", family_name="Noto Sans SC", style_name="Regular", weight=400)
    build_fixture_ttf(fdir / "NotoSansSC-Bold.ttf", family_name="Noto Sans SC", style_name="Bold", weight=700)
    build_fixture_ttf(fdir / "NotoSansSC-Black.ttf", family_name="Noto Sans SC Black", style_name="Regular", weight=900)
    build_fixture_ttf(fdir / "NotoSerifSC-Regular.ttf", family_name="Noto Serif SC", style_name="Regular", weight=400)
    build_fixture_ttf(fdir / "NotoSerifSC-Bold.ttf", family_name="Noto Serif SC", style_name="Bold", weight=700)
    return fdir


def build_fixture_pptx(dest: Path, text: str = "FlowOS 2027 把创造流接回来") -> Path:
    """Create a valid PPTX containing engine-substituted Microsoft YaHei / SimSun / Segoe UI."""
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    box = slide.shapes.add_textbox(0, 0, prs.slide_width, prs.slide_height)
    tf = box.text_frame
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    run.font.name = "Segoe UI"
    dest.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(dest))

    # Inject explicit <a:ea typeface="Microsoft YaHei"/> plus a second run with SimSun,
    # mirroring vendor/ppt-master FONT_FALLBACK_WIN output.
    with zipfile.ZipFile(dest, "r") as zin:
        entries = {name: zin.read(name) for name in zin.namelist()}

    slide_root = ET.fromstring(entries["ppt/slides/slide1.xml"])
    rpr = slide_root.find(f".//{{{fonts.DML_NS}}}rPr")
    assert rpr is not None
    ET.SubElement(rpr, f"{{{fonts.DML_NS}}}ea", {"typeface": "Microsoft YaHei"})
    # Add a second <a:r> explicitly tagged with SimSun
    para = slide_root.find(f".//{{{fonts.DML_NS}}}p")
    assert para is not None
    r2 = ET.SubElement(para, f"{{{fonts.DML_NS}}}r")
    rpr2 = ET.SubElement(r2, f"{{{fonts.DML_NS}}}rPr", {"lang": "zh-CN"})
    ET.SubElement(rpr2, f"{{{fonts.DML_NS}}}latin", {"typeface": "Times New Roman"})
    ET.SubElement(rpr2, f"{{{fonts.DML_NS}}}ea", {"typeface": "SimSun"})
    t2 = ET.SubElement(r2, f"{{{fonts.DML_NS}}}t")
    t2.text = "排版测试"
    entries["ppt/slides/slide1.xml"] = ET.tostring(
        slide_root, encoding="utf-8", xml_declaration=True
    )

    # Set theme1.xml to engine-emitted fallback faces
    theme_root = ET.fromstring(entries["ppt/theme/theme1.xml"])
    for bucket in ("majorFont", "minorFont"):
        node = theme_root.find(f".//{{{fonts.DML_NS}}}{bucket}")
        if node is not None:
            lat = node.find(f"{{{fonts.DML_NS}}}latin")
            if lat is not None:
                lat.set("typeface", "Segoe UI")
            ea = node.find(f"{{{fonts.DML_NS}}}ea")
            if ea is not None:
                ea.set("typeface", "Microsoft YaHei")
    entries["ppt/theme/theme1.xml"] = ET.tostring(
        theme_root, encoding="utf-8", xml_declaration=True
    )

    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for name, data in entries.items():
            zout.writestr(name, data)
    return dest


def test_fonts_lock_json_and_fetch_script_offline(tmp_path: Path):
    data = json.loads(LOCK_FILE.read_text(encoding="utf-8"))
    assert data["schemaVersion"] == 1
    assert data["license"] == "OFL-1.1"
    entries = data["fonts"]
    assert len(entries) >= 14
    families = {entry["family"] for entry in entries}
    assert {"Inter", "Source Serif 4", "Noto Sans SC", "Noto Serif SC"} <= families
    for entry in entries:
        assert entry["format"] == "static-ttf"
        assert entry["outlines"] == "glyf"
        assert entry["license"] == "OFL-1.1"
        assert len(entry["sha256"]) == 64

    # Offline --check against empty directory exits non-zero cleanly
    empty_dir = tmp_path / "empty-fonts"
    proc_fail = subprocess.run(
        [sys.executable, str(FETCH_SCRIPT), "--check", "--dir", str(empty_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_fail.returncode != 0
    assert "[missing]" in proc_fail.stderr

    # Offline --check against a custom lockfile with pre-existing verified file + OFL.txt
    mini_dir = tmp_path / "mini-fonts"
    ttf = build_fixture_ttf(mini_dir / "Inter-Regular.ttf", family_name="Inter")
    sha = hashlib.sha256(ttf.read_bytes()).hexdigest()
    mini_lock = tmp_path / "mini.lock.json"
    mini_lock.write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "fonts": [
                    {
                        "file": "Inter-Regular.ttf",
                        "sha256": sha,
                        "url": "https://invalid.local/Inter-Regular.ttf",
                        "bytes": ttf.stat().st_size,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    # Run fetch (idempotent cache hit -> writes OFL.txt without touching network)
    proc_ok = subprocess.run(
        [sys.executable, str(FETCH_SCRIPT), "--dir", str(mini_dir), "--lock", str(mini_lock)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_ok.returncode == 0, proc_ok.stderr + proc_ok.stdout
    assert (mini_dir / "OFL.txt").is_file()
    assert "SIL OPEN FONT LICENSE Version 1.1" in (mini_dir / "OFL.txt").read_text(
        encoding="utf-8"
    )

    proc_chk = subprocess.run(
        [
            sys.executable,
            str(FETCH_SCRIPT),
            "--check",
            "--dir",
            str(mini_dir),
            "--lock",
            str(mini_lock),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_chk.returncode == 0, proc_chk.stderr + proc_chk.stdout


def test_resolve_supports_roles_legacy_and_aliases(tmp_path: Path):
    fdir = create_fixture_fonts_dir(tmp_path)

    # 1. M9 type.roles style (editorial-magazine with Source Han Serif SC alias + italic)
    roles_style = {
        "preset": "editorial-magazine",
        "type": {
            "latin": "Source Serif 4",
            "cjk": "Source Han Sans SC",
            "roles": {
                "display": {
                    "family": "'Source Serif 4', 'Source Han Serif SC'",
                    "weight": 700,
                },
                "heading": {
                    "latin": "Source Serif 4",
                    "cjk": "Source Han Serif SC",
                    "weight": 600,
                    "style": "italic",
                },
                "body": {
                    "family": "'Inter', 'Source Han Sans SC'",
                    "weight": 400,
                },
                "numeric": {
                    "family": "Inter",
                    "weight": 500,
                },
            },
        },
    }
    res = fonts.resolve(roles_style, fonts_dir=fdir)
    assert res.available is True
    assert res.heading_latin_family == "Source Serif 4"
    assert res.heading_cjk_family == "Noto Serif SC"
    assert res.latin_family == "Inter"
    assert res.cjk_family == "Noto Sans SC"
    resolved_files = {a.path.name for a in res.fonts}
    assert "SourceSerif4-Regular.ttf" in resolved_files
    assert "SourceSerif4-Semibold.ttf" in resolved_files
    assert "SourceSerif4-Bold.ttf" in resolved_files
    assert "SourceSerif4-It.ttf" in resolved_files
    assert "NotoSerifSC-Regular.ttf" in resolved_files
    assert "NotoSerifSC-Bold.ttf" in resolved_files
    assert "Inter-Medium.ttf" in resolved_files
    assert "NotoSansSC-Regular.ttf" in resolved_files
    assert res.missing_families == []

    # 2. Legacy style with Source Han Sans SC alias and Black title_weight
    legacy_style = {
        "preset": "cn-launch-stage",
        "type": {
            "latin": "Inter Display",
            "cjk": "思源黑体 SC",
            "title_weight": 900,
        },
    }
    res2 = fonts.resolve(legacy_style, fonts_dir=fdir)
    assert res2.latin_family == "Inter"
    assert res2.cjk_family == "Noto Sans SC"
    files2 = {a.path.name for a in res2.fonts}
    assert {"Inter-Regular.ttf", "Inter-Bold.ttf", "Inter-Black.ttf"} <= files2
    assert {"NotoSansSC-Regular.ttf", "NotoSansSC-Bold.ttf", "NotoSansSC-Black.ttf"} <= files2


def test_subset_keeps_only_used_glyphs(tmp_path: Path):
    ttf = build_fixture_ttf(
        tmp_path / "Mini.ttf",
        family_name="MiniSans",
        style_name="Regular",
        weight=400,
    )
    sfnt_bytes, outline_fmt, g_before, g_after, meta = fonts.subset_font_bytes(
        ttf,
        "Hi 创流",
        keep_basic_ascii=False,
    )
    assert outline_fmt == "TTF(glyf)"
    assert g_after < g_before
    assert meta["family_name"] == "MiniSans"
    assert meta["fsType"] == 0

    tt_sub = TTFont(ttf.parent / "unused" if False else __import__("io").BytesIO(sfnt_bytes))
    try:
        cmap = tt_sub.getBestCmap()
        for used in ("H", "i", "创", "流"):
            assert ord(used) in cmap
        for unused in ("Q", "Z", "未", "用", "字"):
            assert ord(unused) not in cmap
    finally:
        tt_sub.close()


def test_eot_header_fields_and_verification(tmp_path: Path):
    ttf = build_fixture_ttf(
        tmp_path / "Inter-Bold.ttf",
        family_name="Inter",
        style_name="Bold",
        weight=700,
    )
    sfnt_bytes, _, _, _, meta = fonts.subset_font_bytes(ttf, "ABC 123")
    eot_bytes = fonts.wrap_as_eot(sfnt_bytes, meta, is_subset=True)

    parsed = fonts.verify_eot_payload(eot_bytes)
    assert parsed["eot_size"] == len(eot_bytes)
    assert parsed["font_data_size"] == len(sfnt_bytes)
    assert parsed["version"] == fonts.EOT_VERSION_22
    assert parsed["magic"] == fonts.EOT_MAGIC
    assert parsed["flags"] == fonts.EOT_FLAG_TTEMBED_SUBSET
    assert parsed["weight"] == 700
    assert parsed["fsType"] == 0
    assert parsed["family_name"] == "Inter"
    assert parsed["style_name"] == "Bold"
    assert parsed["root_string"] == ""
    assert parsed["root_string_checksum"] == fonts.EOT_ROOTSTRING_CS_XORKEY
    assert parsed["reloaded_glyphs"] > 0

    # Corrupt magic number -> must raise
    bad_magic = bytearray(eot_bytes)
    bad_magic[34:36] = b"\x00\x00"
    with pytest.raises(ValueError, match="MagicNumber"):
        fonts.verify_eot_payload(bytes(bad_magic))


def test_embed_pptx_structure_rewrites_bundle_and_idempotency(tmp_path: Path):
    fdir = create_fixture_fonts_dir(tmp_path)
    deck = tmp_path / "deck"
    (deck / "svg_output").mkdir(parents=True)
    style = {
        "preset": "editorial-magazine",
        "type": {
            "latin": "Inter",
            "cjk": "Noto Sans SC",
            "roles": {
                "display": {"family": "'Source Serif 4', 'Source Han Serif SC'", "weight": 700},
                "body": {"family": "'Inter', 'Noto Sans SC'", "weight": 400},
            },
        },
    }
    (deck / "style.json").write_text(json.dumps(style), encoding="utf-8")
    pptx_path = build_fixture_pptx(deck / "exports" / "sample.pptx")

    report = fonts.embed_pptx(
        pptx_path,
        deck_dir=deck,
        fonts_dir=fdir,
        bundle=True,
    )
    assert report["status"] == "embedded"
    assert report["python_pptx_reopened_slides"] == 1
    assert report["vendor_contract_ok"] is True
    assert set(report["vendor_typefaces"]) >= {
        "Inter",
        "Source Serif 4",
        "Noto Sans SC",
        "Noto Serif SC",
    }
    assert report["theme_rewrites"] > 0
    assert report["slide_rewrites"] > 0

    # Inspect PPTX internals
    with zipfile.ZipFile(pptx_path, "r") as zf:
        fnt_parts = sorted(n for n in zf.namelist() if n.startswith("ppt/fonts/"))
        assert len(fnt_parts) == len(report["parts"])
        for part in fnt_parts:
            assert part.endswith(".fntdata")
            fonts.verify_eot_payload(zf.read(part))

        pres = ET.fromstring(zf.read("ppt/presentation.xml"))
        assert pres.attrib.get("embedTrueTypeFonts") == "1"
        assert pres.attrib.get("saveSubsetFonts") == "1"
        ef_lst = pres.find(f"{{{fonts.PML_NS}}}embeddedFontLst")
        assert ef_lst is not None
        dts = pres.find(f"{{{fonts.PML_NS}}}defaultTextStyle")
        if dts is not None:
            children = list(pres)
            assert children.index(ef_lst) < children.index(dts)

        rels = ET.fromstring(zf.read("ppt/_rels/presentation.xml.rels"))
        font_rels = [r for r in rels if r.attrib.get("Type") == fonts.FONT_REL_TYPE]
        assert len(font_rels) == len(fnt_parts)

        ct = ET.fromstring(zf.read("[Content_Types].xml"))
        fnt_ct = [
            el
            for el in ct
            if el.tag == f"{{{fonts.CT_NS}}}Default"
            and el.attrib.get("Extension", "").lower() == "fntdata"
        ]
        assert len(fnt_ct) == 1
        assert fnt_ct[0].attrib.get("ContentType") == fonts.FONT_CONTENT_TYPE

        # Verify engine-substituted font names were rewritten back
        theme_root = ET.fromstring(zf.read("ppt/theme/theme1.xml"))
        major_ea = theme_root.find(f".//{{{fonts.DML_NS}}}majorFont/{{{fonts.DML_NS}}}ea")
        minor_ea = theme_root.find(f".//{{{fonts.DML_NS}}}minorFont/{{{fonts.DML_NS}}}ea")
        major_latin = theme_root.find(f".//{{{fonts.DML_NS}}}majorFont/{{{fonts.DML_NS}}}latin")
        minor_latin = theme_root.find(f".//{{{fonts.DML_NS}}}minorFont/{{{fonts.DML_NS}}}latin")
        assert major_ea is not None and major_ea.attrib["typeface"] == "Noto Serif SC"
        assert minor_ea is not None and minor_ea.attrib["typeface"] == "Noto Sans SC"
        assert major_latin is not None and major_latin.attrib["typeface"] == "Noto Serif SC"  # draws the figures too
        assert minor_latin is not None and minor_latin.attrib["typeface"] == "Inter"

        slide_root = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
        ea_faces = {el.attrib["typeface"] for el in slide_root.iter(f"{{{fonts.DML_NS}}}ea")}
        latin_faces = {el.attrib["typeface"] for el in slide_root.iter(f"{{{fonts.DML_NS}}}latin")}
        assert "Microsoft YaHei" not in ea_faces
        assert "SimSun" not in ea_faces
        assert {"Noto Sans SC", "Noto Serif SC"} <= ea_faces
        assert "Segoe UI" not in latin_faces
        assert "Times New Roman" not in latin_faces
        assert {"Inter", "Noto Serif SC"} <= latin_faces and "Source Serif 4" not in latin_faces

    # Verify --bundle outputs
    bundle_dir = deck / "exports" / "fonts"
    assert (bundle_dir / "OFL.txt").is_file()
    assert (bundle_dir / "安装字体说明.md").is_file()
    assert (bundle_dir / "Inter-Regular.ttf").is_file()
    assert (bundle_dir / "NotoSansSC-Regular.ttf").is_file()

    # Idempotency: running embed a second time must NOT duplicate parts/rels/content-types
    report2 = fonts.embed_pptx(pptx_path, deck_dir=deck, fonts_dir=fdir)
    assert report2["status"] == "embedded"
    assert len(report2["parts"]) == len(report["parts"])
    with zipfile.ZipFile(pptx_path, "r") as zf:
        fnt_parts2 = [n for n in zf.namelist() if n.startswith("ppt/fonts/")]
        assert len(fnt_parts2) == len(fnt_parts)
        rels2 = ET.fromstring(zf.read("ppt/_rels/presentation.xml.rels"))
        font_rels2 = [r for r in rels2 if r.attrib.get("Type") == fonts.FONT_REL_TYPE]
        assert len(font_rels2) == len(font_rels)
        ct2 = ET.fromstring(zf.read("[Content_Types].xml"))
        fnt_ct2 = [
            el
            for el in ct2
            if el.tag == f"{{{fonts.CT_NS}}}Default"
            and el.attrib.get("Extension", "").lower() == "fntdata"
        ]
        assert len(fnt_ct2) == 1
        pres2 = ET.fromstring(zf.read("ppt/presentation.xml"))
        assert len(pres2.findall(f"{{{fonts.PML_NS}}}embeddedFontLst")) == 1
    assert len(Presentation(str(pptx_path)).slides) == 1


def test_graceful_degradation_when_fonts_dir_missing(tmp_path: Path):
    missing_dir = tmp_path / "does-not-exist"
    pptx_path = build_fixture_pptx(tmp_path / "sample.pptx")
    before_bytes = pptx_path.read_bytes()

    # Python API skips gracefully
    report = fonts.embed_pptx(pptx_path, fonts_dir=missing_dir)
    assert report["status"] == "skipped"
    assert pptx_path.read_bytes() == before_bytes
    assert fonts.build_font_face_css(fonts_dir=missing_dir) == ""

    # CLI embed exits 0 with "skipped"
    proc_embed = subprocess.run(
        [
            sys.executable,
            "-B",
            str(FONTS_SCRIPT),
            "embed",
            str(pptx_path),
            "--fonts-dir",
            str(missing_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_embed.returncode == 0
    assert "skipped" in (proc_embed.stdout + proc_embed.stderr).lower()

    # CLI css exits 0 with warning
    proc_css = subprocess.run(
        [
            sys.executable,
            "-B",
            str(FONTS_SCRIPT),
            "css",
            "--fonts-dir",
            str(missing_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_css.returncode == 0
    assert proc_css.stdout.strip() == ""
    assert "skipped" in proc_css.stderr.lower()


def test_css_quoting_aliases_and_snapshot_wrapper_html(tmp_path: Path):
    fdir = create_fixture_fonts_dir(tmp_path)
    css_text = fonts.build_font_face_css(fonts_dir=fdir)
    assert "@font-face{" in css_text
    assert "font-family:'Source Serif 4';" in css_text
    assert "font-family:'Noto Serif SC';" in css_text
    assert "font-family:'Source Han Serif SC';" in css_text
    assert "font-family:'Source Han Sans SC';" in css_text
    assert "font-display:block;" in css_text
    assert "url('file://" in css_text

    # Snapshot HTML wrapper injects @font-face and auto-quotes unquoted Source Serif 4
    raw_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" '
        'font-family="Source Serif 4, Noto Serif SC, serif">'
        '<text x="80" y="200" font-size="64">Hello 标题</text></svg>'
    )
    html_with_fonts = snapshot._html_wrapper(raw_svg, 1280, 720, font_css=css_text)
    assert "@font-face{" in html_with_fonts
    assert "font-family:'Source Serif 4';" in html_with_fonts
    assert 'font-family="\'Source Serif 4\', \'Noto Serif SC\', serif"' in html_with_fonts

    # Without font_css, existing wrapper behavior is preserved (no @font-face)
    html_plain = snapshot._html_wrapper(raw_svg, 1280, 720)
    assert "@font-face" not in html_plain


def _runs(pptx: Path) -> dict[str, tuple[str, str]]:
    """Text -> (latin, ea) as PowerPoint resolves it, following theme references."""
    a = f"{{{fonts.DML_NS}}}"
    with zipfile.ZipFile(pptx) as zf:
        theme = fonts.ET.fromstring(zf.read("ppt/theme/theme1.xml"))
        slide = fonts.ET.fromstring(zf.read("ppt/slides/slide1.xml"))
    named = {
        f"+{key}-{suffix}": theme.find(f".//{a}{bucket}/{a}{tag}").get("typeface")
        for key, bucket in (("mj", "majorFont"), ("mn", "minorFont"))
        for suffix, tag in (("lt", "latin"), ("ea", "ea"))
    }
    out = {}
    for run in slide.iter(f"{a}r"):
        faces = [run.find(f"{a}rPr/{a}{tag}").get("typeface") for tag in ("latin", "ea")]
        out[run.find(f"{a}t").text] = tuple(named.get(face, face) for face in faces)
    return out


def test_handwritten_and_display_chinese_survive_the_engine(tmp_path: Path):
    """The engine files these faces under latin and sets Han in KaiTi/SimHei/SimSun/YaHei."""
    fdir = tmp_path / "fonts"
    for file, family, weight in (
        ("LXGWWenKaiLite-Regular.ttf", "LXGW WenKai Lite", 400),
        ("LXGWWenKaiLite-Medium.ttf", "LXGW WenKai Lite Medium", 500),
        ("SmileySans-Oblique.ttf", "Smiley Sans Oblique", 400),
        ("NotoSerifSC-Regular.ttf", "Noto Serif SC", 400),
        ("SourceSerif4-Regular.ttf", "Source Serif 4", 400),
    ):
        build_fixture_ttf(fdir / file, family_name=family, weight=weight)
    pages = {
        "标题": ("+mj-lt", "+mj-ea", "'LXGW WenKai Lite', 'KaiTi', serif", ("LXGW WenKai Lite",) * 2),
        "中粗": ("LXGW WenKai Lite Medium", "KaiTi", "'LXGW WenKai Lite Medium', 'KaiTi'", ("LXGW WenKai Lite Medium",) * 2),
        "混排": ("Source Serif 4", "KaiTi", "'Source Serif 4', 'LXGW WenKai Lite', 'KaiTi'", ("Noto Serif SC", "LXGW WenKai Lite")),
        "别名": ("得意黑", "SimHei", "'得意黑', 'SimHei'", ("Smiley Sans Oblique",) * 2),
        "宋体": ("Source Serif 4", "SimSun", "'Source Serif 4', 'Noto Serif SC'", ("Noto Serif SC", "Noto Serif SC")),
        "漏写": ("Source Serif 4", "SimSun", "'Source Serif 4', '得意黑'", ("Noto Serif SC", "Noto Serif SC")),
    }
    deck = tmp_path / "deck"
    (deck / "svg_output").mkdir(parents=True)
    # The title differs from the declared heading face on purpose: the page wins.
    roles = {"heading": {"family": "'Source Serif 4', 'Noto Serif SC'"}}
    (deck / "style.json").write_text(json.dumps({"type": {"roles": roles}}), encoding="utf-8")
    texts = "".join(f'<text font-family="{stack}">{text}</text>' for text, (_l, _e, stack, _w) in pages.items())
    (deck / "svg_output" / "01.svg").write_text(f"<svg>{texts}</svg>", encoding="utf-8")

    from pptx import Presentation

    prs = Presentation()
    frame = prs.slides.add_slide(prs.slide_layouts[6]).shapes.add_textbox(0, 0, 100, 100).text_frame
    for text, (latin, ea, _stack, _want) in pages.items():
        run = frame.add_paragraph().add_run()
        run.text, run.font.name = text, latin
        fonts_ea = run._r.get_or_add_rPr().makeelement(f"{{{fonts.DML_NS}}}ea", {"typeface": ea})
        run._r.rPr.append(fonts_ea)
    src = tmp_path / "raw.pptx"
    prs.save(str(src))
    with zipfile.ZipFile(src) as zf:
        entries = {name: zf.read(name) for name in zf.namelist()}
    theme = fonts.ET.fromstring(entries["ppt/theme/theme1.xml"])
    major = theme.find(f".//{{{fonts.DML_NS}}}majorFont")
    major.find(f"{{{fonts.DML_NS}}}latin").set("typeface", "LXGW WenKai Lite")
    major.find(f"{{{fonts.DML_NS}}}ea").set("typeface", "KaiTi")
    entries["ppt/theme/theme1.xml"] = fonts.ET.tostring(theme)
    with zipfile.ZipFile(src, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)

    report = fonts.embed_pptx(src, output_pptx=tmp_path / "out.pptx", deck_dir=deck, fonts_dir=fdir)
    assert report["status"] == "embedded" and report["vendor_contract_ok"]
    assert _runs(tmp_path / "out.pptx") == {text: want for text, (*_rest, want) in pages.items()}
    assert {"LXGW WenKai Lite", "LXGW WenKai Lite Medium", "Smiley Sans Oblique"} <= {
        part["typeface"] for part in report["parts"]
    }
    lost = [w for w in report["warnings"] if "font stack" in w]
    assert len(lost) == 1 and "'SimHei' right after '得意黑'" in lost[0]


def test_the_chinese_serif_draws_the_figures_beside_it(tmp_path: Path):
    """PowerPoint loses embedded faces now and then; Noto Serif SC is on the machine and has the same figures, 1.25 times as wide here."""
    fdir = tmp_path / "fonts"
    for face, wide in (("SourceSerif4", 480), ("NotoSerifSC", 600)):
        name = {"SourceSerif4": "Source Serif 4", "NotoSerifSC": "Noto Serif SC"}[face]
        for style, weight in (("Regular", 400), ("Bold", 700)):
            build_fixture_ttf(fdir / f"{face}-{style}.ttf", family_name=name, style_name=style, weight=weight, advance=wide)
    build_fixture_ttf(fdir / "NotoSerifSC-Black.ttf", family_name="Noto Serif SC Black", weight=900, advance=640)
    deck = tmp_path / "deck"
    deck.mkdir()
    roles = {"heading": {"family": "'Source Serif 4', 'Noto Serif SC'", "weight": 700}, "body": {"family": "'Source Serif 4', 'Noto Serif SC'", "weight": 400}}
    roles["display"] = {**roles["heading"], "weight": 900}
    (deck / "style.json").write_text(json.dumps({"type": {"roles": roles}}), encoding="utf-8")

    from pptx import Presentation
    from pptx.util import Pt

    prs = Presentation()
    frame = prs.slides.add_slide(prs.slide_layouts[6]).shapes.add_textbox(0, 0, 100, 100).text_frame
    runs = {"123": ("+mn-lt", False), "45": ("Source Serif 4", False), "演示 12": ("+mn-lt", False), "6": ("+mn-lt", True)}
    slide = prs.slides[0]
    for text, bold in (("78", True), ("90", False)):
        run = slide.shapes.add_textbox(0, 0, 100, 100).text_frame.paragraphs[0].add_run()
        run.text, run.font.name, run.font.size, run.font.bold = text, "+mn-lt", Pt(100), bold
    for text, (face, italic) in runs.items():
        run = frame.add_paragraph().add_run()
        run.text, run.font.name, run.font.size, run.font.bold, run.font.italic = text, face, Pt(100), True, italic
    prs.save(str(tmp_path / "raw.pptx"))

    def look(path: Path) -> dict[str, tuple[str, float]]:
        shapes = Presentation(str(path)).slides[0].shapes
        for shape, pt, face in ((shapes[1], 75, "Noto Serif SC Black"), (shapes[2], 80, "+mn-lt")):
            run = shape.text_frame.paragraphs[0].runs[0]
            assert (run.font.name, run.font.size.pt, run.font.bold) == (face, pt, False)
            # the room on top makes up for the smaller size, so the figures stay on their line
            assert shape.text_frame.margin_top == 45720 + round((100 - pt) * 12700 * 0.973)
        return {r.text: (r.font.name, r.font.size.pt) for p in shapes[0].text_frame.paragraphs for r in p.runs}

    out = tmp_path / "out.pptx"
    report = fonts.embed_pptx(tmp_path / "raw.pptx", output_pptx=out, deck_dir=deck, fonts_dir=fdir)
    want = {"123": ("Noto Serif SC Black", 75), "45": ("Noto Serif SC Black", 75), "演示 12": ("+mn-lt", 100), "6": ("Source Serif 4", 100)}
    assert report["shared_serif_rewrites"] > 0 and look(out) == want
    with zipfile.ZipFile(out) as zf:
        theme = ET.fromstring(zf.read("ppt/theme/theme1.xml"))
    assert {el.get("typeface") for el in theme.iter(f"{{{fonts.DML_NS}}}latin")} == {"Noto Serif SC"}
    # a finished file may be done again: nothing shrinks twice
    again = fonts.embed_pptx(out, deck_dir=deck, fonts_dir=fdir)
    assert again["shared_serif_rewrites"] == 0 and look(out) == want


@pytest.mark.parametrize(
    ("stack", "lost"),
    [
        ("'LXGW WenKai Lite', serif", False),
        ("'Inter', 'LXGW WenKai Lite', 'KaiTi', serif", False),
        ("'Inter', 'LXGW WenKai Lite', 'Noto Serif SC'", True),
        ("'Inter', 'Smiley Sans Oblique', 'KaiTi'", True),
        ("'Inter', 'Noto Sans SC', 'LXGW WenKai Lite'", False),
        ("'Inter', 'Noto Sans SC'", False),
    ],
)
def test_stacks_that_would_lose_their_chinese(stack: str, lost: bool):
    assert bool(fonts.lost_cjk_stacks([stack])) is lost


def test_builtin_catalog_and_notices_match_the_lock_file():
    keys = ("file", "family", "typeface", "slot", "weight", "style")
    entries = json.loads(LOCK_FILE.read_text(encoding="utf-8"))["fonts"]
    assert [{k: e[k] for k in keys} for e in entries] == [dict(e) for e in fonts.BUILTIN_CATALOG]
    script = FETCH_SCRIPT.read_text(encoding="utf-8")
    notices = [line for line in fonts.OFL_LICENSE_TEXT.splitlines() if "Copyright 20" in line]
    assert len(notices) == 7 and all(line in script for line in notices)


def test_fetch_takes_one_pinned_font_out_of_an_archive(tmp_path: Path):
    ttf = build_fixture_ttf(tmp_path / "Face.ttf", family_name="Face").read_bytes()
    archive = tmp_path / "face.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("Face.ttf", ttf)
        zf.writestr("../outside.ttf", b"never extracted")

    def fetch(name: str, **changes) -> subprocess.CompletedProcess:
        entry = {
            "file": "Face.ttf", "sha256": hashlib.sha256(ttf).hexdigest(), "bytes": len(ttf),
            "url": archive.as_uri(), "archive_member": "Face.ttf",
            "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(), **changes,
        }  # fmt: skip
        lock = tmp_path / f"{name}.json"
        lock.write_text(json.dumps({"fonts": [entry]}), encoding="utf-8")
        command = [sys.executable, str(FETCH_SCRIPT), "--dir", str(tmp_path / name), "--lock", str(lock)]
        return subprocess.run(command, capture_output=True, text=True, check=False)

    assert fetch("good").returncode == 0
    assert (tmp_path / "good" / "Face.ttf").read_bytes() == ttf
    assert sorted(p.name for p in (tmp_path / "good").iterdir()) == ["Face.ttf", "OFL.txt"]
    for name, changes in (("tampered", {"archive_sha256": "0" * 64}), ("absent", {"archive_member": "No.ttf"})):
        result = fetch(name, **changes)
        assert result.returncode != 0 and "archive for Face.ttf" in result.stderr
        assert not list((tmp_path / name).glob("Face*"))


def test_real_fonts_if_present(tmp_path: Path):
    real_dir = REPO_ROOT / ".fonts"
    if not (real_dir / "Inter-Regular.ttf").is_file() or not (
        real_dir / "NotoSansSC-Regular.ttf"
    ).is_file():
        pytest.skip("real .fonts/ not populated locally (run scripts/fetch_fonts.py)")

    for preset_name, style in (
        ("keynote-apple", {"type": {"latin": "Inter", "cjk": "Noto Sans SC"}}),
        (
            "editorial-magazine",
            {
                "type": {
                    "roles": {
                        "display": {"family": "'Source Serif 4', 'Noto Serif SC'", "weight": 700},
                        "body": {"family": "'Inter', 'Noto Sans SC'", "weight": 400},
                    }
                }
            },
        ),
        ("swiss-data", {"type": {"latin": "Inter", "cjk": "Noto Sans SC"}}),
        (
            "cn-launch-stage",
            {"type": {"latin": "Inter", "cjk": "Noto Sans SC", "title_weight": 900}},
        ),
    ):
        res = fonts.resolve(style, fonts_dir=real_dir)
        assert res.available, preset_name
        assert res.fonts, preset_name
        assert res.missing_families == [], preset_name

    # Spot-check real TTF subset + EOT roundtrip
    sfnt, fmt, before, after, meta = fonts.subset_font_bytes(
        real_dir / "Inter-Regular.ttf", "FlowOS 2027"
    )
    assert fmt == "TTF(glyf)"
    assert after < before
    eot = fonts.wrap_as_eot(sfnt, meta, is_subset=True)
    parsed = fonts.verify_eot_payload(eot)
    assert parsed["magic"] == fonts.EOT_MAGIC
    assert parsed["version"] == fonts.EOT_VERSION_22


def test_a_prefix_named_only_in_text_survives_font_embedding() -> None:
    """``Requires="p159"`` names a prefix; written back as ``ns4``, PowerPoint refuses to open the file."""
    p = "http://schemas.openxmlformats.org/presentationml/2006/main"
    mc = "http://schemas.openxmlformats.org/markup-compatibility/2006"
    p159 = "http://schemas.microsoft.com/office/powerpoint/2015/09/main"
    xml = (
        f'<p:sld xmlns:p="{p}" xmlns:mc="{mc}" xmlns:p159="{p159}"><mc:AlternateContent><mc:Choice Requires="p159">'
        "<p159:morph/></mc:Choice></mc:AlternateContent></p:sld>"
    )
    assert "xmlns:p159=" in fonts.ET.tostring(fonts._parse(xml.encode()), encoding="unicode")
