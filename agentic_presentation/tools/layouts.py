"""Small, executable layout contracts shared by discovery and compilation."""

from pathlib import Path
from typing import Literal

from pydantic import Field

from agentic_presentation.engines.html import html, measure_overflow
from agentic_presentation.engines.validation import validate_slide
from agentic_presentation.schemas import (
    BarValue,
    DesignIR,
    DesignTokens,
    Kind,
    LayoutId,
    PagePlan,
    Role,
    SlideElement,
    SlideIR,
    StrictModel,
)

from .composition import Canvas
from .freeform import compile_canvas
from .themes import PRESETS, ThemeRequest, page_tokens
from .workspace import Aspect, Task


class Contract(StrictModel):
    role: Role
    flow: Literal["hero", "rows", "columns", "split", "bars", "photo", "pairs", "callout"]
    min_items: int
    max_items: int
    max_chars: int
    kinds: tuple[Kind, ...]
    media_slots: int = 0
    image_counts: tuple[int, ...] = ()
    semantics: tuple[str, ...]
    guidance: str


def contract(role, flow, lo, hi, limit, meaning, guide, kinds=("text",)):
    return Contract(
        role=role,
        flow=flow,
        min_items=lo,
        max_items=hi,
        max_chars=limit,
        semantics=meaning.split(),
        guidance=guide,
        kinds=kinds,
        media_slots=int("image" in kinds),
        image_counts=((1,) if role == "cover" else (1, 2, 3))
        if flow == "photo"
        else (1, 2)
        if flow == "split"
        else (),
    )


CATALOG = {
    c.role: c
    for c in (
        contract("cover", "hero", 0, 1, 100, "opening", "Name the topic and audience."),
        contract("statement", "hero", 1, 1, 180, "claim", "Support a single assertion."),
        contract("agenda", "rows", 2, 5, 64, "hierarchy", "Use short parallel headings."),
        contract(
            "comparison",
            "columns",
            2,
            3,
            115,
            "comparison",
            "Use the same units and baseline.",
            ("text", "metric"),
        ),
        contract("timeline", "columns", 2, 4, 75, "time", "Order from earliest to latest."),
        contract(
            "process", "columns", 2, 4, 75, "sequence cause", "State what changes at each step."
        ),
        contract(
            "metrics",
            "columns",
            1,
            3,
            45,
            "quantity proportion",
            "Include unit and period.",
            ("metric",),
        ),
        contract(
            "chart",
            "split",
            1,
            2,
            110,
            "trend proportion geography",
            "Supply a labeled chart or map image first.",
            ("image", "text"),
        ),
        contract(
            "architecture", "rows", 2, 4, 85, "hierarchy dependency", "Order layers by dependency."
        ),
        contract(
            "case",
            "split",
            1,
            2,
            140,
            "evidence geography",
            "Lead with a source image.",
            ("image", "text"),
        ),
        contract("risk", "rows", 1, 4, 92, "cause", "Pair each risk with mitigation."),
        contract("roadmap", "columns", 2, 4, 75, "time sequence", "Show one milestone per period."),
        contract("conclusion", "rows", 1, 3, 100, "decision", "Prioritize actions by impact."),
        contract("closing", "hero", 0, 1, 110, "closing", "End on a specific next step."),
    )
}


BARS = contract(
    "chart",
    "bars",
    2,
    5,
    25,
    "quantity comparison proportion",
    "Bind 2–5 bar items to {label, value}. Use the same unit in the title and nonnegative values.",
    ("bar",),
)


PHOTOS = {
    role: contract(
        role,
        "photo",
        1,
        3 if role == "cover" else 6,
        140,
        "image " + " ".join(CATALOG[role].semantics),
        "One photo and up to two text or metric slots."
        if role == "cover"
        else "Lead with one photo and up to two text or metric slots, or two/three images followed by one caption each. Use cover for photography.",
        ("image", "text", "metric"),
    )
    for role in ("cover", "closing", "case", "comparison", "process", "statement", "conclusion")
}
PAIRS = {
    role: contract(
        role,
        "pairs",
        4,
        6,
        120,
        " ".join(CATALOG[role].semantics),
        "Alternate a numeric label or date and its explanation, two or three times.",
        ("metric", "text"),
    )
    for role in ("comparison", "timeline", "roadmap", "process", "conclusion")
}
CALLOUT = contract(
    "statement",
    "callout",
    1,
    2,
    140,
    "quantity claim",
    "Supply one short metric, optionally followed by an explanation.",
    ("metric", "text"),
)


