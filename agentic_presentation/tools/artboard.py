"""Publications, executive readouts and stage screens. No content/brand constants."""

from decimal import Decimal
from math import cos, isclose, sin, tau

from agentic_presentation.schemas import PagePlan

from .academy import AcademicPage, mix, underlays
from .atomic import H, W
from .atomic_catalog import LAYOUTS

PROFILES = {"briefing": "咨询简报", "journal": "艺术刊物", "keynote": "发布会"}
NAMES = {"briefing": "简报", "journal": "刊物", "keynote": "舞台"}
VARIANTS = {
    "cover": "开篇",
    "closing": "收束",
    "split": "摄影跨页",
    "steps": "行动顺序",
    "compare": "双栏对照",
    "kpi": "指标",
    "cards": "要点",
    "quote": "引言",
    "divider": "分章",
    "agenda": "目录",
    "bars": "横向条形",
    "donut": "构成圆环",
    "columns": "竖向柱图",
    "bridge": "变化瀑布",
    "pair": "同轴对照",
    "stack": "分项堆叠",
}
MODES = {d + "-" + k: label + " · " + VARIANTS[k] for d, label in NAMES.items() for k in VARIANTS}


def modes(key, c, tags, direction):
    d = direction if direction in PROFILES else "briefing"
    if key == "chart":
        kinds = ["bars", "columns"]
        if "构成" in tags and all(p.value > 0 for p in c.charts[0].points):
            kinds.append("donut")
        main = {"briefing": "bars", "journal": "columns", "keynote": "donut"}[d]
    elif key == "dual":
        kinds = ["pair"]
        if "可加总" in tags:
            kinds.extend(["bridge", "stack"])
        main = {"briefing": "bridge", "journal": "pair", "keynote": "stack"}[d]
    elif key in VARIANTS and direction in PROFILES:
        if key == "split" and not c.image:
            return []
        return [d + "-" + key]
    elif direction == "auto" and c.image and key in ("cover", "split", "closing"):
        return ["journal-" + key]
    else:
        return []
    return [d + "-" + kind for kind in sorted(kinds, key=lambda k: k != main)]


def note(mode):
    d, kind = mode.split("-", 1)
    return {
        "bridge": "从基期总量出发，逐项加减并核对期末总量",
        "stack": "两期用同一比例尺，每段高度来自原始分项",
        "pair": "同一条数轴对照两组读数，标签按行对齐",
        "bars": "类别按输入顺序排列，条形均从零起算",
        "columns": "柱高共用零线，解读与数据分栏",
        "donut": "只处理明确的构成关系，保留原数和占比",
    }.get(
        kind,
        {
            "briefing": "结论与依据分区，正文沿统一的标题线展开",
            "journal": "用非对称分栏和留白区分阅读层次",
            "keynote": "放大核心信息，保留简短的现场解读",
        }[d],
    )


def fmt(value):
    return format(Decimal(str(value)).normalize(), "f")


