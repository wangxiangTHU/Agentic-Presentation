"""Responsive renditions of measured master grids. No template binaries or brands."""

import json
import re
from decimal import Decimal
from pathlib import Path

from agentic_presentation.schemas import PagePlan

from .academy import mix, underlays
from .annual_layouts import signed
from .artboard import Spread, fmt
from .atomic import W
from .atomic_catalog import LAYOUTS

GRIDS = json.loads(
    (Path(__file__).parents[1] / "vendor" / "office-grids.json").read_text(encoding="utf8")
)


def options(key, c, code, ctx):
    modes = []
    if c.image or getattr(ctx, "direction", "auto") not in {
        "briefing",
        "annual",
        "auto",
        "editorial",
    }:
        return {}
    if key in {"cover", "closing"} and c.subtitle:
        modes = ["cover", "lower"]
    if key == "kpi" and len(c.items) == 3:
        modes = ["lead", "trailing", "roof"] if "全年" in c.items[0].heading else ["side"]
    if key == "agenda" and len(c.items) == 5:
        modes = ["two_three", "three_two"]
    if key in {"focus", "cards"} and len(c.items) == 3:
        modes = ["spine", "end"]
    if key == "steps" and len(c.items) == 3:
        modes = ["side", "spine"]
    if key == "compare":
        modes = ["pair", "double"]
    if key == "dual" and code in {"R2", "P3"} and len(c.charts[0].points) == 4:
        modes = ["side", "narrow"]
    if key == "matrix" and len(c.items) == 4:
        modes = ["matrix"]
    if key == "chart" and c.subtitle and all(p.value >= 0 for p in c.charts[0].points):
        modes = ["side"]
    if code == "P6":
        modes = ["side"]
    if code == "P5":
        modes = ["narrow"]
    if code == "P4":
        modes = ["narrow"]
    if key == "table" and not code and 3 <= len(c.table.headers) <= 4:
        modes = ["narrow"]
    return {"grid-" + g: GRIDS[g]["origin"] + " · " + GRIDS[g]["part"] for g in modes if g in GRIDS}


def fit(grid, x, y, w, h):
    return [(x + r[0] * w, y + r[1] * h, r[2] * w, r[3] * h) for r in grid["regions"]]


def quarterly(ctx):
    if ctx.occasion not in {"annual_review", "annual_plan"}:
        return None
    # A cover may reuse a uniquely identifiable complete series; never guess from an arbitrary chart.
    series = [
        (ch, p.content.unit)
        for p in getattr(ctx, "pages", [])
        if p.content.charts
        for ch in p.content.charts
        if [q.label for q in ch.points] == ["Q1", "Q2", "Q3", "Q4"]
        and ch.heading.endswith("目标" if ctx.occasion == "annual_plan" else "实际")
    ]
    if (
        len(series) == 1
        and min(p.value for p in series[0][0].points) >= 0
        and max(p.value for p in series[0][0].points) > 0
    ):
        return series[0]


