"""Small, executable layout contracts shared by discovery and compilation."""

from pathlib import Path
from typing import Literal

from agentic_presentation.schemas import (
    BarValue,
    DesignIR,
    DesignTokens,
    Kind,
    PagePlan,
    Role,
    SlideElement,
    SlideIR,
    StrictModel,
)

from .workspace import Empty, Task


class Contract(StrictModel):
    role: Role
    flow: Literal["hero", "rows", "columns", "split", "bars"]
    min_items: int
    max_items: int
    max_chars: int
    kinds: tuple[Kind, ...]
    media_slots: int = 0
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


class Query(StrictModel):
    role: Role | None = None
    semantic: str | None = None


class Layouts(StrictModel):
    layouts: list[Contract]
    title_limit: int = 85
    reserved_id: str = "title"


def query_layouts(root: Path, request: Query) -> Layouts:
    """Filter roles by semantic tag such as time, comparison, hierarchy, cause or geography."""
    return Layouts(
        layouts=[
            c
            for c in [*CATALOG.values(), BARS]
            if (not request.role or c.role == request.role)
            and (not request.semantic or request.semantic in c.semantics)
        ]
    )


def get_design_system(root: Path, request: Empty) -> DesignIR:
    """Get default typography, spacing in inches, grid, colors and density."""
    return DesignIR(layout_preferences=list(CATALOG))


def check_contract(plan: PagePlan, spec: Task) -> Contract:
    has_bars = any(item.kind == "bar" for item in plan.components)
    contract = BARS if plan.role == "chart" and has_bars else CATALOG[plan.role]
    items = plan.components
    if not contract.min_items <= len(items) <= min(contract.max_items, spec.design.max_components):
        raise ValueError(f"{plan.role}: invalid component count")
    if len({"title", *(item.id for item in items)}) != len(items) + 1:
        raise ValueError("Duplicate or reserved element ID")
    if set(plan.content) != {item.bind for item in items} or len(items) != len(plan.content):
        raise ValueError("Each canonical value must have exactly one binding")
    for index, item in enumerate(items):
        value = plan.content[item.bind]
        if item.kind not in contract.kinds or (item.kind == "image") != (
            index < contract.media_slots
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
    contract = check_contract(plan, spec)
    t = spec.design.tokens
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
