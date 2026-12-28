"""Native editable PPTX renderer for the initial Slide IR element set."""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

from agentic_presentation.schemas import ElementType, SlideIR


def _rgb(value: str) -> RGBColor:
    value = value.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"Expected #RRGGBB color, got {value!r}")
    return RGBColor(*(int(value[i:i+2], 16) for i in (0, 2, 4)))


def render_presentation(slides: list[SlideIR], output: str | Path) -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    for slide_ir in slides:
        slide = prs.slides.add_slide(blank)
        for item in slide_ir.elements:
            x, y = Inches(item.x), Inches(item.y)
            w, h = Inches(item.width), Inches(item.height)
            if item.type == ElementType.TEXT:
                shape = slide.shapes.add_textbox(x, y, w, h)
                frame = shape.text_frame
                frame.word_wrap = True
                paragraph = frame.paragraphs[0]
                paragraph.text = item.text or ""
                if item.font_size:
                    paragraph.font.size = Pt(item.font_size)
                if item.color:
                    paragraph.font.color.rgb = _rgb(item.color)
            elif item.type == ElementType.RECT:
                from pptx.enum.shapes import MSO_SHAPE
                shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
                if item.fill:
                    shape.fill.solid()
                    shape.fill.fore_color.rgb = _rgb(item.fill)
                shape.line.fill.background()
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    prs.save(target)
    return target
