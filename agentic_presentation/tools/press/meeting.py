"""Executive reading order. The numerical marks are editable PowerPoint objects."""

from ..finance import D, fmt, pct, signed, verified_parts
from .board import bands
from .system import LEFT as M
from .system import LIVE as S
from .system import RIGHT as R
from .system import Surface


def interval(x1, x2, inset_left=0.0, inset_right=0.0):
    """Observable Plot BarX._x/_width, in physical page units."""
    return min(x1, x2) + inset_left, max(0.0, abs(x2 - x1) - inset_left - inset_right)


def expand(values):
    """D3 stackOffsetExpand for one positive stack. Reject missing or negative evidence."""
    total = sum(values)
    if not values or min(values) <= 0:
        raise ValueError("需要可核对的正数分项")
    current = 0.0
    for v in values:
        start = current
        current += float(v / total)
        yield start, current


class Meeting(Surface):
    def reading_field(self, mode):
        """One continuous guide per fact group, clear of signed exceptions."""
        from ..academy import mix

        x, y, w, h = {
            "digest": (0, 1.76, 6.53, 4.84),
            "register": (3.28, 1.54, 3.26, 5.1),
            "balance": (5.55, 1.54, 1.73, 4.19),
            "variance": (4.67, 1.54, 2.21, 5.12),
            "mandate": (0, 1.54, 13.333, 1.55) if self.c.subtitle else (0, 1.54, 4.54, 5.13),
        }[mode]
        self.panel(x, y, w, h, mix(self.base, self.bg, 0.888), ident="readingField")

    def mast(self, topic):
        self.title(M, 0.47, 9.87, 0.85, 35, ink=self.ink)
        self.label("section", topic, R - 2, 0.34, 2, 0.48, 18, self.base, True, "right")
        self.label(
            "folio", self.page, R - 2, 0.86, 2, 0.38, 14, self.muted, True, "right", num=True
        )
        self.rule(M, 1.53, S, self.base, 0.028)
        self.footnote()

    def variance_rows(self, table):
        # Keep the baseline on one continuous scale even when all deltas are negative.
        self.mast("预算差额" if table else "差额分析")
        if table:
            t = self.c.table
            data = t.rows
            headers = t.headers
            diff = [D(r[-1]) - D(r[-2]) for r in data]
            span = [M, 2.5, 4.05, 5.6, 7.15]
            if self.c.unit:
                self.label("unit", self.c.unit, 7.42, 1.83, 1.12, 0.5, 18, self.muted)
        else:
            a, b = self.c.charts
            headers = [self.c.unit, a.heading, b.heading]
            data = [
                [p.label, fmt(p.value), fmt(q.value)]
                for p, q in zip(a.points, b.points, strict=True)
            ]
            diff = [D(q.value) - D(p.value) for p, q in zip(a.points, b.points, strict=True)]
            span = [M, 2.67, 4.69, 6.72]
        low, high = float(min(0, *diff)), float(max(0, *diff))
        if high <= low:
            raise ValueError("差额皆为零")
        left, right = 7.62, 10.69
        scale = (right - left) / (high - low)
        zero = left - low * scale
        for j, v in enumerate(headers):
            self.label(
                f"r0c{j}" if table else f"k{j}",
                v,
                span[j],
                1.84,
                span[j + 1] - span[j] - 0.1,
                0.5,
                18,
                self.muted,
                True,
                "right" if j else "left",
            )
        self.label("key", "差额", 11.01, 1.84, R - 11.01, 0.5, 18, self.muted, True, "right")
        self.rule(M, 2.48, S, self.line, 0.012)
        end = 5.73 if table else 6.66
        self.panel(zero - 0.009, 2.48, 0.018, end - 2.48, self.muted, ident="origin")
        for i, (row, v, (y, h)) in enumerate(
            zip(data, diff, bands(len(data), 2.48, end, 0), strict=True)
        ):
            mid = y + h / 2
            x, w = interval(zero, zero + float(v) * scale)
            tone = self.negative if v < 0 else self.base
            if v and w < 0.024:
                raise ValueError("差额小于可读标尺")
            if v:
                self.panel(x, mid - 0.117, w, 0.234, tone, ident=f"variance{i}")
            for j, cell in enumerate(row):
                ident = f"r{i + 1}c{j}" if table else f"v{j - 1}_{i}" if j else f"l{i}"
                self.label(
                    ident,
                    cell,
                    span[j],
                    mid - 0.3,
                    span[j + 1] - span[j] - 0.1,
                    0.6,
                    20,
                    self.ink,
                    j in (0, len(row) - 1),
                    "right" if j else "left",
                    num=bool(j),
                )
            self.number(
                f"diff{i}", signed(v), 10.89, mid - 0.32, R - 10.89, 0.64, 24, tone, "right"
            )
        if table:
            self.rule(M, end, S, self.base, 0.016)
            self.label("cap", "合计", M, 5.91, 1.64, 0.61, 20, self.ink, True)
            for j in range(1, len(headers)):
                self.number(
                    f"sum{j}",
                    fmt(sum(D(r[j]) for r in data)),
                    span[j],
                    5.91,
                    span[j + 1] - span[j] - 0.1,
                    0.61,
                    20,
                    self.ink,
                    "right",
                )
            self.number(
                "net",
                signed(sum(diff)),
                10.89,
                5.89,
                R - 10.89,
                0.65,
                25,
                self.negative if sum(diff) < 0 else self.base,
                "right",
            )

    def digest(self, lead):
        self.mast("经营表现" if lead else "关键指标")
        if lead:
            it = self.points[0]
            self.label("h0", it.heading, M, 2.28, 5.45, 0.57, 23, self.ink, True)
            self.number("v0", it.value, M, 3.08, 5.82, 1.64, 78, self.base)
            self.label("b0", it.body, M, 5.04, 5.65, 0.95, 21, self.muted, lines=2)
            for i, it in enumerate(self.points[1:], 1):
                y = 2.14 + (i - 1) * 2.42
                if i == 2:
                    self.rule(6.97, y - 0.32, R - 6.97, self.line, 0.015)
                self.label(f"h{i}", it.heading, 6.97, y, 2.67, 0.75, 20, self.ink, True)
                self.number(
                    f"v{i}", it.value, 9.74, y - 0.1, R - 9.74, 0.93, 35, self.base, "right"
                )
                self.label(
                    f"b{i}", it.body, 6.97, y + 0.84, R - 6.97, 0.89, 18, self.muted, lines=2
                )
        else:
            for i, it in enumerate(self.points):
                mid = 2.58 + 1.61 * i
                if i:
                    self.rule(M, mid - 0.81, S, self.line, 0.012)
                self.label(f"h{i}", it.heading, M, mid - 0.34, 2.8, 0.68, 21, self.ink, True)
                self.number(f"v{i}", it.value, 3.58, mid - 0.55, 2.6, 1.1, 45, self.base, "right")
                self.label(
                    f"b{i}", it.body, 6.94, mid - 0.52, R - 6.94, 1.04, 19, self.muted, lines=2
                )

    def mandate(self):
        self.mast("行动安排")
        top = 1.88
        if self.c.subtitle:
            self.label("subtitle", self.c.subtitle, M, 1.89, S, 0.88, 32, self.base, True)
            top = 3.1
        for i, (it, (y, h)) in enumerate(
            zip(self.points, bands(len(self.points), top, 6.61, 0), strict=True)
        ):
            mid = y + h / 2
            if i or self.c.subtitle:
                self.rule(M, y, S, self.line, 0.012)
            self.label(f"h{i}", it.heading, M, mid - 0.46, 3.8, 0.92, 22, self.ink, True, lines=2)
            self.label(f"b{i}", it.body, 4.91, mid - 0.5, R - 4.91, 1.0, 19, self.muted, lines=2)

    def budget(self):
        t = self.c.table
        values = [D(r[2]) for r in t.rows]
        total = sum(values)
        if min(values) <= 0:
            raise ValueError("预算占比需要正值")
        import re

        amount = fmt(total) + self.c.unit
        if re.search(r"(?<![\d.,+−-])" + re.escape(amount), self.c.title):
            self.header("预算构成")
            self.layers[-1]["emphasis"] = (amount, self.base)
        else:
            self.banner("预算构成")
            self.title(M, 1.045, 8.71, 0.81, 36, ink=self.ink)
            self.number("total", fmt(total), 9.6, 1.0, 1.91, 0.84, 36, self.base, "right")
            self.label("unit", self.c.unit, 11.62, 1.22, 1.05, 0.49, 18, self.muted)
        slots = [(M, 1.83), (2.62, 1.35), (4.14, 1.56), (9.81, 2.84)]
        for j, (x, w) in enumerate(slots):
            self.label(
                f"r0c{j}",
                t.headers[j],
                x,
                2.19,
                w,
                0.52,
                18,
                self.muted,
                True,
                "right" if j == 2 else "left",
            )
        self.label("key", "预算占比", 6.12, 2.19, 2.2, 0.52, 18, self.muted, True)
        self.rule(M, 2.91, S, self.line, 0.013)
        for i, (r, v, (top, h)) in enumerate(
            zip(t.rows, values, bands(len(values), 2.96, 6.64, 0), strict=True)
        ):
            mid = top + h / 2
            for j, (x, w) in enumerate(slots):
                self.label(
                    f"r{i + 1}c{j}",
                    r[j],
                    x,
                    mid - 0.29,
                    w,
                    0.58,
                    19,
                    self.ink,
                    j in (0, 2),
                    "right" if j == 2 else "left",
                    num=j == 2,
                )
            length = 2.02 * float(v / max(values))
            if length < 0.03:
                raise ValueError("分项在当前标尺过小")
            self.panel(6.12, mid - 0.108, length, 0.216, self.base, ident=f"portion{i}")
            self.number(
                f"pct{i}", pct(v, total), 8.23, mid - 0.28, 1.16, 0.56, 18, self.base, "right"
            )
        self.footnote()

    def splitbar(self):
        self.mast("差额构成")
        values, unit = verified_parts(self.c, self.row.source_note)
        total = sum(values)
        self.label("cap", "预算缺口", M, 1.95, 1.75, 0.53, 20, self.ink, True)
        self.number("total", fmt(total), 2.52, 1.72, 1.74, 0.92, 40, self.base, "right")
        self.label("unit", unit, 4.41, 1.98, 1.8, 0.53, 18, self.muted)
        for i, (it, v, (a, b)) in enumerate(zip(self.points, values, expand(values), strict=True)):
            x, w = interval(M + a * S, M + b * S)
            if w < 2.08:
                raise ValueError("分段过窄")
            tone = self.base if not i else self.pending
            self.panel(x, 2.94, w, 0.84, tone, ident=f"share{i}")
            self.number(f"pct{i}", pct(v, total), x + 0.18, 3.015, w - 0.36, 0.69, 25, "#FFFFFF")
            self.label(f"h{i}", it.heading, x, 4.12, w - 0.22, 0.6, 22, tone, True)
            self.label(f"b{i}", it.body, x, 4.94, w - 0.18, 1.77, 18, self.ink, lines=5)
