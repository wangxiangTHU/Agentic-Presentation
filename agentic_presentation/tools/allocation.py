"""Plan an entire deck without writing partial pages or modifying approved slides."""

from contextlib import nullcontext
from pathlib import Path
from random import Random

from PIL import Image
from pydantic import Field

from agentic_presentation.engines.html import browser_page
from agentic_presentation.schemas import LayoutId, PagePlan, StrictModel

from .layouts import Candidate, Ranking, rank_layouts
from .workspace import Workspace, browser_path, safe_child, task


class AllocationRequest(Workspace):
    measure_text: bool = False
    plans: list[PagePlan] = Field(min_length=1, max_length=50)
    seed: int = Field(default=0, strict=True, ge=0, le=2**31 - 1)


class Assignment(Ranking):
    position: int
    selected: LayoutId | None = None
    pinned: bool = False


class Allocation(StrictModel):
    measured: bool
    ready: bool
    pages: list[Assignment]
    blockers: list[str]
    score: int | None = None


def sequence(rows: list[list[Candidate]], seed: int) -> tuple[int, list[LayoutId | None]]:
    """Keep up to 48 whole-deck prefixes. Prioritize fit and avoid monotonous runs."""
    rng = Random(seed)
    paths: list[tuple[int, tuple[LayoutId | None, ...], tuple[str, ...]]] = [(0, (), ())]
    for row in rows:
        options = []
        for score, keys, families in paths:
            for c in row:
                family = c.family
                penalty = 0
                if families and family == families[-1]:
                    penalty += 22
                if len(families) >= 2 and family == families[-2]:
                    penalty += 7
                penalty += min(8, keys.count(c.layout_id) * 2)
                options.append(
                    (score + c.score - penalty, (*keys, c.layout_id), (*families, family))
                )
        rng.shuffle(options)
        options.sort(key=lambda state: -state[0])
        paths = options[:48]
    score, keys, _ = paths[0]
    return score, list(keys)


def allocate_deck_layouts(folder: Path, request: AllocationRequest) -> Allocation:
    """Rank complete plans in order. Pin layout_id optionally. When ready, put_slide each plan with its selected layout_id."""
    spec = task(folder)
    if len(request.plans) != spec.slide_count:
        raise ValueError("Provide all plans in slide order")
    if len({plan.slide_id for plan in request.plans}) != len(request.plans):
        raise ValueError("Duplicate slide ID")
    engine = nullcontext()
    if request.measure_text:
        chrome = browser_path()
        if not chrome:
            raise ValueError(
                "Need Chromium to measure candidates. Set measure_text=false for estimates."
            )
        engine = browser_page(chrome, 40 / 3 if spec.aspect == "16:9" else 10, 7.5)
    pages = []
    rows = []
    blockers = []
    ratios = {}
    for position, plan in enumerate(request.plans, 1):
        for item in plan.canvas.layers if plan.canvas else plan.components:
            name = plan.content.get(item.id if plan.canvas else item.bind)
            if item.kind != "image" or not isinstance(name, str) or name in ratios:
                continue
            asset = safe_child(folder / "assets", name)
            if not asset.is_file():
                blockers.append(f"{position}: missing asset for {item.id}")
                continue
            try:
                with Image.open(asset, formats=("JPEG", "PNG")) as picture:
                    ratio = picture.width / picture.height
                    picture.verify()
                ratios[name] = ratio
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
                blockers.append(f"{position}: unreadable image for {item.id}")
    with engine as browser:
        rankings = [rank_layouts(p, spec, browser=browser, ratios=ratios) for p in request.plans]
    for position, (plan, ranking) in enumerate(zip(request.plans, rankings, strict=True), 1):
        page = Assignment(
            **ranking.model_dump(),
            position=position,
            pinned=plan.layout_id is not None or plan.canvas is not None,
        )
        pages.append(page)
        viable = [
            c for c in page.candidates if plan.layout_id is None or c.layout_id == plan.layout_id
        ]
        if not viable:
            if plan.layout_id:
                page.rejected.setdefault(
                    plan.layout_id, "Pinned layout incompatible with this content"
                )
            blockers.append(
                f"{position}: no compatible layout, check rejected fields or split the page"
            )
        else:
            # Never sacrifice an otherwise much better fit merely for variety.
            rows.append([c for c in viable if c.score >= viable[0].score - 18])
    if blockers:
        return Allocation(
            measured=request.measure_text, ready=False, pages=pages, blockers=blockers
        )
    score, keys = sequence(rows, request.seed)
    for page, key in zip(pages, keys, strict=True):
        page.selected = key
    return Allocation(
        measured=request.measure_text, ready=True, pages=pages, blockers=[], score=score
    )
