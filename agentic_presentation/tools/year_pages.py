"""Annual layouts. All marks are native, all captions and measures remain editable."""

from decimal import Decimal

from .academy import mix
from .artboard import fmt
from .atomic import W
from .body import marks

BOTH = "annual_review annual_plan"
NOTES = {
    "year": ("年度扉页", "用年份和汇报主题建立主次，团队与数据口径放在页边。"),
    "balance": ("年度主指标", "把年度结果和比较基准放在同一视线内，次要指标靠右排列。"),
    "deliveries": ("分项成果", "文字说明放中间，输出结果按右边界对齐。"),
    "quarters": ("季度对照", "在相同零基线下比较各季的基数和结果，保留每个原数。"),
    "schedule": ("项目甘特图", "在一条季度轴上标注各项目的起止、负责人和验收标准。"),
    "allocation": ("年度目标分配", "每项在统一标尺上比较，百分比依据未取整的数据计算。"),
    "response": ("风险响应清单", "触发条件、责任人和应对动作按行对应。"),
    "mandate": ("年度行动", "结尾突出需要确认的事项和执行节点。"),
}


def choose(key, c, occasion):
    if occasion not in BOTH.split():
        return
    if key == "cover" and not c.image and (c.kicker or "").isdigit() and len(c.kicker) == 4:
        return "year"
    if key == "closing" and not c.image:
        return "mandate"
    if key == "kpi" and len(c.items) == 3:
        if any(s in c.items[0].heading for s in ["全年", "年度"]):
            return "balance"
        return "deliveries"
    if (
        key == "dual"
        and all([p.label for p in chart.points] == ["Q1", "Q2", "Q3", "Q4"] for chart in c.charts)
        and max(p.value for chart in c.charts for p in chart.points) > 0
    ):
        return "quarters"
    if key == "table":
        h = c.table.headers
        if h == ["项目", "负责组", "开始", "结束", "验收标准"] and all(
            r[2] in ("Q1", "Q2", "Q3", "Q4") and r[3] in ("Q1", "Q2", "Q3", "Q4") and r[2] <= r[3]
            for r in c.table.rows
        ):
            return "schedule"
        if h == ["触发条件", "负责人", "应对动作"]:
            return "response"
    if (
        key == "chart"
        and c.charts[0].heading in {"年度目标", "项目预算"}
        and sum(x.value for x in c.charts[0].points) > 0
    ):
        return "allocation"


def rule(p, y):
    p.paint(p.m, y, p.w, 0.014, mix(p.bg, p.t.foreground, 0.24))