def smart_contract(plan: PagePlan) -> Contract:
    kinds = [c.kind for c in plan.components]
    role = plan.role
    if "bar" in kinds and role == "chart":
        return BARS
    if (
        "image" in kinds
        and role in PHOTOS
        and (role != "case" or len(kinds) > 2 or "metric" in kinds)
    ):
        return PHOTOS[role]
    if role in PAIRS and len(kinds) in (4, 6) and kinds == ["metric", "text"] * (len(kinds) // 2):
        return PAIRS[role]
    if role == "statement" and kinds[:1] == ["metric"]:
        return CALLOUT
    return CATALOG[role]


class Query(StrictModel):
    role: Role | None = None
    semantic: str | None = None
    plan: PagePlan | None = None
    design: DesignIR | None = None
    aspect: Aspect = "16:9"


class Candidate(StrictModel):
    layout_id: LayoutId | None
    family: str
    score: int
    estimated_lines: dict[str, int]
    # Portion of original pixels visible, or of the slot filled for contain.
    image_fit: dict[str, float] = Field(default_factory=dict)
    max_items: int
    media_slots: int


class Ranking(StrictModel):
    slide_id: str
    candidates: list[Candidate]
    rejected: dict[str, str]
    bindings: dict[str, str]


class Layouts(StrictModel):
    ranking: Ranking | None = None
    layouts: list[Contract]
    title_limit: int = 85
    reserved_id: str = "title"


def query_layouts(root: Path, request: Query) -> Layouts:
    """Discover role contracts or rank alternate layouts for a plan with a given design and aspect."""
    role = request.role
    ranking = None
    if request.plan:
        if role and role != request.plan.role:
            raise ValueError("Query role conflicts with plan role")
        role = request.plan.role
        spec = Task(slide_count=1, aspect=request.aspect, design=request.design or DesignIR())
        ranking = rank_layouts(request.plan, spec)
        if request.plan.canvas:
            return Layouts(layouts=[], ranking=ranking)
    layouts = [
        c
        for c in [*CATALOG.values(), BARS, *PHOTOS.values(), *PAIRS.values(), CALLOUT]
        if (not role or c.role == role)
        and (not request.semantic or request.semantic in c.semantics)
    ]
    if request.plan:
        flow = smart_contract(request.plan).flow
        layouts = [c for c in layouts if c.flow == flow]
        if not layouts:
            raise ValueError("Semantic tag or component type conflicts with the plan")
    return Layouts(layouts=layouts, ranking=ranking)


def get_design_system(root: Path, request: ThemeRequest) -> DesignIR:
    """Resolve editorial, harbor, press or signal into editable design tokens for workspace creation."""
    return DesignIR(tokens=PRESETS[request.theme].model_copy(), layout_preferences=list(CATALOG))


def check_contract(plan: PagePlan, spec: Task, *, smart: bool = False) -> Contract:
    has_bars = any(item.kind == "bar" for item in plan.components)
    if smart:
        contract = smart_contract(plan)
    else:
        contract = BARS if plan.role == "chart" and has_bars else CATALOG[plan.role]
    items = plan.components
    limit = 6 if smart and contract.flow in ("bars", "columns", "rows") else contract.max_items
    limit = min(limit, spec.design.max_components)
    if not contract.min_items <= len(items) <= limit:
        raise ValueError(
            f"{plan.role}: got {len(items)} components, need {contract.min_items} to {limit}"
        )
    media = sum(i.kind == "image" for i in items)
    if smart and contract.flow == "split" and not media:
        raise ValueError(f"{plan.role}: needs a leading image slot")
    if len({"title", *(item.id for item in items)}) != len(items) + 1:
        raise ValueError("Duplicate or reserved element ID")
    if set(plan.content) != {item.bind for item in items} or len(items) != len(plan.content):
        raise ValueError("Each canonical value must have exactly one binding")
    for index, item in enumerate(items):
        value = plan.content[item.bind]
        if item.kind not in contract.kinds or (item.kind == "image") != (
            index
            < (media if smart and contract.flow in ("split", "photo") else contract.media_slots)
        ):
            raise ValueError(f"Invalid slot for {item.id}")
        if item.kind == "bar":
            if not isinstance(value, BarValue):
                raise ValueError("Each bar requires a label and a numeric value")
            continue
        if not isinstance(value, str):
            raise TypeError("Text and image slots require strings")
        if item.kind == "image":
            if Path(value).suffix.lower() not in {".png", ".jpg", ".jpeg"}:
                raise ValueError("Expected a PNG or JPEG asset")
        elif len(value) > contract.max_chars:
            raise ValueError(f"{item.id}: limit {contract.max_chars} characters")
    if has_bars:
        bars = list(plan.content.values())
        if len({bar.label for bar in bars}) != len(bars) or not any(bar.value for bar in bars):
            raise ValueError("Use distinct categories and at least one positive value")
    return contract


# Each layout declares its capacity, visual family, preferred roles and base fit.
# These are independent geometries. All authored values must survive a projection.
class Pattern(StrictModel):
    family: str
    lo: int
    hi: int
    media: int = 0
    preferred: tuple[Role, ...] = ()
    fit: int = 90


PATTERNS: dict[LayoutId, Pattern] = {
    "photo-cover": Pattern(family="cover", lo=1, hi=2, media=1, preferred=("cover",), fit=99),
    "photo-inset": Pattern(family="inset", lo=1, hi=3, media=1, preferred=("case",), fit=91),
    "photo-left": Pattern(
        family="portrait", lo=1, hi=3, media=1, preferred=("case", "process"), fit=95
    ),
    "photo-right": Pattern(
        family="portrait", lo=1, hi=3, media=1, preferred=("statement", "comparison"), fit=95
    ),
    "panorama": Pattern(family="panorama", lo=1, hi=2, media=1, preferred=("closing",), fit=98),
    "diptych": Pattern(family="gallery", lo=4, hi=4, media=2),
    "triptych": Pattern(family="gallery", lo=6, hi=6, media=3),
    "focus": Pattern(family="numeric", lo=1, hi=2),
    "parallel": Pattern(family="comparison", lo=4, hi=6, preferred=("comparison", "conclusion")),
    "schedule": Pattern(
        family="timetable", lo=4, hi=6, preferred=("timeline", "roadmap", "process")
    ),
    "display": Pattern(family="display", lo=0, hi=1, preferred=("cover", "closing")),
    "opening": Pattern(family="headline", lo=0, hi=1, preferred=("statement",)),
    "index": Pattern(family="list", lo=1, hi=6, preferred=("agenda", "risk", "architecture")),
    "rail": Pattern(family="split", lo=1, hi=4, preferred=("conclusion", "statement")),
    "spread": Pattern(
        family="columns",
        lo=2,
        hi=4,
        preferred=("comparison", "metrics", "timeline", "process", "roadmap"),
    ),
    "matrix": Pattern(family="grid", lo=4, hi=6, preferred=("metrics", "comparison")),
    "bars-inline": Pattern(family="horizontal", lo=2, hi=6, fit=96),
    "bars-stacked": Pattern(family="stacked", lo=2, hi=6, fit=92),
    "columns": Pattern(family="columns", lo=2, hi=5, fit=98),
    "media-side": Pattern(family="split", lo=1, hi=2, media=1, preferred=("case",)),
    "media-top": Pattern(family="figure", lo=2, hi=2, media=1, preferred=("chart",)),
    "media-pair": Pattern(family="pair", lo=2, hi=2, media=2),
}


def choices(contract: Contract) -> tuple[LayoutId, ...]:
    if contract.flow == "photo":
        singles = ("photo-left", "photo-right", "panorama")
        if contract.role == "cover":
            return ("photo-cover", *singles)
        if contract.role == "case":
            return (*singles, "photo-inset", "diptych", "triptych")
        return (*singles, "diptych", "triptych")
    if contract.flow == "pairs":
        if contract.role == "comparison":
            # Keep previously saved comparison pins valid. Prefer keeping pairs together.
            return ("parallel", "schedule", "index", "rail", "spread", "matrix")
        return ("parallel", "schedule")
    if contract.flow == "callout":
        return ("focus",)
    if contract.flow == "hero":
        return (
            ("display", "opening", "rail")
            if contract.role == "statement"
            else ("display", "opening")
        )
    if contract.flow == "split":
        basic = ("media-side", "media-top", "media-pair")
        return (
            (*basic, "photo-left", "photo-right", "panorama", "photo-inset")
            if contract.role == "case"
            else basic
        )
    if contract.flow == "bars":
        return ("bars-inline", "bars-stacked", "columns")
    return ("index", "rail", "spread", "matrix")


def project(
    plan: PagePlan, spec: Task, contract: Contract, key: LayoutId
) -> tuple[SlideIR, Candidate]:
    if key not in choices(contract):
        raise ValueError(f"{key} cannot display {contract.flow} content")
    rule = PATTERNS[key]
    count = len(plan.components)
    images = sum(c.kind == "image" for c in plan.components)
    if rule.media != images:
        raise ValueError(f"{key} requires {rule.media} image slots, got {images}")
    if not rule.lo <= count <= rule.hi:
        raise ValueError(f"{key} takes {rule.lo} to {rule.hi} items, got {count}")
    canvas = Canvas(plan, spec)
    slide = canvas.project(key)
    # Refuse any projection that changes authored values or forgets a binding.
    projected = {el.id: el for el in slide.elements}
    for item in plan.components:
        source = plan.content[item.bind]
        if isinstance(source, BarValue):
            label = projected.get(item.id + ".label")
            number = projected.get(item.id + ".value")
            if (
                not label
                or label.text != source.label
                or not number
                or float(number.text) != source.value
                or (source.value > 0) != (item.id in projected)
            ):
                raise ValueError(f"{item.id}: incomplete chart projection")
        elif (
            item.id not in projected
            or (projected[item.id].asset or projected[item.id].text) != source
        ):
            raise ValueError(f"{item.id}: missing canonical value")
    checks = validate_slide(slide, check_font=False)
    if not checks.passed:
        raise ValueError(checks.issues[0].message)

    # Title and body wrapping compete against the preferred reading order.
    wraps = sum(n - 1 for n in canvas.lines.values())
    score = rule.fit + (12 if plan.role in rule.preferred else 0) - 3 * wraps
    if key == "columns" and max(len(d.label) for d in plan.content.values()) > 7:
        score -= 8
    if contract.flow == "pairs" and key not in ("parallel", "schedule"):
        score -= 30
    if key == "spread" and count == 4:
        score -= 4
    if key == "rail" and plan.role == "conclusion":
        score += 3
    return slide, Candidate(
        layout_id=key,
        family=rule.family,
        score=score,
        estimated_lines=canvas.lines,
        max_items=min(rule.hi, spec.design.max_components),
        media_slots=rule.media,
    )


def rank_layouts(
    plan: PagePlan, spec: Task, *, browser=None, ratios: dict[str, float] | None = None
) -> Ranking:
    result = Ranking(
        slide_id=plan.slide_id,
        candidates=[],
        rejected={},
        bindings={c.id: c.bind for c in plan.components},
    )
    if plan.canvas:
        result.bindings = {k: k for k in plan.content}
        try:
            slide = compile_canvas(plan, spec)
            validation = validate_slide(slide, check_font=False)
            if not validation.passed:
                raise ValueError(validation.issues[0].message)
            if browser is not None and (overflow := measure_overflow(browser, html(slide, None))):
                raise ValueError(f"Browser overflow in {', '.join(overflow)}")
            result.candidates.append(
                Candidate(
                    layout_id=None,
                    family="canvas",
                    score=100,
                    estimated_lines={},
                    max_items=80,
                    media_slots=sum(e.type == "image" for e in slide.elements),
                )
            )
        except ValueError as exc:
            result.rejected["canvas"] = str(exc)
        return result
    try:
        contract = check_contract(plan, spec, smart=True)
    except (TypeError, ValueError) as exc:
        result.rejected["content"] = str(exc)
        return result
    for key in choices(contract):
        try:
            slide, candidate = project(plan, spec, contract, key)
            for el in slide.elements:
                if el.type == "image" and ratios and el.asset in ratios:
                    ratio = ratios[el.asset] * el.height / el.width
                    quality = min(ratio, 1 / ratio)
                    candidate.image_fit[el.id] = round(quality, 4)
                    candidate.score -= round((1 - quality) * (42 if el.fit == "cover" else 20))
            if browser is not None:
                overflow = measure_overflow(browser, html(slide, None))
                if overflow:
                    raise ValueError(f"Browser overflow in {', '.join(overflow)}")
        except ValueError as exc:
            result.rejected[key] = str(exc)
        else:
            result.candidates.append(candidate)
    result.candidates.sort(key=lambda c: (-c.score, c.layout_id))
    return result


def bar_elements(
    plan: PagePlan, t: DesignTokens, top: float, area: float, remaining: float
) -> list[SlideElement]:
    """One zero baseline and one shared scale. Keep labels, shapes and values editable."""
    peak = max(bar.value for bar in plan.content.values())
    stride = remaining / len(plan.components)
    unit = area / 12
    bar_x = t.margin + 3 * unit
    bar_area = 7 * unit - t.gap
    output = []
    for i, item in enumerate(plan.components):
        datum = plan.content[item.bind]
        center = top + stride * (i + 0.5)
        height = min(0.50, stride * 0.46)
        text_h = t.body_size * 1.35 / 72
        color = t.accent if datum.value == peak else t.muted
        output.append(
            SlideElement(
                id=item.id + ".label",
                type="text",
                role="label",
                text=datum.label,
                x=t.margin,
                y=center - text_h / 2,
                width=3 * unit - t.gap,
                height=text_h,
                font_size=t.body_size,
                color=t.foreground,
            )
        )
        if datum.value:
            output.append(
                SlideElement(
                    id=item.id,
                    type="rect",
                    role="bar",
                    fill=color,
                    x=bar_x,
                    y=center - height / 2,
                    width=bar_area * (datum.value / peak),
                    height=height,
                )
            )
        label = str(int(datum.value)) if datum.value.is_integer() else str(datum.value)
        output.append(
            SlideElement(
                id=item.id + ".value",
                type="text",
                role="metric",
                text=label,
                x=bar_x + 7 * unit,
                y=center - text_h / 2,
                width=2 * unit,
                height=text_h,
                font_size=t.body_size,
                color=t.foreground,
            )
        )
    return output


def compile_page(plan: PagePlan, spec: Task) -> SlideIR:
    if plan.canvas:
        return compile_canvas(plan, spec)
    if plan.layout_id is not None:
        contract = check_contract(plan, spec, smart=True)
        return project(plan, spec, contract, plan.layout_id)[0]
    contract = check_contract(plan, spec)
    t = page_tokens(spec.design.tokens, plan.tone)
    width = 40 / 3 if spec.aspect == "16:9" else 10
    h = 7.5
    m, g = t.margin, t.gap
    flow = contract.flow
    area = width - 2 * m
    title_top = 1.8 if flow == "hero" else m
    title_height = 1.65 if flow == "hero" else 1.32
    elements = [
        SlideElement(
            id="title",
            type="text",
            role="title",
            text=plan.title,
            x=m,
            y=title_top,
            width=area,
            height=title_height,
            font_size=t.title_size,
            color=t.foreground,
        )
    ]
    top = title_top + title_height + g
    remaining = h - m - top
    if flow == "bars":
        elements.extend(bar_elements(plan, t, top, area, remaining))
    slots = [] if flow == "bars" else plan.components
    count = len(slots)
    for index, item in enumerate(slots):
        x, y, w, box_h = m, top, area, remaining
        if flow == "rows":
            box_h = (remaining + g) / count - g
            y += index * (box_h + g)
        elif flow == "split" and count == 2:
            unit = (area + g) / t.columns
            x += 8 * unit if index else 0
            w = unit * (4 if index else 8) - g
        elif flow == "columns":
            w = (area + g) / count - g
            x += index * (w + g)
            y += remaining * 0.22
            box_h = remaining * 0.78
        value = plan.content[item.bind]
        is_image = item.kind == "image"
        metric = item.kind == "metric"
        elements.append(
            SlideElement(
                id=item.id,
                type="image" if is_image else "text",
                role=item.kind,
                x=x,
                y=y,
                width=w,
                height=box_h,
                asset=value if is_image else None,
                fit=item.fit,
                focus_x=item.focus_x,
                focus_y=item.focus_y,
                text=None if is_image else value,
                font_size=t.title_size if metric else t.body_size,
                color=t.accent if metric else t.foreground,
            )
        )
    return SlideIR(
        slide_id=plan.slide_id,
        title=plan.title,
        purpose=plan.purpose,
        width=width,
        height=h,
        tokens=t,
        role=plan.role,
        plan=plan,
        elements=elements,
        source_claim_ids=plan.source_claim_ids,
    )
