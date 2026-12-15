#!/usr/bin/env python3
"""Wave 0 Spike S1 prototype: subset fonts with fontTools, wrap as W3C EOT
(.fntdata), and embed into an existing PPTX via p:embeddedFontLst.

Usage (requires fontTools + python-pptx + lxml):
    uv run --no-project --with fonttools --with python-pptx --with lxml \\
        python docs/spikes/embed_fonts_proto.py \\
        work/spike/product-launch/exports/product-launch.pptx \\
        work/spike/product-launch/exports/product-launch-embedded.pptx \\
        --fonts-dir .fonts \\
        --rewrite-theme-latin "Inter" \\
        --rewrite-theme-ea "Noto Sans SC"
"""

from __future__ import annotations

import argparse
import io
import json
import re
import struct
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from fontTools.subset import Options as SubsetOptions
from fontTools.subset import Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

PML_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
DML_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"

FONT_REL_TYPE = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/font"
)
FONT_CONTENT_TYPE = "application/x-fontdata"

EOT_VERSION_22 = 0x00020002
EOT_MAGIC = 0x504C
EOT_FLAG_TTEMBED_SUBSET = 0x00000001
EOT_ROOTSTRING_CS_XORKEY = 0x50475342

ET.register_namespace("p", PML_NS)
ET.register_namespace("a", DML_NS)
ET.register_namespace("r", REL_NS)


@dataclass
class FontSpec:
    typeface: str
    slot: str  # regular | bold | italic | boldItalic
    path: Path
    vf_weight: int | None = None


@dataclass
class EmbeddedPartReport:
    typeface: str
    slot: str
    source_file: str
    outline_format: str
    source_bytes: int
    subset_font_bytes: int
    eot_bytes: int
    glyphs_before: int
    glyphs_after: int
    part_name: str
    rel_id: str


def extract_pptx_text(pptx_path: Path) -> str:
    """Extract all text from slide XMLs (including shapes inside <p:grpSp>)."""
    chunks: list[str] = []
    with zipfile.ZipFile(pptx_path, "r") as zf:
        xml_parts = sorted(
            n
            for n in zf.namelist()
            if (
                (n.startswith("ppt/slides/slide") and n.endswith(".xml"))
                or (n.startswith("ppt/notesSlides/notesSlide") and n.endswith(".xml"))
            )
        )
        for name in xml_parts:
            root = ET.fromstring(zf.read(name))
            for elem in root.iter(f"{{{DML_NS}}}t"):
                if elem.text:
                    chunks.append(elem.text)
    return "".join(chunks)


def subset_font_bytes(
    font_path: Path,
    text: str,
    *,
    vf_weight: int | None = None,
) -> tuple[bytes, str, int, int, dict[str, object]]:
    """Subset a static TTF/OTF (or instantiated VF TTF) to glyphs used in text.

    Returns (raw_sfnt_bytes, outline_format, glyphs_before, glyphs_after, meta).
    """
    tt = TTFont(font_path)
    if "fvar" in tt and vf_weight is not None:
        tt = instancer.instantiateVariableFont(
            tt, {"wght": float(vf_weight)}, inplace=True
        )
    outline_format = (
        "TTF(glyf)"
        if "glyf" in tt
        else ("OTF(CFF)" if "CFF " in tt else "OTHER")
    )
    glyphs_before = len(tt.getGlyphOrder())

    # Always keep basic space + ASCII digits/punctuation so fallback metrics work cleanly
    keep_text = text + " 0123456789%.,:-/()"
    options = SubsetOptions()
    options.notdef_outline = True
    options.recommended_glyphs = True
    options.name_IDs = ["*"]
    options.name_legacy = True
    options.name_languages = ["*"]
    options.layout_features = ["kern", "liga", "tnum", "pnum", "ccmp", "locl"]
    options.drop_tables += ["DSIG"]

    subsetter = Subsetter(options=options)
    subsetter.populate(text=keep_text)
    subsetter.subset(tt)

    glyphs_after = len(tt.getGlyphOrder())

    buf = io.BytesIO()
    tt.save(buf)
    sfnt_bytes = buf.getvalue()

    # Reload to read accurate post-subset metadata (head.checkSumAdjustment, OS/2, name)
    tt_sub = TTFont(io.BytesIO(sfnt_bytes))
    os2 = tt_sub["OS/2"]
    head = tt_sub["head"]
    name_tbl = tt_sub["name"]

    panose_bytes = bytes(
        [
            os2.panose.bFamilyType,
            os2.panose.bSerifStyle,
            os2.panose.bWeight,
            os2.panose.bProportion,
            os2.panose.bContrast,
            os2.panose.bStrokeVariation,
            os2.panose.bArmStyle,
            os2.panose.bLetterForm,
            os2.panose.bMidline,
            os2.panose.bXHeight,
        ]
    )
    meta = {
        "panose": panose_bytes,
        "panose_hex": panose_bytes.hex().upper(),
        "italic": 1 if (os2.fsSelection & 0x01) else 0,
        "weight": int(os2.usWeightClass),
        "fsType": int(os2.fsType),
        "ur1": int(os2.ulUnicodeRange1),
        "ur2": int(os2.ulUnicodeRange2),
        "ur3": int(os2.ulUnicodeRange3),
        "ur4": int(os2.ulUnicodeRange4),
        "cp1": int(getattr(os2, "ulCodePageRange1", 0)),
        "cp2": int(getattr(os2, "ulCodePageRange2", 0)),
        "checkSumAdjustment": int(head.checkSumAdjustment),
        "family_name": name_tbl.getDebugName(1) or font_path.stem,
        "style_name": name_tbl.getDebugName(2) or "Regular",
        "version_name": name_tbl.getDebugName(5) or "Version 1.0",
        "full_name": name_tbl.getDebugName(4) or font_path.stem,
    }
    tt_sub.close()
    tt.close()
    return sfnt_bytes, outline_format, glyphs_before, glyphs_after, meta


