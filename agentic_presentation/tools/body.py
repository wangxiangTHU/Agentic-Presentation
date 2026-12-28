"""Visual decisions expressed as editable text, photos and native contours."""

import re
from decimal import Decimal
from math import cos, sin

from agentic_presentation.schemas import PagePlan

from .academy import mix, underlays
from .artboard import Spread, fmt
from .atomic import H, W
from .atomic_catalog import LAYOUTS
from .decisions import goal, rule_for
from .open_design import vector

# Verb/object vocabulary applies across industries. Unknowns retain ordinal markers.
ICONS = [
    ("Timer", "计时|计量|等待|时长|耗时|等候|追踪|倒计时|结算时间|时间|计次|time"),
    ("ClipboardCheck", "核对|复核|检查|清点|验收|确认|核验|审核|比对|验证|check"),
    ("DoorOpen", "开通|开放|开启|开门|通道|入场|入馆|入口|准入|启动|open"),
    ("ScanLine", "扫描|扫码|识别|过闸|scan"),
    ("Truck", "运输|发运|配送|物流|派送|到货|运输|交付|deliver"),
    ("Package", "拣货|打包|包装|出库|入库|库存|仓储|货物|装箱|stock"),
    ("Search", "调研|研究|发现|观察|检索|寻找|搜索|筛选|查找|survey"),
    ("UsersRound", "观众|用户|客流|人数|受访|访谈|招募|人员|客户|团队|user"),
    ("ChartNoAxesColumn", "分析|评估|测算|统计|占比|考核|评审|指标|跟踪|analysis"),
    ("CalendarDays", "日期|周期|计划|排期|日程|试行|周末|频次|schedule"),
    ("Database", "存储|检索|采集|数据|整合|备份|data"),
    ("MousePointerClick", "触达|选择|点击|转化|报名|预约|请求|click"),
    ("MapPin", "定位|选址|区域|门店|地点|走访|地址|location"),
    ("FileText", "登记|记录|报告|文件|汇报|清单|方案|归档|签署|report"),
    ("Lightbulb", "创意|思考|创作|想法|设计|提出|创新|idea"),
    ("BookOpen", "阅读|文献|学习|培训|课程|学习|教程|教育|learn"),
    ("Layers", "搭建|构建|组装|开发|部署|集成|协调|分层|model"),
    ("Workflow", "流程|协作|分配|处理|测试|演练|执行|运行|测试|实施|process"),
    ("Flag", "完成|目标|上线|发布|交付|总结|结束|落地|finish"),
]


def icon_for(item):
    for phrase in (item.heading, item.body or ""):
        for name, pattern in ICONS:
            if re.search(pattern, phrase, re.IGNORECASE):
                return name


def marks(p, op, **kwargs):
    return p.lab.call("decisions", "composeMarks", dict(op=op, **kwargs))


def number(p, key, text, x, y, w, h, pt, ink=None, align="left", bold=None):
    p.text(
        key,
        text,
        x,
        y,
        w,
        h,
        pt,
        ink=ink or p.t.foreground,
        face=p.t.number_font,
        bold=(p.d != "journal") if bold is None else bold,
        align=align,
    )


def dot(p, x, y, diam, color):
    p.paint(x - diam / 2, y - diam / 2, diam, diam, color, "disc")


def rowline(p, x, y, w):
    p.paint(x, y, w, 0.014, mix(p.t.background, p.t.foreground, 0.25))


def opening(p):
    if p.d == "briefing":
        p.header(p.d)
    elif p.d == "journal":
        p.title(p.m, 0.46, p.w, 0.92, 36)
        rowline(p, p.m, 1.54, p.w)
    else:
        p.title(p.m, 0.47, p.w, 1, 39, align="center")


def hero(p, value, tag):
    t, m = p.t, p.m
    if p.d == "journal":
        number(p, "hero", value, m, 1.83, 4.82, 2.32, 111, t.accent)
        p.text("mark", tag, m, 4.30, 4.62, 0.60, 18, bold=True)
        p.text("subtitle", p.c.subtitle, m, 5.08, 4.68, 1.68, 18, ink=t.secondary, lines=4)
    else:
        number(p, "hero", value, m, 1.92, 4.92, 2.15, 105, t.accent)
        p.text("mark", tag, m, 4.09, 4.8, 0.62, 18, bold=True)
        p.text("subtitle", p.c.subtitle, m, 4.91, 4.66, 1.74, 18, ink=t.secondary, lines=4)


