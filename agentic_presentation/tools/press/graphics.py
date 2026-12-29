"""Business graphics. Use independent semantic checks in checks.py on export candidates."""

from ..academy import mix
from ..artboard import fmt
from ..finance import WHITE, D, pct, signed, verified_parts
from .system import LEFT as M
from .system import LIVE as S
from .system import RIGHT as R
from .system import Surface


class Graphics(Surface):
    def growth(self):
        a, b = self.c.charts
        amounts = [D(q.value) - D(p.value) for p, q in zip(a.points, b.points, strict=True)]
        peak = max(amounts)
        total = sum(D(q.value) for q in b.points)
        self.header("增长来源")
        self.label("heading", "全年增量", M, 2.15, 1.56, 0.54, 19, self.muted, True)
        net = signed(sum(amounts))
        extent = min(2.81, 0.14 + 0.277 * len(net))
        self.number("net", net, 2.37, 1.995, extent, 0.78, 33, self.base)
        self.label("unit", self.c.unit, 2.45 + extent, 2.15, 1.51, 0.5, 18, self.muted)
        for j, (tx, x, w) in enumerate(
            [(a.heading, 7.3, 1.61), (b.heading, 9.12, 1.6), ("目标占比", 10.99, 1.68)]
        ):
            self.label(f"col{j}", tx, x, 2.18, w, 0.48, 18, self.muted, True, "right")
        h = 3.77 / len(amounts)
        for i, v in enumerate(amounts):
            y = 2.86 + h * i
            cy = y + h / 2
            hi = v == peak
            if hi:
                self.panel(M - 0.14, y, S + 0.28, h, self.soft)
            self.rule(M - 0.14, y, S + 0.28, self.line, 0.012)
            self.label(f"l{i}", a.points[i].label, M, cy - 0.24, 1.67, 0.52, 19, self.ink, True)
            w = 3.46 * float(v / peak)
            if w > 0.005:
                self.panel(
                    2.46,
                    cy - 0.155,
                    w,
                    0.31,
                    self.base if hi else mix(self.base, WHITE, 0.56),
                    ident=f"increase{i}",
                )
            self.number(
                f"diff{i}",
                signed(v),
                6.01,
                cy - 0.272,
                1.12,
                0.56,
                21,
                self.base if hi else self.ink,
                "right",
            )
            for k, tx, x, width in [
                (f"v0_{i}", fmt(a.points[i].value), 7.3, 1.61),
                (f"v1_{i}", fmt(b.points[i].value), 9.12, 1.6),
                (f"pct{i}", pct(b.points[i].value, total), 10.99, 1.68),
            ]:
                self.label(
                    k,
                    tx,
                    x,
                    cy - 0.24,
                    width,
                    0.5,
                    19,
                    self.base if hi else self.ink,
                    hi,
                    "right",
                    num=True,
                )
        self.rule(M - 0.14, 6.63, S + 0.28, self.line, 0.012)
        self.footnote()

    def top_line(self, label):
        self.header(label)

    def waterfall_page(self):
        # Inherit the audited waterfall, then apply deck materials to the actual bars.
        self.waterfall("bridge" if self.c.table else "drivers")
        for layer in self.layers:
            if layer["id"].startswith("change"):
                a = layer["fill"]
                layer["material"] = {"stops": [(0, a), (1, mix(a, WHITE, 0.22))], "angle": 90}
            if layer["id"] == "axis":
                layer["size"] = 18
        self.footnote()

    def difference(self, mode):
        a, b = self.c.charts
        raw = [(D(p.value), D(q.value)) for p, q in zip(a.points, b.points, strict=True)]
        ds = [y - x for x, y in raw]
        hi = max(0, *ds)
        lo = min(0, *ds)
        peak = max(max(v) for v in raw)
        if not peak:
            raise ValueError("无正值时用明细")
        drift = mode == "turn"
        heading = "实际减预算" if not self.isplan else "目标减实际"
        self.header("季度表现" if not self.isplan else "季度目标")
        self.panel(
            M, 2.27, 3.31, 4.29, self.field, stops=[(0, self.field), (1, self.base)], angle=62
        )
        self.label(
            "netLabel",
            "全年增量" if self.isplan else "全年净差",
            1.01,
            2.64,
            2.54,
            0.64,
            20,
            WHITE,
            True,
        )
        self.number("net", signed(sum(ds)), 0.97, 3.44, 2.79, 1.18, 52, self.luminous)
        self.label("unit", self.c.unit, 1.02, 4.64, 2.54, 0.54, 18, self.light)
        self.rule(1.01, 5.52, 2.57, mix(self.field, WHITE, 0.5), 0.014)
        self.label("calc", heading, 1.02, 5.83, 2.57, 0.54, 18, WHITE)
        start = 6.29
        w = (R - start) / len(raw)
        zero = 2.56 + 1.86 * float(hi / (hi - lo or 1)) if drift else 4.67
        self.bar("axisZero", start, zero, R - start, 0.014, self.muted)
        self.label(
            "key", "季度差额" if drift else "季度金额", 4.29, 2.36, 1.85, 0.55, 17, self.muted, True
        )
        self.label("keyUnit", self.c.unit, 4.29, 2.94, 1.85, 0.49, 16, self.muted)
        for j, s in enumerate((a, b)):
            self.label(
                "series" + str(j),
                s.heading,
                4.29,
                5.53 + 0.56 * j,
                1.94,
                0.48,
                18,
                self.base if j else self.muted,
                True,
            )
        self.rule(4.29, 5.42, R - 4.29, self.line, 0.01)
        for i, (p, q) in enumerate(raw):
            x = start + (i + 0.5) * w
            v = ds[i]
            color = self.negative if v < 0 else self.base
            if drift:
                length = 1.86 * float(v / (hi - lo or 1))
                if abs(length) > 0.005:
                    self.panel(
                        x - 0.24 * w,
                        min(zero, zero - length),
                        0.48 * w,
                        abs(length),
                        color,
                        ident="bar" + str(i),
                        angle=90,
                        stops=[(0, color), (1, mix(color, WHITE, 0.28))],
                    )
                top = zero - length - (0.52 if v >= 0 else -0.035)
            else:
                for j, val in enumerate([p, q]):
                    length = 2.01 * float(val / peak)
                    self.bar(
                        f"column{j}_{i}",
                        x + w * (-0.29 if j == 0 else 0.018),
                        zero - length,
                        0.268 * w,
                        length,
                        self.base if j else mix(self.base, WHITE, 0.69),
                    )
                top = zero - 2.01 * float(max(p, q) / peak) - 0.54
            for j, val in enumerate((p, q)):
                self.number(
                    f"v{j}_{i}",
                    fmt(val),
                    x - 0.49 * w,
                    5.53 + 0.56 * j,
                    0.98 * w,
                    0.47,
                    19,
                    self.base if j else self.muted,
                    "center",
                )
            self.number(
                "q" + str(i),
                a.points[i].label,
                x - 0.48 * w,
                4.984 if not drift else 5.027,
                0.96 * w,
                0.38,
                16,
                self.ink,
                "center",
            )
            self.number(
                "diff" + str(i), signed(v), x - 0.47 * w, top, 0.94 * w, 0.50, 20, color, "center"
            )
        self.footnote()

    def breakdown(self, mode):
        funding = mode == "funding"
        split = mode == "reconcile"
        if split:
            vals, unit = verified_parts(self.c, self.row.source_note)
            name = "预算缺口"
            self.header("缺口核对")
        elif funding:
            t = self.c.table
            vals = [D(r[2]) for r in t.rows]
            unit = self.c.unit
            name = "申请金额"
            self.header("预算分配")
        else:
            a, b = self.c.charts
            vals = [D(q.value) for q in b.points]
            unit = self.c.unit
            name = "年度目标"
            self.header("目标构成")
        total = sum(vals)
        if not total or min(vals) < 0 or len(vals) > 5:
            raise ValueError("构成图需要正总量与非负分项")
        # Contiguous angle shares are proportional. Separate the legend with matching keys.
        colors = (
            [self.base, self.pending]
            if split
            else [
                self.field,
                self.base,
                mix(self.base, WHITE, 0.30),
                mix(self.base, WHITE, 0.57),
                mix(self.base, WHITE, 0.75),
            ]
        )
        cx, cy, r = 2.76, 4.37, 2.06
        cursor = -0.25
        for i, v in enumerate(vals):
            end = cursor + float(v / total)
            if v:
                self.arc(f"sector{i}", cx, cy, r, 0.41, cursor, end, colors[i])
            cursor = end
        self.label("status", name, cx - 1.30, cy - 1, 2.60, 0.49, 18, self.muted, True, "center")
        self.number("total", fmt(total), cx - 1.35, cy - 0.47, 2.70, 1.00, 47, self.ink, "center")
        self.label("unit", unit, cx - 1.14, cy + 0.60, 2.28, 0.45, 17, self.muted, False, "center")
        if split:
            for i, it in enumerate(self.points):
                y = 2.32 + i * 2.22
                self.rule(5.28, y, R - 5.28, self.line, 0.015)
                self.circle(f"swatch{i}", 5.39, y + 0.54, 0.093, colors[i])
                self.label(f"h{i}", it.heading, 5.68, y + 0.27, 2.28, 0.58, 22, self.ink, True)
                self.number(
                    f"amount{i}",
                    fmt(vals[i]) + " " + unit,
                    8.13,
                    y + 0.16,
                    2.72,
                    0.83,
                    30,
                    colors[i],
                    "right",
                )
                self.number(
                    f"pct{i}",
                    pct(vals[i], total),
                    10.99,
                    y + 0.28,
                    1.61,
                    0.58,
                    22,
                    colors[i],
                    "right",
                )
                self.label(f"b{i}", it.body, 5.69, y + 1.02, 6.94, 1.13, 18, self.muted, lines=2)
        else:
            if funding:
                labels = [*t.headers, "占比"]
                xs = [(5.47, 1.38), (6.93, 1.04), (8.09, 1.16), (10.86, 1.81), (9.37, 1.17)]
            else:
                labels = ["分项", a.heading, b.heading, "增量", "目标占比"]
                xs = [(5.44, 1.24), (6.77, 1.45), (8.3, 1.45), (9.80, 1.25), (11.11, 1.54)]
            for j, (x, w) in enumerate(xs):
                self.label(
                    f"r0c{j}",
                    labels[j],
                    x,
                    2.5,
                    w,
                    0.45,
                    18,
                    self.muted,
                    True,
                    "left" if j == 0 or funding and j in (1, 3) else "right",
                )
            step = 3.42 / len(vals)
            for i, v in enumerate(vals):
                y = 3.06 + step * i
                self.rule(5.16, y, R - 5.16, self.line, 0.013)
                self.circle(f"swatch{i}", 5.26, y + step / 2, 0.086, colors[i])
                if funding:
                    names = [f"r{i + 1}c{j}" for j in range(4)]
                    parts = t.rows[i]
                else:
                    names = [f"l{i}", f"v0_{i}", f"v1_{i}", f"diff{i}"]
                    parts = [
                        a.points[i].label,
                        fmt(a.points[i].value),
                        fmt(v),
                        signed(v - D(a.points[i].value)),
                    ]
                for j, (x, w) in enumerate(xs):
                    k = (names + [f"pct{i}"])[j]
                    text = (parts + [pct(v, total)])[j]
                    left = j == 0 or funding and j in (1, 3)
                    col = (
                        self.base
                        if j == 2 or (not funding and j == 3)
                        else self.ink
                        if left
                        else self.muted
                    )
                    self.label(
                        k,
                        text,
                        x,
                        y + step / 2 - 0.237,
                        w,
                        0.49,
                        18,
                        col,
                        j in (0, 2) or not funding and j == 3,
                        "left" if left else "right",
                        num=not left,
                    )
        self.footnote()

    def timeline(self):
        self.header("交付排期")
        rows = self.c.table.rows
        n = len(rows)
        times = [(int(r[2][1]), int(r[3][1])) for r in rows]
        step = 3.49 / n
        x0 = 4.32
        cell = 1.4
        self.label("workload", "同期项目数", M, 2.29, 3.36, 0.52, 20, self.ink, True)
        for k in range(4):
            v = sum(a <= k + 1 <= b for a, b in times)
            x = x0 + cell * k
            self.panel(
                x, 2.16, cell, 4.49, self.soft if not k % 2 else mix(self.base, WHITE, 0.916)
            )
            self.number(f"load{k}", str(v) + " 项", x, 2.30, cell, 0.53, 21, self.base, "center")
        for i, (x, w, text) in enumerate(
            [
                (M, 1.94, "项目"),
                (2.69, 1.52, "负责组"),
                *((x0 + j * cell, cell, f"Q{j + 1}") for j in range(4)),
                (10.21, 2.43, "验收标准"),
            ]
        ):
            self.label(
                "h" + str(i),
                text,
                x,
                2.84,
                w,
                0.44,
                16,
                self.muted,
                True,
                "center" if 2 <= i <= 5 else "left",
            )
        step = 3.26 / n
        for i, r in enumerate(rows):
            y = 3.39 + i * step
            self.rule(M, y, S, self.line, 0.012)
            mid = y + step / 2
            for j, (x, w, v) in enumerate(
                [(M, 1.94, r[0]), (2.69, 1.52, r[1]), (10.21, 2.43, r[-1])]
            ):
                self.label(f"v{i}x{j}", v, x, mid - 0.237, w, 0.5, 18, self.ink, j == 0)
            a, b = times[i]
            x = x0 + (a - 1) * cell
            w = (b + 1 - a) * cell
            self.panel(
                x,
                mid - 0.235,
                w,
                0.47,
                self.base,
                ident=f"lane{i}",
                stops=[(0, self.field), (1, self.base)],
            )
            self.number(
                f"span{i}",
                r[2] if a == b else r[2] + " – " + r[3],
                x + 0.04,
                mid - 0.222,
                w - 0.08,
                0.45,
                18,
                WHITE,
                "center",
            )
        self.rule(M, 6.65, S, self.line, 0.012)
        self.footnote()

    def rows_page(self, mode):
        t = self.c.table
        lookup = mode == "response"
        self.header("风险预警" if lookup else "数据明细")
        n = len(t.headers)
        widths = [4.45, 2.46, S - 6.91] if lookup else [S / n] * n
        step = 3.81 / len(t.rows)
        if lookup:
            self.panel(M + 6.91, 2.16, S - 6.91, 4.53, self.soft)
        self.panel(M, 2.16, S, 0.72, self.field)
        for i, row in enumerate([t.headers, *t.rows]):
            y = 2.16 if i == 0 else 2.88 + (i - 1) * step
            cy = y + (0.72 if i == 0 else step) * 0.5
            if i:
                if not lookup and i == t.highlight_row:
                    self.panel(M, y, S, step, self.soft)
                self.rule(M, y, S, self.line, 0.012)
            for j, text in enumerate(row):
                x = M + sum(widths[:j])
                self.label(
                    f"r{i}c{j}",
                    text,
                    x + 0.21,
                    cy - 0.24,
                    widths[j] - 0.31,
                    0.50,
                    18,
                    WHITE if i == 0 else self.base if lookup and j == 2 else self.ink,
                    not i or (j == 2 if lookup else t.highlight_row == i),
                )
        self.rule(M, 6.69, S, self.line)
        if self.c.unit:
            self.label(
                "unit", self.c.unit, R - 1.63, 1.34, 1.63, 0.44, 16, self.muted, False, "right"
            )
        self.footnote()

    def bars_page(self):
        self.header("分项对照")
        ch = self.c.charts[0]
        peak = max(p.value for p in ch.points)
        if peak <= 0:
            raise ValueError("no positive values")
        self.label("series", ch.heading, M, 2.48, 4.14, 0.68, 23, self.base, True)
        self.label("subtitle", self.c.subtitle, M, 3.36, 3.99, 2.67, 20, self.ink, lines=6)
        self.label("unit", self.c.unit, M, 6.03, 4.01, 0.41, 17, self.muted)
        step = 4.23 / len(ch.points)
        for i, p in enumerate(ch.points):
            y = 2.28 + step * (i + 0.5)
            self.label(f"l{i}", p.label, 5.18, y - 0.22, 1.79, 0.5, 18, self.ink, True)
            self.bar(f"scale{i}", 7.05, y - 0.133, 4.04 * p.value / peak, 0.266, self.base)
            self.number(f"v{i}", fmt(p.value), 11.17, y - 0.25, 1.46, 0.53, 20, self.base, "right")
        self.footnote()

    def matrix_page(self):
        self.header("分类对照")
        for i in range(2):
            self.label(
                f"row{i}", self.c.axes.rows[i], M, 3.3 + i * 2, 1.88, 0.55, 18, self.base, True
            )
            self.label(
                f"column{i}",
                self.c.axes.columns[i],
                2.74 + 5 * i,
                2.04,
                4.62,
                0.51,
                18,
                self.base,
                True,
            )
        for i, it in enumerate(self.points):
            x = 2.56 + (i % 2) * 5.08
            y = 2.67 + (i // 2) * 2
            self.panel(x, y, 4.99, 1.91, self.soft)
            self.label(f"h{i}", it.heading, x + 0.18, y + 0.23, 4.54, 0.65, 21, self.ink, True)
            self.label(f"b{i}", it.body, x + 0.18, y + 0.99, 4.54, 0.89, 18, self.muted, lines=2)
        self.footnote()
