"""Delivery is computed from live dependencies. No user-supplied completion flag."""

from pathlib import Path
from typing import Literal

from pydantic import Field

from agentic_presentation.engines.pptx import verify_pptx
from agentic_presentation.schemas import (
    BarValue,
    BridgeValue,
    Copy,
    CritiqueIssue,
    Identifier,
    Layer,
    PagePlan,
    StrictModel,
)

from .pages import Inspection, Page, Put, file_hash, inspect, page_file, put_slide
from .rendering import Build, preview, qa
from .workspace import Workspace, safe_child, save, task

EditValue = Copy | BarValue | BridgeValue


def replace_values(plan: PagePlan, edits: dict[str, EditValue]) -> PagePlan:
    """Resolve public element IDs first, then validate all replacements together."""
    data = plan.model_dump()
    bindings = (
        {key: key for key in plan.content}
        if plan.canvas
        else {component.id: component.bind for component in plan.components}
    )
    for key, value in edits.items():
        if key == "title":
            data["title"] = value
        elif key in bindings:
            data["content"][bindings[key]] = value
        else:
            raise ValueError(f"Unknown element ID: {key}")
    return PagePlan.model_validate(data)


class Patch(Page):
    expected_revision: str
    element_id: Identifier
    value: EditValue | None = None
    layer: Layer | None = None


def apply_slide_patch(folder: Path, request: Patch) -> Inspection:
    """Replace one value, the title, or a whole canvas layer by ID using the current revision."""
    old = inspect(folder, request.position)
    if old.revision != request.expected_revision:
        raise ValueError("Stale revision")
    if (request.value is None) == (request.layer is None):
        raise ValueError("Supply exactly one value or canvas layer")
    if request.layer is not None:
        if not old.slide.plan.canvas or request.element_id != request.layer.id:
            raise ValueError("Canvas edit must keep the layer ID")
        data = old.slide.plan.model_dump()
        layers = data["canvas"]["layers"]
        idx = next((i for i, f in enumerate(layers) if f["id"] == request.element_id), None)
        if idx is None or layers[idx]["kind"] != request.layer.kind:
            raise ValueError("Unknown layer or changed kind")
        layers[idx] = request.layer.model_dump()
        plan = PagePlan.model_validate(data)
    else:
        plan = replace_values(old.slide.plan, {request.element_id: request.value})
    return put_slide(
        folder,
        Put(
            workspace_id=request.workspace_id,
            position=request.position,
            expected_revision=request.expected_revision,
            plan=plan,
        ),
    )


class Review(StrictModel):
    evidence_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    verdict: Literal["pass", "fail", "unjudgeable"]
    summary: Copy
    issues: list[CritiqueIssue] = Field(default_factory=list, max_length=50)

    @property
    def accepted(self) -> bool:
        return self.verdict == "pass" and not any(i.blocks_delivery for i in self.issues)


class ReviewRequest(Workspace):
    position: int | None = Field(default=None, ge=1, le=50, strict=True)
    review: Review


class Status(StrictModel):
    complete: bool
    blockers: list[str]
    slide_evidence: dict[int, str]
    deck_evidence: str | None
    reviews: dict[str, Review]
    current_export: str | None


def prior(folder: Path, label: str, token: str) -> Review | None:
    path = qa(folder, f"review-{label}.json")
    if path.is_file():
        review = Review.model_validate_json(path.read_bytes())
        if review.evidence_id == token:
            return review
    return None


def status(folder: Path) -> Status:
    count = task(folder).slide_count
    blockers = []
    pages = []
    tokens = {}
    reviews = {}
    if len(list((folder / "slides").glob("*.json"))) != count:
        blockers.append("slide_count")
    for pos in range(1, count + 1):
        if not page_file(folder, pos).is_file():
            blockers.append(f"missing_slide:{pos}")
            continue
        page = inspect(folder, pos)
        pages.append(page.slide)
        if not page.validation.passed:
            blockers.append(f"invalid_slide:{pos}")
            continue
        rec = preview(folder, pos, page)
        if rec is None:
            blockers.append(f"render_required:{pos}")
            continue
        if rec.overflow:
            blockers.append(f"overflow:{pos}")
            continue
        tokens[pos] = rec.token()
        review = prior(folder, str(pos), tokens[pos])
        if review:
            reviews[str(pos)] = review
        if not review or not review.accepted:
            blockers.append(f"review_required:{pos}")
    if len({p.slide_id for p in pages}) != len(pages):
        blockers.append("duplicate_slide_id")
    deck_token = None
    export = None
    path = qa(folder, "build.json")
    target = safe_child(folder, "answer.pptx")
    if len(tokens) == count and path.is_file() and target.is_file():
        build = Build.model_validate_json(path.read_bytes())
        if build.previews == list(tokens.values()) and build.pptx_hash == file_hash(target):
            verify_pptx(target, pages)
            export = str(target)
            if build.backend and len(build.pixel_deltas) == count and build.current(folder):
                deck_token = build.token()
            else:
                blockers.append("office_preview_required")
    if not export:
        blockers.append("export_required")
    if deck_token:
        review = prior(folder, "deck", deck_token)
        if review:
            reviews["deck"] = review
        if not review or not review.accepted:
            blockers.append("deck_review_required")
    return Status(
        complete=not blockers,
        blockers=blockers,
        slide_evidence=tokens,
        deck_evidence=deck_token,
        reviews=reviews,
        current_export=export,
    )


def record_review(folder: Path, request: ReviewRequest) -> Status:
    """Record a host verdict on a rendered slide. Omit position for the exported comparison sheets."""
    review = request.review
    if review.verdict == "pass" and not review.accepted:
        raise ValueError("Resolve blocking issues before passing")
    state = status(folder)
    pos = request.position
    token = state.slide_evidence.get(pos) if pos else state.deck_evidence
    if not token or token != review.evidence_id:
        raise ValueError("Review requires current evidence for this target")
    save(qa(folder, f"review-{pos or 'deck'}.json"), review)
    return status(folder)


def get_task_status(folder: Path, request: Workspace) -> Status:
    """Return current renders, reviews, export and delivery blockers."""
    return status(folder)


def validate_deck(folder: Path, request: Workspace) -> Status:
    """Recheck all dependencies and the exported package. Only complete=true clears delivery."""
    return status(folder)
