"""Data-bound alternatives shared by annual, executive and technical presentations."""

from decimal import Decimal, InvalidOperation

from ..academy import mix
from ..artboard import fmt
from ..finance import WHITE, D, pct, signed, verified_parts
from .flow import links, ribbon, treemap
from .system import LEFT as M
from .system import LIVE as S
from .system import RIGHT as R
from .system import Surface


def quartiles(c):
    t = c.table
    if (
        not t
        or t.headers[-3:] != ["下四分位", "中位数", "上四分位"]
        or len(t.headers) != 5
        or not 2 <= len(t.rows) <= 5
    ):
        return False
    try:
        data = [[Decimal(x) for x in row[2:]] for row in t.rows]
        return all(
            len(r) == 3
            and all(x.is_finite() for x in r)
            and r == sorted(r)
            and r[0] >= 0
            and r[2] > r[0]
            for r in data
        )
    except (ValueError, InvalidOperation):
        return False


def pairs(c):
    if not c.charts or len(c.charts) != 2 or not c.unit:
        return False
    a, b = c.charts
    return (
        2 <= len(a.points) <= 5
        and [p.label for p in a.points] == [p.label for p in b.points]
        and min(p.value for p in a.points + b.points) >= 0
        and max(p.value for p in a.points + b.points) > 0
    )


