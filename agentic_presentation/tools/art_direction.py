"""Compile several slot-preserving alternatives and optimize a whole sequence."""

from contextlib import nullcontext
from pathlib import Path

from pydantic import Field

from agentic_presentation.engines.html import browser_page
from agentic_presentation.schemas import (
    BarFrame,
    ImagePlacement,
    PagePlan,
    PhotoFrame,
    StrictModel,
    TextFrame,
)

from .atomic import Compose, H, PageInput, W, compose_atomic_slide
from .atomic_catalog import Lookup, find_atomic_layouts
from .atomic_themes import ThemeKey, ThemeTokens, palettes
from .direction import Brief, Option, recommend_design
from .preflight import CanvasReport, Preflight, check_page
from .treatments import Treatment, choices
from .workspace import Workspace, browser_path, task

THEMES = {
    "briefing": "consulting",
    "journal": "magazine",
    "editorial": "magazine",
    "technical": "tech",
    "teaching": "tech",
    "cinema": "stage",
    "poster": "stage",
    "minimal": "consulting",
}


class DeckPage(PageInput):
    treatment: Treatment | None = None


class Design(Workspace):
    brief: Brief
    pages: list[DeckPage] = Field(min_length=1, max_length=50)
    theme: ThemeKey | ThemeTokens | None = None
    measure_text: bool = True


class Candidate(StrictModel):
    treatment: Treatment
    family: str
    merit: float | None = None
    factors: dict[str, float] = Field(default_factory=dict)
    title_pt: float | None = None
    title_lines: int | None = None
    image_fit: float | None = None
    placement: ImagePlacement | None = None
    warnings: list[str] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)


class Decision(StrictModel):
    position: int
    slide_id: str
    layout: str
    treatment: Treatment
    placement: ImagePlacement | None
    candidates: list[Candidate]
    sequence_adjustment: int
    plan: PagePlan


class Proposal(StrictModel):
    ready: bool
    measured: bool
    direction: Option
    theme: ThemeKey | ThemeTokens
    cautions: list[str]
    pages: list[Decision]


def resolve_page(folder, page, pos, count):
    found = find_atomic_layouts(
        folder, Lookup(layout=page.layout, tags=page.tags, content=page.content, limit=15)
    )
    ids = [v.key for v in found.candidates]
    if not ids:
        details = [
            f"{name} {issues[0].path} {issues[0].reason}"
            for name, issues in list(found.rejected.items())[:3]
        ]
        raise ValueError("No compatible layout. " + (", ".join(details) or "Check tags and layout"))
    if ids == ["steps"] and not (page.tags or page.layout):
        raise ValueError("Confirm ordered steps with a sequence tag, or regroup parallel ideas")
    if len(ids) == 1 or len(found.matched_tags[ids[0]]) > len(found.matched_tags[ids[1]]):
        return ids[0]
    # Prefer neutral parallel statements to invented steps. A page tag or layout
    # can declare ordering. A deck-level relationship does not imply page intent.
    order = ["cards"]
    if pos == 1:
        order.append("cover")
    if pos == count:
        order.append("closing")
    order.extend(["split", "quote"])
    return next((name for name in order if name in ids), ids[0])


def family(layout, kind, photo):
    if kind != "classic":
        return kind
    if photo:
        return "panorama" if layout == "closing" else "photo_right"
    if layout in ("cards", "kpi", "compare"):
        return "panels"
    return layout


def placement(plan):
    for frame in plan.canvas.layers:
        if isinstance(frame, PhotoFrame):
            return ImagePlacement(fit=frame.fit, focus_x=frame.focus_x, focus_y=frame.focus_y)
    return None


def grade(layout: str, kind: Treatment, result: CanvasReport, tokens: ThemeTokens, medium: str):
    frames = [f for f in result.plan.canvas.layers if isinstance(f, TextFrame)]
    title = next(f for f in frames if f.id == "title")
    lines = result.lines["title"]
    fit = result.image_fit.get("image")
    blockers = [*result.blockers, *(w for w in result.warnings if "low contrast" in w)]
    score = Candidate(
        treatment=kind,
        family=family(layout, kind, fit is not None),
        title_pt=title.size,
        title_lines=lines,
        image_fit=fit,
        placement=placement(result.plan),
        warnings=result.warnings,
        blockers=blockers,
    )
    if blockers:
        return score
    # Marginal fit has priority over variety. Compare only alternatives for
    # the same semantic page, never interpret this as an absolute quality grade.
    features = score.factors
    body = [f for f in frames if f.id == "subtitle" or f.id.startswith(("b", "h"))]
    target = {"stage": 22, "screen": 18, "handout": 16}[medium]
    features["small_print"] = min(0, min(f.size for f in frames) - target + 2) * 2
    if body:
        features["reading_size"] = round(2 * min(2, min(f.size for f in body) - target), 2)
        features["wrapping"] = -sum(max(0, result.lines[f.id] - 3) for f in body)
    features["title"] = round(
        0.4 * min(8, title.size - tokens.heading_pt) - 2 * max(0, lines - 1), 2
    )
    if fit is not None:
        features["image_fit"] = round(-38 * (1 - fit), 2)
    bar_sizes = [f.size for f in result.plan.canvas.layers if isinstance(f, BarFrame)]
    if bar_sizes:
        features["chart_readability"] = min(0, min(bar_sizes) - target) * 2
    if kind in ("columns", "ledger", "side_title"):
        heads = [f.size for f in frames if f.id.startswith("h")]
        features["type_hierarchy"] = min(5, min(heads) - tokens.body_pt)
    if kind == "columns" and layout in ("kpi", "steps"):
        numbers = [f.size for f in frames if f.id.startswith(("v", "n"))]
        features["scannable_numbers"] = min(7, (min(numbers) - tokens.heading_pt) / 3)
    if kind in ("ledger", "side_title") and any(
        len(str(result.plan.content[f.id])) > 23 for f in body if f.id.startswith("b")
    ):
        features["long_explanations"] = 4
    if kind == "side_title" and layout == "compare" and lines <= 4:
        features["stacked_comparison"] = 7
    if kind == "side_title" and layout == "cards":
        features["narrow_column"] = -sum(max(0, result.lines[f.id] - 1) for f in body)
    if kind in ("bookend", "panorama", "photo_left", "photo_right") and layout in (
        "cover",
        "closing",
    ):
        features["bookends"] = 5
    score.merit = round(sum(features.values()), 2)
    return score