def chart(p, kind):
    c, t, m = p.c, p.t, p.m
    opening(p)
    s = c.charts[0]
    v = [x.value for x in s.points]
    n = len(v)
    high = v.index(max(v))
    cap = s.heading + "（" + c.unit + "）"
    share = max(v) / sum(v)
    if kind == "radius":
        # D3 preserves input order. Use the same angular scale for all sectors.
        a = marks(p, "pie", values=v)
        cx, cy = 3.22, 4.15
        for k, (start, end) in enumerate(a):
            if abs((end - start) / (2 * 3.141592653589793) - v[k] / sum(v)) > 0.00001:
                raise ValueError("构成比例与角度不符")
            angles = [start + (end - start) * j / 66 for j in range(67)]
            outer = 2.25 if k == high else 2.01
            vector(
                p,
                [
                    (cx + r * sin(w), cy - r * cos(w))
                    for r, parts in [(outer, angles), (1.61, reversed(angles))]
                    for w in parts
                ],
                t.accent if k == high else mix(t.accent, t.background, 0.36 + 0.52 * k / n),
            )
        number(p, "hero", f"{share:.0%}", cx - 1.52, cy - 0.88, 3.04, 1.22, 56, t.accent, "center")
        p.text("mark", s.points[high].label, cx - 1, cy + 0.42, 2, 0.51, 17, align="center")
        x = 6.20
        p.caption("caption", cap, x, 1.94, W - m - x, t.secondary, 17)
        rows = (
            marks(p, "points", n=n, start=2.63, end=4.60)
            if n <= 4
            else marks(p, "points", n=n, start=2.57, end=4.77)
        )
        for i, pt in enumerate(s.points):
            y = rows[i]
            color = t.accent if high == i else t.foreground
            dot(
                p,
                x + 0.10,
                y + 0.22,
                0.16,
                t.accent if high == i else mix(t.accent, t.background, 0.36 + 0.52 * i / n),
            )
            p.text(f"l{i}", pt.label, x + 0.43, y, 3.34, 0.48, 17, ink=color)
            number(
                p, f"v{i}", fmt(pt.value), W - m - 1.82, y - 0.05, 1.82, 0.53, 21, color, "right"
            )
        p.text("subtitle", c.subtitle, x, 5.41, W - m - x, 1.31, 17, ink=t.secondary, lines=4)
        return
    if kind == "track":
        p.text("subtitle", c.subtitle, m, 2.32, 4.09, 3.71, 25, face=t.title_font, lines=7)
    else:
        hero(p, f"{share:.0%}", s.points[high].label)
    x = 6.16 if kind != "track" else 5.52
    w = W - m - x
    p.caption("caption", cap, x, 2.08, w, t.secondary, 18)
    spec = marks(p, "position", n=n, start=2.74, end=6.43, values=v, span=w)
    for i, point in enumerate(s.points):
        y = spec["rows"][i]
        color = t.accent if i == high else t.secondary
        p.text(f"l{i}", point.label, x, y - 0.34, w - 2.0, 0.45, 18, ink=color, bold=i == high)
        number(p, f"v{i}", fmt(point.value), x + w - 1.90, y - 0.42, 1.90, 0.55, 22, color, "right")
        h = min(0.14, spec["size"] * 0.16)
        p.paint(x, y + 0.22, w, h, mix(t.background, t.foreground, 0.12))
        if v[i] > 0:
            p.paint(x, y + 0.22, spec["lengths"][i], h, t.accent if i == high else t.neutral_bar)


def photo(p, kind):
    c, t, m = p.c, p.t, p.m
    if kind == "plate":
        p.image(m, 0.48, p.w, 3.97)
        p.caption("kicker", c.kicker, m, 4.79, 5.75, pt=16)
        p.title(m, 5.36 if c.kicker else 4.88, 6.07, 1.36, 40, lines=2)
        p.text("subtitle", c.subtitle, m + 6.4, 4.89, p.w - 6.4, 1.94, 19, ink=t.secondary, lines=4)
        return
    left = p.d != "keynote"
    if p.d == "briefing":
        p.header(p.d)
        p.image(m, 1.91, 7.01, 4.67)
        x = m + 7.53
        p.caption("kicker", c.kicker, x, 2.39, W - m - x, pt=19)
        if c.kicker:
            p.paint(x, 3.09, 0.54, 0.043, t.accent)
        p.text("subtitle", c.subtitle, x, 3.46 if c.kicker else 2.41, W - m - x, 3, 21, lines=6)
    else:
        x = W - 5.31 if left else m
        p.image(0 if left else 5.95, 0, W - 5.95, H)
        p.caption("kicker", c.kicker, x, 1.24, 4.44, pt=17)
        p.title(x, 2.02, 4.57, 1.96, 47, lines=2)
        p.paint(x, 4.24, 0.93, 0.036, t.accent)
        p.text("subtitle", c.subtitle, x, 4.66, 4.60, 2.12, 18, ink=t.secondary, lines=5)
        p.note_x = x
        p.note_width = 4.61
        p.full = True