def build(key, row, name, theme, record, i, count, ctx):
    c = row.content
    grid_id = name.removeprefix("grid-")
    grid = GRIDS[grid_id]
    p = Spread(c, theme, row.placement, row.subject)
    t = theme
    m, w = p.m, p.w
    accent, ink, quiet, on = t.accent, t.foreground, t.secondary, t.on_accent
    hair = mix(p.bg, ink, 0.22)
    tint = mix(p.bg, accent, 0.085)
    footer = quiet
    # Reuse hierarchy, never the absolute small print intended for a 4:3 handout.
    base = max(18, t.body_pt)
    heading = round(max(t.heading_pt - 2, min(t.heading_pt + 4, base * grid["heading_ratio"])))
    record.diagnostics["master_ratio"] = grid["heading_ratio"]

    def text(k, v, x, y, d, h, pt, col=None, bold=False, lines=1, align="left", number=False):
        p.text(
            k,
            v,
            x,
            y,
            d,
            h,
            pt,
            ink=col or ink,
            bold=bold,
            lines=lines,
            align=align,
            face=t.number_font if number else t.body_font,
        )

    def num(k, v, x, y, d, h, pt, col=None, align="left"):
        text(k, v, x, y, d, h, pt, col or accent, True, 1, align, True)

    def headline():
        p.title(m, 0.53, w, 0.96, heading)

    if key in {"cover", "closing"}:
        # Native lower title rail. The ambient field is plotted data, never a fabricated illustration.
        hero = quarterly(ctx) if key == "cover" else None
        cut = grid["title"][1] * 7.5
        if grid_id == "cover":
            p.bg = accent
            footer = on
            if c.kicker:
                num("kicker", c.kicker, m, 0.84, w * 0.50, 1.30, 43, on)
            left = m if hero else max(m, grid["title"][0] * W)
            if hero:
                series, unit = hero
                peak = max(point.value for point in series.points)
                start = m + w * 0.607
                col = w * 0.393 / 4
                base = 5.54
                text(
                    "chartHeading",
                    series.heading + "  /  " + unit,
                    start,
                    0.78,
                    w * 0.39,
                    0.48,
                    18,
                    on,
                    True,
                )
                for j, q in enumerate(series.points):
                    height = q.value / peak * 3.27
                    x = start + j * col
                    if height > 0.008:
                        p.paint(
                            x + 0.12 * col,
                            base - height,
                            0.76 * col,
                            height,
                            on if q.value == peak else mix(accent, on, 0.48),
                        )
                    num(
                        f"coverV{j}",
                        fmt(q.value),
                        x,
                        base - height - 0.54,
                        col,
                        0.48,
                        17,
                        on,
                        "center",
                    )
                    text(
                        f"coverL{j}",
                        q.label,
                        x,
                        base + 0.14,
                        col,
                        0.45,
                        16,
                        on,
                        True,
                        align="center",
                    )
            usable = w * 0.574 if hero else W - left - m
            p.title(left, cut - 0.48, usable, 1.75, 55 if hero else 57, lines=2, ink=on)
            text("subtitle", c.subtitle, left, cut + 1.65, usable, 1.16, 20, on, False, 2)
        else:
            p.paint(0, 0, W, cut, accent)
            if c.kicker:
                num("kicker", c.kicker, m, 0.63, w, 1.43, 54, on)
            p.title(m, cut - 2.13, w, 1.74, 60, lines=2, ink=on)
            text("subtitle", c.subtitle, m, cut + 0.53, w, 1.20, 23, ink, False, 2)
    elif key == "agenda":
        headline()
        regions = sorted(fit(grid, m, 1.84, w, 4.99), key=lambda v: (round(v[0], 1), v[1]))
        for j, (it, (x, y, d, h)) in enumerate(zip(c.items, regions, strict=True)):
            p.paint(x, y, d, 0.017, hair)
            num(f"n{j}", f"{j + 1:02}", x, y + 0.16, 0.96, h - 0.32, 31)
            text(f"h{j}", it.heading, x + 1.08, y + 0.16, d - 1.16, h - 0.32, 21, ink, True, 2)
    elif key == "kpi" and grid_id in {"lead", "trailing"}:
        headline()
        regions = fit(grid, m, 1.99, w, 4.56)
        x, y, d, h = regions[0]
        p.paint(x, y, d, h, accent)
        for j, (it, (x, y, d, h)) in enumerate(zip(c.items, regions, strict=True)):
            x += 0.34
            d -= 0.68
            if not j:
                text("h0", it.heading, x, y + 0.52, d, 0.65, 20, on, True)
                num("v0", it.value, x, y + 1.38, d, 1.43, 57, on)
                text("b0", it.body, x, y + 3.10, d, 1.00, 18, on, False, 2)
            else:
                if j == 2:
                    p.paint(x, y - 0.12, d, 0.014, hair)
                text(f"h{j}", it.heading, x, y + 0.04, d, 0.51, 18, quiet)
                num(f"v{j}", it.value, x, y + 0.55, d, 0.82, 33, ink)
                text(f"b{j}", it.body, x, y + 1.44, d, 0.58, 18, quiet)
    elif key == "kpi" and grid_id == "roof":
        headline()
        regions = fit(grid, m, 1.74, w, 4.95)
        for j, (it, (x, y, d, h)) in enumerate(zip(c.items, regions, strict=True)):
            if j == 0:
                p.paint(x, y, d, h, tint)
                num("v0", it.value, x + 0.29, y + 0.39, d * 0.46, 1.52, 60)
                text("h0", it.heading, x + d * 0.51, y + 0.39, d * 0.45, 0.64, 21, ink, True)
                text("b0", it.body, x + d * 0.51, y + 1.12, d * 0.46, 1.04, 18, quiet, False, 2)
            else:
                text(f"h{j}", it.heading, x + 0.16, y + 0.08, d - 0.32, 0.52, 18, quiet, True)
                num(f"v{j}", it.value, x + 0.16, y + 0.65, d - 0.32, 0.72, 31, ink)
                text(f"b{j}", it.body, x + 0.16, y + 1.42, d - 0.32, 0.90, 18, quiet, False, 2)
    elif key in {"focus", "cards", "steps"} and grid_id in {"spine", "end"}:
        regions = fit(grid, m, 0.93, w, 5.74)
        x, y, d, h = regions[0]
        split = x + d + 0.12 if grid_id == "spine" else x - 0.12
        if grid_id == "spine":
            p.paint(0, 0, split, 7.5, accent)
        else:
            p.paint(split, 0, W - split, 7.5, accent)
            footer = on
        if c.subtitle:
            p.title(x, y + 0.6, d - 0.26, 0.84, 23, ink=on)
            text("subtitle", c.subtitle, x, y + 1.96, d - 0.37, 2.8, 39, on, True, 3)
        else:
            p.title(x, y + 1.34, d - 0.27, 2.2, 36, lines=3, ink=on)
        for j, (it, (x, y, d, h)) in enumerate(zip(c.items, regions[1:], strict=True)):
            if grid_id == "spine":
                x += 0.32
            d -= 0.34
            if j:
                p.paint(x, y - 0.15, d, 0.014, hair)
            text(f"h{j}", it.heading, x, y + 0.07, d, 0.59, 21, accent, True)
            text(f"b{j}", it.body, x, y + 0.74, d, 1.00, 18, ink, False, 2)
    elif key == "compare":
        headline()
        regions = fit(grid, m, 2.03, w, 4.49)
        for j, (it, (x, y, d, h)) in enumerate(zip(c.items, regions, strict=True)):
            if not j and grid_id == "double":
                p.paint(x - 0.11, y - 0.13, d + 0.11, h + 0.13, tint)
            x += 0.2
            d -= 0.40
            color = quiet if j else accent
            match = (
                re.search(r"预算缺口[0-9.]+([^，]+)，", row.source_note or "")
                if ctx.occasion == "annual_review"
                else None
            )
            amounts = (
                re.findall(r"\d+(?:\.\d+)?\s*" + re.escape(match[1]), it.body) if match else []
            )
            if len(amounts) == 1:
                text(f"state{j}", ["已确认", "待核实"][j], x, y, d, 0.52, 18, color, True)
                num(f"amount{j}", amounts[0], x, y + 0.65, d, 1.16, 47, color)
            p.paint(x, y + 1.98, d, 0.023, color)
            text(f"h{j}", it.heading, x, y + 2.18, d, 0.59, 21, ink, True)
            text(f"b{j}", it.body, x, y + 2.86, d, 1.67, 18, ink, False, 4)
    elif key == "matrix":
        headline()
        cells = fit(grid, m + 1.82, 2.38, w - 1.82, 4.20)
        for j, v in enumerate(c.axes.columns):
            text(
                f"column{j}",
                v,
                cells[j][0] + 0.18,
                1.68,
                cells[j][2] - 0.36,
                0.55,
                18,
                accent,
                True,
            )
        for j, v in enumerate(c.axes.rows):
            text(f"row{j}", v, m, cells[j * 2][1] + 0.44, 1.6, 0.89, 19, accent, True, 2)
        for j, (it, (x, y, d, h)) in enumerate(zip(c.items, cells, strict=True)):
            p.paint(x, y, d, h, tint)
            text(f"h{j}", it.heading, x + 0.18, y + 0.17, d - 0.36, 0.58, 20, ink, True)
            text(f"b{j}", it.body, x + 0.18, y + 0.86, d - 0.36, 1.02, 18, quiet, False, 2)
    else:
        # Caption-and-content masters become a column for the central assertion
        # and a shared, unbroken evidence area. The gap scales with the master.
        regions = fit(grid, m, 0.55, w, 6.05)
        extent = regions[0][2]
        x = regions[1][0] + 0.12
        d = m + w - x
        p.title(
            m,
            0.79,
            extent - 0.12,
            2.65,
            min(35, heading + 2) if grid_id == "side" else min(28, heading),
            lines=4,
            ink=accent,
        )
        if key == "dual":
            first, second = c.charts
            deltas = [
                Decimal(str(v.value)) - Decimal(str(u.value))
                for u, v in zip(first.points, second.points, strict=True)
            ]
            label = "实际减预算" if "预算" in first.heading else "目标减实际"
            text("measure", "全年" + label, m, 3.95, extent - 0.10, 0.56, 18, quiet, True)
            net = signed(sum(deltas))
            inline = (len(net) * 0.33 + len(c.unit) * 0.28 + 0.32) <= extent
            width = len(net) * 0.33 + 0.12 if inline else extent - 0.1
            num("net", net, m, 4.63, width, 1.03, 39)
            if inline:
                text("unit", c.unit, m + width + 0.06, 4.95, extent - width - 0.06, 0.53, 18, quiet)
            else:
                text("unit", c.unit, m, 5.75, extent - 0.1, 0.53, 18, quiet)
            legend = min(1.72, d * 0.245)
            start = x + legend
            col = (d - legend) / 4
            hi, lo = max(0, *deltas), min(0, *deltas)
            scale = 2.22 / float(hi - lo or 1)
            zero = 1.88 + float(hi) * scale
            p.paint(start, zero, 4 * col, 0.015, quiet)
            for j, (v, delta) in enumerate(zip(first.points, deltas, strict=True)):
                left = start + j * col
                height = abs(float(delta)) * scale
                if height > 0.008:
                    p.paint(
                        left + 0.20 * col,
                        zero - height if delta > 0 else zero,
                        0.6 * col,
                        height,
                        accent if delta > 0 else quiet,
                    )
                num(
                    f"diff{j}",
                    signed(delta),
                    left,
                    zero - height - 0.68 if delta >= 0 else zero + height + 0.05,
                    col,
                    0.59,
                    21,
                    accent if delta >= 0 else ink,
                    "center",
                )
                text(f"q{j}", v.label, left, 0.55, col, 0.51, 18, ink, True, align="center")
            for k, series in enumerate(c.charts):
                y = 4.90 + k * 0.88
                text(f"legend{k}", series.heading, x, y, legend - 0.03, 0.51, 18, quiet, True)
                for j, point in enumerate(series.points):
                    num(
                        f"v{k}_{j}",
                        fmt(point.value),
                        start + j * col,
                        y,
                        col,
                        0.51,
                        18,
                        accent if k else ink,
                        "center",
                    )
                p.paint(x, y + 0.63, d, 0.014, hair)
        elif key == "chart":
            series = c.charts[0]
            text("subtitle", c.subtitle, m, 3.66, extent - 0.21, 2.73, 18, quiet, False, 6)
            text("series", series.heading + "（" + c.unit + "）", x, 0.83, d, 0.65, 19, ink, True)
            peak = max(p.value for p in series.points)
            if peak <= 0:
                raise ValueError("No positive scale")
            step = 4.98 / len(series.points)
            for j, point in enumerate(series.points):
                y = 1.68 + step * (j + 0.5)
                text(f"l{j}", point.label, x, y - 0.25, d * 0.25, 0.50, 17)
                bar = d * 0.5 * point.value / peak
                if bar > 0.008:
                    p.paint(
                        x + d * 0.27,
                        y - 0.13,
                        bar,
                        0.26,
                        accent if point.value == peak else t.neutral_bar,
                    )
                num(
                    f"v{j}",
                    fmt(point.value),
                    x + d * 0.78,
                    y - 0.26,
                    d * 0.22,
                    0.55,
                    19,
                    ink,
                    "right",
                )
        elif key in {"kpi", "steps"}:
            step = 5.94 / len(c.items)
            for j, it in enumerate(c.items):
                y = 0.77 + j * step
                if j:
                    p.paint(x, y - 0.22, d, 0.015, hair)
                num(
                    f"v{j}" if it.value else f"n{j}",
                    it.value or f"{j + 1:02}",
                    x,
                    y + 0.10,
                    d * 0.32,
                    1.05,
                    35,
                )
                text(f"h{j}", it.heading, x + d * 0.34, y, d * 0.66, 0.56, 20, ink, True)
                text(f"b{j}", it.body, x + d * 0.34, y + 0.62, d * 0.66, 1.07, 18, quiet, False, 2)
        elif key == "table":
            rows = c.table.rows
            funds = c.table.headers == ["项目", "负责组", "申请金额", "验收标准"]
            if funds:
                amounts = [Decimal(r[2]) for r in rows if re.fullmatch(r"\d+(?:\.\d+)?", r[2])]
                if len(amounts) != len(rows) or sum(amounts) <= 0:
                    raise ValueError("Invalid funding breakdown")
                text(
                    "status",
                    "待审批" if "尚未获批" in (row.source_note or "") else "申请总额",
                    m,
                    4.08,
                    extent,
                    0.58,
                    18,
                    quiet,
                )
                num("total", fmt(sum(amounts)), m, 4.82, extent, 0.96, 38)
            if c.unit:
                text("unit", c.unit, m, 6.04, extent, 0.5, 17, quiet)
            step = 5.06 / len(rows)
            cuts = {
                3: [0, 0.43, 0.65, 1],
                4: [0, 0.24, 0.44, 0.69, 1],
                5: [0, 0.23, 0.41, 0.55, 0.69, 1],
            }[len(c.table.headers)]
            for j, entries in enumerate([c.table.headers, *rows]):
                y = 1.08 if not j else 1.54 + step * (j - 0.5)
                p.paint(x, 1.54 + step * j, d, 0.014, hair if j else accent)
                for k, val in enumerate(entries):
                    text(
                        f"v{j}x{k}",
                        val,
                        x + d * cuts[k],
                        y - 0.32,
                        d * (cuts[k + 1] - cuts[k]) - 0.055,
                        0.64,
                        18,
                        quiet if not j else accent if k == 0 else ink,
                        bool(j and not k),
                    )
        else:
            raise ValueError("Unsupported master")
    note_width = split - m - 0.25 if grid_id in {"spine", "end"} else w - 1.52
    text(
        "source",
        row.source_note,
        m,
        6.96,
        note_width,
        0.37,
        13,
        on if grid_id in {"spine", "cover"} else quiet,
    )
    text(
        "folio",
        f"{i:02}   /   {count:02}",
        W - m - 1.27,
        6.96,
        1.27,
        0.34,
        13,
        footer,
        align="right",
        number=True,
    )
    record.source = f"{grid['origin']} · {grid['part']}"
    record.reasons.append("按母版的相对分区适配当前画幅和主题")
    record.native_shapes = sum(f["kind"] == "rect" for f in p.layers)
    underlays(p.layers)
    return PagePlan(
        slide_id=row.slide_id,
        title=c.title,
        purpose=row.purpose,
        role=LAYOUTS[key].role,
        content=p.values,
        canvas={"background": p.bg, "layers": p.layers},
        evidence=row.evidence,
        source_claim_ids=row.source_claim_ids,
    )