def build(p, kind):
    m, w, c, t = p.m, p.w, p.c, p.t
    a, f, b, s = t.accent, t.foreground, p.bg, t.secondary

    def num(k, v, x, y, width, h, pt, ink=None, align="left"):
        p.text(k, v, x, y, width, h, pt, ink=ink or a, face=t.number_font, align=align, bold=True)

    if kind == "year":
        p.paint(0, 0, W, 5.87, a)
        p.paint(m, 1.39, w, 0.012, mix(t.on_accent, a, 0.5))
        p.text("subtitle", c.subtitle, m, 0.50, w, 0.58, 19, ink=t.on_accent, bold=True)
        num("kicker", c.kicker, m, 2.06, w, 0.93, 37, t.on_accent)
        p.title(m, 3.18, w, 1.88, 72, ink=t.on_accent)
        return
    if kind == "mandate":
        p.paint(m, 1.94, 1.06, 0.056, a)
        p.title(m, 2.39, w, 1.63, 47, lines=2, ink=a)
        p.text("subtitle", c.subtitle, m, 4.28, w, 0.96, 22, lines=2)
        return
    p.header("briefing")
    if kind == "balance":
        first = c.items[0]
        cut = w * 0.535
        p.paint(m, 2.03, cut, 4.34, a)
        p.text(
            "h0", first.heading, m + 0.36, 2.47, cut - 0.72, 0.56, 18, bold=True, ink=t.on_accent
        )
        num("v0", first.value, m + 0.33, 3.24, cut - 0.63, 1.18, 49, t.on_accent)
        p.text("b0", first.body, m + 0.37, 5.24, cut - 0.72, 0.54, 18, ink=t.on_accent)
        for i, r in enumerate(c.items[1:], 1):
            y = 2.02 + 2.38 * (i - 1)
            x = m + cut + 0.53
            z = w - cut - 0.53
            if i == 2:
                p.paint(x, 4.14, z, 0.018, t.neutral_bar)
            p.text(f"h{i}", r.heading, x, y, z, 0.44, 18, bold=True, ink=s)
            num(f"v{i}", r.value, x, y + 0.49, z, 0.83, 35, f)
            p.text(f"b{i}", r.body, x, y + 1.39, z, 0.49, 18, ink=s)
    elif kind in {"deliveries", "response"}:
        rows = [(i.heading, i.body, i.value) for i in c.items] if c.items else c.table.rows
        headers = ["工作事项", "核对依据", "实际结果"] if c.items else c.table.headers
        cuts = [0, 0.255, 0.75, 1] if c.items else [0, 0.4, 0.61, 1]
        for i, row in enumerate([headers, *rows]):
            y = 2.0 if not i else 2.38 + (i - 0.5) * 4.18 / len(rows)
            if i:
                rule(p, 2.38 + i * 4.18 / len(rows))
            for j, v in enumerate(row):
                size = 18 if not i else (29 if c.items and j == 2 else 18)
                p.text(
                    f"v{i}x{j}",
                    v,
                    m + w * cuts[j],
                    y - (0.28 if not i else min(0.52 if c.items else 0.31, 1.95 / len(rows))),
                    w * (cuts[j + 1] - cuts[j]) - 0.09,
                    0.56 if not i else min(1.04 if c.items else 0.62, 3.9 / len(rows)),
                    size,
                    lines=2 if i and j == 1 else 1,
                    bold=bool(i and j != 1),
                    align="right" if j == 2 else "left",
                    ink=s if not i else (a if j == 2 else f),
                )
    elif kind == "quarters":
        values = [v.value for chart in c.charts for v in chart.points]
        lengths = marks(p, "position", values=values, span=3.12, n=4, start=0, end=1)["lengths"]
        p.text("unit", c.unit, m, 1.81, w * 0.3, 0.43, 16, ink=s)
        for j, chart in enumerate(c.charts):
            x = m + w - 4.55 + j * 2.39
            p.paint(x, 1.91, 0.22, 0.22, a if j else t.neutral_bar)
            p.text(f"legend{j}", chart.heading, x + 0.33, 1.80, 1.81, 0.45, 16, bold=True)
        rule(p, 5.99)
        for i in range(4):
            x = m + w * (i + 0.5) / 4
            for j in range(2):
                k = 4 * j + i
                h = lengths[k]
                center = x + (0.544 if j else -0.544)
                if h > 0.01:
                    p.paint(center - 0.416, 5.99 - h, 0.832, h, a if j else t.neutral_bar)
                num(
                    f"v{k}",
                    fmt(values[k]),
                    center - 0.525,
                    5.46 - h,
                    1.05,
                    0.48,
                    17,
                    a if j else f,
                    "center",
                )
            p.text(
                f"q{i}",
                c.charts[0].points[i].label,
                x - 0.6,
                6.14,
                1.2,
                0.46,
                18,
                align="center",
                bold=True,
            )
    elif kind == "schedule":
        n = len(c.table.rows)
        col = w * 0.117
        x = m + 0.341 * w
        for j, title in enumerate(["项目", "负责组", "Q1", "Q2", "Q3", "Q4", "验收标准"]):
            start = [m, m + w * 0.19, *[x + v * col for v in range(4)], m + w * 0.82][j]
            p.text(
                f"h{j}",
                title,
                start,
                1.83,
                col if 2 <= j <= 5 else 0.145 * w,
                0.49,
                17,
                align="center" if 2 <= j <= 5 else "left",
                bold=True,
                ink=s,
            )
        for j in range(4):
            p.paint(x + j * col, 2.5, col - 0.04, 4.05, mix(b, a, 0.055 if j % 2 else 0.105))
        for i, (name, owner, start, end, deliver) in enumerate(c.table.rows):
            y = 2.5 + 4.05 * (i + 0.5) / n
            for j, (v, l, width) in enumerate(
                [(name, 0, 0.18), (owner, 0.19, 0.14), (deliver, 0.82, 0.18)]
            ):
                p.text(
                    f"v{i}x{j}",
                    v,
                    m + l * w,
                    y - 0.29,
                    width * w,
                    0.58,
                    17,
                    bold=j != 1,
                    ink=f if j != 2 else a,
                )
            left = int(start[1]) - 1
            p.paint(x + left * col + 0.05, y - 0.144, (int(end[1]) - left) * col - 0.14, 0.288, a)
    elif kind == "allocation":
        rows = c.charts[0].points
        total = sum(Decimal(str(v.value)) for v in rows)
        left = w * 0.32
        p.text("subtitle", c.subtitle, m, 4.32, left - 0.2, 1.83, 18, ink=s, lines=4)
        p.text("label", c.charts[0].heading, m, 2.24, left - 0.16, 0.56, 18, bold=True)
        num("sum", fmt(total), m, 2.92, left - 0.16, 1.16, 45)
        p.text("unit", c.unit, m, 6.29, left - 0.2, 0.42, 18, ink=s)
        for i, r in enumerate(rows):
            x = m + left + 0.35
            z = w - left - 0.35
            y = 2.10 + (i + 0.5) * 4.4 / len(rows)
            p.text(f"label{i}", r.label, x, y - 0.42, z * 0.38, 0.45, 18, bold=True)
            num(f"v{i}", fmt(r.value), x + 0.41 * z, y - 0.45, 0.28 * z, 0.5, 19, f, "right")
            share = Decimal(str(r.value)) / total
            num(
                f"pct{i}",
                fmt(round(100 * share, 1)) + "%",
                x + 0.72 * z,
                y - 0.45,
                0.28 * z,
                0.5,
                19,
                a,
                "right",
            )
            p.paint(x, y + 0.15, z, 0.125, mix(b, f, 0.11))
            if float(share) * z > 0.01:
                p.paint(x, y + 0.15, float(share) * z, 0.125, a)