def dual(p, kind):
    c, t, m = p.c, p.t, p.m
    opening(p)
    a, b = c.charts
    n = len(a.points)
    values = [pt.value for s in (a, b) for pt in s.points]
    diff = kind == "difference"
    if diff:
        start, end = [sum(Decimal(str(v.value)) for v in s.points) for s in (a, b)]
        delta = end - start
        text = ("+" if delta > 0 else "−" if delta < 0 else "") + fmt(abs(delta))
        p.caption("operation", b.heading + " − " + a.heading, m, 2.82, 3.72, t.secondary, 17)
        number(p, "hero", text + " " + c.unit, m, 3.54, 3.74, 1.26, 62, t.accent)
        number(p, "totals", fmt(start) + " → " + fmt(end), m, 5.10, 3.72, 0.66, 24, t.secondary)
    x = m + 4.04 if diff else m
    right = W - m
    width = right - x
    if not diff:
        p.caption("legend", c.unit, x, 2.06, 1.47, t.secondary, 16)
    colors = [t.secondary, t.accent]
    for j, label in enumerate([a.heading, b.heading]):
        cx = right - 2.92 + j * 1.53
        dot(p, cx, 2.28, 0.17, colors[j])
        if j == 0:
            dot(p, cx, 2.28, 0.095, t.background)
        p.text(f"series{j}", label, cx + 0.18, 2.05, 1.19, 0.48, 17, ink=colors[j], bold=True)
    rowline(p, x, 2.72, width)
    x0 = x + 1.55
    span = width - 5.06
    coords = marks(p, "position", n=n, start=2.95, end=6.48, values=values, span=span)
    lengths = coords["lengths"]
    if span <= 0 or max(values) <= 0:
        raise ValueError("缺少有效比较范围")
    for i, (pa, pb) in enumerate(zip(a.points, b.points, strict=True)):
        y = coords["rows"][i]
        p.text(f"l{i}", pa.label, x, y - 0.25, 1.37, 0.49, 17, bold=True)
        l, r = x0 + lengths[i], x0 + lengths[n + i]
        p.paint(x0, y - 0.009, span, 0.018, mix(t.background, t.foreground, 0.18))
        if abs(r - l) > 0.001:
            p.paint(min(r, l), y - 0.035, abs(r - l), 0.07, mix(t.accent, t.background, 0.32))
        dot(p, l, y, 0.26, t.secondary)
        dot(p, l, y, 0.196, t.background)
        dot(p, r, y, 0.136 if abs(r - l) < 0.16 else 0.20, t.accent)
        for j, v in enumerate([pa.value, pb.value]):
            number(
                p,
                f"v{j}_{i}",
                fmt(v),
                right - 3.11 + j * 1.53,
                y - 0.31,
                1.45,
                0.65,
                24,
                colors[j],
                "center",
            )
        if i + 1 < n:
            rowline(p, x, (coords["rows"][i] + coords["rows"][i + 1]) / 2, width)


