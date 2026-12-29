"""Inspect rendered pixels and return a reversible color-only proposal."""

from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops
from pydantic import Field

from agentic_presentation.engines.html import html, measure_overflow, png
from agentic_presentation.schemas import PagePlan, StrictModel, TextFrame

from .direction import LOOKS, resolve
from .pages import Page, digest, evaluate, inspect
from .rendering import preview, qa, renderer
from .workspace import atomic, task


class Analyze(Page):
    evidence_id: str = Field(min_length=1, max_length=128)
    repair: bool = False
    opening_style: str | None = Field(None, max_length=64)


class Reading(StrictModel):
    id: str
    color: str
    threshold: float
    p10: float | None
    samples: int
    weak: bool


class Visual(StrictModel):
    revision: str
    evidence_id: str
    before: list[Reading]
    after: list[Reading]
    image_fraction: float | None
    changes: list[str]
    warnings: list[str]
    plan: PagePlan
    images: list[str]


def rgb(data):
    return Image.open(BytesIO(data), formats=("PNG",)).convert("RGB")


def capture(browser, slide, folder):
    if measure_overflow(browser, html(slide, folder / "assets")):
        raise ValueError("Fix text overflow before analyzing visual contrast")
    return png(browser)


def exposure(browser, css):
    browser.evaluate(
        """css=>{
      let node=document.querySelector('style#exposure');
      if(!node){node=document.createElement('style'); node.id='exposure';document.head.append(node)}
      node.textContent=css;
    }""",
        css,
    )
    return rgb(png(browser))


def light(pixel):
    def channel(n):
        n = n / 255
        return n / 12.92 if n <= 0.04045 else ((n + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(pixel[0]) + 0.7152 * channel(pixel[1]) + 0.0722 * channel(pixel[2])


def probe(browser, slide):
    # Identical black/white exposures isolate the actual glyphs, including on busy photos.
    black = exposure(browser, "div,div span{color:black!important}")
    white = exposure(browser, "div,div span{color:white!important}")
    mask = ImageChops.difference(black, white).convert("L")
    ground = exposure(browser, "div,div span{color:transparent!important}")
    samples = {}
    for e in slide.elements:
        if e.type != "text":
            continue
        box = tuple(round(96 * v) for v in (e.x, e.y, e.x + e.width, e.y + e.height))
        pixels = ground.crop(box).tobytes()
        indices = [i * 3 for i, a in enumerate(mask.crop(box).tobytes()) if a >= 128]
        samples[e.id] = [
            light(pixels[i : i + 3]) for i in indices[:: max(1, (len(indices) + 4095) // 4096)]
        ]
    return samples


def reading(e, colors, code):
    fg = light(bytes.fromhex(code[1:]))
    heavy = e.bold if e.bold is not None else e.role in ("title", "metric")
    limit = 3 if e.font_size >= (14 if heavy else 18) else 4.5
    ratios = sorted((max(fg, n) + 0.05) / (min(fg, n) + 0.05) for n in colors)
    low = ratios[(len(ratios) - 1) // 10] if ratios else None
    return Reading(
        id=e.id,
        color=code,
        threshold=limit,
        p10=round(low, 3) if low else None,
        samples=len(ratios),
        weak=low is None or low < limit,
    )


def inspect_opening(browser, style, warnings):
    look = LOOKS[resolve(LOOKS, style, "style")]
    black = exposure(browser, "img{filter:brightness(0)}")
    white = exposure(browser, "img{filter:brightness(0) invert(1)}")
    mask = ImageChops.difference(black, white).convert("L")
    share = sum(mask.histogram()[128:]) / (mask.width * mask.height)
    lo, hi = look.image_range
    if share + 0.005 < lo or share - 0.005 > hi:
        warnings.append(
            f"{look.name}开场页的图片可见面积约为 {share:.0%}，参考范围为 {lo:.0%} 至 {hi:.0%}。{look.photo}"
        )
    return round(share, 4)


def check_contrast(browser, slide, plan, repair):
    """Measure the loaded page and optionally adjust unlocked text on the candidate."""
    frames = (
        {f.id: f for f in plan.canvas.layers if isinstance(f, TextFrame)} if plan.canvas else {}
    )
    samples = probe(browser, slide)
    t = slide.tokens
    readings, changes = [], []
    for el in slide.elements:
        if el.type != "text":
            continue
        value = reading(el, samples[el.id], el.color)
        readings.append(value)
        frame = frames.get(el.id)
        if not (repair and value.weak and value.samples and frame and not frame.locked):
            continue
        for code in dict.fromkeys([t.foreground, t.background, t.accent, "#FFFFFF", "#000000"]):
            if not reading(el, samples[el.id], code).weak:
                frame.color = code
                changes.append(el.id)
                break
    return readings, changes


def load_verified(browser, folder, current, pos):
    """Load the exact slide for sampling after checking its preview record."""
    source = rgb(qa(folder, f"slide-{pos}.png").read_bytes())
    actual = rgb(capture(browser, current.slide, folder))
    if source.size != actual.size:
        raise ValueError(f"Slide {pos} preview size changed. Render slide again")
    # Separate Chrome processes can round an antialiased edge differently.
    difference = ImageChops.difference(actual, source)
    if (
        any(hi > 2 for _, hi in difference.getextrema())
        or sum(sum(channel.histogram()[1:]) for channel in difference.split())
        > 0.001 * source.width * source.height
    ):
        raise ValueError(
            f"Slide {pos} preview changed at {difference.getbbox()}. Render slide again"
        )


def analyze_render(folder: Path, request: Analyze) -> Visual:
    """Measure contrast at actual glyph positions in a current preview. Optional opening_style checks visible photo area. repair renders a proposed canvas without saving or approving it."""
    pos = request.position
    current = inspect(folder, pos)
    rec = preview(folder, pos, current)
    if (
        not current.validation.passed
        or not rec
        or rec.overflow
        or rec.token() != request.evidence_id
    ):
        raise ValueError("Provide current render evidence without overflow")
    original = qa(folder, f"slide-{pos}.png")
    plan = current.slide.plan.model_copy(deep=True)
    images = [str(original)]
    warnings = []
    with renderer(current) as browser:
        load_verified(browser, folder, current, pos)
        share = (
            inspect_opening(browser, request.opening_style, warnings)
            if request.opening_style
            else None
        )
        before, changes = check_contrast(browser, current.slide, plan, request.repair)
        after = before
        if changes:
            candidate = evaluate(folder, task(folder), plan)
            if not candidate.validation.passed:
                raise ValueError("Proposed canvas failed validation")
            result = capture(browser, candidate.slide, folder)
            after, _ = check_contrast(browser, candidate.slide, plan, False)
            if any(v.weak and v.id in changes for v in after):
                raise ValueError("Candidate did not improve weak contrast. Recompose instead")
            path = qa(folder, f"candidate-{pos}-{digest(result)[:16]}.png")
            atomic(path, result)
            images.append(str(path))
    for v in after:
        if v.weak:
            warnings.append(f"{v.id}: 字形样本不足或局部反差偏低。检查文字位置、背景或衬底。")
    return Visual(
        revision=current.revision,
        evidence_id=request.evidence_id,
        before=before,
        after=after,
        image_fraction=share,
        changes=changes,
        warnings=warnings,
        plan=plan,
        images=images,
    )
