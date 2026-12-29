"""Native financial comparisons and text spreads. No deck IDs or preferred colors."""

from ..academy import mix
from ..finance import WHITE, D, fmt, signed
from .system import LEFT as M
from .system import LIVE as S
from .system import RIGHT as R
from .system import Surface


def bands(n, lo, hi, padding=0.18):
    """D3 scaleBand.rescale, continuous, centered, positive extent, inner padding only."""
    if not 0 <= padding < 1 or n < 1 or hi <= lo:
        raise ValueError("Invalid scale domain")
    step = (hi - lo) / max(1, n - padding)
    width = step * (1 - padding)
    start = lo + (hi - lo - step * (n - padding)) / 2
    return [(start + i * step, width) for i in range(n)]


def diverge(values):
    """D3 stackOffsetDiverging for one series of signed contributions."""
    pos = neg = 0
    for v in values:
        if v > 0:
            yield pos, pos + v
            pos += v
        elif v < 0:
            yield neg + v, neg
            neg += v
        else:
            yield 0, 0


def use_bullets(c):
    from .compositions import pairs

    return pairs(c) and min(min(p.value for p in ch.points) for ch in c.charts) > 0


class Board(Surface):
    def bullet(self):
        """D3 bullet's range, measurement and marker share one scale across all rows."""
        if not use_bullets(self.c):
            raise ValueError("子弹图需要两组正值")
        a, b = self.c.charts
        self.header("同口径对照")
        high = max(p.value for p in a.points + b.points)
        self.label("unit", self.c.unit, M, 2.14, 1.88, 0.47, 18, self.muted, True)
        self.panel(7.65, 2.18, 0.037, 0.35, self.ink)
        self.panel(9.35, 2.27, 0.18, 0.16, self.base)
        for j, (tx, x) in enumerate(
            zip([a.heading, b.heading, "差额"], [7.73, 9.57, 11.12], strict=True)
        ):
            self.label(
                f"col{j}",
                tx,
                x,
                2.13,
                [1.52, 1.46, 1.52][j],
                0.46,
                18,
                self.base if j == 1 else self.muted,
                True,
                "right",
            )
        self.rule(M, 2.8, S, self.line, 0.015)
        limits = bands(len(a.points), 2.97, 6.62, 0.1)
        for i, (p, q, (top, h)) in enumerate(zip(a.points, b.points, limits, strict=True)):
            mid = top + h * 0.5
            change = D(q.value) - D(p.value)
            col = self.negative if change < 0 else self.base
            marker = 2.9 + 4.61 * p.value / high
            length = 4.61 * q.value / high
            if min(length, marker - 2.9) < 0.045:
                raise ValueError("数值在当前标尺上过小")
            self.label(f"l{i}", p.label, M, mid - 0.26, 2.06, 0.52, 20, self.ink, True)
            self.panel(2.9, mid - 0.135, 4.61, 0.27, self.soft, ident=f"lane{i}")
            self.panel(2.9, mid - 0.105, length, 0.21, self.base, ident=f"amount{i}")
            self.panel(marker - 0.044, mid - 0.25, 0.088, 0.5, WHITE)
            self.panel(marker - 0.023, mid - 0.25, 0.046, 0.5, self.ink, ident=f"tick{i}")
            for j, pt in enumerate((p, q)):
                self.label(
                    f"v{j}_{i}",
                    fmt(pt.value),
                    [7.73, 9.51][j],
                    mid - 0.27,
                    1.52,
                    0.54,
                    20,
                    self.ink,
                    bool(j),
                    "right",
                    num=True,
                )
            self.number(f"diff{i}", signed(change), 11.12, mid - 0.3, 1.52, 0.6, 23, col, "right")
        self.footnote()

    def contribution(self):
        tab = self.c.table
        self.header("预算差额")
        amounts = [D(r[3]) - D(r[2]) for r in tab.rows]
        positive = sum(max(0, v) for v in amounts)
        negative = sum(min(0, v) for v in amounts)
        if positive <= 0 or negative >= 0:
            raise ValueError("没有相互抵消的差额")
        scale = 8.18 / float(positive - negative)
        zero = M + float(-negative) * scale
        self.panel(
            9.37, 2.21, 3.96, 4.39, self.field, stops=[(0, self.field), (1, self.base)], angle=52
        )
        self.label("cap", "净差额", 9.83, 2.63, 2.83, 0.55, 20, self.light, True)
        self.number("net", signed(sum(amounts)), 9.8, 3.25, 2.98, 1.18, 53, self.luminous)
        self.rule(9.85, 4.78, 2.65, mix(self.field, WHITE, 0.39), 0.012)
        self.label(
            "key",
            tab.headers[3] + " − " + tab.headers[2],
            9.85,
            5.13,
            2.75,
            0.98,
            19,
            WHITE,
            True,
            lines=2,
        )
        self.label("minus", "低于预算", M, 2.02, 3.72, 0.45, 18, self.negative, True)
        self.label("plus", "高于预算", 5.13, 2.02, 3.71, 0.45, 18, self.base, True, "right")
        self.paint(zero - 0.012, 2.52, 0.024, 1.09, self.ink)
        for i, (a, b) in enumerate(diverge(amounts)):
            width = float(b - a) * scale
            if width < 1.07:
                raise ValueError("区段太窄，改用明细")
            x = zero + float(a) * scale
            tone = self.negative if b <= 0 else (self.base if a == 0 else self.field)
            self.panel(x, 2.62, width, 0.88, tone, ident=f"part{i}")
            self.label(
                f"name{i}",
                tab.rows[i][0],
                x + 0.035,
                2.73,
                width - 0.07,
                0.62,
                18,
                WHITE,
                True,
                "center",
            )
        edges = [M, 2.48, 4.07, 5.58, 7.18, 8.84]
        step = 2.8 / (len(tab.rows) + 1)
        if step < 0.52:
            raise ValueError("正文行高不足")
        for i, row in enumerate([tab.headers, *tab.rows]):
            y = 3.8 + i * step
            self.rule(M, y, 8.18, self.line, 0.012)
            tone = self.base if not i or amounts[i - 1] >= 0 else self.negative
            for j, txt in enumerate([*row, "差额" if not i else signed(amounts[i - 1])]):
                self.label(
                    f"r{i}c{j}",
                    txt,
                    edges[j],
                    y + 0.012,
                    edges[j + 1] - edges[j] - 0.06,
                    step - 0.024,
                    18,
                    tone if j == 4 else self.ink,
                    not i or j in (0, 4),
                    "right" if j else "left",
                    num=bool(i and j),
                )
        self.footnote()

    def index_spread(self):
        # A cut edge connects the large statement to its supporting claims.
        self.banner("研究设计" if self.research else "关键行动")
        self.path(
            "wing",
            [(0, 1.22), (5.02, 1.22), (5.48, 3.88), (5.02, 6.6), (0, 6.6)],
            self.field,
            self.base,
            35,
        )
        if self.c.subtitle:
            self.title(M, 1.96, 4.1, 1.17, 23, ink=self.light, lines=2)
            self.rule(M, 3.31, 0.77, self.luminous, 0.055)
            self.label("subtitle", self.c.subtitle, M, 3.66, 4.13, 2.28, 38, WHITE, True, lines=3)
        else:
            self.rule(M, 2.13, 0.82, self.luminous, 0.062)
            self.title(M, 2.48, 4.12, 3.06, 39, ink=WHITE, lines=4)
        for i, (item, (top, h)) in enumerate(
            zip(self.points, bands(len(self.points), 1.23, 6.62, 0.08), strict=True)
        ):
            self.rule(6.04, top, R - 6.04, self.line, 0.013)
            self.number(f"n{i}", f"{i + 1:02}", 6.04, top + 0.16, 1.1, 0.84, 32, self.base)
            self.label(f"h{i}", item.heading, 7.34, top + 0.13, 5.28, 0.56, 21, self.ink, True)
            self.label(
                f"b{i}", item.body, 7.34, top + 0.744, 5.28, h - 0.75, 18, self.muted, lines=2
            )
        self.footnote()

    def routing(self):
        table = self.c.table
        self.header("应对安排")
        for j, (x, w) in enumerate(((M, 4.18), (5.29, 2.36), (8.3, 4.37))):
            self.label(
                f"r0c{j}",
                table.headers[j],
                x,
                2.15,
                w,
                0.5,
                18,
                self.muted,
                True,
                "center" if j == 1 else "left",
            )
        self.rule(M, 2.77, S, self.line)
        for i, (row, (y, h)) in enumerate(
            zip(table.rows, bands(len(table.rows), 2.98, 6.56, 0.13), strict=True), 1
        ):
            self.label(f"r{i}c0", row[0], M, y + 0.04, 4.33, h - 0.08, 19, self.ink, True)
            self.label(
                f"r{i}c1", row[1], 5.29, y + 0.04, 2.36, h - 0.08, 18, self.muted, False, "center"
            )
            self.label(f"r{i}c2", row[2], 8.3, y + 0.04, 4.35, h - 0.08, 20, self.base, True)
            if i < len(table.rows):
                self.rule(M, y + h + 0.047, S, self.line, 0.01)
        self.footnote()

    def metric_spread(self):
        self.header("关键成果" if not self.isplan else "年度指标")
        for i, (it, (x, w)) in enumerate(zip(self.points, bands(3, M, R, 0.089), strict=True)):
            self.rule(x, 2.28, w, self.line, 0.015)
            self.rule(x, 2.26, 0.68, self.base, 0.052)
            self.label(f"h{i}", it.heading, x, 2.59, w, 0.67, 23, self.ink, True)
            self.number(f"v{i}", it.value, x, 3.32, w, 1.44, 63, self.base)
            self.panel(x, 5.05, w, 1.39, self.soft)
            self.label(f"b{i}", it.body, x + 0.17, 5.15, w - 0.34, 1.18, 18, self.ink, lines=2)
        self.footnote()
