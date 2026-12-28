"""Small, executable layout contracts shared by discovery and compilation."""

from pathlib import Path
from typing import Literal

from agentic_presentation.schemas import (
    DesignIR,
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
    flow: Literal["hero", "rows", "columns", "split"]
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
            for c in CATALOG.values()
            if (not request.role or c.role == request.role)
            and (not request.semantic or request.semantic in c.semantics)
        ]
    )


def get_design_system(root: Path, request: Empty) -> DesignIR:
    """Get default typography, spacing in inches, grid, colors and density."""
    return DesignIR(layout_preferences=list(CATALOG))


def check_contract(plan: PagePlan, spec: Task) -> None:
    contract = CATALOG[plan.role]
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
        if item.kind == "image":
            if Path(value).suffix.lower() not in {".png", ".jpg", ".jpeg"}:
                raise ValueError("Expected a PNG or JPEG asset")
        elif len(value) > contract.max_chars:
            raise ValueError(f"{item.id}: limit {contract.max_chars} characters")


def compile_page(plan: PagePlan, spec: Task) -> SlideIR:
    check_contract(plan, spec)
    t = spec.design.tokens
    width = 40 / 3 if spec.aspect == "16:9" else 10
    h = 7.5
    m, g = t.margin, t.gap
    flow = CATALOG[plan.role].flow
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
    count = len(plan.components)
    for index, item in enumerate(plan.components):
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