def metrics(p, kind):
    c, t, m = p.c, p.t, p.m
    opening(p)
    idx = goal(c)
    if kind == "index":
        # Use equal typographic weight for unrelated indicators.
        for i, item in enumerate(c.items):
            y = 2.01 + i * 4.58 / len(c.items)
            number(p, f"v{i}", item.value, m, y, 3.77, 1.13, 47, t.accent)
            p.text(f"h{i}", item.heading, m + 4.12, y + 0.18, 2.96, 0.80, 22, bold=True, lines=2)
            p.text(
                f"b{i}",
                item.body,
                m + 7.26,
                y + 0.12,
                p.w - 7.26,
                1.12,
                18,
                ink=t.secondary,
                lines=3,
            )
            if i + 1 < len(c.items):
                rowline(p, m, y + 4.58 / len(c.items) - 0.16, p.w)
        return
    other = [i for i in range(len(c.items)) if i != idx]
    focal = c.items[idx]
    reverse = p.d == "journal"
    block = p.d == "briefing"
    if block:
        p.paint(m, 1.94, 5.78, 4.66, t.foreground)
        hi = t.background
        sub = mix(t.background, t.foreground, 0.17)
    else:
        hi = t.accent
        sub = t.secondary
    start = W - m - 5.27 if reverse else m + 0.4 if block else m
    large = 4.99 if block else 5.27 if reverse else 5.63
    side = m if reverse else m + 6.45
    width = p.w - 6.45
    p.text(f"h{idx}", focal.heading, start, 2.50, large, 0.59, 18, bold=True, ink=sub)
    number(p, f"v{idx}", focal.value, start, 3.18, large, 1.66, 78, hi)
    p.text(f"b{idx}", focal.body, start, 5.13, large, 1.12, 18, ink=sub, lines=3)
    for k, j in enumerate(other):
        item = c.items[j]
        y = 2.24 + 2.43 * k if len(other) == 2 else 3.2
        if k:
            rowline(p, side, y - 0.36, width)
        p.text(f"h{j}", item.heading, side, y + 0.14, 2.40, 0.81, 18, bold=True, lines=2)
        number(
            p, f"v{j}", item.value, side + 2.46, y - 0.07, width - 2.46, 0.98, 35, t.accent, "right"
        )
        p.text(f"b{j}", item.body, side, y + 1.03, width, 0.87, 18, ink=t.secondary, lines=2)
    if not block:
        p.paint(
            m + (p.w - 5.86 if reverse else 6.05),
            2.36,
            0.015,
            3.95,
            mix(t.foreground, t.background, 0.22),
        )


def process(p, kind, trial):
    c, t, m = p.c, p.t, p.m
    n = len(c.items)
    opening(p)
    icons = [icon_for(x) for x in c.items]
    glyphs = []
    if all(icons) and len(set(icons)) == n:
        glyphs = marks(p, "icons", names=icons)
        if sum(map(len, glyphs)) > 43:
            glyphs = []
    if glyphs:
        trial.source += " · Lucide"
        trial.diagnostics["lucide_icons"] = n
        trial.reasons.append("动作符号 " + ", ".join(icons))

    def icon(i, x, y, size, ink):
        for shape in glyphs[i]:
            vector(p, [(x + u * size / 24, y + v * size / 24) for u, v in shape], ink)

    if kind == "ledger" or p.d == "journal":
        pitch = 4.74 / n
        for i, item in enumerate(c.items):
            center = 2.00 + pitch * (i + 0.5)
            number(p, f"n{i}", f"{i + 1:02}", m, center - 0.53, 1.10, 1.06, 42, t.accent)
            if glyphs:
                icon(i, m + 1.49, center - 0.36, 0.72, t.accent)
            left = m + (2.68 if glyphs else 1.54)
            p.text(
                f"h{i}",
                item.heading,
                left,
                center - 0.34,
                m + 5.78 - left,
                0.82,
                22,
                bold=True,
                lines=2,
                face=t.title_font,
            )
            p.text(
                f"b{i}",
                item.body,
                m + 6.01,
                center - 0.34,
                p.w - 6.01,
                1.0,
                17,
                ink=t.secondary,
                lines=2,
            )
            if i + 1 < n:
                rowline(p, m, center + pitch / 2, p.w)
        return
    w = p.w / n
    centers = marks(p, "points", n=n, start=m + w / 2, end=W - m - w / 2)
    for i, item in enumerate(c.items):
        x = centers[i]
        left = x - w / 2 + 0.14
        width = w - 0.28
        if glyphs:
            icon(i, x - 0.59, 2.07, 1.18, t.accent)
        if i + 1 < n:
            p.paint(x + 0.39, 3.87, w - 0.78, 0.015, mix(t.foreground, t.background, 0.31))
            vector(p, [(x + w - 0.49, 3.80), (x + w - 0.36, 3.88), (x + w - 0.49, 3.96)], t.accent)
        if glyphs:
            number(p, f"n{i}", f"{i + 1:02}", x - 0.36, 3.63, 0.72, 0.51, 18, t.accent, "center")
        else:
            number(p, f"n{i}", f"{i + 1:02}", x - 0.85, 2.50, 1.7, 1.23, 52, t.accent, "center")
        p.text(f"h{i}", item.heading, left, 4.40, width, 0.68, 24, bold=True, align="center")
        p.text(
            f"b{i}",
            item.body,
            left,
            5.35,
            width,
            1.38,
            18,
            lines=3,
            ink=t.secondary,
            align="center",
        )


