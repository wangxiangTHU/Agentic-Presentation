"""Alternative geometries use the same slot contracts and editable page builder."""

from typing import TYPE_CHECKING, Literal

from .composition import line_count, text_height
from .freeform import contrast

if TYPE_CHECKING:
    from .atomic import Page

Treatment = Literal[
    "classic",
    "bookend",
    "photo_left",
    "photo_right",
    "panorama",
    "ledger",
    "columns",
    "wide_chart",
    "large_labels",
    "side_title",
]


def choices(layout: str, photo: bool) -> list[Treatment]:
    options: list[Treatment] = ["classic"]
    if layout in ("cover", "closing", "quote") and not photo:
        options.append("bookend")
    if layout in ("cover", "closing", "split") and photo:
        options.extend(["photo_right", "photo_left", "panorama"])
    if layout in ("cards", "compare", "steps", "kpi"):
        options.extend(["ledger", "columns"])
    if layout == "chart":
        options.append("wide_chart")
    if layout == "dual":
        options.append("large_labels")
    if layout in ("compare", "cards"):
        options.append("side_title")
    return options


def feature(page: "Page", layout: str, treatment: Treatment):
    """Choose a full-height portrait or a wide photographic band without overlaying type."""
    t, c, m = page.t, page.c, page.m
    width, height = page.w + 2 * m, 7.5
    inverse = layout in ("cover", "closing", "quote")
    ink, secondary, accent = t.foreground, t.secondary, t.accent
    if inverse:
        page.bg = t.foreground
        ink = secondary = t.background
        accent = max((t.accent, t.surface, t.background), key=lambda x: contrast(page.bg, x))
    x, w = m, page.w
    if treatment == "panorama":
        # The title block and the image occupy disjoint bands, including for wide photos.
        h = 4.07 if c.kicker or (c.subtitle and len(c.subtitle) > 36) else 4.58
        page.image(0, 0, width, h)
        y = h + 0.31
        if c.kicker:
            page.text("kicker", c.kicker, m, y, w, 0.42, max(16, t.label_pt), ink=accent, bold=True)
            y += 0.49
        page.title(x, y, w, 0.92, t.heading_pt + 7, ink=ink)
        page.text(
            "subtitle", c.subtitle, m, y + 1.04, w, 1.27, t.body_pt + 1, ink=secondary, lines=3
        )
        return
    if c.image:
        photo_w = width * (0.48 if inverse else 0.51)
        left = treatment == "photo_left"
        page.image(0 if left else width - photo_w, 0, photo_w, height)
        x += photo_w if left else 0
        w -= photo_w - 0.14
    size = t.display_pt if inverse else t.heading_pt + 5
    if not c.image:
        size += 5
    # Balance the actual title and subtitle block as a unit, with a firm type floor.
    while size > 30 and line_count(c.title, w, size) > 2:
        size -= 1
    heading = text_height(size, min(2, line_count(c.title, w, size))) + 0.08
    body = text_height(t.body_pt + 1, line_count(c.subtitle or "", w, t.body_pt + 1)) + 0.1
    y = max(0.9, (height - heading - (body + 0.28 if c.subtitle else 0)) / 2)
    page.text("kicker", c.kicker, x, 0.63, w, 0.49, max(16, t.label_pt + 1), ink=accent, bold=True)
    page.title(x, y, w, heading, size, lines=2, ink=ink)
    page.text(
        "subtitle",
        c.subtitle,
        x,
        y + heading + 0.28,
        w,
        body,
        t.body_pt + 1,
        lines=6,
        ink=secondary,
    )