def wrap_as_eot(
    sfnt_bytes: bytes,
    meta: dict[str, object],
    *,
    is_subset: bool = True,
    charset: int = 0x01,
) -> bytes:
    """Wrap raw SFNT font bytes in an uncompressed W3C EOT 2.2 (0x00020002) header.

    Reference: W3C Member Submission 'Embedded OpenType (EOT) File Format', §3.3 & §4.3.2.
    All EOT header numeric fields are little-endian; name strings are UTF-16LE.
    """
    family_u16 = str(meta["family_name"]).encode("utf-16-le")
    style_u16 = str(meta["style_name"]).encode("utf-16-le")
    version_u16 = str(meta["version_name"]).encode("utf-16-le")
    full_u16 = str(meta["full_name"]).encode("utf-16-le")
    root_u16 = b""  # Empty RootString => permitted anywhere (OFL font)

    flags = EOT_FLAG_TTEMBED_SUBSET if is_subset else 0
    panose = bytes(meta["panose"])
    assert len(panose) == 10

    # Fixed 82-byte prefix before Padding1..FamilyName..FontData
    # Wait: let's assemble header dynamically so EOTSize is exact.
    tail = bytearray()
    # Padding1 + FamilyNameSize + FamilyName
    tail += struct.pack("<HH", 0, len(family_u16)) + family_u16
    # Padding2 + StyleNameSize + StyleName
    tail += struct.pack("<HH", 0, len(style_u16)) + style_u16
    # Padding3 + VersionNameSize + VersionName
    tail += struct.pack("<HH", 0, len(version_u16)) + version_u16
    # Padding4 + FullNameSize + FullName
    tail += struct.pack("<HH", 0, len(full_u16)) + full_u16
    # Version 0x00020001+ : Padding5 + RootStringSize + RootString
    tail += struct.pack("<HH", 0, len(root_u16)) + root_u16
    # Version 0x00020002 : RootStringCheckSum, EUDCCodePage, Padding6, SignatureSize,
    #                      EUDCFlags, EUDCFontSize
    root_cs = (sum(root_u16) ^ EOT_ROOTSTRING_CS_XORKEY) & 0xFFFFFFFF
    tail += struct.pack("<IIHHII", root_cs, 0, 0, 0, 0, 0)

    fixed_fmt = "<4I10sBBIHH4I2II4I"
    fixed_size = struct.calcsize(fixed_fmt)  # 80 bytes
    eot_size = fixed_size + len(tail) + len(sfnt_bytes)

    fixed = struct.pack(
        fixed_fmt,
        eot_size,
        len(sfnt_bytes),
        EOT_VERSION_22,
        flags,
        panose,
        charset & 0xFF,
        int(meta["italic"]) & 0xFF,
        int(meta["weight"]),
        int(meta["fsType"]),
        EOT_MAGIC,
        int(meta["ur1"]),
        int(meta["ur2"]),
        int(meta["ur3"]),
        int(meta["ur4"]),
        int(meta["cp1"]),
        int(meta["cp2"]),
        int(meta["checkSumAdjustment"]),
        0,
        0,
        0,
        0,
    )
    assert len(fixed) == fixed_size
    eot_bytes = fixed + bytes(tail) + sfnt_bytes
    assert len(eot_bytes) == eot_size
    return eot_bytes


