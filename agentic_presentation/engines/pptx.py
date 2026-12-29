"""Native PowerPoint shapes derived from the same boxes as the HTML preview."""

import re
import zipfile
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_COLOR_TYPE, MSO_FILL
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

from agentic_presentation.schemas import FADE_STOPS, ElementType, SlideIR


def _rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value.removeprefix("#"))


def _contour(shape, points):
    """Closed editable path with the same normalized vertices as CSS clip-path."""
    props = shape._element.spPr
    node = OxmlElement("a:custGeom")
    for tag in ("avLst", "gdLst", "ahLst", "cxnLst", "rect", "pathLst"):
        node.append(OxmlElement(f"a:{tag}"))
    node[-2].attrib.update({"l": "l", "t": "t", "r": "r", "b": "b"})
    path = OxmlElement("a:path")
    path.set("w", "100000")
    path.set("h", "100000")
    node[-1].append(path)
    for i, (x, y) in enumerate(points):
        command = OxmlElement("a:lnTo" if i else "a:moveTo")
        pt = OxmlElement("a:pt")
        pt.set("x", str(round(x * 100000)))
        pt.set("y", str(round(y * 100000)))
        command.append(pt)
        path.append(command)
    path.append(OxmlElement("a:close"))
    props.replace(props.prstGeom, node)


def _shade(shape, item):
    # An editable native linear fill, preserving the full picture below it.
    fill = OxmlElement("a:gradFill")
    stops = OxmlElement("a:gsLst")
    fill.append(stops)
    for percent, weight in FADE_STOPS:
        stop = OxmlElement("a:gs")
        stop.set("pos", str(percent * 1000))
        color = OxmlElement("a:srgbClr")
        color.set("val", item.fill[1:])
        alpha = OxmlElement("a:alpha")
        alpha.set("val", str(round(weight * item.strength * item.opacity * 100000)))
        color.append(alpha)
        stop.append(color)
        stops.append(stop)
    line = OxmlElement("a:lin")
    line.set(
        "ang", str(60000 * {"left": 0, "top": 90, "right": 180, "bottom": 270}[item.fade_from])
    )
    line.set("scaled", "0")
    fill.append(line)
    shape._element.spPr.insert_element_before(
        fill, "a:ln", "a:effectLst", "a:effectDag", "a:extLst"
    )