def ledger(page: "Page", layout: str):
    """Give long explanations a wide reading column and keep related rows aligned."""
    t, c, m = page.t, page.c, page.m
    page.top()
    n = len(c.items)
    stride = min(2.12, 5.0 / n)
    start = 1.83 + (5 - n * stride) / 2
    for i, item in enumerate(c.items):
        y = start + i * stride
        x = m
        if layout == "steps":
            page.text(
                f"n{i}",
                f"{i + 1:02}",
                m,
                y,
                0.86,
                0.67,
                27,
                face=t.number_font,
                ink=t.accent,
                bold=True,
            )
            x += 1.08
        if layout == "kpi":
            page.text(
                f"v{i}",
                item.value,
                m,
                y,
                4.05,
                stride - 0.14,
                44,
                ink=t.accent,
                bold=True,
                face=t.body_font,
            )
            x += 4.33
        w = m + page.w - x
        page.text(
            f"h{i}",
            item.heading,
            x,
            y,
            w * 0.30,
            stride - 0.13,
            t.body_pt + 6,
            lines=2,
            bold=True,
            ink=t.accent if layout == "compare" else t.foreground,
        )
        page.text(
            f"b{i}",
            item.body,
            x + w * 0.33,
            y + 0.04,
            w * 0.67,
            stride - 0.17,
            t.body_pt + 2,
            lines=3,
            ink=t.secondary,
        )


def side_title(page: "Page"):
    """Long-form comparison with one continuous title margin and stacked explanations."""
    t, c, m = page.t, page.c, page.m
    edge = 5.25
    panel = page.surface("margin", 0, 0, edge, 7.5, t.foreground, rounded=False)
    page.title(m, 0.92, edge - 2 * m, 5.66, t.heading_pt + 6, lines=5, ink=t.background, over=panel)
    x = edge + m
    w = page.w - edge
    stride = min(2.9, (7.5 - 2 * m) / len(c.items))
    start = (7.5 - stride * len(c.items)) / 2 + 0.17
    for i, item in enumerate(c.items):
        y = start + i * stride
        page.text(f"h{i}", item.heading, x, y, w, 0.68, t.body_pt + 9, bold=True, ink=t.accent)
        page.text(
            f"b{i}",
            item.body,
            x,
            y + 0.78,
            w,
            stride - 0.89,
            t.body_pt + 2,
            lines=4,
            ink=t.secondary,
        )


def columns(page: "Page", layout: str):
    """Use type scale and negative space for a comparison, process or metric series."""
    t, c = page.t, page.c
    page.top()
    n = len(c.items)
    gap = t.gap + 0.18
    w = (page.w - gap * (n - 1)) / n
    for i, item in enumerate(c.items):
        x = page.m + i * (w + gap)
        if layout == "kpi":
            page.text(
                f"v{i}",
                item.value,
                x,
                2.11,
                w,
                1.66,
                66 if n > 1 else 80,
                ink=t.accent,
                bold=True,
                face=t.number_font if item.value.isascii() else t.body_font,
            )
        if layout == "steps":
            page.text(
                f"n{i}",
                f"{i + 1:02}",
                x,
                2.05,
                w,
                1.26,
                51,
                ink=t.accent,
                bold=True,
                face=t.number_font,
            )
        y = 3.95 if layout == "kpi" else 3.52 if layout == "steps" else 2.55
        page.text(
            f"h{i}",
            item.heading,
            x,
            y,
            w,
            0.97,
            t.body_pt + 6,
            ink=t.accent if layout in ("cards", "compare") else t.foreground,
            bold=True,
            lines=2,
        )
        page.text(f"b{i}", item.body, x, y + 1.12, w, 5.88 - y, t.body_pt, lines=5, ink=t.secondary)


def apply_treatment(page: "Page", layout: str, treatment: Treatment):
    if treatment not in choices(layout, bool(page.c.image)):
        raise ValueError(f"{treatment} is not available for this {layout} input")
    if treatment == "ledger":
        ledger(page, layout)
    elif treatment == "columns":
        columns(page, layout)
    elif treatment == "wide_chart":
        page.graph(wide=True)
    elif treatment == "large_labels":
        page.graph(paired=True, wide=True)
    elif treatment == "side_title":
        side_title(page)
    else:
        feature(page, layout, treatment)