def verify_eot_payload(eot_bytes: bytes) -> dict[str, object]:
    """Parse back an EOT 2.2 payload and reload its inner SFNT bytes with fontTools."""
    (
        eot_size,
        font_data_size,
        version,
        flags,
        panose,
        charset,
        italic,
        weight,
        fs_type,
        magic,
    ) = struct.unpack_from("<IIII10sBBIHH", eot_bytes, 0)
    if eot_size != len(eot_bytes):
        raise ValueError(f"EOTSize mismatch: header={eot_size}, actual={len(eot_bytes)}")
    if magic != EOT_MAGIC:
        raise ValueError(f"Invalid EOT MagicNumber: {magic:#06x}")
    if version != EOT_VERSION_22:
        raise ValueError(f"Unexpected EOT version: {version:#010x}")
    font_data = eot_bytes[-font_data_size:]
    tt = TTFont(io.BytesIO(font_data))
    glyph_count = len(tt.getGlyphOrder())
    tt.close()
    return {
        "eot_size": eot_size,
        "font_data_size": font_data_size,
        "version": f"{version:#010x}",
        "flags": f"{flags:#010x}",
        "magic": f"{magic:#06x}",
        "weight": weight,
        "fsType": fs_type,
        "reloaded_glyphs": glyph_count,
    }