class Spread(AcademicPage):
    def folio(self, number, total):
        self.text(
            "folio",
            f"{number:02}   /   {total:02}",
            W - self.m - 1.27,
            6.96,
            1.27,
            0.34,
            13,
            align="right",
            face=self.t.number_font,
            ink=self.t.secondary,
        )

    def header(self, d):
        t, m = self.t, self.m
        if d == "briefing":
            self.title(m, 0.46, self.w, 0.87, t.heading_pt + 1)
            self.paint(m, 1.48, self.w, 0.022, t.neutral_bar)
            self.paint(m, 1.462, 1.17, 0.055, t.accent)
        elif d == "journal":
            self.title(m, 0.57, self.w, 1.02, t.heading_pt + 3)
        else:
            self.title(m, 0.50, self.w, 1.05, t.heading_pt + 5, align="center")

    def caption(self, key, txt, x, y, w, ink=None, pt=15):
        self.text(key, txt, x, y, w, 0.49, pt, ink=ink or self.t.accent, bold=True)

    def photo_story(self, d, key):
        c, t, m = self.c, self.t, self.m
        if not c.image:
            self.statement(d)
            return
        if d == "briefing":
            if key == "split":
                self.header(d)
                self.image(m, 1.93, 6.74, 4.65)
                x = m + 7.25
                w = W - m - x
                self.caption("kicker", c.kicker, x, 2.47, w)
                self.text("subtitle", c.subtitle, x, 3.15, w, 3.32, 21, lines=7)
            else:
                self.image(6.31, 0, W - 6.31, H)
                self.paint(0, 0, 6.31, H, t.foreground)
                self.caption("kicker", c.kicker, m, 0.68, 5.08, t.background)
                self.title(m, 2.04, 5.08, 2.06, 45, lines=2, ink=t.background)
                self.paint(m, 4.37, 0.79, 0.045, t.neutral_bar)
                self.text(
                    "subtitle", c.subtitle, m, 4.77, 5.08, 1.79, 20, lines=4, ink=t.background
                )
                self.note_color = t.background
                self.note_width = 5.07
        elif d == "journal":
            if key == "cover" and len(c.title) <= 9 and not c.title.isascii():
                self.image(0, 0, 8.55, H)
                self.caption("kicker", c.kicker, 9.11, 0.62, 3.71, pt=15)
                pt = min(58, 5.12 * 72 / (len(c.title) * 1.08))
                self.box(
                    "title",
                    "text",
                    11.02,
                    1.4,
                    1.39,
                    5.37,
                    size=pt,
                    vertical=True,
                    font_family=t.title_font,
                    color=t.foreground,
                    bold=True,
                    tracking_em=0.045,
                )
                self.text(
                    "subtitle", c.subtitle, 9.13, 1.47, 1.52, 4.94, 21, ink=t.secondary, lines=10
                )
                self.note_x = 9.11
                self.note_width = 3.9
            elif key == "split":
                self.image(6.23, 0, W - 6.23, H)
                self.caption("kicker", c.kicker, m, 0.71, 4.78)
                self.title(m, 1.66, 4.92, 1.99, 43, lines=2)
                self.text("subtitle", c.subtitle, m, 4.03, 4.7, 2.72, 18, lines=6, ink=t.secondary)
                self.note_width = 4.94
            else:
                self.image(m, 0.47, self.w, 3.48)
                self.caption("kicker", c.kicker, m, 4.20, self.w)
                self.title(m, 4.88 if c.kicker else 4.43, 6.70, 1.64, 41, lines=2)
                self.text(
                    "subtitle",
                    c.subtitle,
                    m + 7.08,
                    4.92 if c.kicker else 4.62,
                    self.w - 7.08,
                    1.75,
                    18,
                    lines=4,
                    ink=t.secondary,
                )
        elif key == "split":
            self.image(0, 0, 5.65, H)
            x = 6.44
            self.caption("kicker", c.kicker, x, 1.27, 5.96)
            self.title(x, 2.03, 6.05, 1.97, 46, lines=2)
            self.text("subtitle", c.subtitle, x, 4.22, 5.98, 2.29, 19, lines=5, ink=t.secondary)
            self.note_x = x
            self.note_width = 6.12
        else:
            self.image(0, 0, W, H)
            dark = mix(t.accent, "#040914", 0.93)
            self.paint(0, 0, W, H, dark, opacity=0.24)
            self.paint(0, 0, W, H, dark, opacity=0.91, fade="bottom")
            self.text(
                "kicker",
                c.kicker,
                m,
                2.30,
                self.w,
                0.51,
                17,
                bold=True,
                ink="#FFFFFF",
                align="center",
            )
            self.title(m, 3.02, self.w, 1.82, 80, ink="#FFFFFF", align="center")
            self.text(
                "subtitle",
                c.subtitle,
                m,
                5.20,
                self.w,
                1.39,
                24,
                ink="#FFFFFF",
                align="center",
                lines=3,
            )
            self.note_color = "#FFFFFF"

    def statement(self, d):
        t, c, m = self.t, self.c, self.m
        center = d == "keynote"
        align = "center" if center else "left"
        self.text(
            "number",
            c.number,
            m,
            0.7,
            self.w,
            1.25,
            60,
            face=t.number_font,
            ink=t.accent,
            align=align,
        )
        self.text("kicker", c.kicker, m, 1, self.w, 0.55, 18, ink=t.accent, align=align)
        self.title(m, 2.1, self.w, 2.54, 66 if center else 54, lines=2, align=align)
        self.text(
            "subtitle", c.subtitle, m, 4.98, self.w, 1.38, 21, lines=3, align=align, ink=t.secondary
        )

    def metrics(self, d):
        self.header(d)
        t, c, m = self.t, self.c, self.m
        n = len(c.items)
        col = self.w / n
        for i, item in enumerate(c.items):
            x = m + i * col
            if d == "briefing":
                pitch = 4.54 / n
                y = 1.95 + i * pitch
                if i:
                    self.paint(m, y - 0.16, self.w, 0.012, t.neutral_bar)
                self.text(f"h{i}", item.heading, m, y + 0.23, 2.88, 0.76, 20, bold=True)
                self.text(
                    f"v{i}",
                    item.value,
                    m + 3,
                    y,
                    3.59,
                    1.09,
                    41,
                    ink=t.accent,
                    face=t.number_font,
                    bold=True,
                )
                self.text(
                    f"b{i}",
                    item.body,
                    m + 6.8,
                    y + 0.15,
                    self.w - 6.8,
                    0.97,
                    17,
                    lines=2,
                    ink=t.secondary,
                )
                continue
            w = col - 0.24
            if d == "journal":
                y = 2.07 + i * 0.47
                self.text(f"v{i}", item.value, x, y, w, 1.28, 53, ink=t.accent, face=t.number_font)
                self.text(f"h{i}", item.heading, x, y + 1.54, w, 0.68, 22, bold=True)
                self.text(f"b{i}", item.body, x, y + 2.39, w, 1.27, 16, lines=3, ink=t.secondary)
            else:
                self.text(
                    f"h{i}", item.heading, x, 2.45, w, 0.62, 20, align="center", ink=t.secondary
                )
                self.text(
                    f"v{i}",
                    item.value,
                    x,
                    3.32,
                    w,
                    1.39,
                    60,
                    align="center",
                    face=t.number_font,
                    bold=True,
                    ink=t.accent,
                )
                self.text(
                    f"b{i}",
                    item.body,
                    x,
                    5.06,
                    w,
                    1.19,
                    17,
                    lines=3,
                    align="center",
                    ink=t.secondary,
                )

    def sequence(self, d, key):
        self.header(d)
        t, c, m = self.t, self.c, self.m
        n = len(c.items)
        col = self.w / n
        if d == "keynote" and key == "steps":
            self.paint(m + col / 2, 2.87, self.w - col, 0.028, t.neutral_bar)
        for i, item in enumerate(c.items):
            x = m + i * col
            if d == "briefing" or key == "agenda":
                h = 4.78 / n
                y = 1.94 + i * h
                self.text(
                    f"n{i}",
                    f"{i + 1:02}",
                    m,
                    y,
                    0.85,
                    0.83,
                    26,
                    face=t.number_font,
                    bold=True,
                    ink=t.accent,
                )
                self.text(
                    f"h{i}",
                    item.heading,
                    m + 1.12,
                    y + 0.02,
                    3.33 if item.body else self.w - 1.19,
                    h - 0.12,
                    21,
                    bold=True,
                    lines=2,
                )
                self.text(
                    f"b{i}",
                    item.body,
                    m + 4.64,
                    y + 0.03,
                    self.w - 4.64,
                    h - 0.16,
                    18,
                    lines=3,
                    ink=t.secondary,
                )
                if i < n - 1:
                    self.paint(m, y + h - 0.085, self.w, 0.012, t.neutral_bar)
            elif d == "journal":
                self.text(
                    f"n{i}",
                    f"{i + 1:02}",
                    x,
                    2.07,
                    col - 0.22,
                    1.31,
                    57,
                    face=t.number_font,
                    ink=t.accent,
                )
                self.text(f"h{i}", item.heading, x, 3.80, col - 0.27, 0.93, 21, bold=True, lines=2)
                self.text(
                    f"b{i}", item.body, x, 4.92, col - 0.31, 1.83, 17, lines=5, ink=t.secondary
                )
            else:
                if key == "steps":
                    self.paint(x + col / 2 - 0.56, 2.23, 1.12, 1.27, t.background)
                self.text(
                    f"n{i}",
                    f"{i + 1:02}",
                    x,
                    2.37,
                    col,
                    1.03,
                    39,
                    face=t.number_font,
                    align="center",
                    ink=t.accent,
                )
                self.text(
                    f"h{i}",
                    item.heading,
                    x + 0.1,
                    3.92,
                    col - 0.2,
                    0.77,
                    22,
                    bold=True,
                    align="center",
                )
                self.text(
                    f"b{i}",
                    item.body,
                    x + 0.11,
                    4.82,
                    col - 0.22,
                    1.70,
                    17,
                    lines=4,
                    align="center",
                    ink=t.secondary,
                )

    def compare(self, d):
        t, c, m = self.t, self.c, self.m
        if d == "briefing":
            self.header(d)
            for i, item in enumerate(c.items):
                y = 2.08 + 2.24 * i
                self.paint(m, y, 3.38, 1.77, t.accent if i == 0 else t.foreground)
                self.text(
                    f"h{i}",
                    item.heading,
                    m + 0.25,
                    y + 0.52,
                    2.9,
                    0.84,
                    20,
                    bold=True,
                    ink=t.on_accent if i == 0 else t.background,
                    align="center",
                )
                self.text(f"b{i}", item.body, m + 3.95, y + 0.18, self.w - 4.06, 1.56, 19, lines=4)
        elif d == "journal":
            self.title(m, 1.69, 4.3, 3.87, 52, lines=3)
            for i, item in enumerate(c.items):
                y = 1.24 + 2.71 * i
                self.text(f"h{i}", item.heading, 5.96, y, 6.35, 0.79, 24, bold=True, ink=t.accent)
                self.text(f"b{i}", item.body, 5.96, y + 0.93, 6.35, 1.61, 18, lines=4)
        else:
            self.header(d)
            for i, item in enumerate(c.items):
                x = m + i * self.w / 2
                w = self.w / 2 - 0.41
                self.text(
                    f"h{i}",
                    item.heading,
                    x,
                    2.48,
                    w,
                    1.11,
                    32,
                    bold=True,
                    ink=t.accent if i == 1 else t.foreground,
                )
                self.text(f"b{i}", item.body, x, 4.05, w, 2.29, 20, lines=5, ink=t.secondary)

    def layout(self, kind, values, labels, peak=None):
        peak = peak or max(max(row) for row in values)
        if peak <= 0:
            raise ValueError("图表需要正数")
        layout = self.lab.call(
            "echarts", "ecLayout", {"kind": kind, "values": values, "labels": labels, "peak": peak}
        )
        if len(layout) != len(values):
            raise ValueError("系列数量不符")
        for col, raw in zip(layout, values, strict=True):
            if len(col) != len(raw):
                raise ValueError("图形缺失")
            for rect, value in zip(col, raw, strict=True):
                if None in rect:
                    raise ValueError("坐标缺失")
                a, b, w, h = rect
                if kind == "donut":
                    ratio = (b - a) / tau
                else:
                    ratio = w if kind in ("bars", "horizontal", "pair") else h
                    if min(a, b, w, h) < -1e-6 or max(a + w, b + h) > 1.00001:
                        raise ValueError("图表超出绘图区")
                if not isclose(ratio, value / peak, abs_tol=0.00001):
                    raise ValueError("图形和数据比例不一致")
        return layout

    def chart(self, d, kind):
        from .open_design import vector

        t, c, m = self.t, self.c, self.m
        self.header(d)
        s = c.charts[0]
        values = [v.value for v in s.points]
        labels = [v.label for v in s.points]
        n = len(values)
        total = sum(values)
        primary = max(values)
        cap = s.heading + "（" + c.unit + "）"
        if kind == "donut":
            arcs = self.layout(kind, [values], labels, total)[0]
            cx, cy = 3.23, 4.09
            colors = [mix(t.accent, t.background, i * 0.63 / (n - 1)) for i in range(n)]
            for i, (a, b, r0, r1) in enumerate(arcs):

                def ring(pos, r):
                    return (cx + r * cos(pos), cy + r * sin(pos))

                angles = [a + (b - a) * j / 65 for j in range(66)]
                pts = [ring(pos, 2.06) for pos in angles] + [
                    ring(pos, 2.06 * r0 / r1) for pos in reversed(angles)
                ]
                vector(self, pts, colors[i])
            self.text(
                "share",
                f"{100 * primary / total:.0f}%",
                cx - 1.09,
                cy - 0.64,
                2.18,
                0.91,
                37,
                face=t.number_font,
                ink=t.accent,
                align="center",
                bold=True,
            )
            self.text(
                "peaklabel",
                labels[values.index(primary)],
                cx - 0.97,
                cy + 0.33,
                1.94,
                0.50,
                15,
                align="center",
            )
            self.caption("caption", cap, 6.17, 1.95, 6.38, ink=t.secondary)
            for i, (label, v) in enumerate(zip(labels, values, strict=True)):
                y = 2.61 + i * 2.05 / n
                self.paint(6.17, y + 0.12, 0.14, 0.14, colors[i])
                self.text(f"l{i}", label, 6.58, y, 2.95, 0.51, 17)
                self.text(
                    f"v{i}",
                    fmt(v),
                    9.70,
                    y - 0.03,
                    1.92,
                    0.50,
                    19,
                    face=t.number_font,
                    bold=True,
                    align="right",
                )
            self.text("subtitle", c.subtitle, 6.17, 4.98, 6.10, 1.73, 18, ink=t.secondary, lines=4)
        elif kind == "bars":
            rects = self.layout("horizontal", [values], labels)[0]
            self.caption("caption", cap, m, 1.93, 6.98, t.secondary)
            for i, (_, y, w, h) in enumerate(rects):
                top = 2.68 + y * 3.56
                hh = h * 3.56
                if w > 0:
                    self.paint(
                        m + 1.67,
                        top,
                        4.24 * w,
                        hh,
                        t.accent if values[i] == primary else t.neutral_bar,
                    )
                self.text(f"l{i}", labels[i], m, top + hh / 2 - 0.207, 1.59, 0.52, 16)
                self.text(
                    f"v{i}",
                    fmt(values[i]),
                    m + 1.85 + 4.24 * w,
                    top + hh / 2 - 0.29,
                    1.14,
                    0.62,
                    21,
                    bold=True,
                    face=t.number_font,
                )
            self.paint(8.14, 2.15, 0.016, 4.16, t.neutral_bar)
            self.text("subtitle", c.subtitle, 8.61, 2.52, 4.0, 3.89, 22, lines=8)
        else:
            rects = self.layout("vertical", [values], labels)[0]
            self.caption("caption", cap, 5.85, 1.95, 6.13, ink=t.secondary)
            self.text("subtitle", c.subtitle, m, 2.67, 4.03, 3.79, 24, lines=8, face=t.title_font)
            w = W - m - 5.85
            self.paint(5.85, 5.95, w, 0.012, t.neutral_bar)
            for i, (x, y, dx, dy) in enumerate(rects):
                if dy > 0:
                    self.paint(
                        5.85 + x * w,
                        3.26 + y * 2.69,
                        dx * w,
                        dy * 2.69,
                        t.accent if values[i] == primary else t.neutral_bar,
                    )
                start = 5.85 + w * i / n
                self.text(
                    f"v{i}",
                    fmt(values[i]),
                    start,
                    2.59 + y * 2.69,
                    w / n,
                    0.63,
                    26,
                    bold=True,
                    align="center",
                    face=t.number_font,
                )
                self.text(f"l{i}", labels[i], start, 6.10, w / n, 0.50, 16, align="center")

    def dual(self, d, kind):
        t, c, m = self.t, self.c, self.m
        self.header(d)
        series = c.charts
        names = [s.heading for s in series]
        labels = [v.label for v in series[0].points]
        n = len(labels)
        values = [[v.value for v in s.points] for s in series]
        if kind == "pair":
            rects = self.layout("pair", values, labels)
            self.caption("unit", c.unit, m, 1.98, 1.41, t.secondary)
            for j, name in enumerate(names):
                start = m + 2.04 + j * 4.8
                color = t.neutral_bar if j == 0 else t.accent
                self.paint(start, 2.10, 0.21, 0.19, color)
                self.caption(f"series{j}", name, start + 0.36, 1.96, 4.21, t.foreground)
                for i, (x, y, w, h) in enumerate(rects[j]):
                    top = 2.64 + 3.9 * y
                    if w > 0:
                        self.paint(m + 1.94 + x * 8.58, top, w * 8.58, h * 3.9, color)
                    self.text(
                        f"v{j}_{i}",
                        fmt(values[j][i]),
                        m + 2.08 + w * 8.58,
                        top + h * 1.95 - 0.185,
                        1.31,
                        0.373,
                        16,
                        bold=True,
                        face=t.number_font,
                    )
            for i, label in enumerate(labels):
                self.text(f"l{i}", label, m, 2.64 + (i + 0.5) * 3.9 / n - 0.23, 1.81, 0.50, 17)
            return
        exact = [[Decimal(str(v)) for v in row] for row in values]
        totals = [sum(row) for row in exact]
        if kind == "bridge":
            changes = [b - a for a, b in zip(*exact, strict=True)]
            incoming = [totals[0] + sum(changes[:i]) for i in range(n)]
            bases = (
                [0] + [float(min(a, a + b)) for a, b in zip(incoming, changes, strict=True)] + [0]
            )
            sizes = [float(totals[0])] + [float(abs(v)) for v in changes] + [float(totals[1])]
            peak = max(a + b for a, b in zip(bases, sizes, strict=True))
            if totals[0] + sum(changes) != totals[1]:
                raise ValueError("分项变化与总量不符")
            names = [names[0], *labels, names[1]]
            rects = self.layout("bridge", [bases, sizes], names, peak)[1]
            self.caption("unit", c.unit, W - m - 2.52, 1.74, 2.5, t.secondary)
            for i, (x, y, w, h) in enumerate(rects):
                center = m + (x + w / 2) * self.w
                width = self.w / len(names)
                left = center - width / 2
                metric = fmt(sizes[i])
                if 0 < i <= n:
                    change = changes[i - 1]
                    metric = ("+" if change > 0 else "") + fmt(change)
                    value = fmt(values[0][i - 1]) + " → " + fmt(values[1][i - 1])
                    self.text(
                        f"pair{i}",
                        value,
                        left,
                        6.21,
                        width,
                        0.47,
                        16,
                        face=t.number_font,
                        align="center",
                        ink=t.secondary,
                    )
                if h > 0:
                    self.paint(
                        m + x * self.w,
                        2.97 + y * 2.49,
                        w * self.w,
                        h * 2.49,
                        t.foreground
                        if i == 0
                        else t.accent
                        if i == n + 1 or changes[i - 1] < 0
                        else t.neutral_bar,
                    )
                self.text(
                    f"v{i}",
                    metric,
                    left,
                    2.97 + y * 2.49 - 0.61,
                    width,
                    0.58,
                    22,
                    bold=True,
                    align="center",
                    face=t.number_font,
                )
                self.text(
                    f"l{i}",
                    names[i],
                    left + 0.04,
                    5.63,
                    width - 0.08,
                    0.49,
                    17,
                    align="center",
                    bold=True,
                )
                if i < n + 1:
                    level = float(incoming[i]) if i < n else float(totals[1])
                    start = x + w if h > 0 else x
                    gap = rects[i + 1][0] - start
                    self.paint(
                        m + start * self.w,
                        5.46 - 2.49 * level / peak,
                        gap * self.w,
                        0.014,
                        t.neutral_bar,
                    )
            return
        # Stacked totals and a compact paired-value key. Row labels never depend on fill contrast.
        peak = float(max(totals))
        rects = self.layout("stack", [list(v) for v in zip(*values, strict=True)], names, peak)
        for j, source in enumerate(names):
            self.text(
                f"total{j}",
                fmt(totals[j]),
                m + 3.13 * j,
                1.91 + 3.35 * (1 - float(totals[j]) / peak),
                3.13,
                0.58,
                24,
                bold=True,
                align="center",
                face=t.number_font,
            )
            self.text(f"series{j}", source, m + 3.13 * j, 6.10, 3.13, 0.51, 17, align="center")
            self.text(
                f"col{j}",
                source,
                9.72 + j * 1.55,
                2.37,
                1.44,
                0.52,
                17,
                align="right",
                ink=t.secondary,
            )
        self.caption("unit", c.unit, 7.46, 2.37, 1.99, t.secondary)
        for i, group in enumerate(rects):
            color = mix(t.accent, t.background, 0.62 * i / max(1, n - 1))
            y = 3.19 + i * 3.05 / n
            self.paint(7.47, y + 0.13, 0.16, 0.16, color)
            self.text(f"l{i}", labels[i], 7.88, y, 1.78, 0.51, 17)
            for j, (x, top, w, h) in enumerate(group):
                if h > 0:
                    self.paint(m + 6.26 * x, 2.53 + 3.35 * top, w * 6.26, h * 3.35, color)
                self.text(
                    f"v{i}_{j}",
                    fmt(values[j][i]),
                    9.72 + j * 1.55,
                    y,
                    1.44,
                    0.53,
                    19,
                    bold=True,
                    face=t.number_font,
                    align="right",
                )


def build(key, row, mode, t, lab, trial, number, total):
    d, kind = mode.split("-", 1)
    p = Spread(row.content, t, row.placement, row.subject)
    p.lab = lab
    p.note_x = t.margin
    p.note_width = p.w - 1.45
    p.note_color = t.secondary
    trial.source = "Agentic Presentation / " + PROFILES[d]
    if key in ("chart", "dual"):
        trial.source = "apache/echarts@6.1.0/" + kind
        if key == "chart":
            p.chart(d, kind)
        else:
            p.dual(d, kind)
    elif key in ("cover", "closing", "split"):
        p.photo_story(d, key)
    elif key == "kpi":
        p.metrics(d)
    elif key in ("steps", "cards", "agenda"):
        p.sequence(d, key)
    elif key == "compare":
        p.compare(d)
    else:
        p.statement(d)
    if key not in ("cover", "closing", "split"):
        p.folio(number, total)
    p.text("source", row.source_note, p.note_x, 6.96, p.note_width, 0.37, 13, ink=p.note_color)
    trial.reasons.append(note(mode))
    trial.native_shapes = sum(layer["kind"] == "rect" for layer in p.layers)
    underlays(p.layers)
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
