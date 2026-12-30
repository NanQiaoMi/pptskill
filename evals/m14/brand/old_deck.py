"""An old deck of an invented farm brand (山禾): its own theme colours, a commercial font, a logo on the master."""

from __future__ import annotations

import io
import re
from pathlib import Path

from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

GREEN, AMBER, INK = "#00A36C", "#F2A900", "#17302A"
THEME = {"dk1": INK, "lt1": "#FFFFFF", "dk2": "#0B4F3A", "lt2": "#F3F7F2", "accent1": GREEN, "accent2": AMBER,
         "accent3": "#7A8F87", "accent4": "#2F6FDE", "accent5": "#C8D8CF", "accent6": "#5A3E2B", "hlink": GREEN, "folHlink": "#7A8F87"}
FONTS = {"latin": "Georgia", "ea": "方正兰亭黑"}


def logo(light: bool = False, box: str | None = None) -> bytes:
    """Three fields rising to a hill, 3:1, on a transparent ground (or on a box of its own)."""
    image = Image.new("RGBA", (720, 240), box or (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    main, second = ("#FFFFFF", "#FFFFFF") if light else (INK, GREEN)
    draw.polygon([(10, 220), (120, 30), (230, 220)], fill=main)
    draw.polygon([(150, 220), (250, 80), (350, 220)], fill=second)
    for i in range(3):
        draw.rectangle((400, 50 + 60 * i, 700 - 70 * i, 80 + 60 * i), fill=main)
    data = io.BytesIO()
    image.save(data, "PNG")
    return data.getvalue()


def _retheme(xml: str) -> str:
    for slot, value in THEME.items():
        xml = re.sub(rf"(<a:{slot}>).*?(</a:{slot}>)", rf'\g<1><a:srgbClr val="{value[1:]}"/>\g<2>', xml, flags=re.S)
    for kind in ("major", "minor"):
        def fonts(m: re.Match[str]) -> str:
            part = re.sub(r'<a:latin typeface="[^"]*"', f'<a:latin typeface="{FONTS["latin"]}"', m[0], count=1)
            return re.sub(r'<a:ea typeface="[^"]*"', f'<a:ea typeface="{FONTS["ea"]}"', part, count=1)
        xml = re.sub(rf"<a:{kind}Font>.*?</a:{kind}Font>", fonts, xml, flags=re.S)
    return xml


def build(path: Path, *, themed: bool = True) -> Path:
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    master = deck.slide_masters[0]
    theme = next(rel.target_part for rel in master.part.rels.values() if rel.reltype.endswith("/theme"))
    if themed:
        theme._blob = _retheme(theme.blob.decode("utf-8")).encode("utf-8")
        master.shapes._spTree.append(_picture(deck, master, logo()))
    for title in ("山禾春耕计划", "三块试验田", "收成比去年高", "谢谢"):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.4), deck.slide_height)
        bar.fill.solid()
        bar.fill.fore_color.theme_color = MSO_THEME_COLOR.ACCENT_1
        box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(8), Inches(1))
        run = box.text_frame.paragraphs[0].add_run()
        run.text, run.font.size = title, Pt(40)
        run.font.color.rgb = RGBColor.from_string(INK[1:] if themed else "333333")
        tag = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(10), Inches(5), Inches(1), Inches(1))
        tag.fill.solid()
        tag.fill.fore_color.rgb = RGBColor.from_string((AMBER if themed else "#4472C4")[1:])
    deck.save(path)
    return path


def _picture(deck: Presentation, master, data: bytes):
    """python-pptx adds pictures to slides only: draw it on a scratch slide, then move it to the master."""
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    picture = slide.shapes.add_picture(io.BytesIO(data), Inches(11), Inches(0.3), width=Inches(1.8))
    image_part = slide.part.related_part(picture._element.blip_rId)
    rel_id = master.part.relate_to(image_part, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image")
    element = picture._element
    element.getparent().remove(element)
    element.blipFill.blip.rEmbed = rel_id
    ids = deck.slides._sldIdLst
    deck.part.drop_rel(ids[-1].rId)
    ids.remove(ids[-1])
    return element
