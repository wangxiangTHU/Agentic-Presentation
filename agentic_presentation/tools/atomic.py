"""Compile an independent page payload and appearance to an ordinary editable canvas."""

from pathlib import Path
from typing import get_args

from pydantic import Field

from agentic_presentation.schemas import (
    Copy,
    Evidence,
    Identifier,
    ImagePlacement,
    PagePlan,
    StrictModel,
    Subject,
)

from .atomic_catalog import LAYOUTS, AtomicContent, Lookup, check, find_atomic_layouts
from .atomic_themes import ThemeKey, ThemeTokens, palettes
from .composition import clause_width, line_count, text_height
from .editions import Treatment as Edition
from .editions import apply_treatment as apply_edition
from .treatments import Treatment, apply_treatment

W, H = 40 / 3, 7.5


class PageInput(StrictModel):
    slide_id: Identifier
    purpose: Copy
    content: AtomicContent
    placement: ImagePlacement | None = None
    subject: Subject | None = None
    layout: str | None = Field(None, max_length=48)
    tags: list[str] = Field(default_factory=list, max_length=12)
    evidence: list[Evidence] = Field(default_factory=list, max_length=30)
    source_claim_ids: list[Identifier] = Field(default_factory=list, max_length=30)


class Compose(PageInput):
    theme: ThemeKey | ThemeTokens
    treatment: Treatment | Edition | None = "classic"
    source_note: str | None = Field(None, min_length=1, max_length=48, pattern=r"\S")


class Composed(StrictModel):
    layout: str
    plan: PagePlan