class Compositions(Surface):
    def partition(self, mode):
        split = mode == "flow"
        if split:
            parts = verified_parts(self.c, self.row.source_note)
            if not parts:
                raise ValueError("缺少已核实的总额")
            values, unit = parts
            self.header("缺口来源")
        else:
            table = self.c.table
            unit = self.c.unit
            values = [D(r[2]) for r in table.rows]
            self.header("预算构成")
        total = sum(values)
        vals = list(map(float, values))
        if min(vals) <= 0 or len(vals) > 5:
            raise ValueError("构成图要求正值")
        if split:
            self.label("cap", "预算缺口", M, 3.36, 2.34, 0.52, 20, self.muted, True)
            self.number("total", fmt(total), M, 3.94, 2.48, 1.02, 52, self.ink)
            self.label("unit", unit, M, 5.06, 1.9, 0.46, 18, self.muted)
            for i, (a, b, width) in enumerate(links(vals, 2.48, 3.86, 1.25)):
                if width < 0.14:
                    raise ValueError("细流过窄")
                tone = [self.base, self.pending][i]
                self.path(
                    "link" + str(i),
                    ribbon(3.32, 6.82, a, b, width),
                    mix(self.base, WHITE, 0.75),
                    mix(tone, WHITE, 0.28),
                    0,
                )
                self.panel(3.21, a - width / 2, 0.11, width, self.field, ident=f"origin{i}")
                self.panel(6.82, b - width / 2, 0.11, width, tone, ident=f"out{i}")
                it = self.points[i]
                y = 2.22 + 2.37 * i
                self.label(f"h{i}", it.heading, 7.16, y, 2.64, 0.54, 21, self.ink, True)
                self.number(
                    f"pct{i}", pct(values[i], total), 10.73, y - 0.06, 1.94, 0.62, 26, tone, "right"
                )
                self.number(
                    f"amount{i}", fmt(values[i]) + " " + unit, 7.16, y + 0.56, 4.68, 0.66, 28, tone
                )
                self.label(f"b{i}", it.body, 7.16, y + 1.33, 5.5, 0.96, 18, self.muted, lines=2)
                if not i:
                    self.rule(7.16, 4.52, R - 7.16, self.line)
        else:
            rects = treemap(vals, M, 2.31, 5.02, 4.2)
            for i, (x, y, w, h) in rects.items():
                if min(w, h) < 1.03 or w < 1.43:
                    raise ValueError("分块放不下标签")
                tone = [
                    self.field,
                    self.base,
                    mix(self.base, WHITE, 0.79),
                    mix(self.base, WHITE, 0.53),
                    self.soft,
                ][i]
                self.panel(x, y, w, h, tone, ident=f"tile{i}")
                ink = WHITE if i < 2 else self.ink
                self.label(
                    f"tag{i}",
                    table.rows[i][0],
                    x + 0.11,
                    y + h / 2 - 0.5,
                    w - 0.22,
                    0.45,
                    18,
                    ink,
                    True,
                    "center",
                )
                self.number(
                    f"pct{i}",
                    pct(values[i], total),
                    x + 0.07,
                    y + h / 2 - 0.01,
                    w - 0.14,
                    0.55,
                    22,
                    ink,
                    "center",
                )
            self.number("total", fmt(total), 6.09, 2.12, 2.52, 0.86, 40, self.base)
            self.label("unit", unit, 8.64, 2.37, 2.2, 0.48, 18, self.muted)
            self.rule(6.1, 3.12, R - 6.1, self.base, 0.021)
            step = 3.55 / (len(vals) + 1)
            for i, row in enumerate([table.headers, *table.rows]):
                y = 3.16 + i * step
                for j, (x, w) in enumerate(((6.1, 1.42), (7.64, 1.28), (9.03, 1.21), (10.4, 2.27))):
                    self.label(
                        f"r{i}c{j}",
                        row[j],
                        x,
                        y + (step - 0.46) / 2,
                        w,
                        0.46,
                        18,
                        self.base if j == 2 or not i else self.ink,
                        not i or j == 2,
                        "right" if j == 2 else "left",
                        num=bool(i and j == 2),
                    )
                if i != len(vals):
                    self.rule(6.1, y + step, R - 6.1, self.line, 0.01)
        self.footnote()

    def interval(self):
        if not quartiles(self.c):
            raise ValueError("缺少有序四分位数")
        table = self.c.table
        self.header("分布区间")
        xs = [(M, 1.21), (2.06, 1.01), (8.2, 1.36), (9.8, 1.24), (11.24, 1.41)]
        for j, (x, w) in enumerate(xs):
            self.label(
                f"r0c{j}",
                table.headers[j],
                x,
                2.31,
                w,
                0.48,
                18,
                self.muted,
                True,
                "left" if not j else "right",
            )
        self.label("key", "四分位区间与中位数", 3.64, 2.31, 4.26, 0.48, 18, self.base, True)
        self.rule(M, 2.97, S, self.base, 0.02)
        maximum = max(float(row[4]) for row in table.rows)
        step = 3.58 / len(table.rows)
        for i, row in enumerate(table.rows):
            mid = 3.02 + (i + 0.5) * step
            if i:
                self.rule(M, mid - step / 2, S, self.line, 0.011)
            x0, x1, x2 = [3.65 + 4.16 * float(z) / maximum for z in row[2:]]
            self.rule(3.65, mid, 4.16, self.line, 0.014)
            self.panel(
                x0, mid - 0.13, x2 - x0, 0.26, mix(self.base, WHITE, 0.71), ident=f"range{i}"
            )
            self.circle(f"median{i}", x1, mid, 0.134, self.base)
            for j, (x, w) in enumerate(xs):
                self.label(
                    f"r{i + 1}c{j}",
                    row[j],
                    x,
                    mid - 0.255,
                    w,
                    0.51,
                    22 if j == 3 else 18,
                    self.base if j == 3 else self.ink,
                    j in (0, 3),
                    "left" if not j else "right",
                    num=j > 0,
                )
        self.footnote()

    def paired(self):
        if not pairs(self.c):
            raise ValueError("需要两组同单位同顺序数据")
        a, b = self.c.charts
        self.header("分项对比")
        top = max(p.value for p in a.points + b.points)
        self.label("unit", self.c.unit, M, 2.29, 1.7, 0.52, 18, self.muted, True)
        for j, (x, text) in enumerate(((8.04, a.heading), (9.72, b.heading), (11.4, "差额"))):
            width = 1.45 if j < 2 else 1.26
            self.label("axis" + str(j), text, x, 2.32, width, 0.48, 18, self.muted, True, "right")
        for j, (x, tx) in enumerate(((2.87, a.heading), (5.35, b.heading))):
            self.circle(f"keyDot{j}", x, 2.55, 0.091, self.muted if j == 0 else self.base)
            self.label(f"k{j}", tx, x + 0.19, 2.31, 1.95, 0.49, 18, self.muted, True)
        self.rule(M, 2.94, S, self.base, 0.02)
        step = 3.62 / len(a.points)
        for i, (p, q) in enumerate(zip(a.points, b.points, strict=True)):
            mid = 3.00 + (i + 0.5) * step
            if i:
                self.rule(M, mid - step / 2, S, self.line, 0.01)
            self.label(f"l{i}", p.label, M, mid - 0.25, 1.79, 0.5, 19, self.ink, True)
            self.rule(2.82, mid, 4.91, self.line, 0.013)
            start, end = [2.82 + 4.91 * r.value / top for r in (p, q)]
            if abs(start - end) < 0.189:
                raise ValueError("数值相近导致标记重叠")
            diff = D(q.value) - D(p.value)
            tone = self.base if diff >= 0 else self.negative
            self.panel(
                min(start, end),
                mid - 0.045,
                abs(start - end),
                0.09,
                mix(tone, WHITE, 0.37),
                ident=f"span{i}",
            )
            self.circle(f"base{i}", start, mid, 0.083, self.muted)
            self.circle(f"end{i}", end, mid, 0.103, self.base)
            for j, (x, r) in enumerate(((8.04, p), (9.72, q))):
                self.label(
                    f"v{j}_{i}",
                    fmt(r.value),
                    x,
                    mid - 0.26,
                    1.45,
                    0.52,
                    19,
                    self.ink,
                    bool(j),
                    "right",
                    num=True,
                )
            self.number(f"diff{i}", signed(diff), 11.38, mid - 0.29, 1.28, 0.58, 22, tone, "right")
        self.footnote()

    def sequence_panel(self):
        self.header("行动安排")
        if len(self.points) != 3:
            raise ValueError("需要三段有序说明")
        w = S / 3
        for i, it in enumerate(self.points):
            x = M + i * w
            col = [self.field, self.base, mix(self.base, WHITE, 0.82)][i]
            ink = WHITE if i < 2 else self.ink
            self.panel(x, 2.52, w, 1.75, col)
            self.number(f"seq{i}", f"{i + 1:02}", x + 0.22, 2.85, 1.3, 0.94, 39, ink)
            self.label(f"h{i}", it.heading, x + 1.56, 3.02, w - 1.79, 0.58, 22, ink, True, "right")
            self.label(f"b{i}", it.body, x + 0.02, 4.76, w - 0.31, 1.77, 19, self.ink, lines=4)
        self.footnote()
