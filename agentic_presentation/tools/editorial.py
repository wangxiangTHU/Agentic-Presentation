"""General editorial alternatives. No sample names, slide positions or client copy."""

import re
from math import gcd

from agentic_presentation.schemas import PagePlan

from .atomic import H, Page, W
from .atomic_catalog import LAYOUTS


def cinematic(p, edge, strength):
    t, c, m = p.t, p.c, p.m
    if not c.image or p.placement.fit != "cover":
        raise ValueError("An edge-to-edge picture requires cover cropping")
    p.image(0, 0, W, H)
    # The photo is a background. Its soft edge is a separate editable layer.
    light = t.background
    p.box(
        "shade",
        "rect",
        0,
        0,
        W,
        H,
        fill=t.foreground,
        fade_from=edge,
        strength=strength,
        over=["image"],
    )

    def line(id, value, x, y, w, h, size, **kwargs):
        if value is None:
            return
        p.text(id, value, x, y, w, h, size, ink=light, **kwargs)
        p.layers[-1]["over"] = ["image", "shade"]

    if edge in ("left", "right"):
        w = min(p.w * 0.46, 6.05)
        x = m if edge == "left" else W - m - w
        align = edge
        line("kicker", c.kicker, x, 0.69, w, 0.64, t.label_pt + 2, align=align)
        if c.kicker:
            p.layers[-1]["tracking_em"] = 0.10
        line("title", c.title, x, 1.57, w, 3.10, 144, face=t.title_font, lines=2, align=align)
        line("subtitle", c.subtitle, x, 5.05, w, 1.44, t.body_pt, lines=3, align=align)
        return x, w, light, align
    y = 0.58 if edge == "top" else 3.57
    line("kicker", c.kicker, m, y, p.w, 0.47, t.label_pt + 1)
    line(
        "title",
        c.title,
        m,
        y + (0.57 if c.kicker else 0),
        p.w,
        1.78,
        t.display_pt + 16,
        face=t.title_font,
    )
    line("subtitle", c.subtitle, m, y + (2.41 if c.kicker else 1.87), p.w, 0.85, t.body_pt, lines=2)
    return m, p.w, light, "left"


def spread(p, side):
    t, c, m = p.t, p.c, p.m
    w = p.w * 0.36
    x = m if side == "right" else W - m - w
    photo_width = W - w - m - 2 * p.g
    p.image(W - photo_width if side == "right" else 0, 0, photo_width, H)
    p.text("kicker", c.kicker, x, 0.66, w, 0.56, t.label_pt + 2, ink=t.accent, bold=True)
    p.text("title", c.title, x, 1.54, w, 2.00, t.display_pt + 17, lines=2, face=t.title_font)
    p.text("subtitle", c.subtitle, x, 3.88, w, 2.64, t.body_pt, lines=6)
    return x, w, t.secondary, "left"


def unit_size(c):
    vals = [p.value for p in c.charts[0].points]
    if not all(v > 0 and float(v).is_integer() for v in vals):
        return None
    unit = gcd(*map(int, vals))
    # No rounding, no assumption that the measurements sum to a valid total.
    if not 8 <= sum(vals) / unit <= 54 or min(vals) / sum(vals) < 0.117:
        return None
    return unit


