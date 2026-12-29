from agentic_presentation.schemas import PagePlan

from ..academy import underlays
from ..atomic_catalog import LAYOUTS
from .board import Board
from .brief import CATALOG
from .compositions import Compositions
from .editorial import Editorial
from .feature import Feature
from .graphics import Graphics
from .meeting import Meeting


class Page(Editorial, Graphics, Compositions, Board, Meeting, Feature):
    pass


def build(key, row, name, theme, trial, index, count, ctx):
    mode = name.removeprefix("press-")
    page = Page(row, theme, ctx, index, count)
    selected_mode = mode
    if mode.endswith("-tint"):
        mode = mode.removesuffix("-tint")
        page.reading_field(mode)
    if mode in {"sweep", "fold", "signoff", "coda", "quote"}:
        page.face(mode)
    elif mode in {"chapter", "directory"}:
        page.index(mode)
    elif mode == "photo":
        page.photo_page()
    elif mode in {"summit", "proof"}:
        page.figures(mode)
    elif mode in {"ledger", "triptych", "figure", "duo"}:
        page.peers(mode)
    elif mode in {"list", "thesis"}:
        page.argument(mode)
    elif mode in {"overture", "fan", "orbit", "pulse", "decision", "milestones"}:
        getattr(page, mode)()
    elif mode == "track":
        page.steps_page()
    elif mode in {"trend", "turn"}:
        page.difference(mode)
    elif mode in {"variance", "balance"}:
        page.variance_rows(mode == "balance")
    elif mode in {"digest", "register"}:
        page.digest(mode == "digest")
    elif mode == "mandate":
        page.mandate()
    elif mode == "splitbar":
        page.splitbar()
    elif mode == "budget":
        page.budget()
    elif mode == "bullet":
        page.bullet()
    elif mode == "contribution":
        page.contribution()
    elif mode == "atlas":
        page.metric_spread()
    elif mode == "spine":
        page.index_spread()
    elif mode == "route":
        page.routing()
    elif mode in {"flow", "tiles"}:
        page.partition(mode)
    elif mode == "paired":
        page.paired()
    elif mode == "range":
        page.interval()
    elif mode == "phases":
        page.sequence_panel()
    elif mode == "stream":
        page.waterfall_page()
    elif mode == "growth":
        page.growth()
    elif mode in {"shares", "funding", "reconcile"}:
        page.breakdown(mode)
    elif mode == "calendar":
        page.timeline()
    elif mode in {"records", "response"}:
        page.rows_page(mode)
    elif mode == "bars":
        page.bars_page()
    elif mode == "matrix":
        page.matrix_page()
    else:
        raise ValueError("Unknown composition")
    underlays(page.layers)
    trial.source = "设计工作室 · " + CATALOG[selected_mode][0]
    trial.native_shapes = sum(l["kind"] == "rect" for l in page.layers)
    return PagePlan(
        slide_id=row.slide_id,
        title=row.content.title,
        purpose=row.purpose,
        role=LAYOUTS[key].role,
        content=page.values,
        canvas={"background": page.bg, "layers": page.layers},
        evidence=row.evidence,
        source_claim_ids=row.source_claim_ids,
    )
