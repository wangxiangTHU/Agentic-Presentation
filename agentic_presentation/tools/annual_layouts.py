"""Native layouts for content-backed annual decisions. No external assets."""

import re
from decimal import Decimal

from .academy import mix
from .artboard import fmt
from .year_pages import rule


def signed(v):
    return ("+" if v > 0 else "") + fmt(v)


def build(p, kind, note):
    m, w, c, t = p.m, p.w, p.c, p.t
    a, f, s, b = t.accent, t.foreground, t.secondary, p.bg
    muted = mix(b, a, 0.12)

    def label(key, text, x, y, width, h=0.52, size=18, ink=None, bold=False, align="left", lines=1):
        p.text(key, text, x, y, width, h, size, ink=ink or f, bold=bold, align=align, lines=lines)

    def big(key, text, x, y, width, h, size, ink=None, align="left"):
        p.text(
            key,
            text,
            x,
            y,
            width,
            h,
            size,
            ink=ink or a,
            face=t.number_font,
            bold=True,
            align=align,
        )

    if kind in {"actions", "paths"}:
        # The assertion has precedence over the question. Preserve both.
        p.title(m, 0.44, w, 0.65, 22, ink=s)
        label("subtitle", c.subtitle, m, 1.21, w, 1.18, 44, a, True)
        rule(p, 2.70)
        for i, item in enumerate(c.items):
            if kind == "actions":
                y = 2.87 + i * 1.29
                big(f"n{i}", f"{i + 1:02}", m, y + 0.19, 0.85, 0.63, 21)
                label(f"h{i}", item.heading, m + 1.18, y + 0.04, 3.25, 0.97, 21, f, True, lines=2)
                label(f"b{i}", item.body, m + 4.7, y + 0.04, w - 4.7, 0.99, 19, lines=2)
                if i < 2:
                    rule(p, y + 1.12)
            else:
                col = (w + 0.36) / len(c.items)
                x = m + i * col
                big(f"n{i}", f"{i + 1:02}", x, 3.16, col - 0.36, 0.71, 25)
                label(f"h{i}", item.heading, x, 4.10, col - 0.36, 0.74, 21, f, True)
                label(f"b{i}", item.body, x, 5.02, col - 0.36, 1.44, 18, s, lines=3)
        return
    p.header("briefing")
    if kind == "lead":
        first = c.items[0]
        label("h0", first.heading, m, 2.12, w * 0.59, 0.57, 20, s, True)
        big("v0", first.value, m - 0.03, 2.86, w * 0.59, 1.82, 73)
        label("b0", first.body, m, 5.06, w * 0.59, 0.72, 21)
        for j, r in enumerate(c.items[1:], 1):
            x = m + 0.64 * w
            y = 1.95 + (j - 1) * 2.41
            if j == 2:
                p.paint(x, y - 0.26, 0.36 * w, 0.015, t.neutral_bar)
            label(f"h{j}", r.heading, x, y, 0.36 * w, 0.5, 18, s)
            big(f"v{j}", r.value, x, y + 0.55, 0.36 * w, 0.87, 32, f)
            label(f"b{j}", r.body, x, y + 1.49, 0.36 * w, 0.55, 18, s)
    elif kind == "results":
        for i, r in enumerate(c.items):
            y = 1.98 + 1.56 * i
            if i:
                rule(p, y - 0.27)
            big(f"v{i}", r.value, m, y, 2.75, 1.03, 36)
            label(f"h{i}", r.heading, m + 2.99, y + 0.08, 2.72, 0.89, 20, f, True, lines=2)
            label(f"b{i}", r.body, m + 5.98, y + 0.06, w - 5.98, 0.96, 18, s, lines=2)
    elif kind == "unresolved":
        # Never infer an amount from multiple numbers or an unknown unit.
        unit = re.search(r"预算缺口[0-9.]+([^，]+)，", note or "")
        for i, row in enumerate(c.items):
            x = m + i * (w + 0.68) / 2
            cw = (w - 0.68) / 2
            color = s if i else a
            label(f"state{i}", ["已确认", "待核实"][i], x, 2.01, cw, 0.56, 19, color, True)
            match = (
                re.findall(r"[0-9]+(?:\.[0-9]+)?\s*" + re.escape(unit[1]), row.body) if unit else []
            )
            if len(match) == 1:
                big(f"amount{i}", match[0], x, 2.64, cw, 1.12, 44, color)
            p.paint(x, 3.98, cw, 0.025, color)
            label(f"h{i}", row.heading, x, 4.23, cw, 0.66, 23, f, True)
            label(f"b{i}", row.body, x, 5.06, cw, 1.65, 18, s, lines=4)
    elif kind in {"movement", "pressure"}:
        # Signed quarter differences share one zero line. Original values
        # stay directly below their marks, on the same column grid.
        left = m + 2.32
        cw = (w - 2.32) / 4
        first, second = c.charts
        deltas = [
            Decimal(str(q.value)) - Decimal(str(v.value))
            for v, q in zip(first.points, second.points, strict=True)
        ]
        high = max(0, *deltas)
        low = min(0, *deltas)
        scale = 1.44 / float(high - low or 1)
        zero = 2.96 + float(high) * scale
        label("unit", c.unit, m, 1.78, 2.14, 0.5, 17, s)
        label(
            "measure",
            "实际减预算" if kind == "movement" else "目标减实际",
            m,
            zero - 0.25,
            2.15,
            0.50,
            18,
            f,
            True,
        )
        p.paint(left, zero, w - 2.32, 0.018, s)
        rule(p, 5.06)
        for j, series in enumerate(c.charts):
            label(f"legend{j}", series.heading, m, 5.30 + j * 0.69, 2.23, 0.51, 18, s)
        for i, d in enumerate(deltas):
            x = left + cw * i
            label(f"q{i}", first.points[i].label, x, 1.78, cw, 0.48, 18, f, True, "center")
            h = abs(float(d)) * scale
            if h > 0.008:
                p.paint(x + 0.24 * cw, zero - h if d > 0 else zero, 0.52 * cw, h, a if d > 0 else s)
            big(
                f"diff{i}",
                signed(d),
                x,
                zero - h - 0.62 if d >= 0 else zero + h + 0.04,
                cw,
                0.56,
                21,
                a if d >= 0 else f,
                "center",
            )
            for j, series in enumerate(c.charts):
                big(
                    f"v{j}_{i}",
                    fmt(series.points[i].value),
                    x,
                    5.30 + j * 0.69,
                    cw,
                    0.51,
                    18,
                    s if not j else f,
                    "center",
                )
    elif kind == "drivers":
        first, second = c.charts
        diffs = [
            Decimal(str(q.value)) - Decimal(str(v.value))
            for v, q in zip(first.points, second.points, strict=True)
        ]
        peak = max(0, *diffs)
        floor = min(0, *diffs)
        total = sum(Decimal(str(q.value)) for q in second.points)
        if total <= 0:
            raise ValueError("无有效目标总额")
        span = 2.66
        scale = span / float(peak - floor or 1)
        zero = m + 7.52 - float(floor) * scale
        order = list(range(len(diffs)))
        order.sort(key=lambda i: -diffs[i])
        for k, txt, x, cw, align in [
            ("unit", c.unit, 0, 1.87, "left"),
            ("legend0", first.heading, 1.92, 1.58, "right"),
            ("legend1", second.heading, 3.69, 1.55, "right"),
            ("ratio", "目标占比", 5.46, 1.60, "right"),
            ("gap", "目标减实际", 7.52, span, "left"),
            ("delta", "增量", 10.26, w - 10.26, "right"),
        ]:
            label(k, txt, m + x, 1.86, cw, 0.50, 17, s, True, align)
        rule(p, 2.50)
        p.paint(zero, 2.58, 0.014, 3.94, t.neutral_bar)
        for rank, i in enumerate(order):
            y = 2.57 + (rank + 0.5) * 3.99 / len(order)
            d = diffs[i]
            color = a if d == peak and d > 0 else f
            label(f"l{i}", first.points[i].label, m, y - 0.30, 1.87, 0.60, 19, color, True)
            for j, series in enumerate(c.charts):
                big(
                    f"v{j}_{i}",
                    fmt(series.points[i].value),
                    m + (3.69 if j else 1.92),
                    y - 0.30,
                    1.55 if j else 1.58,
                    0.60,
                    20,
                    color if j else s,
                    "right",
                )
            share = Decimal(str(second.points[i].value)) * 100 / total
            label(
                f"pct{i}",
                fmt(share.quantize(Decimal(".1"), rounding="ROUND_HALF_UP")) + "%",
                m + 5.46,
                y - 0.30,
                1.60,
                0.60,
                18,
                s,
                False,
                "right",
            )
            h = abs(float(d)) * scale
            if h > 0.008:
                p.paint(
                    zero if d > 0 else zero - h,
                    y - 0.14,
                    h,
                    0.28,
                    a if color == a else (t.neutral_bar if d > 0 else s),
                )
            big(f"diff{i}", signed(d), m + 10.26, y - 0.32, w - 10.26, 0.64, 22, color, "right")
    elif kind == "timeline":
        rows = c.table.rows
        step = 4.10 / len(rows)
        x = m + w * 0.316
        col = w * 0.116
        for j, title in enumerate(["项目", "负责组", "Q1", "Q2", "Q3", "Q4", "验收标准"]):
            start = [m, m + 0.166 * w, *[x + k * col for k in range(4)], m + 0.80 * w][j]
            label(
                f"h{j}",
                title,
                start,
                1.81,
                col if 2 <= j <= 5 else 0.15 * w,
                0.50,
                18,
                s,
                True,
                "center" if 2 <= j <= 5 else "left",
            )
        for j in range(4):
            p.paint(x + j * col, 2.44, col - 0.035, 4.10, muted if j % 2 == 0 else mix(b, a, 0.045))
        for i, (name, owner, start, end, accept) in enumerate(rows):
            y = 2.44 + (i + 0.5) * step
            for j, (value, pos, width) in enumerate(
                [(name, 0, 0.16), (owner, 0.166, 0.146), (accept, 0.8, 0.20)]
            ):
                label(
                    f"v{i}x{j}",
                    value,
                    m + pos * w,
                    y - 0.37,
                    width * w,
                    0.74,
                    18,
                    f,
                    j == 0,
                    lines=2,
                )
            u = x + (int(start[1]) - 1) * col + 0.045
            width = (int(end[1]) - int(start[1]) + 1) * col - 0.12
            p.paint(u, y - 0.267, width, 0.534, a)
            label(
                f"span{i}",
                start if start == end else start + " – " + end,
                u,
                y - 0.25,
                width,
                0.5,
                18,
                t.on_accent,
                True,
                "center",
            )
    elif kind == "funds":
        amounts = [
            Decimal(r[2]) for r in c.table.rows if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", r[2])
        ]
        if len(amounts) != len(c.table.rows):
            raise ValueError("需要明确申请金额")
        label(
            "status",
            "待审批" if "尚未获批" in (note or "") else "申请总额",
            m,
            2.54,
            3.03,
            0.56,
            19,
            s,
            True,
        )
        total = fmt(sum(amounts))
        inline = c.unit and len(total) * 0.47 + len(c.unit) * 0.28 < 2.64
        width = len(total) * 0.47 + 0.1 if inline else 3.1
        big("total", total, m, 3.18, width, 1.46, 55)
        if inline:
            label("unit", c.unit, m + width + 0.08, 3.75, 2.88 - width, 0.53, 18, s)
        elif c.unit:
            label("unit", c.unit, m, 4.71, 3, 0.49, 18, s)
        x = m + 3.12
        right = w - 3.12
        cuts = [0, 0.192, 0.348, 0.526, 0.72, 1]
        for i, row in enumerate([c.table.headers, *c.table.rows]):
            step = 4.07 / len(amounts)
            y = 2.1 if not i else 2.49 + (i - 0.5) * step
            p.paint(x, 2.49 + i * step, right, 0.013, t.neutral_bar if not i else muted)
            if not sum(amounts):
                raise ValueError("没有可加总的申请额")
            share = amounts[i - 1] * 100 / sum(amounts)
            label(
                f"pct{i - 1}" if i else "share",
                fmt(share.quantize(Decimal(".1"), rounding="ROUND_HALF_UP")) + "%" if i else "占比",
                x + right * cuts[3] + 0.05,
                y - 0.34,
                right * 0.152,
                0.68,
                18,
                s,
                False,
                "right",
            )
            for j, val in enumerate(row):
                col = j if j < 3 else 4
                label(
                    f"v{i}x{j}",
                    val,
                    x + cuts[col] * right,
                    y - 0.34,
                    (cuts[col + 1] - cuts[col]) * right - 0.04,
                    0.68,
                    18 if not i else 20 if j == 2 else 18,
                    s if not i else a if j == 2 else f,
                    bool(i and j == 2),
                    "right" if j == 2 else "left",
                    lines=2,
                )
    else:
        raise ValueError("Unknown annual composition")