def _material(shape, item):
    mat = item.material
    props = shape._element.spPr
    if mat.geometry == "orbit":
        shape.fill.background()
        shape.line.color.rgb = _rgb(item.fill)
        shape.line.width = Pt(0.8)
        dash = OxmlElement("a:prstDash")
        dash.set("val", "sysDash")
        props.ln.append(dash)
    elif mat.stops:
        grad = OxmlElement("a:gradFill")
        group = OxmlElement("a:gsLst")
        grad.append(group)
        for pos, rgb in mat.stops:
            stop = OxmlElement("a:gs")
            stop.set("pos", str(round(pos * 100000)))
            clr = OxmlElement("a:srgbClr")
            clr.set("val", rgb[1:])
            alpha = OxmlElement("a:alpha")
            alpha.set("val", str(round(item.opacity * 100000)))
            clr.append(alpha)
            stop.append(clr)
            group.append(stop)
        if mat.radial:
            line = OxmlElement("a:path")
            line.set("path", "circle")
            pos = OxmlElement("a:fillToRect")
            pos.attrib.update({"l": "30000", "t": "72000", "r": "70000", "b": "28000"})
            line.append(pos)
        else:
            line = OxmlElement("a:lin")
            line.attrib.update({"ang": str(60000 * mat.angle), "scaled": "0"})
        grad.append(line)
        props.replace(props.solidFill, grad)
    if mat.shadow:
        effects = props.find("{*}effectLst")
        if effects is None:
            effects = OxmlElement("a:effectLst")
            props.insert_element_before(effects, "a:scene3d", "a:sp3d", "a:extLst")
        shadow = OxmlElement("a:outerShdw")
        shadow.attrib.update(
            {
                "blurRad": str(Pt(30 if mat.radial else 16)),
                "dist": str(Pt(16 if mat.radial else 6)),
                "dir": "8100000" if mat.radial else "5400000",
                "algn": "ctr",
                "rotWithShape": "0",
            }
        )
        tint = OxmlElement("a:srgbClr")
        tint.set("val", mat.shadow[1:])
        alpha = OxmlElement("a:alpha")
        alpha.set("val", "37000" if mat.radial else "18500")
        tint.append(alpha)
        shadow.append(tint)
        effects.append(shadow)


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
                if item.unit_scale < 1 and not item.emphasis:
                    from .type_runs import metric_runs

                    for part, scale in metric_runs(item.text, item.unit_scale):
                        run = paragraph.add_run()
                        run.text = part
                        run.font.size = Pt(item.font_size * scale)
                elif item.emphasis:
                    word, tone = item.emphasis
                    before, found, after = item.text.partition(word)
                    for part, marked in [(before, False), (found, True), (after, False)]:
                        if part:
                            run = paragraph.add_run()
                            run.text = part
                            if marked:
                                run.font.color.rgb = _rgb(tone)
                else:
                    paragraph.text = item.text or ""
                paragraph.alignment = {
                    "left": PP_ALIGN.LEFT,
                    "center": PP_ALIGN.CENTER,
                    "right": PP_ALIGN.RIGHT,
                }[item.align]
                paragraph.space_before = paragraph.space_after = Pt(0)
                size = item.font_size or model.tokens.body_size
                paragraph.line_spacing = Pt(size * 1.2)
                paragraph.font.name = item.font_family or model.tokens.font_family
                if item.font_family:
                    east = OxmlElement("a:ea")
                    east.set("typeface", item.font_family)
                    paragraph.font._rPr.append(east)
                if re.search(r"[\u3400-\u9fff]", item.text or ""):
                    paragraph.font._rPr.set("lang", "zh-CN")
                    paragraph._p.get_or_add_pPr().set("eaLnBrk", "1")
                    paragraph._p.get_or_add_pPr().set("hangingPunct", "1")
                if item.vertical:
                    frame._txBody.bodyPr.set("vert", "eaVert")
                if item.tracking_em:
                    paragraph.font._rPr.set("spc", str(round(item.tracking_em * size * 100)))
                paragraph.font.size = Pt(size)
                paragraph.font.bold = (
                    item.bold if item.bold is not None else item.role in ("title", "metric")
                )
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
                    fit = max if item.fit == "cover" else min
                    scale = fit(w / im.width, h / im.height)
                    iw, ih = max(1, round(scale * im.width)), max(1, round(scale * im.height))
                if item.fit == "cover":
                    # Preserve the full source in the PPTX. Match CSS object-position.
                    shape = slide.shapes.add_picture(str(media), x, y, w, h)
                    dx, dy = 1 - w / iw, 1 - h / ih
                    shape.crop_left, shape.crop_right = dx * item.focus_x, dx * (1 - item.focus_x)
                    shape.crop_top, shape.crop_bottom = dy * item.focus_y, dy * (1 - item.focus_y)
                else:
                    shape = slide.shapes.add_picture(
                        str(media),
                        x + round((w - iw) * item.focus_x),
                        y + round((h - ih) * item.focus_y),
                        iw,
                        ih,
                    )
            elif item.type == ElementType.RECT:
                kind = MSO_SHAPE.ROUNDED_RECTANGLE if item.radius else MSO_SHAPE.RECTANGLE
                if item.material and item.material.geometry != "rect":
                    kind = MSO_SHAPE.OVAL
                shape = slide.shapes.add_shape(kind, x, y, w, h)
                if item.radius and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
                    shape.adjustments[0] = min(0.5, item.radius / min(item.width, item.height))
                if item.contour:
                    _contour(shape, item.contour)
                if item.fade_from:
                    _shade(shape, item)
                elif item.fill:
                    shape.fill.solid()
                    shape.fill.fore_color.rgb = _rgb(item.fill)
                    if item.opacity < 1:
                        alpha = OxmlElement("a:alpha")
                        alpha.set("val", str(round(item.opacity * 100000)))
                        shape._element.spPr.solidFill.srgbClr.append(alpha)
                shape.line.fill.background()
                shape.shadow.inherit = False
                if item.material:
                    _material(shape, item)
            else:
                shape = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, x, y, x + w, y + h)
                shape.line.width = Pt(model.tokens.line_pt)
                shape.line.color.rgb = _rgb(item.color or model.tokens.accent)
            shape.name = item.id
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    prs.save(target)
    verify_pptx(target, slides, assets)
    return target


def verify_pptx(path: Path, slides: list[SlideIR], assets: Path | None = None) -> None:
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
            if el.type == "rect" and el.role == "bar":
                bounds = (shape.left, shape.top, shape.width, shape.height)
                expected = tuple(Inches(v) for v in (el.x, el.y, el.width, el.height))
                if (
                    bounds != expected
                    or not hasattr(shape, "fill")
                    or shape.fill.type != MSO_FILL.SOLID
                    or shape.fill.fore_color.type != MSO_COLOR_TYPE.RGB
                    or shape.fill.fore_color.rgb != _rgb(el.fill)
                ):
                    raise ValueError(f"Bar geometry or color mismatch for {el.id}")
            if el.type == "image" and assets:
                if not el.asset or (assets / el.asset).resolve().parent != assets.resolve():
                    raise ValueError("Invalid picture reference")
                if (
                    not hasattr(shape, "image")
                    or shape.image.blob != (assets / el.asset).read_bytes()
                ):
                    raise ValueError(f"Picture source mismatch for {el.id}")
            if el.type == "text" and (
                not shape.has_text_frame
                or shape.text.replace("\v", "\n") != (el.text or "").replace("\v", "\n")
            ):
                raise ValueError(f"Editable text mismatch for {el.id}")
