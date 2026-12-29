"""Data-bound, photo-free annual reports. All measurements in inches."""

import json
import re
from colorsys import rgb_to_hls
from decimal import Decimal
from pathlib import Path

from agentic_presentation.schemas import PagePlan

from .academy import ink_color, mix, underlays
from .artboard import fmt
from .atomic import H, W
from .atomic_catalog import LAYOUTS
from .freeform import contrast
from .industrial import Board, extended


def quarterly(ctx):
    from .office_grid import quarterly as resolve

    return resolve(ctx)


def verified_parts(c, note):
    from .public_patterns import verified_parts as resolve

    return resolve(c, note)


PROFILE = json.loads(
    (Path(__file__).parents[1] / "vendor" / "finance.json").read_text(encoding="utf8")
)
M = max(0.59, min(0.78, W * PROFILE["margin"] + 0.16))
R = W - M
WIDTH = R - M
WHITE = "#FFFFFF"
SPEC = {
    "opening": "年度扉页与季度柱图",
    "type": "年度扉页与大号年份",
    "close": "结论与行动",
    "lead": "关键数和参照值",
    "facts": "大数字与证据同排",
    "delta": "同零点的正负差额和两组原值",
    "pairs": "同尺度的金额和差额",
    "bridge": "分项如何抵消或贡献净差",
    "drivers": "增量瀑布图与目标份额",
    "split": "已确认与未核实的金额",
    "thesis": "结论与三条依据",
    "calendar": "项目周期与每季在排数量",
    "capital": "预算构成、金额和验收条件",
    "response": "按触发条件查找责任和动作",
    "months": "逐月检查节点",
    "lines": "时间顺序与行动清单",
}


def D(n):
    return Decimal(str(n).replace(",", ""))


def signed(v):
    return ("+" if v > 0 else "−" if v < 0 else "") + fmt(abs(v))


def pct(v, total):
    return fmt((D(v) * 100 / D(total)).quantize(Decimal(".1"), rounding="ROUND_HALF_UP")) + "%"


def tones(theme):
    # Distinguish quantities, signed exceptions and open decisions, not departments.
    a = ink_color(theme.accent, WHITE)
    hue = rgb_to_hls(*(int(a[i : i + 2], 16) / 255 for i in (1, 3, 5)))[0]
    warm = hue < 0.13 or hue > 0.91
    paper = mix(theme.background, WHITE, 0.4)
    if contrast(a, paper) < 4.5:
        paper = mix(a, WHITE, 0.975)
    colors = {
        "ink": mix(a, "#101625", 0.78),
        "base": a,
        "field": mix(a, "#05152A", 0.56),
        "soft": mix(a, WHITE, 0.916),
        "paper": paper,
        "line": mix(a, "#F2F0E9", 0.8),
        "muted": mix(a, "#515C69", 0.79),
        "negative": "#624599" if warm else "#A13C25",
        "pending": "#78541D" if not warm else "#425291",
        "light": mix(a, WHITE, 0.76),
        "luminous": mix(a, "#FCDE94" if warm else "#A0F4D8" if hue < 0.51 else "#A8DFEF", 0.88),
    }
    for role, back in (
        ("muted", "paper"),
        ("ink", "paper"),
        ("negative", "paper"),
        ("pending", "paper"),
        ("luminous", "field"),
        ("light", "field"),
    ):
        if contrast(colors[role], colors[back]) < 4.5:
            colors[role] = ink_color(colors[role], colors[back])
    return colors