def variants(folder, spec, browser, request, page, layout, theme):
    available = choices(layout, bool(page.content.image))
    if page.treatment is not None:
        if page.treatment not in available:
            raise ValueError(f"{layout} supports only {', '.join(available)} for this input")
        available = [page.treatment]
    tokens = palettes()[theme] if isinstance(theme, str) else theme
    results, plans = [], {}
    for kind in available:
        try:
            source = Compose(
                **page.model_dump(exclude={"layout", "treatment"}),
                layout=layout,
                treatment=kind,
                theme=theme,
            )
            plan = compose_atomic_slide(folder, source).plan
            settings = Preflight(
                workspace_id=request.workspace_id,
                plans=[plan],
                measure_text=request.measure_text,
                repair=page.placement is None,
            )
            report = check_page(folder, spec, plan, browser, settings)
            if (
                page.subject
                and not page.placement
                and any("subject cannot fit" in issue for issue in report.blockers)
            ):
                # The source region is wider/taller than this viewport. Retry with
                # all pixels visible, while keeping any explicit crop a hard pin.
                source.placement = ImagePlacement(fit="contain")
                full = compose_atomic_slide(folder, source).plan
                report = check_page(folder, spec, full, browser, settings)
                report.warnings.append("image: used contain to preserve the subject")
            candidate = grade(layout, kind, report, tokens, request.brief.medium)
            results.append(candidate)
            if not candidate.blockers:
                plans[kind] = report.plan
        except ValueError as exc:
            results.append(Candidate(treatment=kind, family=kind, blockers=[str(exc)[:180]]))
    if not plans:
        raise ValueError(
            "No safe composition. " + " | ".join(f"{c.treatment} {c.blockers[0]}" for c in results)
        )
    return results, plans


def sequence(rows):
    """Exact dynamic program. A two-page suffix is sufficient for these costs."""
    states = {(): (0, [])}
    for row in rows:
        nxt = {}
        for history, (value, path) in states.items():
            for item in row:
                if item.merit is None:
                    continue
                shape = item.family
                penalty = 0
                if history and history[-1] == shape:
                    penalty = 9 if history != (shape, shape) else 18
                elif len(history) == 2 and history[0] == shape:
                    penalty = 2
                total = value + item.merit - penalty
                key = (*history[-1:], shape)
                if key not in nxt or total > nxt[key][0]:
                    nxt[key] = (total, [*path, (item.treatment, -penalty)])
        states = nxt
    return max(states.values(), key=lambda state: state[0])[1]


def design_deck(folder: Path, request: Design) -> Proposal:
    """Plan a complete 16:9 deck from an ordered brief and typed page content. Optional layout, treatment and theme are hard pins. Checks alternatives in Chromium by default. Inspect the chosen plans before put_slide. No writes or approval."""
    spec = task(folder)
    if spec.aspect != "16:9" or spec.slide_count != len(request.pages):
        raise ValueError("Provide one page per requested slide in a 16:9 workspace")
    if len({p.slide_id for p in request.pages}) != spec.slide_count:
        raise ValueError("Duplicate slide ID")
    brief = request.brief.model_copy()
    if brief.image_count is None:
        brief.image_count = len({p.content.image for p in request.pages if p.content.image})
    style = recommend_design(folder, brief)
    option = style.options[0]
    theme = request.theme or THEMES[option.key]
    engine = nullcontext()
    if request.measure_text:
        chrome = browser_path()
        if not chrome:
            raise ValueError("Chromium required. Use measure_text=false for estimates only")
        engine = browser_page(chrome, W, H)
    layouts, rows, plans = [], [], []
    with engine as browser:
        for pos, page in enumerate(request.pages, 1):
            try:
                key = resolve_page(folder, page, pos, spec.slide_count)
                row, valid = variants(folder, spec, browser, request, page, key, theme)
            except ValueError as exc:
                raise ValueError(f"Slide {pos} ({page.slide_id}): {exc}") from exc
            layouts.append(key)
            rows.append(row)
            plans.append(valid)
    decisions = [
        Decision(
            position=i + 1,
            slide_id=request.pages[i].slide_id,
            layout=layouts[i],
            treatment=kind,
            placement=placement(plans[i][kind]),
            candidates=rows[i],
            sequence_adjustment=cost,
            plan=plans[i][kind],
        )
        for i, (kind, cost) in enumerate(sequence(rows))
    ]
    return Proposal(
        ready=request.measure_text,
        measured=request.measure_text,
        direction=option,
        theme=theme,
        cautions=style.cautions,
        pages=decisions,
    )