def _rewrite_theme_fonts(
    theme_xml: bytes, latin_face: str | None, ea_face: str | None
) -> bytes:
    """Update majorFont/minorFont latin & ea typefaces in ppt/theme/theme1.xml."""
    if not latin_face and not ea_face:
        return theme_xml
    root = ET.fromstring(theme_xml)
    for bucket in ("majorFont", "minorFont"):
        node = root.find(f".//{{{DML_NS}}}{bucket}")
        if node is None:
            continue
        if latin_face:
            for tag in ("latin", "cs"):
                el = node.find(f"{{{DML_NS}}}{tag}")
                if el is not None:
                    el.set("typeface", latin_face)
        if ea_face:
            el = node.find(f"{{{DML_NS}}}ea")
            if el is not None:
                el.set("typeface", ea_face)
            for el in node.findall(f"{{{DML_NS}}}font"):
                if el.attrib.get("script") in {"Hans", "Hant", "Jpan", "Hang"}:
                    el.set("typeface", ea_face)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def embed_fonts_into_pptx(
    input_pptx: Path,
    output_pptx: Path,
    font_specs: list[FontSpec],
    *,
    rewrite_theme_latin: str | None = None,
    rewrite_theme_ea: str | None = None,
) -> dict[str, object]:
    """Subset, EOT-wrap, and embed fonts into a copy of input_pptx."""
    deck_text = extract_pptx_text(input_pptx)
    unique_chars = sorted(set(deck_text))
    cjk_count = sum(1 for c in unique_chars if "\u4e00" <= c <= "\u9fff")

    with zipfile.ZipFile(input_pptx, "r") as zin:
        entries = {name: zin.read(name) for name in zin.namelist()}

    if rewrite_theme_latin or rewrite_theme_ea:
        for name in list(entries):
            if name.startswith("ppt/theme/theme") and name.endswith(".xml"):
                entries[name] = _rewrite_theme_fonts(
                    entries[name], rewrite_theme_latin, rewrite_theme_ea
                )

    pres_root = ET.fromstring(entries["ppt/presentation.xml"])
    rels_root = ET.fromstring(entries["ppt/_rels/presentation.xml.rels"])
    ct_root = ET.fromstring(entries["[Content_Types].xml"])

    # Remove any prior font relationships/parts for idempotency
    for rel in list(rels_root):
        if rel.attrib.get("Type") == FONT_REL_TYPE:
            rels_root.remove(rel)
    for name in list(entries):
        if name.startswith("ppt/fonts/") and name.endswith(".fntdata"):
            del entries[name]

    # Allocate fresh rIds
    existing_rids = [
        int(m.group(1))
        for rel in rels_root
        if (m := re.fullmatch(r"rId(\d+)", rel.attrib.get("Id", "")))
    ]
    next_rid = max(existing_rids, default=0) + 1

    # Group slots by typeface while preserving order
    by_typeface: dict[str, list[tuple[FontSpec, bytes, dict[str, object], str, int, int, int]]] = {}
    for spec in font_specs:
        sfnt_bytes, outline_fmt, g_before, g_after, meta = subset_font_bytes(
            spec.path, deck_text, vf_weight=spec.vf_weight
        )
        eot_bytes = wrap_as_eot(sfnt_bytes, meta, is_subset=True)
        verify_eot_payload(eot_bytes)
        by_typeface.setdefault(spec.typeface, []).append(
            (spec, eot_bytes, meta, outline_fmt, len(sfnt_bytes), g_before, g_after)
        )

    embedded_lst = ET.Element(f"{{{PML_NS}}}embeddedFontLst")
    reports: list[EmbeddedPartReport] = []
    font_index = 1

    for typeface, items in by_typeface.items():
        ef_elem = ET.SubElement(embedded_lst, f"{{{PML_NS}}}embeddedFont")
        first_meta = items[0][2]
        ET.SubElement(
            ef_elem,
            f"{{{PML_NS}}}font",
            {
                "typeface": typeface,
                "panose": str(first_meta["panose_hex"]),
                "pitchFamily": "34",
                "charset": "0",
            },
        )
        for spec, eot_bytes, _meta, outline_fmt, sub_len, g_before, g_after in items:
            part_filename = f"font{font_index}.fntdata"
            part_zip_path = f"ppt/fonts/{part_filename}"
            rid = f"rId{next_rid}"
            next_rid += 1
            font_index += 1

            entries[part_zip_path] = eot_bytes
            ET.SubElement(
                rels_root,
                f"{{{PKG_REL_NS}}}Relationship",
                {
                    "Id": rid,
                    "Type": FONT_REL_TYPE,
                    "Target": f"fonts/{part_filename}",
                },
            )
            ET.SubElement(
                ef_elem,
                f"{{{PML_NS}}}{spec.slot}",
                {f"{{{REL_NS}}}id": rid},
            )
            reports.append(
                EmbeddedPartReport(
                    typeface=typeface,
                    slot=spec.slot,
                    source_file=spec.path.name,
                    outline_format=outline_fmt,
                    source_bytes=spec.path.stat().st_size,
                    subset_font_bytes=sub_len,
                    eot_bytes=len(eot_bytes),
                    glyphs_before=g_before,
                    glyphs_after=g_after,
                    part_name=part_zip_path,
                    rel_id=rid,
                )
            )

    # Set presentation flags required by PowerPoint to read embeddedFontLst
    pres_root.set("embedTrueTypeFonts", "1")
    pres_root.set("saveSubsetFonts", "1")

    existing_ef = pres_root.find(f"{{{PML_NS}}}embeddedFontLst")
    if existing_ef is not None:
        idx = list(pres_root).index(existing_ef)
        pres_root.remove(existing_ef)
    else:
        dts = pres_root.find(f"{{{PML_NS}}}defaultTextStyle")
        idx = list(pres_root).index(dts) if dts is not None else len(pres_root)
    pres_root.insert(idx, embedded_lst)

    # Register fntdata content type if absent
    has_fntdata_ct = any(
        el.tag == f"{{{CT_NS}}}Default"
        and el.attrib.get("Extension", "").lower() == "fntdata"
        for el in ct_root
    )
    if not has_fntdata_ct:
        ET.SubElement(
            ct_root,
            f"{{{CT_NS}}}Default",
            {"Extension": "fntdata", "ContentType": FONT_CONTENT_TYPE},
        )

    entries["ppt/presentation.xml"] = ET.tostring(
        pres_root, encoding="utf-8", xml_declaration=True
    )
    entries["ppt/_rels/presentation.xml.rels"] = ET.tostring(
        rels_root, encoding="utf-8", xml_declaration=True
    )
    entries["[Content_Types].xml"] = ET.tostring(
        ct_root, encoding="utf-8", xml_declaration=True
    )

    output_pptx.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_pptx, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for name, data in entries.items():
            zout.writestr(name, data)

    # Validation pass 1: python-pptx re-open
    from pptx import Presentation

    prs = Presentation(str(output_pptx))
    reopened_slides = len(prs.slides)

    # Validation pass 2: XML parse every XML/rels part + check compressed sizes
    compressed_sizes: dict[str, int] = {}
    with zipfile.ZipFile(output_pptx, "r") as zchk:
        for info in zchk.infolist():
            if info.filename.endswith((".xml", ".rels")):
                ET.fromstring(zchk.read(info.filename))
            if info.filename.startswith("ppt/fonts/"):
                compressed_sizes[info.filename] = info.compress_size

    # Validation pass 3: vendor/ppt-master/scripts/pptx_embedded_fonts.py contract
    vendor_scripts = Path(__file__).resolve().parents[2] / "vendor" / "ppt-master" / "scripts"
    vendor_contract_ok = False
    vendor_typefaces: list[str] = []
    if vendor_scripts.is_dir():
        sys.path.insert(0, str(vendor_scripts))
        try:
            import pptx_embedded_fonts as pef

            with zipfile.ZipFile(output_pptx, "r") as zchk:
                p_root = ET.fromstring(zchk.read("ppt/presentation.xml"))
                r_root = ET.fromstring(zchk.read("ppt/_rels/presentation.xml.rels"))
                rels_map = {}
                for rel in r_root:
                    rid = rel.attrib.get("Id", "")
                    target = rel.attrib.get("Target", "")
                    if target and not target.startswith("ppt/"):
                        target = f"ppt/{target}"
                    rels_map[rid] = {
                        "type": rel.attrib.get("Type", ""),
                        "target": target,
                        "external": rel.attrib.get("TargetMode") == "External",
                    }
                bundle = pef.capture_embedded_fonts(
                    p_root, rels_map, lambda p: zchk.read(p)
                )
                assert bundle is not None
                vendor_typefaces = list(pef.embedded_font_typefaces(bundle))
                vendor_contract_ok = True
        finally:
            if str(vendor_scripts) in sys.path:
                sys.path.remove(str(vendor_scripts))

    return {
        "input_pptx": str(input_pptx),
        "output_pptx": str(output_pptx),
        "input_bytes": input_pptx.stat().st_size,
        "output_bytes": output_pptx.stat().st_size,
        "delta_bytes": output_pptx.stat().st_size - input_pptx.stat().st_size,
        "unique_chars": len(unique_chars),
        "unique_cjk_chars": cjk_count,
        "python_pptx_reopened_slides": reopened_slides,
        "vendor_contract_ok": vendor_contract_ok,
        "vendor_typefaces": vendor_typefaces,
        "parts": [
            {
                "typeface": r.typeface,
                "slot": r.slot,
                "source_file": r.source_file,
                "outline_format": r.outline_format,
                "source_bytes": r.source_bytes,
                "subset_font_bytes": r.subset_font_bytes,
                "eot_bytes": r.eot_bytes,
                "zip_compressed_bytes": compressed_sizes.get(r.part_name, 0),
                "glyphs_before": r.glyphs_before,
                "glyphs_after": r.glyphs_after,
                "part_name": r.part_name,
                "rel_id": r.rel_id,
            }
            for r in reports
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Wave 0 S1 PPTX font embedding prototype")
    parser.add_argument("input_pptx", type=Path)
    parser.add_argument("output_pptx", type=Path)
    parser.add_argument("--fonts-dir", type=Path, default=Path(".fonts"))
    parser.add_argument("--rewrite-theme-latin", default="Inter")
    parser.add_argument("--rewrite-theme-ea", default="Noto Sans SC")
    parser.add_argument(
        "--cjk-mode",
        choices=("noto-ttf", "source-han-vf", "source-han-otf"),
        default="noto-ttf",
        help="Compare Google Fonts static Noto TTF vs Adobe VF TTF instantiated vs Adobe CFF OTF",
    )
    args = parser.parse_args(argv)

    fd = args.fonts_dir
    specs = [
        FontSpec("Inter", "regular", fd / "Inter-Regular.ttf"),
        FontSpec("Inter", "bold", fd / "Inter-Bold.ttf"),
    ]
    if args.cjk_mode == "noto-ttf":
        specs += [
            FontSpec("Noto Sans SC", "regular", fd / "NotoSansSC-Regular.ttf"),
            FontSpec("Noto Sans SC", "bold", fd / "NotoSansSC-Bold.ttf"),
        ]
    elif args.cjk_mode == "source-han-vf":
        specs += [
            FontSpec("Source Han Sans CN", "regular", fd / "SourceHanSansCN-VF.ttf", vf_weight=400),
            FontSpec("Source Han Sans CN", "bold", fd / "SourceHanSansCN-VF.ttf", vf_weight=700),
        ]
    elif args.cjk_mode == "source-han-otf":
        specs += [
            FontSpec("Source Han Sans CN", "regular", fd / "SourceHanSansCN-Regular.otf"),
            FontSpec("Source Han Sans CN", "bold", fd / "SourceHanSansCN-Bold.otf"),
        ]

    report = embed_fonts_into_pptx(
        args.input_pptx,
        args.output_pptx,
        specs,
        rewrite_theme_latin=args.rewrite_theme_latin,
        rewrite_theme_ea=args.rewrite_theme_ea,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