def options(key, row, code, ctx):
    if (
        extended(row)
        or row.content.image
        or getattr(ctx, "style", None)
        or ctx.direction not in {"annual", "auto"}
    ):
        return {}
    annual = ctx.occasion in {"annual_review", "annual_plan"}
    if not annual and ctx.direction != "annual":
        return {}
    c = row.content
    modes = []
    if key == "cover" and c.kicker:
        modes = ["type"]
        if getattr(ctx, "pages", None) and quarterly(ctx):
            modes.insert(0, "opening")
    elif key == "closing" and not c.kicker:
        modes = ["close"]
    elif key == "kpi" and len(c.items) == 3:
        modes = (
            ["facts"]
            if code == "R4"
            else ["lead", "facts"]
            if "全年" in c.items[0].heading
            else ["facts"]
        )
    elif key == "dual":
        a, b = c.charts
        if (
            [p.label for p in a.points] == [p.label for p in b.points]
            and 2 <= len(a.points) <= 5
            and min(p.value for s in c.charts for p in s.points) >= 0
        ):
            if code == "P1" and "增量" in row.tags and sum(p.value for p in b.points) > 0:
                modes = ["drivers"]
            elif code in {"R2", "P3"}:
                modes = ["delta", "pairs"]
    elif (
        code == "R3"
        and 2 <= len(c.table.rows) <= 5
        and c.table.headers == ["分项", "上年实际", "预算", "实际"]
        and all(re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", v) for r in c.table.rows for v in r[1:])
    ):
        modes = ["bridge"]
    elif code == "R5" and verified_parts(c, row.source_note):
        modes = ["split"]
    elif key == "focus" and len(c.items) == 3 and not c.kicker:
        modes = ["thesis"]
    elif (
        code == "P4"
        and 2 <= len(c.table.rows) <= 5
        and all(re.fullmatch(r"Q[1-4]", v) for r in c.table.rows for v in r[2:4])
    ):
        modes = ["calendar"]
    elif (
        code == "P5"
        and len(c.table.rows) <= 5
        and all(re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", r[2]) for r in c.table.rows)
        and sum(D(r[2]) for r in c.table.rows) > 0
    ):
        modes = ["capital"]
    elif code == "P6" and len(c.table.rows) <= 5:
        modes = ["response"]
    elif key == "steps" and 2 <= len(c.items) <= 4:
        modes = ["months", "lines"]
    return {"report-" + x: SPEC[x] for x in modes}


class Report(Board):
    def __init__(self, row, t, ctx, index, count):
        super().__init__(row, t)
        self.ctx = ctx
        self.__dict__.update(tones(t))
        self.bg = self.paper
        self.page = f"{index:02}   /   {count:02}"
        self.isplan = ctx.occasion == "annual_plan"

    def label(self, k, v, x, y, w, h=0.46, pt=18, col=None, b=False, al="left", lines=1, num=False):
        self.txt(k, v, x, y, w, h, pt, col or self.ink, b, lines, al, num)

    def bar(self, k, x, y, w, h, col):
        if min(w, h) > 0.005:
            self.panel(x, y, w, h, col, ident=k)

    def top_line(self, label):
        self.label("section", label, M, 0.29, 2.1, 0.39, 15, self.base, True)
        self.rule(M + 2.32, 0.456, WIDTH - 4.26, self.line, 0.013)
        self.label(
            "folio", self.page, R - 1.7, 0.28, 1.7, 0.36, 14, self.muted, True, "right", num=True
        )
        self.title(M, 0.78, WIDTH, 0.86, 34, ink=self.ink)
        number = re.search(r"\d+(?:\.\d+)?\s*(?:亿元|万元|元|%|万件|门店|户)", self.c.title)
        if number:
            tone = (
                self.negative
                if re.search("低于|不足|缺口|下降", self.c.title[: number.start()])
                else self.base
            )
            self.layers[-1]["emphasis"] = (number[0], tone)

    def foot(self, dark=False):
        self.label(
            "source",
            self.row.source_note,
            M,
            6.94,
            WIDTH,
            0.39,
            13,
            self.light if dark else self.muted,
        )

    def front(self, mode):
        self.bg = self.field
        isopen = mode != "close"
        show = mode == "opening"
        # The hero repeats the source year, never a guessed date.
        if isopen:
            self.label(
                "kicker", self.c.kicker, M, 0.92, 6.04, 1.15, 45, self.luminous, True, num=True
            )
        else:
            self.label("section", "下一步", M, 0.89, 4, 0.68, 24, self.luminous, True)
        self.title(M, 2.30, 6.92 if show else WIDTH, 1.52, 51 if show else 61, ink=WHITE, lines=2)
        self.label(
            "subtitle",
            self.c.subtitle,
            M,
            4.22,
            6.71 if show else 10.96,
            1.44,
            23,
            self.light,
            lines=3,
        )
        if show:
            serie, unit = quarterly(self.ctx)
            self.label(
                "chartHeading",
                serie.heading + "  /  " + unit,
                7.76,
                0.74,
                R - 7.76,
                0.51,
                18,
                self.light,
                True,
                "right",
            )
            peak = max(v.value for v in serie.points)
            for i, p in enumerate(serie.points):
                x = 7.88 + i * 1.22
                h = 3.27 * p.value / peak
                self.bar(
                    f"coverBar{i}",
                    x,
                    5.54 - h,
                    0.94,
                    h,
                    self.luminous if p.value == peak else mix(self.field, self.luminous, 0.46),
                )
                self.label(
                    f"coverV{i}",
                    fmt(p.value),
                    x - 0.13,
                    5.54 - h - 0.57,
                    1.20,
                    0.52,
                    20,
                    WHITE,
                    True,
                    "center",
                    num=True,
                )
                self.label(
                    f"coverL{i}",
                    p.label,
                    x - 0.13,
                    5.72,
                    1.20,
                    0.45,
                    17,
                    self.light,
                    True,
                    "center",
                    num=True,
                )
        self.rule(M, 6.62, WIDTH, mix(self.field, self.light, 0.5), 0.015)
        self.rule(M, 6.62, WIDTH * 0.16, self.luminous, 0.04)
        self.foot(True)

    def lead(self, mode):
        self.top_line(
            ("年度目标" if self.isplan else "成果回顾" if mode == "facts" else "全年表现")
            if self.ctx.occasion in {"annual_plan", "annual_review"}
            else "关键指标"
        )
        if mode == "lead":
            self.panel(0, 1.94, W, 2.65, self.field)
            it = self.points[0]
            self.label("h0", it.heading, M, 2.35, 4.9, 0.64, 26, WHITE, True)
            self.label("b0", it.body, M, 3.24, 4.9, 0.98, 20, self.light, lines=2)
            self.label(
                "v0", it.value, 5.7, 2.34, R - 5.7, 1.64, 69, self.luminous, True, "right", num=True
            )
            for i, it in enumerate(self.points[1:], 1):
                x = M if i == 1 else W / 2 + 0.37
                self.label(f"h{i}", it.heading, x, 5.04, 2.47, 0.59, 20, self.base, True)
                self.label(
                    f"v{i}",
                    it.value,
                    x + 2.51,
                    4.84,
                    3.1,
                    0.91,
                    36,
                    self.ink,
                    True,
                    "right",
                    num=True,
                )
                self.label(f"b{i}", it.body, x, 5.94, 5.64, 0.78, 18, self.muted, lines=2)
            self.paint(W / 2, 4.97, 0.016, 1.5, self.line)
        else:
            for i, it in enumerate(self.points):
                y = 1.91 + i * 1.57
                self.rule(M, y, WIDTH, self.base if not i else self.line, 0.021)
                self.label(f"h{i}", it.heading, M, y + 0.46, 3.12, 0.6, 22, self.ink, True)
                self.label(
                    f"v{i}",
                    it.value,
                    3.96,
                    y + 0.22,
                    3.54,
                    1.22,
                    44,
                    self.base,
                    True,
                    "right",
                    num=True,
                )
                self.label(
                    f"b{i}", it.body, 8.18, y + 0.36, R - 8.18, 1.08, 18, self.muted, lines=2
                )
            self.rule(M, 6.62, WIDTH, self.line)

    def matrix(self, mode):
        # Quarterly actual, budget and target pairs. Keep position and scale shared.
        a, b = self.c.charts
        xval, yval = ([D(p.value) for p in serie.points] for serie in (a, b))
        ds = [y - x for x, y in zip(xval, yval, strict=True)]
        net = sum(ds)
        self.top_line("季度目标" if self.isplan else "季度表现")
        self.panel(0, 1.93, 3.61, 4.68, self.field)
        self.label(
            "totalLabel",
            "全年增量" if self.isplan else "全年净差",
            M,
            2.35,
            2.88,
            0.64,
            21,
            WHITE,
            True,
        )
        self.label("net", signed(net), M, 3.21, 2.87, 1.23, 49, self.luminous, True, num=True)
        self.label("unit", self.c.unit, M, 4.54, 2.77, 0.49, 18, self.light)
        self.label(
            "calc",
            "目标减实际" if self.isplan else "实际减预算",
            M,
            5.81,
            2.91,
            0.47,
            16,
            self.light,
        )
        pos = max([0, *ds])
        neg = min([0, *ds])
        scale = 1.71 / float(pos - neg or 1)
        zero = 2.68 + float(pos) * scale
        peak = max(xval + yval) or 1
        if mode == "delta":
            self.bar("axisZero", 5.86, zero, 6.84, 0.014, self.muted)
        else:
            self.bar("axisZero", 5.86, 4.63, 6.84, 0.014, self.muted)
        for j, s in enumerate([a, b]):
            if mode == "pairs":
                self.bar(
                    f"legend{j}",
                    3.88,
                    5.51 + 0.62 * j,
                    0.17,
                    0.17,
                    mix(self.base, WHITE, 0.53) if j == 0 else self.base,
                )
            self.label(
                f"series{j}",
                s.heading,
                4.17,
                5.39 + 0.62 * j,
                2.09,
                0.51,
                18,
                self.muted if j == 0 else self.base,
                True,
            )
        for i, v in enumerate(ds):
            # Chart and each row of the numeric strip use identical column centers.
            cx = 6.30 + (i + 0.5) * 6.42 / len(ds)
            dx = 6.42 / len(ds)
            k = self.negative if v < 0 else self.base
            if mode == "delta":
                h = abs(float(v)) * scale
                self.bar(f"var{i}", cx - dx * 0.255, zero - h if v > 0 else zero, dx * 0.51, h, k)
                top = zero - h - 0.52 if v >= 0 else zero + h + 0.03
            else:
                for j, t in enumerate((xval[i], yval[i])):
                    h = 2.19 * float(t / peak)
                    self.bar(
                        f"pair{j}_{i}",
                        cx + (-0.34 if j == 0 else 0.01),
                        4.63 - h,
                        0.33,
                        h,
                        mix(self.base, WHITE, 0.53) if j == 0 else self.base,
                    )
                top = 4.63 - 2.19 * float(max(xval[i], yval[i]) / peak) - 0.51
            self.label(
                f"diff{i}",
                signed(v),
                cx - dx * 0.49,
                top,
                dx * 0.98,
                0.48,
                19,
                k,
                True,
                "center",
                num=True,
            )
            self.label(
                f"label{i}",
                a.points[i].label,
                cx - dx * 0.49,
                4.98 if mode == "pairs" else 5.01,
                dx * 0.98,
                0.36,
                15,
                self.ink,
                True,
                "center",
                num=True,
            )
            for j, t in enumerate((xval[i], yval[i])):
                self.label(
                    f"v{j}_{i}",
                    fmt(t),
                    cx - dx * 0.49,
                    5.39 + 0.62 * j,
                    dx * 0.98,
                    0.51,
                    20,
                    self.muted if j == 0 else self.base,
                    j == 1,
                    "center",
                    num=True,
                )
        self.rule(4.01, 5.945, 8.66, self.line)
        self.label(
            "key",
            "差额" if mode == "delta" else "同季比较",
            4.04,
            2.12,
            1.82,
            0.47,
            18,
            self.ink,
            True,
        )

    def waterfall(self, mode):
        is_table = mode == "bridge"
        if is_table:
            t = self.c.table
            names = [r[0] for r in t.rows]
            original = [[D(r[2]), D(r[3])] for r in t.rows]
            heads = t.headers
        else:
            a, b = self.c.charts
            names = [p.label for p in a.points]
            original = [[D(x.value), D(y.value)] for x, y in zip(a.points, b.points, strict=True)]
            heads = ["分项", a.heading, b.heading, "目标占比"]
        vals = [y - x for x, y in original]
        total = sum(y for _, y in original)
        levels = [Decimal(0)]
        for v in vals:
            levels.append(levels[-1] + v)
        if max(levels) == min(levels):
            raise ValueError("没有非零增减")
        self.top_line("分项差额" if is_table else "增长来源")
        # Plot changes around zero; absolute balances stay in the source table below.
        scale = 1.86 / float(max(levels) - min(levels))
        zero = 2.49 + float(max(levels)) * scale
        start = 2.72
        step = (R - start) / (len(vals) + 1)
        bar = step * 0.60
        self.label(
            "axis",
            "实际减预算" if is_table else "目标增量",
            M,
            2.18,
            1.98,
            0.48,
            18,
            self.muted,
            True,
        )
        unit = self.c.unit
        if not unit:
            match = re.search(r"单位为([^，。]+)", self.row.source_note or "")
            unit = match.group(1) if match else ""
        self.label("unit", unit or None, M, 2.8, 1.9, 0.48, 17, self.muted)
        self.bar("axisZero", start, zero, R - start, 0.015, self.muted)
        for i, v in enumerate([*vals, levels[-1]]):
            final = i == len(vals)
            cx = start + step * (i + 0.5)
            y0 = zero if final else zero - float(levels[i]) * scale
            y1 = y0 - float(v) * scale
            color = self.field if final else self.base if v >= 0 else self.negative
            if not final:
                self.bar(f"join{i}", cx + bar / 2, y1, step - bar, 0.017, self.muted)
            self.bar(f"change{i}", cx - bar / 2, min(y0, y1), bar, abs(y0 - y1), color)
            self.label(
                "net" if final else f"diff{i}",
                signed(v),
                cx - step * 0.49,
                min(y0, y1) - 0.57 if v >= 0 else max(y0, y1) + 0.02,
                step * 0.98,
                0.52,
                22,
                color,
                True,
                "center",
                num=True,
            )
        # One category per column with a dedicated total column. Source id axis stays row-major.
        self.panel(0, 5.01, W, 1.71, self.soft)
        h = 0.406
        for j, label in enumerate(heads):
            self.label(
                f"r0c{j}" if is_table else ("series" + str(j - 1) if j in [1, 2] else f"col{j}"),
                label,
                M,
                5.045 + j * h,
                2.06,
                0.40,
                18,
                self.muted,
                j == 0,
            )
        for i in range(len(names) + 1):
            final = i == len(names)
            cx = start + step * (i + 0.5)
            if is_table:
                items = (
                    t.rows[i]
                    if not final
                    else ["合计", *[fmt(sum(D(r[j]) for r in t.rows)) for j in range(1, 4)]]
                )
                keys = [f"r{i + 1}c{j}" for j in range(4)]
            else:
                x, y = original[i] if not final else [sum(x for x, _ in original), total]
                items = [names[i] if not final else "合计", fmt(x), fmt(y), pct(y, total)]
                keys = [f"label{i}", f"v0_{i}", f"v1_{i}", f"pct{i}"]
            for j, (key, v) in enumerate(zip(keys, items, strict=True)):
                self.label(
                    key,
                    v,
                    cx - step * 0.49,
                    5.045 + j * h,
                    step * 0.98,
                    0.40,
                    18,
                    self.base if final else self.ink,
                    final or j == 0,
                    "center",
                    num=j != 0,
                )

    def split(self):
        self.top_line("缺口核对")
        amounts, unit = verified_parts(self.c, self.row.source_note)
        x = M
        for i, v in enumerate(amounts):
            w = WIDTH * float(v / sum(amounts))
            k = self.base if not i else self.pending
            self.bar(f"amountBar{i}", x, 2.06, w, 0.73, k)
            if w >= 1.2:
                self.label(
                    f"segment{i}",
                    pct(v, sum(amounts)),
                    x + 0.07,
                    2.17,
                    w - 0.14,
                    0.52,
                    21,
                    WHITE,
                    True,
                    "center",
                    num=True,
                )
            x += w
        for i, it in enumerate(self.points):
            x = M + i * (WIDTH + 0.7) / 2
            w = (WIDTH - 0.7) / 2
            self.label(f"h{i}", it.heading, x, 3.31, w, 0.54, 21, self.muted, True)
            self.label(
                f"amount{i}",
                fmt(amounts[i]) + " " + unit,
                x,
                3.99,
                w,
                1.04,
                42,
                self.pending if i else self.base,
                True,
                num=True,
            )
            self.label(f"b{i}", it.body, x, 5.21, w, 1.42, 18, self.ink, lines=3)

    def thesis(self):
        self.panel(0, 0, W * 0.43, H, self.field)
        self.label("section", "行动原则", M, 0.53, 4.8, 0.47, 17, self.luminous, True)
        self.title(M, 1.42, 4.88, 0.96, 23, ink=self.light, lines=2)
        self.label("subtitle", self.c.subtitle, M, 2.85, 4.56, 3.6, 43, WHITE, True, lines=4)
        self.label(
            "folio", self.page, R - 1.69, 0.34, 1.69, 0.4, 14, self.muted, True, "right", num=True
        )
        for i, it in enumerate(self.points):
            y = 1.17 + i * 1.88
            self.label(f"n{i}", f"{i + 1:02}", 6.18, y, 0.88, 0.64, 24, self.base, True, num=True)
            self.label(f"h{i}", it.heading, 7.17, y, 5.49, 0.61, 22, self.ink, True)
            self.label(f"b{i}", it.body, 7.17, y + 0.69, 5.5, 0.95, 18, self.muted, lines=2)
            if i < 2:
                self.rule(6.18, y + 1.70, 6.52, self.line)

    def schedule(self):
        self.top_line("项目排期")
        t = self.c.table
        spans = [(int(r[2][1]), int(r[3][1])) for r in t.rows]
        quarter = [sum(x <= k <= y for x, y in spans) for k in range(1, 5)]
        self.label("workload", "同期在排项目", M, 2.03, 3.21, 0.56, 19, self.base, True)
        x0 = 4.35
        cell = 1.37
        for k, n in enumerate(quarter):
            x = x0 + k * cell
            self.panel(x + 0.02, 1.92, cell - 0.04, 1.01, self.soft)
            self.label(
                f"load{k}",
                str(n) + " 项",
                x + 0.05,
                2.03,
                cell - 0.10,
                0.74,
                27,
                self.base,
                True,
                "center",
                num=True,
            )
        for j, (x, w, v) in enumerate(
            [
                (M, 2, "项目"),
                (2.7, 1.55, "负责组"),
                *((x0 + k * cell, cell, f"Q{k + 1}") for k in range(4)),
                (10.10, 2.62, "验收标准"),
            ]
        ):
            self.label(
                f"h{j}",
                v,
                x,
                3.04,
                w,
                0.44,
                17,
                self.muted,
                True,
                "center" if j in range(2, 6) else "left",
            )
        height = 3.21 / len(t.rows)
        for i, r in enumerate(t.rows):
            y = 3.50 + height * i
            self.rule(M, y, WIDTH, self.line)
            cy = y + height / 2
            for j, (x, w, v) in enumerate([(M, 2, r[0]), (2.7, 1.55, r[1]), (10.10, 2.62, r[-1])]):
                self.label(f"v{i}x{j}", v, x, cy - 0.24, w, 0.5, 18, self.ink, j == 0)
            a, b = spans[i]
            x = x0 + (a - 1) * cell
            w = (b - a + 1) * cell
            self.bar(f"lane{i}", x, cy - 0.247, w, 0.5, self.base)
            self.label(
                f"span{i}",
                r[2] if a == b else r[2] + " – " + r[3],
                x + 0.05,
                cy - 0.21,
                w - 0.1,
                0.43,
                18,
                WHITE,
                True,
                "center",
                num=True,
            )
        self.rule(M, 6.71, WIDTH, self.line)

    def capital(self):
        self.top_line("预算分配")
        t = self.c.table
        vals = [D(r[2]) for r in t.rows]
        total = sum(vals)
        self.panel(0, 1.93, 3.21, 4.66, self.field)
        self.label("status", "申请金额", M, 2.49, 2.45, 0.52, 20, WHITE, True)
        self.label("total", fmt(total), M, 3.1, 2.49, 1.34, 55, self.luminous, True, num=True)
        self.label("unit", self.c.unit, M, 4.61, 2.44, 0.49, 18, self.light)
        if "尚未获批" in (self.row.source_note or ""):
            self.label("pending", "待审批", M, 5.77, 2.44, 0.48, 18, self.light, True)
        xs = [(3.47, 1.41), (4.94, 1.09), (6.06, 1.32), (10.52, 2.17), (7.77, 1.13)]
        for j, (x, w) in enumerate(xs):
            self.label(
                f"r0c{j}",
                [*t.headers, "占比"][j],
                x,
                2.17,
                w,
                0.52,
                18,
                self.muted,
                True,
                "right" if j == 2 else "left",
            )
        h = 3.7 / len(vals)
        for i, r in enumerate(t.rows):
            y = 2.87 + i * h
            self.rule(3.56, y, R - 3.56, self.line)
            for j, (x, w) in enumerate(xs):
                v = [*r, pct(vals[i], total)][j]
                self.label(
                    f"r{i + 1}c{j}" if j != 4 else f"pct{i}",
                    v,
                    x,
                    y + h * 0.5 - 0.24,
                    w,
                    0.48,
                    18,
                    self.base if j in [2, 4] else self.ink,
                    j in (0, 2),
                    "right" if j == 2 else "left",
                    num=j in [2, 4],
                )
            self.bar(
                f"fund{i}",
                9.04,
                y + h * 0.5 - 0.12,
                1.27 * float(vals[i] / max(vals)),
                0.204,
                self.base,
            )
        self.rule(3.56, 6.57, R - 3.56, self.line)

    def response(self):
        self.top_line("预警处置")
        t = self.c.table
        xs = [(M + 0.16, 4.16), (5.20, 2.02), (7.74, 4.89)]
        self.panel(7.39, 1.95, W - 7.39, 4.68, self.soft)
        for j, (x, w) in enumerate(xs):
            self.label(f"r0c{j}", t.headers[j], x, 2.21, w, 0.48, 18, self.base, True)
        h = 3.70 / len(t.rows)
        for i, r in enumerate(t.rows):
            y = 2.83 + i * h
            self.rule(M, y, WIDTH, self.line)
            for j, (x, w) in enumerate(xs):
                self.label(
                    f"r{i + 1}c{j}",
                    r[j],
                    x,
                    y + h * 0.5 - 0.26,
                    w,
                    0.53,
                    19,
                    self.base if j == 2 else self.ink,
                    j != 1,
                )

    def steps(self, mode):
        self.top_line("行动安排")
        n = len(self.points)
        if mode == "months":
            step = WIDTH / n
            self.rule(M, 3.53, WIDTH, self.line, 0.032)
            for i, it in enumerate(self.points):
                x = M + step * i
                self.label(f"h{i}", it.heading, x, 2.36, step - 0.21, 0.97, 35, self.base, True)
                self.disc(x + 0.12, 3.54, 0.21, self.base)
                self.label(f"b{i}", it.body, x, 4.1, step - 0.38, 2.1, 20, self.ink, lines=4)
        else:
            for i, it in enumerate(self.points):
                h = 4.58 / n
                y = 1.99 + h * i
                self.rule(M, y, WIDTH, self.line)
                self.label(f"h{i}", it.heading, M, y + 0.21, 3.11, h - 0.22, 27, self.base, True)
                self.label(f"b{i}", it.body, 4.03, y + 0.26, 8.55, h - 0.27, 20, self.ink, lines=2)


def build(key, row, name, theme, trial, index, count, ctx):
    mode = name.removeprefix("report-")
    p = Report(row, theme, ctx, index, count)
    if mode in {"type", "opening", "close"}:
        p.front(mode)
    else:
        if mode in {"lead", "facts"}:
            p.lead(mode)
        elif mode in {"delta", "pairs"}:
            p.matrix(mode)
        elif mode in {"bridge", "drivers"}:
            p.waterfall(mode)
        elif mode == "calendar":
            p.schedule()
        elif mode in {"months", "lines"}:
            p.steps(mode)
        elif mode in {"response", "capital", "thesis", "split"}:
            getattr(p, mode)()
        else:
            raise ValueError("无对应版式")
        if mode == "thesis" and row.source_note:
            raise ValueError("长注释改用通栏版式")
        p.foot()
    underlays(p.layers)
    trial.source = "经营年报 · " + SPEC[mode]
    trial.native_shapes = sum(l["kind"] == "rect" for l in p.layers)
    return PagePlan(
        slide_id=row.slide_id,
        title=row.content.title,
        purpose=row.purpose,
        role=LAYOUTS[key].role,
        content=p.values,
        canvas={"background": p.bg, "layers": p.layers},
        evidence=row.evidence,
        source_claim_ids=row.source_claim_ids,
    )


def measure(trial, picture):
    img = picture.convert("RGB").resize((144, 81))
    samples = list(
        img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata()
    )
    trial.diagnostics.update(
        ink_mass=round(
            sum(0.2126 * r + 0.7152 * g + 0.0722 * b < 196 for r, g, b in samples) / len(samples), 4
        ),
        chroma_mass=round(sum(max(p) - min(p) > 38 for p in samples) / len(samples), 4),
    )


def preference(trial, row):
    d = trial.diagnostics
    if trial.group == "structure" or "ink_mass" not in d:
        return 0
    target = PROFILE["panelColor"] if d["ink_mass"] > 0.22 else PROFILE["lightColor"]
    penalty = min(5, abs(d["chroma_mass"] - target) * 12)
    if d["ink_mass"] < 0.22:
        penalty += min(2, abs(d["ink_mass"] - PROFILE["lightInk"]) * 15)
    bonus = 0
    if trial.variant in {"report-pairs", "report-delta"}:
        a, b = row.content.charts
        diffs = [q.value - p.value for p, q in zip(a.points, b.points, strict=True)]
        two_sided = min(diffs) < 0 < max(diffs)
        bonus = 8 if (trial.variant == "report-delta") == two_sided else 0
    return round(bonus - penalty, 2)


def audit_graph(variant, row, plan, texts):
    """Independently recover endpoints, running balance, totals and durations from the emitted layers."""
    c = row.content
    g = {r.id: r for r in plan.canvas.layers}
    bad = []

    def require(cond, what):
        if not cond:
            bad.append(what)

    def same(a, b):
        return abs(a - b) < 0.003

    def amount(k, v):
        require(texts.get(k, "").strip().replace("−", "-").lstrip("+") == fmt(v), k + " 数值")

    def vertical(k, start, end, cx):
        r = g.get(k)
        if same(start, end):
            require(r is None, k + " 零值")
        else:
            require(
                r
                and same(r.y, min(start, end))
                and same(r.height, abs(start - end))
                and same(r.x + r.width / 2, cx),
                k + " 高度或位置",
            )

    if variant == "report-calendar":
        spans = [(int(r[2][-1]), int(r[3][-1])) for r in c.table.rows]
        for k in range(4):
            load = sum(a <= k + 1 <= b for a, b in spans)
            require(texts.get(f"load{k}") == f"{load} 项", "在排项目数")
        for i, (a, b) in enumerate(spans):
            r = g.get(f"lane{i}")
            require(
                r
                and same(r.x, 4.35 + 1.37 * (a - 1))
                and same(r.width, 1.37 * (1 + b - a))
                and abs(r.y - g[f"v{i}x0"].y) < 0.035,
                "季度位置或跨度",
            )
    if variant == "report-capital":
        vals = [D(r[2]) for r in c.table.rows]
        amount("total", sum(vals))
        for i, v in enumerate(vals):
            r = g.get(f"fund{i}")
            if v:
                require(
                    r
                    and same(r.x, 9.04)
                    and same(r.width, 1.27 * float(v / max(vals)))
                    and abs(r.y + 0.12 - g[f"pct{i}"].y - 0.24) < 0.01,
                    "申请金额比例或位置",
                )
            else:
                require(not r, "零金额")
    if variant in {"report-delta", "report-pairs", "report-bridge", "report-drivers"}:
        if "axisZero" not in g:
            return ["缺少零线"]
        origin = g["axisZero"].y
        pairs = (
            [(D(r[2]), D(r[3])) for r in c.table.rows]
            if c.table
            else [
                (D(x.value), D(y.value))
                for x, y in zip(c.charts[0].points, c.charts[1].points, strict=True)
            ]
        )
        deltas = [y - x for x, y in pairs]
        n = len(pairs)
        amount("net", sum(deltas))
        for i, v in enumerate(deltas):
            amount(f"diff{i}", v)
        if variant in {"report-drivers", "report-bridge"}:
            if c.table:
                for j in range(1, 4):
                    amount(f"r{n + 1}c{j}", sum(D(r[j]) for r in c.table.rows))
            else:
                for j in range(2):
                    amount(f"v{j}_{n}", sum(r[j] for r in pairs))
                require(texts.get(f"pct{n}") == "100%", "目标总占比")
            levels = [sum(deltas[:i]) for i in range(n + 1)]
            unit = 1.86 / float(max(levels) - min(levels) or 1)
            step = (R - 2.72) / (n + 1)
            for i, v in enumerate([*deltas, levels[-1]]):
                a = origin - float(levels[i] if i < n else 0) * unit
                b = a - float(v) * unit
                center = 2.72 + (i + 0.5) * step
                vertical(f"change{i}", a, b, center)
                if i < n:
                    join = g.get(f"join{i}")
                    require(
                        join
                        and same(join.y, b)
                        and same(join.x, center + 0.30 * step)
                        and same(join.width, 0.40 * step),
                        "累计差额连接",
                    )
        else:
            factor = 1.71 / float(max(0, *deltas) - min(0, *deltas) or 1)
            peak = max(v for pair in pairs for v in pair) or 1
            for i, v in enumerate(deltas):
                center = 6.30 + (i + 0.5) * 6.42 / n
                if variant == "report-delta":
                    vertical(f"var{i}", origin, origin - float(v) * factor, center)
                else:
                    for j, value in enumerate(pairs[i]):
                        vertical(
                            f"pair{j}_{i}",
                            origin,
                            origin - 2.19 * float(value / peak),
                            center + (-0.175 if j == 0 else 0.175),
                        )
    return bad
