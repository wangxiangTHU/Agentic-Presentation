"""Control A. Author the same design directly with python-pptx. No tool service."""

import argparse
from pathlib import Path
from time import perf_counter

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Inches, Pt

from .art_direction import H, W, drafts
from .warehouse import MEDIA


def rgb(code):
    return RGBColor.from_string(code[1:])


def direct(output: Path, font: str):
    start = perf_counter()
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(W), Inches(H)
    for p in drafts():
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb(p["canvas"]["background"])

        def label(name, copy, x, y, w, h, size, color, bold, align="left", page=slide):
            obj = page.shapes.add_textbox(*map(Inches, (x, y, w, h)))
            obj.name = name
            tf = obj.text_frame
            tf.auto_size = MSO_AUTO_SIZE.NONE
            tf.vertical_anchor = MSO_ANCHOR.TOP
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            tf.word_wrap = True
            para = tf.paragraphs[0]
            para.text = copy
            para.alignment = {"left": PP_ALIGN.LEFT, "right": PP_ALIGN.RIGHT}[align]
            para.space_before = para.space_after = Pt(0)
            para.line_spacing = Pt(size * 1.2)
            para.font.name = font
            para.font.bold = bold
            para.font.size = Pt(size)
            para.font.color.rgb = rgb(color)

        def block(name, x, y, w, h, color, page=slide):
            shape = page.shapes.add_shape(MSO_SHAPE.RECTANGLE, *map(Inches, (x, y, w, h)))
            shape.name = name
            shape.fill.solid()
            shape.fill.fore_color.rgb = rgb(color)
            shape.line.fill.background()
            shape.shadow.inherit = False

        for frame in p["canvas"]["layers"]:
            name = frame["id"]
            val = p["title"] if name == "title" else p["content"].get(name)
            x, y, w, h = [frame[k] for k in ["x", "y", "width", "height"]]
            if frame["kind"] == "text":
                label(name, val, x, y, w, h, frame["size"], frame["color"], frame["bold"])
            elif frame["kind"] == "rect":
                block(name, x, y, w, h, frame["fill"])
            elif frame["kind"] == "image":
                path = MEDIA / val
                with Image.open(path) as image:
                    ar = image.width / image.height
                shape = slide.shapes.add_picture(str(path), *map(Inches, (x, y, w, h)))
                shape.name = name
                lost_x = max(0, 1 - w / (ar * h))
                lost_y = max(0, 1 - h * ar / w)
                shape.crop_left = lost_x * frame["focus_x"]
                shape.crop_right = lost_x * (1 - frame["focus_x"])
                shape.crop_top = lost_y * frame["focus_y"]
                shape.crop_bottom = lost_y * (1 - frame["focus_y"])
            else:
                peak = max(d["value"] for d in p["content"].values())
                start_x = x + frame["label_width"]
                span = w - frame["value_width"] - frame["label_width"]
                size = frame["size"]
                label(
                    name + ".label",
                    val["label"],
                    x,
                    y,
                    frame["label_width"],
                    h,
                    size,
                    frame["color"],
                    False,
                )
                label(
                    name + ".value",
                    str(val["value"]),
                    start_x + span,
                    y,
                    frame["value_width"],
                    h,
                    size,
                    frame["color"],
                    True,
                    "right",
                )
                thickness = min(h * 0.48, size / 72 * 0.88)
                if val["value"]:
                    block(
                        name,
                        start_x,
                        y + (h - thickness) / 2,
                        span * val["value"] / peak,
                        thickness,
                        frame["fill"],
                    )
    output.parent.mkdir(parents=True, exist_ok=True)
    deck.save(output)
    print(output, round(perf_counter() - start, 2), "s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--font", default="Microsoft YaHei")
    parser.add_argument("--output", type=Path, required=True)
    direct(**vars(parser.parse_args()))
