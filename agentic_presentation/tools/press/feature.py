"""Native shapes for decision slides. Geometry ports described in research/preference12."""

from ..academy import mix
from ..finance import D, fmt, pct, signed, verified_parts
from .system import LEFT as M
from .system import LIVE as S
from .system import RIGHT as R
from .system import WHITE, Surface


def columns(values, top, bottom):
    # AntV ChartColumn: include zero in the domain. Share one physical origin.
    lo, hi = min(0, *values), max(0, *values)
    if hi == lo:
        raise ValueError("全为零，无差额可画")

    def y(x):
        return top + (bottom - top) * float((hi - x) / (hi - lo))

    origin = y(0)
    return origin, [(min(origin, y(v)), abs(y(v) - origin)) for v in values]


def sectors(values):
    # d3-shape pie, sort(null), full turn, zero padding. The input order binds the legend.
    if not values or min(values) <= 0:
        raise ValueError("分项必须为正")
    scale = 1.0 / float(sum(values))
    a = -0.25
    for v in values:
        end = a + float(v) * scale
        yield a, end
        a = end


def stations(n, left, right):
    # AntV SequenceTimeline, transposed. Connect centers, not the page edges.
    step = (right - left) / n
    return [left + step * (i + 0.5) for i in range(n)]


class Feature(Surface):
    def pulse(self):
        a, b = self.c.charts
        data = list(zip(a.points, b.points, strict=True))
        diff = [D(q.value) - D(p.value) for p, q in data]
        zero, marks = columns(diff, 2.36, 4.31)
        self.mast("差额分析")
        self.label("unit", self.c.unit, M, 1.84, 1.94, 0.49, 18, self.muted, True)
        self.label("key", "差额", M, max(2.73, zero - 0.25), 1.94, 0.5, 18, self.ink, True)
        self.panel(2.61, zero - 0.009, R - 2.61, 0.018, self.muted, ident="origin")
        for j, series in enumerate([a, b]):
            self.label(
                f"col{j}",
                series.heading,
                M,
                5.56 + j * 0.57,
                1.88,
                0.53,
                18,
                self.muted if not j else self.ink,
                True,
            )
        width = (R - 2.61) / len(diff)
        for i, ((p, q), v, (y, h), mid) in enumerate(
            zip(data, diff, marks, stations(len(data), 2.61, R), strict=True)
        ):
            tone = self.negative if v < 0 else self.base
            if v:
                if h < 0.028:
                    raise ValueError("差额在当前标尺过小")
                bw = min(width * 0.46, 1.36)
                self.panel(mid - bw / 2, y, bw, h, tone, ident=f"delta{i}")
            x = mid - width * 0.48
            self.number(
                f"diff{i}",
                signed(v),
                x,
                y - 0.66 if v >= 0 else y + h + 0.02,
                width * 0.96,
                0.63,
                24,
                tone,
                "center",
            )
            self.label(
                f"l{i}", p.label, x, 5.015, width * 0.96, 0.50, 19, self.base, True, "center"
            )
            for j, r in enumerate([p, q]):
                self.label(
                    f"v{j}_{i}",
                    fmt(r.value),
                    x,
                    5.56 + j * 0.57,
                    width * 0.96,
                    0.53,
                    19,
                    self.muted if not j else self.ink,
                    bool(j),
                    "center",
                    num=True,
                )

    def overture(self):
        self.mast("经营表现")
        # A single asymmetric fold separates the absolute figure from its references.
        self.path(
            "field", [(0, 1.76), (6.77, 1.76), (6.10, 6.68), (0, 6.68)], self.field, self.base, 24
        )
        self.path("lip", [(6.77, 1.76), (6.10, 6.68), (6.38, 6.68)], self.luminous, self.base, 90)
        lead = self.points[0]
        self.label("h0", lead.heading, M, 2.52, 5.30, 0.61, 23, self.light, True)
        self.number("v0", lead.value, M, 3.27, 5.46, 1.60, 77, WHITE)
        self.label("b0", lead.body, M, 5.13, 5.20, 1, 20, self.light, lines=2)
        for i, it in enumerate(self.points[1:], 1):
            y = 1.90 + 2.44 * (i - 1)
            if i == 2:
                self.rule(7.26, 4.19, R - 7.26, self.line, 0.013)
            self.label(f"h{i}", it.heading, 7.26, y, 5.38, 0.48, 18, self.muted, True)
            self.number(f"v{i}", it.value, 7.26, y + 0.52, 5.38, 0.94, 41, self.base)
            self.label(f"b{i}", it.body, 7.26, y + 1.53, 5.38, 0.56, 18, self.ink)

    def fan(self):
        self.mast("关键成果")
        # Identical folded edges separate labels, never encode magnitude across units.
        # The three short curves are quadratic Beziers sampled as native freeforms.
        pitch = (S + 0.38) / 3
        for i in reversed(range(len(self.points))):
            x = M + i * pitch
            left = 0 if i == 0 else x - 0.39
            end = x + pitch - 0.39 if i < 2 else R + M

            def crease(t, end=end, left=left):
                return (left + (end - left) * t, 3.95 - 0.65 * t * t)

            edge = [crease(j / 24) for j in range(25)]
            self.path(
                f"folioFold{i}", edge + [(end, 6.75), (left, 6.75)], self.base, self.field, 72
            )
            self.path(
                f"binding{i}",
                edge + [(u, v + 0.055) for u, v in reversed(edge)],
                self.base,
                self.luminous,
                0,
            )
            if i < 2:
                self.path(
                    f"return{i}",
                    [(end, 3.30), (end + 0.29, 3.95 - 0.65 * (0.29 / pitch) ** 2), (end, 3.95)],
                    self.field,
                    self.base,
                    70,
                )
        for i, it in enumerate(self.points):
            x = M + i * pitch
            self.number(f"v{i}", it.value, x, 1.92, pitch - 0.38, 1.49, 67, self.base)
            self.label(f"h{i}", it.heading, x, 4.23, pitch - 0.38, 0.68, 24, WHITE, True)
            self.label(f"b{i}", it.body, x, 5.15, pitch - 0.38, 1.36, 19, WHITE, lines=3)

    def orbit(self):
        self.mast("差额构成")
        values, unit = verified_parts(self.c, self.row.source_note)
        total = sum(values)
        for i, (a, b) in enumerate(sectors(values)):
            self.arc(
                f"sector{i}", 3.03, 4.24, 2.21, 0.57, a, b, self.base if i == 0 else self.pending
            )
        self.label("cap", "预算缺口", 1.52, 3.16, 3.02, 0.52, 18, self.muted, True, "center")
        self.number("total", fmt(total), 1.56, 3.79, 2.94, 1.04, 48, self.ink, "center")
        self.label("unit", unit, 1.56, 4.89, 2.94, 0.48, 18, self.muted, False, "center")
        for i, (v, it) in enumerate(zip(values, self.points, strict=True)):
            color = self.base if i == 0 else self.pending
            y = 1.98 + 2.48 * i
            self.number(f"pct{i}", pct(v, total), 5.99, y, 1.84, 0.80, 33, color)
            self.label(f"h{i}", it.heading, 7.99, y + 0.07, R - 7.99, 0.63, 24, self.ink, True)
            self.label(f"b{i}", it.body, 5.99, y + 0.88, R - 5.99, 1.25, 18, self.muted, lines=3)

    def decision(self):
        self.mast("行动安排")
        self.label("subtitle", self.c.subtitle, M, 1.94, S, 1.14, 43, self.base, True)
        pitch = (S + 0.42) / len(self.points)
        for i, it in enumerate(self.points):
            x = M + i * pitch
            self.number(f"order{i}", str(i + 1).zfill(2), x, 3.60, 1, 0.74, 31, self.base)
            self.rule(x + 1.12, 4.0, pitch - 1.54, self.line, 0.022)
            self.label(f"h{i}", it.heading, x, 4.53, pitch - 0.42, 0.66, 23, self.ink, True)
            self.label(f"b{i}", it.body, x, 5.35, pitch - 0.42, 1.42, 19, self.muted, lines=3)

    def milestones(self):
        self.mast("实施进度")
        n = len(self.points)
        mids = stations(n, M, R)
        self.path(
            "connector",
            [(mids[0], 3.72), (mids[-1], 3.72), (mids[-1], 3.76), (mids[0], 3.76)],
            self.base,
            self.flare,
            0,
        )
        for i, (mid, it) in enumerate(zip(mids, self.points, strict=True)):
            color = mix(self.base, self.flare, i / (n - 1))
            w = S / n - 0.34
            self.label(
                f"h{i}",
                it.heading,
                mid - w / 2,
                2.03,
                w,
                1.25,
                25,
                self.ink,
                True,
                "center",
                lines=2,
            )
            self.circle(f"station{i}", mid, 3.74, 0.156, color)
            self.label(
                f"b{i}", it.body, mid - w / 2, 4.40, w, 2.12, 19, self.ink, False, "center", lines=5
            )