def tally(p):
    t, c, m = p.t, p.c, p.m
    unit = unit_size(c)
    series = c.charts[0]
    if not unit:
        raise ValueError("Use bars when exact unit marks cannot fit")
    numeric = bool(re.fullmatch(r"[0-9.,% +−-]+", c.title))
    if numeric:
        p.text(
            "title",
            c.title,
            m - 0.05,
            0.21,
            p.w * 0.43,
            2.98,
            145,
            ink=t.accent,
            face=t.number_font,
        )
        p.text(
            "subtitle",
            c.subtitle,
            m + p.w * 0.47,
            0.94,
            p.w * 0.53,
            1.85,
            t.body_pt + 3,
            lines=4,
            face=t.title_font,
        )
    else:
        p.title(m, 0.57, p.w, 0.94, t.heading_pt + 2)
        p.text("subtitle", c.subtitle, m, 1.8, p.w, 1.05, t.body_pt, ink=t.secondary, lines=2)
    p.text(
        "caption",
        f"{series.heading}（{c.unit}）",
        m,
        3.25,
        p.w * 0.59,
        0.49,
        t.label_pt + 1,
        bold=True,
    )
    p.text(
        "legend",
        f"每条代表 {unit} {c.unit}",
        m + p.w * 0.6,
        3.25,
        p.w * 0.4,
        0.49,
        t.label_pt,
        align="right",
        ink=t.secondary,
    )
    x = m
    count = sum(round(a.value / unit) for a in series.points)
    gap = t.gap * 1.52
    pitch = (p.w - gap * (len(series.points) - 1)) / count
    peak = max(a.value for a in series.points)
    for j, point in enumerate(series.points):
        n = round(point.value / unit)
        w = pitch * n
        color = t.accent if point.value == peak else t.foreground
        # Each native bar encodes the same amount, also across category boundaries.
        for k in range(n):
            p.box(f"tick{j}_{k}", "rect", x + pitch * k, 3.99, pitch * 0.69, 1.14, fill=color)
        p.text(
            f"value{j}", str(int(point.value)), x, 5.28, w, 0.86, 40, ink=color, face=t.number_font
        )
        p.text(f"label{j}", point.label, x, 6.18, w, 0.44, t.label_pt)
        x += w + gap


def metric_unit(item):
    suffix = re.search(r"[(（]([^()（）]+)[)）]$", item.heading)
    return suffix[1] if suffix else re.sub(r"[\d\s.+,−-]", "", item.value)


def pair(p):
    # Keep same-unit figures comparable without treating a third quantity as a peer.
    t, c, m = p.t, p.c, p.m
    if not paired(c):
        raise ValueError("Need two comparable values and one context value")
    p.bg = t.accent
    p.title(m, 0.58, p.w, 1.02, t.heading_pt + 3, ink=t.on_accent)
    for j, item in enumerate(c.items):
        x = m + p.w * (0, 0.375, 0.75)[j]
        w = p.w * (0.35 if j < 2 else 0.25)
        big = j < 2
        p.text(f"h{j}", item.heading, x, 1.94, w, 0.60, t.body_pt - 1, ink=t.on_accent)
        p.text(
            f"v{j}",
            item.value,
            x,
            2.60 if big else 3.38,
            w,
            2.92 if big else 1.93,
            144 if big else 83,
            face=t.number_font if item.value.isascii() else t.title_font,
            ink=t.on_accent,
        )
        p.text(f"b{j}", item.body, x, 5.57, w, 1.15, t.body_pt - 3, lines=3, ink=t.on_accent)
    values = [f for f in p.layers if f["id"] in ("v0", "v1", "v2")]
    shared = min(f["size"] for f in values[:2])
    for i, f in enumerate(values):
        size = shared if i < 2 else min(f["size"], max(13, int(shared * 0.65)))
        f["size"] = size
        f["y"] = 4.54 - size / 72 * 0.96
        f["height"] = max(5.51 - f["y"], 1.45 * size / 72 + 0.003)


def paired(c):
    return (
        len(c.items) == 3
        and metric_unit(c.items[0])
        and metric_unit(c.items[0]) == metric_unit(c.items[1]) != metric_unit(c.items[2])
    )


def editorial(args, key, variant, theme, strength):
    p = Page(args.content, theme, args.placement, args.subject)
    footer = p.m, p.w, theme.secondary, "left"
    if variant.startswith("bleed-"):
        footer = cinematic(p, variant[6:], strength)
    elif variant.startswith("spread-"):
        footer = spread(p, variant[7:])
    elif variant == "tally":
        tally(p)
    elif variant == "pair":
        pair(p)
        footer = p.m, p.w, theme.on_accent, "left"
    else:
        raise ValueError("Unknown editorial layout")
    if args.source_note:
        x, w, color, align = footer
        y = 6.86
        p.text("source", args.source_note, x, y, w, 0.42, 13, ink=color, align=align)
        if variant.startswith("bleed-"):
            p.layers[-1]["over"] = ["image", "shade"]
    return PagePlan(
        slide_id=args.slide_id,
        purpose=args.purpose,
        title=args.content.title,
        role=LAYOUTS[key].role,
        content=p.values,
        canvas={"background": p.bg, "layers": p.layers},
        evidence=args.evidence,
        source_claim_ids=args.source_claim_ids,
    )
