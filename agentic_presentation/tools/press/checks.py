"""Check the actual endpoints of native marks rather than just their numeric labels."""

from math import atan2, hypot, tau

from ..finance import D, audit_graph, fmt, pct, signed, verified_parts


def validate(variant, row, plan, texts):
    c = row.content
    mode = variant.removeprefix("press-").removesuffix("-tint")
    g = {r.id: r for r in plan.canvas.layers}
    errors = []

    def test(cond, code):
        if not cond:
            errors.append(code)

    def near(a, b):
        return abs(a - b) < 0.003

    if mode == "pulse":
        a, b = c.charts
        d = [D(q.value) - D(p.value) for p, q in zip(a.points, b.points, strict=True)]
        lo, hi = min(0, *d), max(0, *d)
        if hi == lo:
            return ["差额没有可用标尺"]
        scale = 1.95 / float(hi - lo)
        y0 = 2.36 + float(hi) * scale
        axis = g.get("origin")
        test(axis and near(axis.y + axis.height / 2, y0), "零线")
        test(sum(k.startswith("delta") for k in g) == sum(v != 0 for v in d), "差额柱数")
        for i, v in enumerate(d):
            bar = g.get(f"delta{i}")
            mid = 2.61 + (i + 0.5) * (12.67333 - 2.61) / len(d)
            if not v:
                test(bar is None, "零值柱")
            else:
                test(
                    bar
                    and near(bar.x + bar.width / 2, mid)
                    and near(bar.y, y0 - max(float(v), 0) * scale)
                    and near(bar.height, abs(float(v)) * scale),
                    "差额方向与比例",
                )
            test(texts.get(f"diff{i}") == signed(v), "差额标签")
            for key in (f"l{i}", f"diff{i}", f"v0_{i}", f"v1_{i}"):
                r = g.get(key)
                test(r and near(r.x + r.width / 2, mid), "列与标签对齐")
    if mode == "milestones":
        line = g.get("connector")
        for i in range(len(c.items)):
            r = g.get(f"station{i}")
            x = 0.66 + (i + 0.5) * 12.01333 / len(c.items)
            test(
                line
                and r
                and near(r.x + r.width / 2, x)
                and near(r.y + r.height / 2, line.y + line.height / 2),
                "节点位置",
            )
            if i in (0, len(c.items) - 1):
                test(line and near(line.x + (line.width if i else 0), x), "连线端点")
    if mode in ("variance", "balance"):
        if mode == "balance":
            t = c.table
            diff = [D(r[3]) - D(r[2]) for r in t.rows]
            for j in range(1, 4):
                test(texts.get(f"sum{j}") == fmt(sum(D(r[j]) for r in t.rows)), "合计列")
            test(texts.get("net") == signed(sum(diff)), "差额合计")
        else:
            a, b = c.charts
            diff = [D(q.value) - D(p.value) for p, q in zip(a.points, b.points, strict=True)]
        floor, ceil = min(0, *diff), max(0, *diff)
        if floor == ceil:
            return ["差额没有可用标尺"]

        def position(v):
            return 7.62 + 3.07 * float((v - floor) / (ceil - floor))

        zero = position(0)
        axis = g.get("origin")
        test(axis and near(axis.x + axis.width / 2, zero), "差额原点")
        test(sum(k.startswith("variance") for k in g) == sum(v != 0 for v in diff), "差额条数")
        for i, v in enumerate(diff):
            bar = g.get(f"variance{i}")
            tag = g.get(f"diff{i}")
            name = g.get(f"l{i}" if mode == "variance" else f"r{i + 1}c0")
            test(
                tag
                and name
                and texts.get(f"diff{i}") == signed(v)
                and near(tag.y + tag.height / 2, name.y + name.height / 2)
                and (
                    bar
                    and near(bar.x, min(zero, position(v)))
                    and near(bar.x + bar.width, max(zero, position(v)))
                    and near(bar.y + bar.height / 2, name.y + name.height / 2)
                    if v
                    else bar is None
                ),
                "同行差额与正负方向",
            )
    if mode == "splitbar":
        parts = verified_parts(c, row.source_note)
        if not parts:
            return ["分项不可核算"]
        values, unit = parts
        total = sum(values)
        test(texts.get("total") == fmt(total) and texts.get("unit") == unit, "缺口总额")
        for i, v in enumerate(values):
            bar, tag, name = g.get(f"share{i}"), g.get(f"pct{i}"), g.get(f"h{i}")
            test(
                tag
                and bar
                and name
                and near(bar.x, 0.66 + 12.01333 * float(sum(values[:i]) / total))
                and near(bar.width, 12.01333 * float(v / total))
                and near(name.x, bar.x)
                and bar.x <= tag.x < tag.x + tag.width <= bar.x + bar.width
                and texts.get(f"pct{i}") == pct(v, total),
                "分段宽度与对应说明",
            )
    if mode == "budget":
        costs = [D(r[2]) for r in c.table.rows]
        import re

        if "total" in texts:
            test(
                texts.get("total") == fmt(sum(costs)) and texts.get("unit") == c.unit, "合计与单位"
            )
        else:
            test(
                re.search(
                    r"(?<![\d.,+−-])" + re.escape(fmt(sum(costs)) + c.unit), texts.get("title", "")
                ),
                "标题中的合计与单位",
            )
        for i, v in enumerate(costs):
            bar = g.get(f"portion{i}")
            cell = g.get(f"r{i + 1}c2")
            test(
                bar
                and cell
                and near(bar.x, 6.12)
                and near(bar.width, 2.02 * float(v / max(costs)))
                and near(bar.y + bar.height / 2, cell.y + cell.height / 2)
                and texts.get(f"pct{i}") == pct(v, sum(costs)),
                "项目占比或行序",
            )
    if mode == "bullet":
        a, b = c.charts
        peak = max(p.value for p in a.points + b.points)
        for i, (p, q) in enumerate(zip(a.points, b.points, strict=True)):
            lane, mark, bar = (g.get(f"{t}{i}") for t in ("lane", "tick", "amount"))
            test(
                lane
                and mark
                and bar
                and near(lane.width, 4.61)
                and near(lane.x, 2.9)
                and near(mark.x + mark.width / 2, lane.x + lane.width * p.value / peak)
                and near(bar.width, lane.width * q.value / peak)
                and near(bar.x, lane.x)
                and near(mark.y + mark.height / 2, bar.y + bar.height / 2)
                and near(lane.y + lane.height / 2, bar.y + bar.height / 2)
                and near(g[f"l{i}"].y + 0.26, bar.y + bar.height / 2)
                and texts.get(f"diff{i}") == signed(D(q.value) - D(p.value)),
                "实际值和比较标记未对齐",
            )
    if mode == "contribution":
        values = [D(x[3]) - D(x[2]) for x in c.table.rows]
        test(texts.get("net") == signed(sum(values)), "分项净差")
        span = sum(map(abs, values))
        base = 0.66 + 8.18 * float(sum(-v for v in values if v < 0) / span)
        pos = neg = base
        for i, v in enumerate(values):
            length = 8.18 * float(abs(v) / span)
            r = g.get(f"part{i}")
            x = pos if v > 0 else neg - length
            test(
                r
                and near(r.x, x)
                and near(r.width, length)
                and near(r.y, 2.62)
                and texts.get(f"name{i}") == c.table.rows[i][0]
                and texts.get(f"r{i + 1}c4") == signed(v),
                "正负差额方向与比例",
            )
            if v > 0:
                pos += length
            else:
                neg -= length
    if mode == "paired":
        a, b = c.charts
        top = max(p.value for p in a.points + b.points)
        for i, (p, q) in enumerate(zip(a.points, b.points, strict=True)):
            left, right = g.get(f"base{i}"), g.get(f"end{i}")
            bridge = g.get(f"span{i}")
            x0, x1 = [2.82 + 4.91 * t.value / top for t in (p, q)]
            test(
                left
                and right
                and bridge
                and near(left.x + left.width / 2, x0)
                and near(right.x + right.width / 2, x1)
                and near(left.y + left.height / 2, right.y + right.height / 2)
                and near(bridge.x, min(x0, x1))
                and near(bridge.width, abs(x0 - x1)),
                "双端点共用标尺",
            )
    if mode == "range":
        peak = max(float(row[4]) for row in c.table.rows)
        for i, record in enumerate(c.table.rows):
            r, m = g.get(f"range{i}"), g.get(f"median{i}")
            lo, md, hi = [3.65 + 4.16 * float(x) / peak for x in record[2:]]
            test(
                r
                and m
                and near(r.x, lo)
                and near(r.x + r.width, hi)
                and near(m.x + m.width / 2, md)
                and near(r.y + r.height / 2, m.y + m.height / 2),
                "中位数与区间",
            )
    if mode in ("tiles", "flow"):
        parts = (
            verified_parts(c, row.source_note)
            if mode == "flow"
            else ([D(r[2]) for r in c.table.rows], c.unit)
        )
        if not parts:
            return ["分项不可核算"]
        values, unit = parts
        total = sum(values)
        test(texts.get("total") == fmt(total) and texts.get("unit") == unit, "总额与单位")
        for i, v in enumerate(values):
            fraction = float(v / total)
            test(texts.get(f"pct{i}") == pct(v, total), "占比")
            if mode == "tiles":
                rect = g.get(f"tile{i}")
                test(
                    rect
                    and near(rect.width * rect.height, 5.02 * 4.2 * fraction)
                    and texts.get(f"tag{i}") == c.table.rows[i][0],
                    "面积与项目",
                )
            else:
                start, band, end = g.get(f"origin{i}"), g.get(f"link{i}"), g.get(f"out{i}")
                test(texts.get(f"amount{i}") == fmt(v) + " " + unit, "流向金额")
                test(
                    start
                    and end
                    and band
                    and band.contour
                    and len(band.contour) == 50
                    and near(start.height, (3.86 - 1.25) * fraction)
                    and near(start.height, end.height)
                    and near(band.y + band.contour[0][1] * band.height, start.y)
                    and near(band.y + band.contour[24][1] * band.height, end.y)
                    and all(
                        near(
                            (band.contour[49 - j][1] - band.contour[j][1]) * band.height, end.height
                        )
                        for j in range(25)
                    ),
                    "流带宽度",
                )
    if mode == "stream":
        return audit_graph("report-bridge", row, plan, texts)
    if mode == "growth":
        a, b = c.charts
        amounts = [D(q.value) - D(p.value) for p, q in zip(a.points, b.points, strict=True)]
        peak = max(amounts)
        total = sum(D(q.value) for q in b.points)
        for i, v in enumerate(amounts):
            r = g.get(f"increase{i}")
            width = 3.46 * float(v / peak)
            test(texts.get(f"pct{i}") == pct(b.points[i].value, total), "目标份额")
            test(
                r is None
                if width <= 0.005
                else r
                and near(r.x, 2.46)
                and near(r.width, width)
                and abs(r.y + 0.155 - g[f"l{i}"].y - 0.24) < 0.04,
                "增量对比尺",
            )
    if mode in ("funding", "shares", "reconcile", "orbit"):
        orbit = mode == "orbit"
        if mode in {"reconcile", "orbit"}:
            parts = verified_parts(c, row.source_note)
            if not parts:
                return ["缺口金额未核实"]
            values, unit = parts
        elif mode == "shares":
            values = [D(v.value) for v in c.charts[1].points]
        else:
            values = [D(r[2]) for r in c.table.rows]
        total = sum(values)
        test(texts.get("total") == fmt(total), "图心总数")
        angle = -0.25
        for i, v in enumerate(values):
            test(texts.get(f"pct{i}") == pct(v, total), "占比")
            if mode == "reconcile":
                test(texts.get(f"amount{i}") == fmt(v) + " " + unit, "分项金额")
            r = g.get(f"sector{i}")
            swatch = g.get(f"swatch{i}")
            if v == 0:
                test(r is None, "零值扇区")
                continue
            if orbit:
                test(
                    texts.get("unit") == unit and texts.get(f"b{i}") == c.items[i].body, "分项说明"
                )
                swatch = g.get(f"pct{i}")
            if (
                not r
                or not r.contour
                or not swatch
                or (swatch.color if orbit else swatch.fill) != r.fill
            ):
                return ["扇区与图例未绑定"]
            points = r.contour
            for j, (u, w) in enumerate(points):
                x, y = (
                    r.x + r.width * u - (3.03 if orbit else 2.76),
                    r.y + r.height * w - (4.24 if orbit else 4.37),
                )
                outer = j < len(points) // 2
                fraction = (j if outer else len(points) - 1 - j) / (len(points) // 2 - 1)
                target = angle + float(v / total) * fraction
                if (
                    not near(
                        hypot(x, y),
                        (2.21 if outer else 1.64) if orbit else (2.06 if outer else 1.65),
                    )
                    or abs((atan2(y, x) / tau - target + 0.5) % 1 - 0.5) > 0.00015
                ):
                    errors.append("扇区角度或半径")
                    break
            angle += float(v / total)
    if mode == "calendar":
        spans = [(int(r[2][1]), int(r[3][1])) for r in c.table.rows]
        for q in range(4):
            test(
                texts.get(f"load{q}") == str(sum(a <= q + 1 <= b for a, b in spans)) + " 项",
                "同期项目数",
            )
        for i, (a, b) in enumerate(spans):
            r = g.get(f"lane{i}")
            test(
                r
                and near(r.x, 4.32 + 1.4 * (a - 1))
                and near(r.width, 1.4 * (1 + b - a))
                and abs(r.y - g[f"v{i}x0"].y) < 0.02,
                "起止季度",
            )
    if mode == "bars":
        points = c.charts[0].points
        maximum = max(p.value for p in points)
        for i, p in enumerate(points):
            r = g.get(f"scale{i}")
            length = 4.04 * p.value / maximum
            test(
                (r is None)
                if length <= 0.005
                else (
                    r
                    and near(r.width, length)
                    and near(r.x, 7.05)
                    and abs(r.y + 0.133 - g[f"l{i}"].y - 0.22) < 0.03
                ),
                "条形数据",
            )
    if mode in ("turn", "trend"):
        if "axisZero" not in g:
            return ["缺基线"]
        a, b = c.charts
        vals = [(D(v.value), D(w.value)) for v, w in zip(a.points, b.points, strict=True)]
        ds = [y - x for x, y in vals]
        test(texts.get("net", "").replace("-", "−") == signed(sum(ds)), "净额")
        zero = g["axisZero"].y
        size = (40 / 3 - 0.66 - 6.29) / len(ds)
        for i, v in enumerate(ds):
            center = 6.29 + (i + 0.5) * size
            if mode == "turn":
                values = [(f"bar{i}", 1.86 * float(v / (max(0, *ds) - min(0, *ds) or 1)), center)]
            else:
                peak = max(max(r) for r in vals)
                values = [
                    (
                        f"column{j}_{i}",
                        2.01 * float(t / peak),
                        center + size * (-0.156 if j == 0 else 0.152),
                    )
                    for j, t in enumerate(vals[i])
                ]
            for k, length, cx in values:
                r = g.get(k)
                test(
                    r is None
                    if abs(length) <= 0.005
                    else (
                        r
                        and near(r.x + r.width / 2, cx)
                        and near(r.height, abs(length))
                        and near(r.y, zero - max(0, length))
                    ),
                    "双序列位置与数值",
                )
    return errors