class Page:
    """All geometry belongs here. No color literals, preset names or example copy."""

    def __init__(
        self,
        content: AtomicContent,
        tokens: ThemeTokens,
        placement: ImagePlacement | None,
        subject: Subject | None = None,
    ):
        self.subject = subject
        self.placement = placement or ImagePlacement(fit="cover")
        self.c, self.t = content, tokens
        self.bg = tokens.background
        self.m, self.g = tokens.margin, tokens.gap
        self.w = W - 2 * self.m
        self.layers = []
        self.values = {}

    def box(self, key, kind, x, y, w, h, **opts):
        self.layers.append(
            {"id": key, "kind": kind, "x": x, "y": y, "width": w, "height": h, **opts}
        )

    def surface(self, key, x, y, w, h, fill=None, rounded=True):
        self.box(
            key,
            "rect",
            x,
            y,
            w,
            h,
            fill=fill or self.t.surface,
            radius=self.t.radius if rounded else 0,
        )
        return key

    def image(self, x, y, w, h):
        self.box("image", "image", x, y, w, h, subject=self.subject, **self.placement.model_dump())
        self.values["image"] = self.c.image

    def text(
        self,
        key,
        value,
        x,
        y,
        w,
        h,
        pt,
        *,
        ink=None,
        bold=False,
        over=None,
        align="left",
        face=None,
        lines=1,
    ):
        if value is None:
            return
        t = self.t
        size = pt
        while size > 13 and (
            line_count(value, w, size) > lines or text_height(size, line_count(value, w, size)) > h
        ):
            size -= 1
        # A small type adjustment avoids leaving a short fragment on its own line.
        if key == "title" and lines > 1 and line_count(value, w, size) > 1:
            for candidate_size in range(int(size) - 1, max(12, int(size * 0.79)), -1):
                if line_count(value, w, candidate_size) == 1:
                    size = candidate_size
                    break
        # Balance long clauses within their own slot. Never insert a break into source text.
        if lines > 1 and align in ("left", "center"):
            candidate = clause_width(value, w, size)
            if text_height(size, line_count(value, candidate, size)) <= h:
                if align == "center":
                    x += (w - candidate) / 2
                w = candidate
        if key == "title" and lines > 1:
            offset = max(0, (h - text_height(size, line_count(value, w, size))) / 2)
            y += offset
            h -= offset
        self.box(
            key,
            "text",
            x,
            y,
            w,
            h,
            size=size,
            bold=bold,
            color=ink or t.foreground,
            align=align,
            font_family=face or t.body_font,
            over=[over] if over else [],
        )
        if key != "title":
            self.values[key] = value

    def title(self, x, y, w, h, pt, **kw):
        self.text("title", self.c.title, x, y, w, h, pt, bold=True, face=self.t.title_font, **kw)

    def top(self):
        self.title(self.m, 0.61, self.w, 0.88, self.t.heading_pt)

    def cover(self):
        t, c, m = self.t, self.c, self.m
        if c.image:
            self.image(W * 0.53, 0, W * 0.47, H)
        w = W * 0.53 - m - self.g if c.image else self.w
        self.text("kicker", c.kicker, m, 0.8, w, 0.5, t.label_pt, bold=True, ink=t.accent)
        self.title(m, 2.09, w, 2.17, t.display_pt, lines=2)
        self.text("subtitle", c.subtitle, m, 4.44, w, 1.23, t.body_pt + 1, ink=t.secondary, lines=3)

    def agenda(self):
        t, m = self.t, self.m
        self.title(m, 0.87, 3.65, 1.95, t.display_pt, lines=2)
        n = len(self.c.items)
        dy = min(1.64, 5.95 / n)
        for j, item in enumerate(self.c.items):
            y = (H - n * dy) / 2 + j * dy + 0.08
            self.text(
                f"order{j}",
                f"{j + 1:02}",
                4.54,
                y,
                0.94,
                0.81,
                30,
                face=t.number_font,
                bold=True,
                ink=t.accent,
            )
            self.text(
                f"item{j}",
                item.heading,
                5.73,
                y + 0.065,
                W - m - 5.73,
                0.82,
                t.body_pt + 5,
                bold=True,
            )

    def divider(self):
        t, m = self.t, self.m
        self.bg = t.accent
        fg = t.on_accent
        number = self.c.number
        if self.c.image:
            self.image(0, 0, 4.6, H)
            self.text("number", number, 5.35, 1.05, 4.22, 1.62, 68, ink=fg, bold=True)
            self.title(5.35, 2.95, 7.16, 1.69, t.display_pt - 6, lines=2, ink=fg)
            self.text(
                "subtitle", self.c.subtitle, 5.35, 4.92, 7.16, 1.52, t.body_pt, ink=fg, lines=3
            )
            return
        self.text(
            "number",
            number,
            m,
            2.14,
            4.39,
            2.98,
            141,
            ink=fg,
            bold=True,
            face=t.number_font if number.isascii() else t.title_font,
        )
        x = 5.46
        self.title(x, 2.11, W - m - x, 1.86, t.display_pt - 6, lines=2, ink=fg)
        self.text("subtitle", self.c.subtitle, x, 4.42, W - m - x, 1.28, t.body_pt, ink=fg, lines=2)

    def closing(self):
        t, c = self.t, self.c
        if c.image:
            self.image(0, 0, W, 4.25)
        y = 4.85 if c.image else 2.51
        self.title(self.m, y, self.w, 1.06, t.display_pt - 6, ink=t.accent, align="center")
        self.text(
            "subtitle",
            c.subtitle,
            self.m,
            y + 1.24,
            self.w,
            0.98,
            t.body_pt + 1,
            align="center",
            lines=2,
        )

    def quote(self):
        t = self.t
        width = self.w - 1
        self.title(
            self.m + 0.5, 2.03, width, 2.4, t.display_pt + 4, lines=2, ink=t.accent, align="center"
        )
        self.text(
            "subtitle",
            self.c.subtitle,
            self.m + 0.5,
            5.11,
            width,
            0.99,
            t.body_pt,
            align="center",
            ink=t.secondary,
            lines=2,
        )

    def split(self):
        t, m, c = self.t, self.m, self.c
        x = W * 0.51
        self.image(x, m, W - x - m, H - 2 * m)
        w = x - m - 2 * self.g
        self.text("kicker", c.kicker, m, 1.02, w, 0.49, t.label_pt, bold=True, ink=t.accent)
        self.title(m, 2.04, w, 1.82, t.heading_pt + 4, lines=2)
        self.text("subtitle", c.subtitle, m, 4.12, w, 2.32, t.body_pt, ink=t.secondary, lines=5)

    def tiles(self, metric=False):
        t, c, m, g = self.t, self.c, self.m, self.g
        self.top()
        n = len(c.items)
        w = (self.w - (n - 1) * g) / n
        pad = g + 0.065
        inner = w - 2 * pad
        for j, item in enumerate(c.items):
            x = m + j * (w + g)
            panel = self.surface(f"panel{j}", x, 1.97, w, H - 1.97 - m)
            x += pad
            if metric:
                num = item.value
                self.text(
                    f"h{j}",
                    item.heading,
                    x,
                    2.58,
                    inner,
                    0.67,
                    t.body_pt + 1,
                    bold=True,
                    over=panel,
                )
                self.text(
                    f"v{j}",
                    num,
                    x,
                    3.37,
                    inner,
                    1.38,
                    t.display_pt + 6,
                    ink=t.accent,
                    bold=True,
                    face=t.number_font if num.isascii() else t.body_font,
                    over=panel,
                )
                self.text(
                    f"b{j}",
                    item.body,
                    x,
                    5.32,
                    inner,
                    1.16,
                    t.body_pt - 2,
                    ink=t.secondary,
                    lines=3,
                    over=panel,
                )
            else:
                self.text(
                    f"order{j}",
                    f"{j + 1:02}",
                    x,
                    2.35,
                    inner,
                    0.86,
                    t.heading_pt,
                    face=t.number_font,
                    bold=True,
                    ink=t.accent,
                    over=panel,
                )
                self.text(
                    f"h{j}",
                    item.heading,
                    x,
                    3.58,
                    inner,
                    0.66,
                    t.body_pt + 3,
                    bold=True,
                    over=panel,
                )
                self.text(
                    f"b{j}",
                    item.body,
                    x,
                    4.52,
                    inner,
                    1.86,
                    t.body_pt - 1,
                    lines=5,
                    ink=t.secondary,
                    over=panel,
                )

    def cards(self):
        self.tiles()

    def kpi(self):
        self.tiles(metric=True)

    def focus(self):
        t, g = self.t, self.g
        self.top()
        self.text(
            "subtitle",
            self.c.subtitle,
            self.m,
            2.82,
            5.14,
            2.69,
            t.heading_pt + 4,
            ink=t.accent,
            bold=True,
            face=t.title_font,
            lines=3,
        )
        x = self.m + 5.14 + 2 * g
        for j, item in enumerate(self.c.items):
            y = 1.98 + j * 1.64
            self.text(
                f"n{j}",
                f"{j + 1:02}",
                x,
                y,
                0.68,
                0.56,
                t.body_pt,
                ink=t.accent,
                bold=True,
                face=t.number_font,
            )
            self.text(
                f"h{j}",
                item.heading,
                x + 0.84,
                y,
                W - self.m - x - 0.84,
                0.51,
                t.body_pt,
                bold=True,
            )
            self.text(
                f"b{j}",
                item.body,
                x + 0.84,
                y + 0.58,
                W - self.m - x - 0.84,
                0.95,
                t.body_pt - 2,
                lines=2,
                ink=t.secondary,
            )

    def compare(self):
        t, g, m = self.t, self.g, self.m
        self.top()
        w = (self.w - g) / 2
        for j, item in enumerate(self.c.items):
            x = m + j * (w + g)
            panel = self.surface(f"panel{j}", x, 2, w, H - m - 2, t.accent if j else t.surface)
            color = t.on_accent if j else t.foreground
            self.text(
                f"h{j}",
                item.heading,
                x + 0.45,
                2.64,
                w - 0.9,
                0.85,
                t.heading_pt - 6,
                ink=color,
                bold=True,
                over=panel,
            )
            self.text(
                f"b{j}",
                item.body,
                x + 0.45,
                3.94,
                w - 0.9,
                2.15,
                t.body_pt,
                ink=color,
                lines=5,
                over=panel,
            )

    def steps(self):
        t, g = self.t, self.g
        self.top()
        n = len(self.c.items)
        w = (self.w - (n - 1) * g) / n
        for j, item in enumerate(self.c.items):
            x = self.m + (w + g) * j
            self.text(
                f"n{j}",
                f"{j + 1:02}",
                x,
                2.35,
                w,
                1.03,
                t.heading_pt + 6,
                ink=t.accent,
                bold=True,
                face=t.number_font,
            )
            self.surface(f"axis{j}", x, 3.61, w, 0.038, t.accent, False)
            self.text(f"h{j}", item.heading, x, 4.02, w, 0.69, t.body_pt + 2, bold=True)
            self.text(f"b{j}", item.body, x, 4.97, w, 1.65, t.body_pt - 1, ink=t.secondary, lines=4)

    def matrix(self):
        t, c, g, m = self.t, self.c, self.g, self.m
        self.top()
        left = 1.76
        w = (self.w - left - g) / 2
        h = (H - m - 2.46 - g) / 2
        for j in range(2):
            x = m + left + j * (w + g)
            y = 2.46 + j * (h + g)
            self.text(
                f"col{j}", c.axes.columns[j], x, 1.79, w, 0.53, t.body_pt, bold=True, align="center"
            )
            self.text(
                f"row{j}",
                c.axes.rows[j],
                m,
                y + (h - 0.54) / 2,
                left - g,
                0.54,
                t.body_pt,
                bold=True,
                ink=t.accent,
            )
        for j, item in enumerate(c.items):
            x = m + left + j % 2 * (w + g)
            y = 2.46 + j // 2 * (h + g)
            panel = self.surface(f"cell{j}", x, y, w, h)
            self.text(
                f"h{j}",
                item.heading,
                x + g,
                y + 0.34,
                w - 2 * g,
                0.5,
                t.body_pt,
                bold=True,
                over=panel,
            )
            self.text(
                f"b{j}",
                item.body,
                x + g,
                y + 1.01,
                w - 2 * g,
                0.74,
                t.body_pt - 3,
                ink=t.secondary,
                lines=2,
                over=panel,
            )

    def graph(self, paired=False, wide=False):
        t, c, m = self.t, self.c, self.m
        self.top()
        gap = 2 * self.g
        w = (self.w - gap) / 2 if paired else self.w if wide else self.w * 0.59
        for j, series in enumerate(c.charts):
            x = m + j * (w + gap)
            self.text(
                f"caption{j}",
                series.heading + "（" + c.unit + "）",
                x,
                1.96,
                w,
                0.54,
                t.body_pt,
                bold=True,
            )
            dy = ((5.48 if wide and not paired else H - m) - 2.72) / len(series.points)
            for k, p in enumerate(series.points):
                key = f"bar{j}_{k}"
                self.values[key] = p
                self.box(
                    key,
                    "bar",
                    x,
                    2.72 + k * dy,
                    w,
                    dy - 0.025,
                    series=f"s{j}",
                    size=max(t.label_pt, 18) if wide else t.label_pt,
                    label_width=(1.76 if paired else 2.06) if wide else 1.56,
                    value_width=(0.95 if paired else 1.45) if wide else 1.22,
                    font_family=t.body_font,
                    fill={"kind": "series_peak", "peak": t.accent, "other": t.neutral_bar},
                    color=t.foreground,
                )
        if wide and not paired:
            self.text(
                "subtitle",
                c.subtitle,
                m,
                5.84,
                self.w,
                1.12,
                t.body_pt + 3,
                ink=t.accent,
                bold=True,
                lines=2,
            )
        elif not paired:
            x = m + w + gap
            self.text(
                "subtitle",
                c.subtitle,
                x,
                2.79,
                W - m - x,
                3.42,
                t.body_pt + 5,
                ink=t.accent,
                face=t.title_font,
                bold=True,
                lines=7,
            )

    def chart(self):
        self.graph()

    def dual(self):
        self.graph(paired=True)

    def table(self):
        t, m = self.t, self.m
        self.top()
        if self.c.unit:
            self.text(
                "unit", self.c.unit, m, 1.51, self.w, 0.34, 15, ink=t.secondary, align="right"
            )
        data = self.c.table
        w = self.w / len(data.headers)
        h = (H - m - 1.87) / (len(data.rows) + 1)
        for i, row in enumerate([data.headers, *data.rows]):
            y = 1.87 + i * h
            selected = i == data.highlight_row
            fill = t.accent if selected else t.surface if i % 2 == 0 else None
            panel = self.surface(f"row{i}", m, y, self.w, h, fill, False) if fill else None
            for j, cell in enumerate(row):
                self.text(
                    f"r{i}c{j}",
                    cell,
                    m + j * w + 0.12,
                    y + (h - 0.36) / 2,
                    w - 0.24,
                    0.4,
                    t.label_pt,
                    bold=selected or i == 0,
                    ink=t.on_accent if selected else t.foreground,
                    align="left" if j == 0 else "center",
                    over=panel,
                )


