"""Persist the canonical plan only. Compute geometry and dependency hashes on read."""

import hashlib
from pathlib import Path

from pydantic import Field

from agentic_presentation.engines.validation import validate_slide as geometry
from agentic_presentation.schemas import (
    CritiqueIR,
    CritiqueIssue,
    Evidence,
    PagePlan,
    SlideIR,
    StrictModel,
)

from .layouts import compile_page
from .workspace import Task, Workspace, safe_child, save, task


class Page(Workspace):
    position: int = Field(ge=1, le=50, strict=True)


class Put(Page):
    plan: PagePlan
    expected_revision: str | None = None


class Inspection(StrictModel):
    revision: str
    slide: SlideIR
    validation: CritiqueIR


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_hash(path: Path) -> str:
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def page_file(folder: Path, position: int) -> Path:
    return safe_child(folder / "slides", f"{position:02}.json")


def evidence(plan: PagePlan, spec: Task) -> list[Evidence]:
    refs = list(plan.evidence)
    if spec.content:
        for claim in spec.content.claims:
            if claim.id in plan.source_claim_ids:
                refs.extend(claim.evidence)
    return refs


def inspect(folder: Path, position: int) -> Inspection:
    spec = task(folder)
    if position > spec.slide_count:
        raise ValueError("Position exceeds requested slide count")
    plan = PagePlan.model_validate_json(page_file(folder, position).read_bytes())
    return evaluate(folder, spec, plan)


def evaluate(folder: Path, spec: Task, plan: PagePlan) -> Inspection:
    slide = compile_page(plan, spec)
    critique = geometry(slide)
    claims = {c.id: c for c in spec.content.claims} if spec.content else {}
    for key in plan.source_claim_ids:
        if key not in claims or claims[key].requires_verification:
            critique.issues.append(
                CritiqueIssue(code="unverified_claim", message=key, severity="error", blocking=True)
            )
    assets = {e.asset for e in slide.elements if e.asset}
    refs = {e.source_id for e in evidence(plan, spec)}
    hashes = []
    for name in sorted(assets | refs):
        path = safe_child(folder / "assets", name)
        if not path.is_file():
            critique.issues.append(
                CritiqueIssue(code="missing_asset", message=name, severity="error", blocking=True)
            )
            continue
        hashes.append(name + "=" + file_hash(path))
        if name in assets:
            from PIL import Image, UnidentifiedImageError

            try:
                with Image.open(path) as im:
                    if im.format not in {"PNG", "JPEG"} or im.width * im.height > 24_000_000:
                        raise ValueError("Expected PNG/JPEG up to 24 megapixels")
                    im.verify()
            except (
                UnidentifiedImageError,
                Image.DecompressionBombError,
                ValueError,
                OSError,
                SyntaxError,
            ) as exc:
                critique.issues.append(
                    CritiqueIssue(
                        code="bad_image", message=str(exc), severity="error", blocking=True
                    )
                )
    critique.passed = not any(i.blocks_delivery for i in critique.issues)
    critique.summary = f"{len(critique.issues)} issue(s)"
    revision = digest((spec.model_dump_json() + slide.model_dump_json() + "".join(hashes)).encode())
    return Inspection(revision=revision, slide=slide, validation=critique)


def put_slide(folder: Path, request: Put) -> Inspection:
    """Save a canvas or template at a 1-based position. Replacing it requires its current revision."""
    spec = task(folder)
    if request.position > spec.slide_count:
        raise ValueError("Position exceeds requested slide count")
    plan = request.plan
    result = evaluate(folder, spec, plan)
    path = page_file(folder, request.position)
    if path.exists():
        old = inspect(folder, request.position)
        if request.expected_revision != old.revision or old.slide.slide_id != plan.slide_id:
            raise ValueError("Stale revision or changed slide ID")
    elif request.expected_revision is not None:
        raise ValueError("No previous revision")
    for other in (folder / "slides").glob("*.json"):
        if (
            other != path
            and PagePlan.model_validate_json(
                safe_child(other.parent, other.name).read_bytes()
            ).slide_id
            == plan.slide_id
        ):
            raise ValueError("Duplicate slide ID")
    if plan.canvas and not result.validation.passed:
        raise ValueError("Canvas not saved: " + result.validation.issues[0].message)
    save(path, plan)
    return result


def inspect_slide(folder: Path, request: Page) -> Inspection:
    """Return the plan, resolved element boxes in inches, dependencies and revision."""
    return inspect(folder, request.position)


def validate_slide(folder: Path, request: Page) -> CritiqueIR:
    """Check geometry, font, references and image integrity before rendering."""
    return inspect(folder, request.position).validation
