"""Compile an author's ordered canvas without reassigning the page to a layout."""

from agentic_presentation.schemas import (
    BarFrame,
    BridgeFrame,
    DesignTokens,
    Frame,
    PagePlan,
    PeakFill,
    PhotoFrame,
    SlideElement,
    SlideIR,
    Surface,
    TextFrame,
)

from .bridge import waterfall
from .themes import page_tokens
from .workspace import Task


def paint(t: DesignTokens, name: str) -> str:
    return name if name.startswith("#") else getattr(t, name)


def contrast(fg: str, bg: str) -> float:
    def light(code):
        channels = [int(code[k : k + 2], 16) / 255 for k in (1, 3, 5)]
        values = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return sum(c * w for c, w in zip(values, (0.2126, 0.7152, 0.0722), strict=True))

    a, b = light(fg), light(bg)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def intersects(a, b):
    return (
        min(a.x + a.width, b.x + b.width) > max(a.x, b.x) + 1e-6
        and min(a.y + a.height, b.y + b.height) > max(a.y, b.y) + 1e-6
    )


def ground(layer: Frame, previous: list[SlideElement], base: str) -> str | None:
    """A photo or partial backing needs visual review. Never infer its contrast."""
    for below in reversed(previous):
        if not intersects(layer, below) or below.id not in layer.over:
            continue
        if (
            below.type == "rect"
            and not below.fade_from
            and not below.material
            and not below.contour
            and below.opacity == 1
            and below.x <= layer.x
            and below.y <= layer.y
            and below.x + below.width + 1e-6 >= layer.x + layer.width
            and below.y + below.height + 1e-6 >= layer.y + layer.height
        ):
            return below.fill
        return None
    return base


def compile_canvas(plan: PagePlan, spec: Task) -> SlideIR:
    scene = plan.canvas
    if scene is None:
        raise ValueError("Expected a free canvas")
    t = page_tokens(spec.design.tokens, plan.tone)
    paper = paint(t, scene.background or "background")
    elements = []
    width = 40 / 3 if spec.aspect == "16:9" else 10
    # The axis is shared by the canvas. Emphasis is local to each series.
    bars = [f for f in scene.layers if isinstance(f, BarFrame)]
    maxima = {}
    for frame in bars:
        value = plan.content[frame.id].value
        maxima[frame.series] = max(maxima.get(frame.series, 0), value)
    peak = max(maxima.values(), default=0)
    keys = {(f.series, plan.content[f.id].label) for f in bars}
    if bars and (not peak or len(keys) != len(bars)):
        raise ValueError("Use distinct bar labels with at least one positive value")
    spans = [b.width - b.label_width - b.value_width for b in bars]
    if spans and (min(spans) <= 0 or max(spans) - min(spans) > 1e-6):
        raise ValueError("All bar tracks must have the same positive length")
    for f in scene.layers:
        box = {
            "id": f.id,
            "x": f.x,
            "y": f.y,
            "width": f.width,
            "height": f.height,
            "over": tuple(f.over),
        }
        val = plan.title if f.id == "title" else plan.content.get(f.id)
        if isinstance(f, Surface):
            elements.append(
                SlideElement(
                    **box,
                    type="rect",
                    role="surface",
                    fill=paint(t, f.fill),
                    material=f.material,
                    contour=f.contour,
                    opacity=f.opacity,
                    fade_from=f.fade_from,
                    strength=f.strength,
                    radius=min(f.radius, f.width / 2, f.height / 2),
                )
            )
        elif isinstance(f, PhotoFrame):
            elements.append(
                SlideElement(
                    **box,
                    type="image",
                    role="image",
                    asset=val,
                    fit=f.fit,
                    focus_x=f.focus_x,
                    focus_y=f.focus_y,
                )
            )
        elif isinstance(f, TextFrame):
            if f.emphasis and (not isinstance(val, str) or f.emphasis[0] not in val):
                raise ValueError("Emphasis must refer to visible copy")
            ink = paint(t, f.color or "foreground")
            bg = ground(f, elements, paper)
            if not f.color and bg and contrast(ink, bg) < 4.5:
                ink = max(
                    [t.background, t.foreground, "#FFFFFF", "#000000"],
                    key=lambda x: contrast(x, bg),
                )
            elements.append(
                SlideElement(
                    **box,
                    type="text",
                    role="title" if f.id == "title" else "body",
                    text=val,
                    emphasis=f.emphasis,
                    unit_scale=f.unit_scale,
                    color=ink,
                    align=f.align,
                    font_size=f.size,
                    font_family=f.font_family,
                    vertical=f.vertical,
                    tracking_em=f.tracking_em,
                    bold=f.bold,
                )
            )
        elif isinstance(f, BridgeFrame):
            elements.extend(
                waterfall(f, val, paint(t, f.color), paint(t, f.fill), paint(t, f.total))
            )
        elif isinstance(f, BarFrame):
            start = f.x + f.label_width
            ink = paint(t, f.color)
            label_h = min(f.height, f.size * 1.45 / 72)
            label_y = f.y + (f.height - label_h) / 2
            for suffix, x, w, txt in (
                ("label", f.x, f.label_width, val.label),
                ("value", start + spans[0], f.value_width, str(val.value).removesuffix(".0")),
            ):
                elements.append(
                    SlideElement(
                        id=f.id + "." + suffix,
                        type="text",
                        x=x,
                        y=label_y,
                        width=w,
                        height=label_h,
                        role="metric" if suffix == "value" else "label",
                        align="right" if suffix == "value" else "left",
                        over=tuple(f.over),
                        text=txt,
                        color=ink,
                        font_size=f.size,
                        font_family=f.font_family,
                    )
                )
            if val.value:
                h = min(f.height * 0.48, f.size / 72 * 0.88)
                fill = f.fill
                if isinstance(fill, PeakFill):
                    fill = fill.peak if val.value == maxima[f.series] else fill.other
                elements.append(
                    SlideElement(
                        id=f.id,
                        type="rect",
                        role="bar",
                        fill=paint(t, fill),
                        x=start,
                        y=label_y + min(label_h, f.size * 1.2 / 72) * 0.5 - h * 0.5,
                        width=spans[0] * val.value / peak,
                        height=h,
                        over=tuple(f.over),
                    )
                )
    return SlideIR(
        slide_id=plan.slide_id,
        title=plan.title,
        purpose=plan.purpose,
        role=plan.role,
        width=width,
        height=7.5,
        tokens=t.model_copy(update={"background": paper}),
        plan=plan,
        elements=elements,
        source_claim_ids=plan.source_claim_ids,
    )