def compare(p, kind):
    c, t, m = p.c, p.t, p.m
    if kind == "fork" and p.d == "keynote":
        p.title(m, 0.70, p.w, 1.26, 48, align="center")
        xs = marks(p, "points", n=2, start=m + p.w / 4, end=W - m - p.w / 4)
        paths = marks(
            p,
            "branches",
            lines=[[[W / 2, 2.24], [x, 3.57]] for x in xs],
            weight=0.045,
            vertical=True,
        )
        for i, path in enumerate(paths):
            x = xs[i]
            vector(p, path, t.accent)
            dot(p, x, 3.57, 0.15, t.accent)
            item = c.items[i]
            w = p.w / 2 - 0.58
            p.text(
                f"h{i}",
                item.heading,
                x - w / 2,
                3.96,
                w,
                0.73,
                28,
                bold=True,
                ink=t.accent,
                align="center",
            )
            p.text(f"b{i}", item.body, x - w / 2, 5.02, w, 1.78, 19, lines=4, align="center")
        dot(p, W / 2, 2.24, 0.24, t.accent)
        dot(p, W / 2, 2.24, 0.10, t.background)
        return
    if kind == "fork":
        p.title(m, 2.18, 4.50, 2.98, 47, lines=3)
        cx = m + 4.79
        end = m + 6.13
        ys = marks(p, "points", n=2, start=2.05, end=4.72)
        paths = marks(p, "branches", lines=[[[cx, 3.64], [end, y]] for y in ys], weight=0.043)
        for i, path in enumerate(paths):
            vector(p, path, t.accent)
            dot(p, end, ys[i], 0.17, t.accent)
        dot(p, cx, 3.64, 0.24, t.accent)
        dot(p, cx, 3.64, 0.11, t.background)
        for i, item in enumerate(c.items):
            x = end + 0.32
            p.text(
                f"h{i}",
                item.heading,
                x,
                ys[i] - 0.36,
                W - m - x,
                0.75,
                26,
                bold=True,
                ink=t.accent,
                face=t.title_font,
            )
            p.text(f"b{i}", item.body, x, ys[i] + 0.53, W - m - x, 1.59, 18, lines=4)
        return
    opening(p)
    for i, item in enumerate(c.items):
        x = m + i * (p.w + 0.64) / 2
        width = (p.w - 0.64) / 2
        p.paint(x, 2.54, width, 0.045, t.accent if i else t.secondary)
        p.text(
            f"h{i}",
            item.heading,
            x,
            2.89,
            width,
            1.22,
            33,
            bold=True,
            ink=t.accent if i else t.foreground,
            face=t.title_font,
            lines=2,
        )
        p.text(f"b{i}", item.body, x, 4.46, width, 2.1, 20, lines=5)


def build(key, row, name, theme, lab, trial, i, total):
    _, d, kind = name.split("-")
    rule = rule_for(name)
    p = Spread(row.content, theme, row.placement, row.subject)
    p.lab, p.d = lab, d
    p.note_x, p.note_width, p.full = p.m, p.w - 1.52, False
    trial.source = "UI UX Pro Max · " + "/".join(rule["refs"])
    if key in ("chart", "dual", "steps") or kind == "fork":
        trial.source += " · D3"
    trial.reasons.append(rule["reason"])
    if key == "steps":
        process(p, kind, trial)
    else:
        {"chart": chart, "dual": dual, "split": photo, "kpi": metrics, "compare": compare}[key](
            p, kind
        )
    if not p.full:
        p.folio(i, total)
    p.text("source", row.source_note, p.note_x, 6.96, p.note_width, 0.37, 13, ink=theme.secondary)
    trial.native_shapes = sum(f["kind"] == "rect" for f in p.layers)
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


def preference(name, ranked, record, direction):
    # Same prior as the user-selected profile, plus bounded evidence for the fit.
    base = 19 if direction != "auto" else 12
    prior = ranked[name] / max(1, max(ranked.values()))
    rank = round(4 * prior, 2)
    # Keep original recommendations when the available typography is cramped.
    valid = record.metrics.get("tight_pairs", 0) == 0 and record.metrics.get("text_area", 1) <= 0.29
    reward = 3 if valid else -3
    if record.diagnostics.get("lucide_icons"):
        reward += 1
    record.diagnostics.update(retrieval_bonus=rank, spacing_bonus=reward)
    return base + rank + reward