COMPONENTS = {key: getattr(Page, key) for key in LAYOUTS}


def compose_atomic_slide(root: Path, request: Compose) -> Composed:
    """Compile a 16:9 component from its typed slots and a separate theme key or token object. Omit layout for unambiguous retrieval. For optional treatments and source_note see get_art_directions. Pass normalized subject bounds to protect the image. Pass plan to preflight_canvas, then put_slide. Does not save or rewrite copy."""
    key = request.layout
    if key is None:
        found = find_atomic_layouts(root, Lookup(content=request.content, tags=request.tags))
        if not found.candidates:
            raise ValueError(
                "No valid layout. Inspect rejected slot paths with find_atomic_layouts"
            )
        if len(found.candidates) > 1:
            ids = [c.key for c in found.candidates]
            if len(found.matched_tags[ids[0]]) == len(found.matched_tags[ids[1]]):
                raise ValueError("Ambiguous layout. Supply a tag or choose from " + ", ".join(ids))
        key = found.candidates[0].key
    if key not in LAYOUTS:
        raise ValueError("Unknown layout. Use find_atomic_layouts")
    spec = LAYOUTS[key]
    issues = check(spec, request.content)
    if issues:
        raise ValueError(
            " | ".join(
                f"{item.path}: {item.reason}"
                + (f" (got {item.actual}, limit {item.limit})" if item.limit is not None else "")
                for item in issues[:5]
            )
        )
    t = palettes()[request.theme] if isinstance(request.theme, str) else request.theme
    if (request.placement or request.subject) and not request.content.image:
        raise ValueError("Image placement requires an image slot")
    page = Page(request.content, t, request.placement, request.subject)
    if request.treatment in get_args(Edition):
        apply_edition(page, key, request.treatment, request.source_note)
    elif request.source_note is not None:
        raise ValueError("Choose a treatment with dedicated source space")
    elif request.treatment in (None, "classic"):
        COMPONENTS[key](page)
    else:
        apply_treatment(page, key, request.treatment)
    plan = PagePlan(
        slide_id=request.slide_id,
        title=request.content.title,
        purpose=request.purpose,
        role=spec.role,
        content=page.values,
        canvas={"background": page.bg, "layers": page.layers},
        evidence=request.evidence,
        source_claim_ids=request.source_claim_ids,
    )
    return Composed(layout=key, plan=plan)
