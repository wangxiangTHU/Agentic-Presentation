"""Native PowerPoint shapes derived from the same boxes as the HTML preview."""

import re
import zipfile
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Inches, Pt

from agentic_presentation.schemas import ElementType, SlideIR


def _rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value.removeprefix("#"))


def render_presentation(
    slides: list[SlideIR], output: str | Path, assets: Path | None = None
) -> Path:
    if not slides:
        raise ValueError("Empty presentation")
    prs = Presentation()
    first = slides[0]
    prs.slide_width, prs.slide_height = Inches(first.width), Inches(first.height)
    for model in slides:
        if (model.width, model.height) != (first.width, first.height):
            raise ValueError("Mixed page sizes")
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = _rgb(model.tokens.background)
        for item in model.elements:
            x, y, w, h = [Inches(v) for v in (item.x, item.y, item.width, item.height)]
            if item.type == ElementType.TEXT:
                shape = slide.shapes.add_textbox(x, y, w, h)
                frame = shape.text_frame
                frame.auto_size = MSO_AUTO_SIZE.NONE
                frame.word_wrap = True
                frame.vertical_anchor = MSO_ANCHOR.TOP
                frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
                paragraph = frame.paragraphs[0]
                paragraph.text = item.text or ""
                paragraph.alignment = {
                    "left": PP_ALIGN.LEFT,
                    "center": PP_ALIGN.CENTER,
                    "right": PP_ALIGN.RIGHT,
                }[item.align]
                paragraph.space_before = paragraph.space_after = Pt(0)
                size = item.font_size or model.tokens.body_size
                paragraph.line_spacing = Pt(size * 1.2)
                paragraph.font.name = model.tokens.font_family
                paragraph.font.size = Pt(size)
                paragraph.font.bold = item.role in ("title", "metric")
                paragraph.font.color.rgb = _rgb(item.color or model.tokens.foreground)
            elif item.type == ElementType.IMAGE:
                if (
                    not assets
                    or not item.asset
                    or (assets / item.asset).resolve().parent != assets.resolve()
                ):
                    raise ValueError("Invalid picture reference")
                media = assets / item.asset
                with Image.open(media) as im:
                    scale = min(w / im.width, h / im.height)
                    iw, ih = round(scale * im.width), round(scale * im.height)
                shape = slide.shapes.add_picture(
                    str(media), x + (w - iw) // 2, y + (h - ih) // 2, iw, ih
                )
            elif item.type == ElementType.RECT:
                shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
                if item.fill:
                    shape.fill.solid()
                    shape.fill.fore_color.rgb = _rgb(item.fill)
                shape.line.fill.background()
                shape.shadow.inherit = False
            else:
                shape = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, x, y, x + w, y + h)
                shape.line.width = Pt(model.tokens.line_pt)
                shape.line.color.rgb = _rgb(item.color or model.tokens.accent)
            shape.name = item.id
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    prs.save(target)
    verify_pptx(target, slides)
    return target


def verify_pptx(path: Path, slides: list[SlideIR]) -> None:
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() or sum(
            bool(re.fullmatch(r"ppt/slides/slide\d+\.xml", n)) for n in archive.namelist()
        ) != len(slides):
            raise ValueError("Broken PPTX package or wrong slide count")
    deck = Presentation(path)
    if len(deck.slides) != len(slides):
        raise ValueError("Slide count mismatch")
    for page, model in zip(deck.slides, slides, strict=True):
        if (deck.slide_width, deck.slide_height) != (Inches(model.width), Inches(model.height)):
            raise ValueError("Slide size mismatch")
        if len(page.shapes) != len(model.elements):
            raise ValueError("Missing shape")
        for shape, el in zip(page.shapes, model.elements, strict=True):
            if shape.name != el.id:
                raise ValueError("Unexpected element ID")
            if el.type == "text" and (
                not shape.has_text_frame
                or shape.text.replace("\v", "\n") != (el.text or "").replace("\v", "\n")
            ):
                raise ValueError(f"Editable text mismatch for {el.id}")
