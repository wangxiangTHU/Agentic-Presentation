"""Stage edits on a copy. Only put_slide may commit the inspected candidate."""

from contextlib import nullcontext
from pathlib import Path

from pydantic import Field

from agentic_presentation.engines.html import html, measure_overflow, png
from agentic_presentation.schemas import Identifier, PagePlan, SlideIR, StrictModel

from .pages import Page, digest, evaluate, inspect
from .preflight import Change, Preflight, check_page
from .quality import EditValue, replace_values
from .rendering import qa, renderer
from .visual import Reading, check_contrast
from .workspace import atomic, task


class RevisionRequest(Page):
    expected_revision: str
    edits: dict[Identifier, EditValue] = Field(default_factory=dict, max_length=81)
    repair: bool = False
    measure_text: bool = True


class Proposal(StrictModel):
    expected_revision: str
    plan: PagePlan
    measured: bool
    ready: bool
    changed_elements: dict[str, list[str]]
    adjustments: list[Change]
    recolored: list[str]
    weak_before: list[Reading]
    weak_after: list[Reading]
    blockers: list[str]
    warnings: list[str]
    images: list[str]


def element_changes(before: SlideIR, after: SlideIR) -> dict[str, list[str]]:
    """Report derived changes too, e.g. a peer's width after the maximum changes."""
    left = {e.id: e.model_dump() for e in before.elements}
    right = {e.id: e.model_dump() for e in after.elements}
    result = {}
    for key in sorted(left.keys() | right.keys()):
        if key not in left:
            result[key] = ["added"]
        elif key not in right:
            result[key] = ["removed"]
        elif left[key] != right[key]:
            result[key] = [k for k, value in left[key].items() if right[key][k] != value]
    return result


def propose_slide_revision(folder: Path, request: RevisionRequest) -> Proposal:
    """Preview simultaneous value edits by ID. Optional repair tries geometry then glyph
    contrast once each. Inspect the diff and PNG before put_slide with expected_revision.
    No saved plan, render evidence, review or export is replaced. Estimates never clear ready.
    """
    pos = request.position
    current = inspect(folder, pos)
    if current.revision != request.expected_revision:
        raise ValueError("Stale revision")
    spec = task(folder)
    plan = replace_values(current.slide.plan, request.edits)
    adjustments, recolored, warnings, blockers, images = [], [], [], [], []
    before, after = [], []
    engine = renderer(current) if request.measure_text else nullcontext()
    with engine as browser:
        if plan.canvas:
            options = Preflight(
                workspace_id=request.workspace_id,
                plans=[plan],
                repair=request.repair,
                measure_text=request.measure_text,
            )
            report = check_page(folder, spec, plan, browser, options)
            plan, adjustments = report.plan, report.changes
            warnings, blockers = report.warnings, report.blockers
        candidate = evaluate(folder, spec, plan)
        if not plan.canvas:
            blockers.extend(i.message for i in candidate.validation.issues if i.blocks_delivery)
        if browser is None:
            warnings.append("Estimate only. Measure with Chromium before saving.")
        elif not blockers:
            # Each measurement starts from clean HTML. Probing changes the browser's CSS.
            for attempt in range(2):
                if not candidate.validation.passed:
                    blockers.append("Candidate failed structural validation")
                    break
                overflow = measure_overflow(browser, html(candidate.slide, folder / "assets"))
                if overflow:
                    blockers.extend(f"{key}: Chromium overflow" for key in overflow)
                    break
                pixels = png(browser)
                readings, fixes = check_contrast(
                    browser, candidate.slide, plan, request.repair and attempt == 0
                )
                after = [v for v in readings if v.weak]
                if attempt == 0:
                    before = after
                if fixes:
                    recolored = fixes
                    candidate = evaluate(folder, spec, plan)
                    continue
                if recolored:
                    # Re-evaluate warnings on the final canvas, not the old colors.
                    final = check_page(
                        folder, spec, plan, browser, options.model_copy(update={"repair": False})
                    )
                    warnings, blockers = final.warnings, final.blockers
                for v in after:
                    blockers.append(f"{v.id}: weak contrast or insufficient glyph samples")
                path = qa(folder, f"proposal-{pos}-{digest(pixels)[:16]}.png")
                atomic(path, pixels)
                images.append(str(path))
                break
    return Proposal(
        expected_revision=current.revision,
        plan=plan,
        measured=request.measure_text,
        ready=bool(images) and not blockers,
        changed_elements=element_changes(current.slide, candidate.slide),
        adjustments=adjustments,
        recolored=recolored,
        weak_before=before,
        weak_after=after,
        blockers=blockers,
        warnings=warnings,
        images=images,
    )
