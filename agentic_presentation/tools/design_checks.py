"""Candidate checks run against the last actual Chromium paint, before deck selection."""

import re
from collections import Counter
from decimal import Decimal
from itertools import combinations, pairwise

from .artboard import fmt
from .playbook import CHECKS, abnormal_row

MEASURE = """() => Array.from(document.querySelectorAll('div')).flatMap(el=>{
 if(!el.textContent.trim())return [];
 const r=document.createRange(), walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);
 const rows=[];
 let node;
 while((node=walker.nextNode()))for(let i=0;i<node.length;i++){
   r.setStart(node,i);r.setEnd(node,i+1);
   const b=r.getBoundingClientRect();
   if(!b.width)continue;
   if(!rows.length||b.y>=rows.at(-1).b-1||b.bottom<=rows.at(-1).y+1) rows.push({x:b.x,y:b.y,r:b.right,b:b.bottom,text:''});
   const z=rows.at(-1); z.y=Math.min(z.y,b.y); z.b=Math.max(z.b,b.bottom); z.r=Math.max(z.r,b.right); z.text+=node.data[i];
 }
 return [{id:el.id,text:el.textContent,pt:parseFloat(getComputedStyle(el).fontSize)*.75,rows}];
})"""


def normalized(s):
    return re.sub(r"\s+", "", str(s)).replace("−", "-")


def d(v):
    return Decimal(str(v))


def core(row, code, variant, texts):
    """Value binding is checked before any totals. Support legacy atomic bar IDs too."""
    c = row.content
    errors = []
    visible = Counter(normalized(x) for x in texts.values())

    def require(value, key=None):
        if value is None:
            return
        n = normalized(value)
        if key is not None:
            if n != normalized(texts.get(key, "")):
                errors.append(key)
        elif visible[n]:
            visible[n] -= 1
        else:
            errors.append(str(value)[:18])

    require(c.title, "title")
    if getattr(row, "metric", None):
        require(row.metric.value, "hero")
        require(row.metric.label, "metricLabel")
    for i, it in enumerate(getattr(row, "relations", None) or []):
        require(it.heading, f"h{i}")
        require(it.body, f"b{i}")
    for v in [c.subtitle, c.kicker, c.number, row.source_note]:
        require(v)
    for i, it in enumerate(c.items or []):
        for j, (prefix, v) in enumerate(zip("hbv", [it.heading, it.body, it.value], strict=True)):
            k = f"{prefix}{i}"
            if variant == "evidence-deliveries":
                k = f"v{i + 1}x{j}"
            require(v, k if k in texts else None)
    if c.axes:
        for x in [*c.axes.rows, *c.axes.columns]:
            require(x)
    if c.charts:
        full = " ".join(texts.values())
        if c.unit not in full:
            errors.append("单位")
        for j, serie in enumerate(c.charts):
            if serie.heading not in full:
                errors.append("系列 " + serie.heading)
            for i, point in enumerate(serie.points):
                k = next((k for k in (f"l{i}", f"q{i}", f"label{i}") if k in texts), None)
                if j == 0:
                    require(point.label, k)
                if variant == "evidence-quarters":
                    k = f"v{4 * j + i}"
                elif len(c.charts) == 1:
                    k = f"v{i}"
                else:
                    k = f"v{j}_{i}"
                if k not in texts:
                    k = next(
                        (x for x in texts if x.startswith(f"bar{j}_{i}") and x.endswith("value")),
                        None,
                    )
                require(fmt(point.value), k)
                if j == 1 and f"diff{i}" in texts:
                    delta = d(point.value) - d(c.charts[0].points[i].value)
                    require(("+" if delta > 0 else "") + fmt(delta), f"diff{i}")
        if "net" in texts and len(c.charts) == 2:
            delta = sum(d(p.value) for p in c.charts[1].points) - sum(
                d(p.value) for p in c.charts[0].points
            )
            require(("+" if delta > 0 else "") + fmt(delta), "net")
    if c.table:
        t = c.table
        if c.unit and c.unit not in " ".join(texts.values()):
            errors.append("表格单位")
        for i, r in enumerate(t.rows, 1):
            for j, v in enumerate(r):
                if variant in {"evidence-schedule", "evidence-timeline", "report-calendar"}:
                    if j in (2, 3):
                        continue
                    k = f"v{i - 1}x{min(j, 2)}"
                elif variant == "evidence-quartiles":
                    k = None
                else:
                    k = next(
                        (x for x in [f"v{i}x{j}", f"c{i}x{j}", f"r{i}c{j}"] if x in texts), None
                    )
                require(v, k)
            if code == "R3" and "diff0" in texts:
                b, a = [
                    next((index for index, h in enumerate(t.headers) if h == v), None)
                    for v in ["预算", "实际"]
                ]
                if a and b:
                    delta = d(r[a].replace(",", "")) - d(r[b].replace(",", ""))
                    if normalized(texts.get(f"diff{i - 1}", "")).lstrip("+") != fmt(delta):
                        errors.append("差额" + str(i))
        if code == "P5" and "total" in texts:
            require(fmt(sum(d(r[2]) for r in t.rows)), "total")
    return errors


def chronology(c, variant, texts):
    if c.charts:
        labels = [p.label for p in c.charts[0].points]
        if all(re.fullmatch(r"Q[1-4]", s) for s in labels):
            return labels == sorted(labels)
    if c.items:
        names = [v.heading for v in c.items]
        months = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二"]

        def month(v):
            if v.endswith("月"):
                if v[:-1] in months:
                    return months.index(v[:-1]) + 1
                if v[:-1].isdigit():
                    return int(v[:-1])

        m = [month(x) for x in names]
        if None not in m:
            q = re.search(r"第([一二三四])季度|Q([1-4])", c.title)
            season = ("一二三四".index(q[1]) + 1 if q[1] else int(q[2])) if q else None
            return m == sorted(m) and all(
                1 <= x <= 12 and (not season or (x - 1) // 3 + 1 == season) for x in m
            )
    if c.table and c.table.headers[2:4] == ["开始", "结束"]:
        for i, (_, _, start, end, *_) in enumerate(c.table.rows):
            if start > end:
                return False
            if variant in {"evidence-timeline", "report-calendar"} and texts.get(f"span{i}") != (
                start if start == end else start + " – " + end
            ):
                return False
        return True
    return None


def portions(row, variant, texts):
    c = row.content
    if variant in {
        "evidence-drivers",
        "evidence-funds",
        "study-ledger",
        "report-capital",
        "report-drivers",
    }:
        values = (
            [d(p.value) for p in c.charts[1].points]
            if c.charts
            else [d(r[2]) for r in c.table.rows]
        )
        total = sum(values)
        return (
            total > 0
            and min(values) >= 0
            and all(
                texts.get(f"pct{i}")
                == fmt((v * 100 / total).quantize(d(".1"), rounding="ROUND_HALF_UP")) + "%"
                for i, v in enumerate(values)
            )
        )
    if not c.charts or not (
        variant.endswith(("-donut", "-radius", "-share", "-allocation", "-stack"))
        or "构成" in row.tags
    ):
        return None
    series = c.charts[0].points
    values = [d(pt.value) for pt in series]
    total = sum(values)
    invalid = (
        total <= 0
        or min(values) < 0
        or len({x.label for x in series}) != len(series)
        or (c.unit in {"%", "％", "百分比"} and abs(total - 100) > d(".05") * len(values))
        or bool({"重叠", "可多选", "非互斥", "多选"} & set(row.tags))
    )
    if invalid:
        return (
            False
            if variant.endswith(("-donut", "-radius", "-share", "-allocation", "-stack"))
            else None
        )
    if "pct0" in texts:
        return all(
            texts.get(f"pct{i}") == fmt(round(v * 100 / total, 1)) + "%"
            for i, v in enumerate(values)
        )
    return True


def collisions(lines):
    bad = []
    for (a, x), (b, y) in combinations(lines, 2):
        if (
            a != b
            and min(x["r"], y["r"]) - max(x["x"], y["x"]) > 2
            and min(x["b"], y["b"]) - max(x["y"], y["y"]) > 2
        ):
            bad.append(a + "/" + b)
    return bad


def breaks(elements):
    bad = []
    for e in elements:
        for r1, r2 in zip(e["rows"], e["rows"][1:]):
            a, b = r1["text"].strip(), r2["text"].strip()
            if (
                re.search(r"[（【《「“‘]$", a)
                or re.match(r"[，。！？：、；）》】”’」%％]", b)
                or (
                    re.search(r"\d$", a)
                    and re.match(
                        r"(?:万元|亿元|元|件|人|户|吨|个|家|万|年|月|天|次|公里|小时|毫秒|个百分点|kg|ms)",
                        b,
                    )
                )
            ):
                bad.append(e["id"])
    return bad


def structure(table, variant, texts, nodes):
    if variant == "report-bridge":
        # Record i is a column. All original fields must have a common center,
        # with every heading on the same baseline as the matching field.
        centers = {}
        for i in range(len(table.rows) + 1):
            for j, label in enumerate(table.headers):
                k = f"r{i}c{j}"
                rows = nodes.get(k, {}).get("rows", [])
                if len(rows) != 1 or not i and texts.get(k) != label:
                    return False
                box = rows[0]
                centers[i, j] = ((box["x"] + box["r"]) / 2, (box["y"] + box["b"]) / 2)
                if i and (
                    abs(centers[i, j][0] - centers[i, 0][0]) > 5
                    or abs(centers[i, j][1] - centers[0, j][1]) > 6
                ):
                    return False
        return all(centers[i, 0][0] < centers[i + 1, 0][0] for i in range(len(table.rows)))
    if variant in {"evidence-schedule", "evidence-timeline", "report-calendar"}:
        if not all(
            texts.get(f"h{i}") == h
            for i, h in enumerate(["项目", "负责组", "Q1", "Q2", "Q3", "Q4", "验收标准"])
        ):
            return False
        return all(all(f"v{i}x{j}" in texts for j in range(3)) for i in range(len(table.rows)))
    if not all(h in texts.values() for h in table.headers):
        return False
    for i in range(len(table.rows) + 1):
        keys = [
            next((v for v in [f"v{i}x{j}", f"r{i}c{j}", f"c{i}x{j}"] if v in texts), None)
            for j in range(len(table.headers))
        ]
        if None in keys:
            return False
        spans = [
            (nodes[k]["rows"][0]["y"], nodes[k]["rows"][-1]["b"]) for k in keys if nodes[k]["rows"]
        ]
        if len(spans) != len(keys) or max(y for y, _ in spans) > min(b for _, b in spans):
            return False
        if not i and variant != "evidence-quartiles" and [texts[k] for k in keys] != table.headers:
            return False
    return True


def shared_axes(c, variant, nodes, plan):
    a, b = c.charts
    if [x.label for x in a.points] != [x.label for x in b.points]:
        return False
    if variant == "press-pulse":
        # Orthogonal to the row lookup above the other charts. Check measured ink,
        # independently of the native-frame and numerical domain checks in V01.
        last = -1
        for i in range(len(a.points)):
            rows = [
                nodes.get(key, {}).get("rows", [])
                for key in (f"l{i}", f"v0_{i}", f"v1_{i}", f"diff{i}")
            ]
            if not all(len(r) == 1 for r in rows):
                return False
            centers = [(r[0]["x"] + r[0]["r"]) / 2 for r in rows]
            if max(centers) - min(centers) > 4 or min(centers) <= last:
                return False
            if not rows[0][0]["y"] < rows[1][0]["y"] < rows[2][0]["y"]:
                return False
            last = max(centers)
        return True
    for i in range(len(a.points)):
        if all(f"v{j}_{i}" in nodes for j in range(2)) and f"l{i}" in nodes:
            cells = [nodes[k]["rows"] for k in (f"l{i}", f"v0_{i}", f"v1_{i}")]
            if not all(cells) or max(r[0]["y"] for r in cells) - min(r[0]["y"] for r in cells) > 50:
                return False
    # Each difference is plotted on one shared scale, in raw units. Check
    # the lengths and origins actually emitted by the native renderer.
    side = "net" in nodes and "q0" in nodes
    if side:
        for i in range(len(a.points)):
            centers = []
            for key in (f"q{i}", f"diff{i}", f"v0_{i}", f"v1_{i}"):
                lines = nodes.get(key, {}).get("rows", [])
                if len(lines) != 1:
                    return False
                centers.append((lines[0]["x"] + lines[0]["r"]) / 2)
            if max(centers) - min(centers) > 4:
                return False
    if variant in {"press-turn", "press-trend"}:
        # V01 checks the shared numeric scale against actual native endpoints.
        return side
    if side or variant in {"evidence-drivers", "evidence-movement", "evidence-pressure"}:
        vertical = variant != "evidence-drivers"
        if not vertical and not nodes.get("gap", {}).get("rows"):
            return False
        values = [float(d(y.value) - d(x.value)) for x, y in zip(a.points, b.points, strict=True)]
        span = (2.22 if side else 1.44 if vertical else 2.66) / (
            max(0, *values) - min(0, *values) or 1
        )
        zero = (
            (1.88 if side else 2.96) + max(0, *values) * span
            if vertical
            else nodes["gap"]["rows"][0]["x"] / 96 - min(0, *values) * span
        )
        shapes = [r for r in plan.canvas.layers if r.kind == "rect"]
        for i, v in enumerate(values):
            if abs(v) * span <= 0.008:
                continue
            node = nodes.get(f"diff{i}")
            if not node or not node["rows"]:
                return False
            row = node["rows"][0]
            if vertical:
                ok = any(
                    abs(r.height - abs(v) * span) < 0.003
                    and abs(r.y + max(0, v) * span - zero) < 0.03
                    and r.x - 0.4 < row["x"] / 96 < r.x + r.width
                    for r in shapes
                )
            else:
                ok = any(
                    abs(r.width - abs(v) * span) < 0.003
                    and abs(r.x - min(0, v) * span - zero) < 0.04
                    and abs(r.y + 0.14 - (row["y"] + row["b"]) / 192) < 0.28
                    for r in shapes
                )
            if not ok:
                return False
    if variant == "evidence-quarters":
        series = [q.value for group in c.charts for q in group.points]
        bars = [
            r for r in plan.canvas.layers if r.kind == "rect" and abs(r.y + r.height - 5.99) < 0.002
        ]
        lengths = sorted(x * 3.12 / max(series) for x in series if x * 3.12 / max(series) > 0.01)
        if len(bars) != len(lengths) or any(
            abs(x - y) > 0.005 for x, y in zip(sorted(r.height for r in bars), lengths)
        ):
            return False
    return True


def neutral_response(table, plan):
    """No live status column. Test emphasis per column, independent of renderer ID."""
    if not plan.canvas:
        return False
    layers = {v.id: v for v in plan.canvas.layers if v.kind == "text"}
    for j in range(len(table.headers)):
        style = set()
        for i in range(1, len(table.rows) + 1):
            cell = next(
                (layers[k] for k in (f"v{i}x{j}", f"r{i}c{j}", f"c{i}x{j}") if k in layers), None
            )
            if not cell:
                return False
            style.add((cell.color, bool(cell.bold)))
        if len(style) > 1:
            return False
    return True


def cover_scale(series, nodes, plan):
    peak = max(p.value for p in series.points)
    if peak <= 0:
        return False
    bars = [
        r for r in plan.canvas.layers if r.kind == "rect" and abs(r.y + r.height - 5.54) < 0.003
    ]
    for i, q in enumerate(series.points):
        height = q.value / peak * 3.27
        label = nodes.get(f"coverL{i}", {}).get("rows", [])
        value = nodes.get(f"coverV{i}", {}).get("rows", [])
        if not label or not value:
            return False
        center = (label[0]["x"] + label[0]["r"]) / 192
        if abs(center - (value[0]["x"] + value[0]["r"]) / 192) > 0.04:
            return False
        if height > 0.008 and not any(
            abs(r.height - height) < 0.003 and abs(r.x + r.width / 2 - center) < 0.05 for r in bars
        ):
            return False
    return True


def review(row, plan, trial, code, elements, ctx=None):
    c = row.content
    variant = {"press-stream": "report-bridge", "press-calendar": "report-calendar"}.get(
        trial.variant, trial.variant
    )
    nodes = {e["id"]: e for e in elements}
    texts = {k: e["text"] for k, e in nodes.items()}
    lines = [(k, line) for k, e in nodes.items() for line in e["rows"]]
    results = {}

    def check(key, passed, detail="", unavailable="当前页没有相应内容"):
        rule = CHECKS[key]
        status = (
            "na"
            if passed is None
            else "pass"
            if passed
            else "warn"
            if rule["policy"] == "penalty"
            else "block"
        )
        results[key] = {
            "status": status,
            "owner": rule["owner"],
            "detail": unavailable
            if passed is None
            else detail
            if passed
            else detail or rule["fix"],
        }

    errors = core(row, code, variant, texts)
    if variant == "learned-chart-split":
        from .learned import bars_consistent

        if not bars_consistent(c.charts, plan):
            errors.append("差额图数值映射")
    if trial.variant.startswith("press-"):
        from .press.checks import validate

        errors.extend(validate(trial.variant, row, plan, texts))
    elif variant.startswith("report-"):
        from .finance import audit_graph

        errors.extend(audit_graph(variant, row, plan, texts))
    if variant == "industrial-readout":
        points = c.charts[0].points
        bars = {r.id: r for r in plan.canvas.layers if r.id.startswith("track")}
        expected = {f"track{i}": v.value for i, v in enumerate(points) if v.value > 0}
        if not expected or bars.keys() != expected.keys():
            errors.append("非零条形缺失或多余")
        else:
            anchor = max(expected, key=expected.get)
            base = bars[anchor]
            for k, value in expected.items():
                if (
                    abs(bars[k].x - base.x) > 0.002
                    or abs(bars[k].width - base.width * value / expected[anchor]) > 0.002
                ):
                    errors.append("条形比例或零点错误")
    cover_ok = None
    if ctx and "chartHeading" in texts and trial.layout == "cover":
        from .office_grid import quarterly

        source_series = quarterly(ctx)
        if not source_series:
            errors.append("封面季度序列存在歧义")
        else:
            series, unit = source_series
            cover_ok = cover_scale(series, nodes, plan)
            if normalized(texts["chartHeading"]) != normalized(series.heading + "/" + unit):
                errors.append("封面单位或系列")
            for i, point in enumerate(series.points):
                if (
                    texts.get(f"coverV{i}") != fmt(point.value)
                    or texts.get(f"coverL{i}") != point.label
                ):
                    errors.append(f"封面季度{i + 1}")
    check("V01", not errors, "、".join(errors[:5]) if errors else "可见原值、单位与文字逐项核对")
    portions_ok = portions(row, variant, texts)
    if trial.variant in {
        "press-funding",
        "press-reconcile",
        "press-shares",
        "press-growth",
        "press-flow",
        "press-tiles",
        "press-splitbar",
        "press-orbit",
        "press-budget",
    }:
        portions_ok = not errors
    if variant in {"study-reconcile", "study-ledger", "report-split"}:
        from .public_patterns import verified_parts

        if variant in {"study-reconcile", "report-split"}:
            split = verified_parts(c, row.source_note)
            values, unit = split or ([], None)
            portions_ok = bool(values) and all(
                normalized(texts.get(f"amount{i}", "")) == fmt(v) + normalized(unit)
                and (
                    f"segment{i}" not in texts
                    or texts[f"segment{i}"]
                    == fmt((v * 100 / sum(values)).quantize(d(".1"), rounding="ROUND_HALF_UP"))
                    + "%"
                )
                for i, v in enumerate(values)
            )
        else:
            values = [d(r[2]) for r in c.table.rows]
        pieces = sorted(
            (r for r in plan.canvas.layers if r.kind == "rect" and r.id.startswith("amountBar")),
            key=lambda r: r.id,
        )
        length = sum(r.width for r in pieces)
        positive = [(j, v) for j, v in enumerate(values) if v > 0]
        portions_ok = bool(
            portions_ok
            and len(pieces) == len(positive)
            and length > 0
            and all(
                r.id == f"amountBar{j}" and abs(r.width / length - float(v / sum(values))) < 0.001
                for r, (j, v) in zip(pieces, positive, strict=True)
            )
        )
        if variant in {"study-reconcile", "report-split"}:
            if portions_ok and min(r.width for r in pieces) >= 1.38:
                portions_ok = all(f"segment{j}" in texts for j in range(2))
            portions_ok = portions_ok and all(
                abs(a.x + a.width - b.x) < 0.005 and abs(a.y - b.y) < 0.005
                for a, b in pairwise(pieces)
            )
        else:
            for part, (j, _) in zip(pieces, positive):
                cell = nodes.get(f"pct{j}", {}).get("rows", [])
                if (
                    not cell
                    or abs(part.x - pieces[0].x) > 0.005
                    or abs((cell[0]["y"] + cell[0]["b"]) / 192 - (part.y + part.height / 2)) > 0.2
                ):
                    portions_ok = False
    check("V02", portions_ok, unavailable="没有可核算的整体构成")
    check("V03", chronology(c, variant, texts), unavailable="没有可识别的季度或月份序列")
    check(
        "V04",
        shared_axes(c, variant, nodes, plan) if c.charts and len(c.charts) == 2 else cover_ok,
        unavailable="没有两组可比数据",
    )
    overlap = collisions(lines)
    check("V05", not overlap, "、".join(overlap[:4]) if overlap else f"{len(lines)} 行实际字框")
    broken = breaks(elements)
    check("V06", not broken, "、".join(broken[:5]) if broken else "行首行尾及数字单位")
    focus = max(
        (
            e["pt"]
            for e in elements
            if e["id"] in {"title", "subtitle", "hero", "total"}
            or re.fullmatch(r"(?:amount|v)\d+", e["id"])
        ),
        default=0,
    )
    decorations = max(
        (e["pt"] for e in elements if re.fullmatch(r"folio|source|kicker|n\d+|number", e["id"])),
        default=0,
    )
    check(
        "V07",
        focus >= decorations and focus >= 21,
        f"主信息 {focus:.0f} pt，附属信息 {decorations:.0f} pt",
    )
    check(
        "V08",
        structure(c.table, variant, texts, nodes) if c.table else None,
        unavailable="没有表格",
    )
    small = [
        e["id"]
        for e in elements
        if e["pt"] < 17.95
        and e["id"] not in {"folio", "source"}
        and (len(e["text"]) >= 7 or re.match(r"b\d+|v\d+x\d+|r\d+c\d+", e["id"]))
    ]
    ordering = [
        nodes[k]["rows"][0]["y"] for k in texts if re.fullmatch("h[0-9]+", k) and nodes[k]["rows"]
    ]
    order_ok = trial.layout != "steps" or not any(y > x + 50 for y, x in pairwise(ordering))
    check(
        "V09",
        not small and order_ok and (trial.contrast_min or 0) >= 3,
        "正文不足18磅 " + "、".join(small[:5]) if small else "" if order_ok else "步骤阅读方向反转",
    )
    source = " ".join(str(v) for v in [c.model_dump(), row.source_note])
    extra = [
        k
        for k, v in texts.items()
        if re.search("导致|因为|归因于|造成|得益于", v) and v not in source
    ]
    # Direct annotation and its record must share a row or column.
    aligned = True
    for i in range(12):
        diff = nodes.get(f"diff{i}")
        target = nodes.get(f"l{i}") or nodes.get(f"q{i}") or nodes.get(f"v{i + 1}x0")
        if diff and target and diff["rows"] and target["rows"]:
            x, y = diff["rows"][0], target["rows"][0]
            aligned &= (
                min(abs(x["x"] + x["r"] - y["x"] - y["r"]), abs(x["y"] + x["b"] - y["y"] - y["b"]))
                < 65
            )
    has_note = bool(row.source_note or c.charts or extra or code in {"R5", "S5"})
    check("V10", not extra and aligned if has_note else None, unavailable="没有注释或归因")
    images = [layer for layer in plan.canvas.layers if layer.kind == "image"] if plan.canvas else []
    if getattr(row, "gallery", None):
        check(
            "V11", [plan.content.get(x.id) for x in images] == row.gallery, "逐张核对素材及图文顺序"
        )
    else:
        check(
            "V11",
            bool(images) == bool(c.image) and (not c.image or c.image in plan.content.values()),
        )
    relevant = code in {"P1", "P2", "P3", "P4", "P5", "P6", "R5", "S7"} or bool(
        re.search("预算|申请|审批|待核|实际|目标", source)
    )
    visible = " ".join(texts.values())
    honest = not any(
        token in visible and token not in source
        for token in ("已批准", "已获批", "已触发", "已完成", "已到账")
    )
    if code == "P6":
        honest &= neutral_response(c.table, plan)
    if code == "P5":
        honest &= "申请" in visible and ("尚未获批" not in source or "尚未获批" in visible)
    if code == "S7":
        anomaly = abnormal_row(c.table)
        honest &= (
            not anomaly or variant == "evidence-acceptance" or anomaly == c.table.highlight_row
        )
    if code == "R5":
        honest &= bool(re.search("待核|待查|需核对|待验证", visible))
    check(
        "V12", honest if relevant or not honest else None, unavailable="不涉及计划、审批或事实状态"
    )
    return results


def apply(row, plan, trial, code, browser, rank=False, ctx=None):
    nodes = browser.evaluate(MEASURE)
    trial.checks = review(row, plan, trial, code, nodes, ctx)
    if rank:
        from . import aesthetics

        aesthetics.evaluate(trial, nodes, row, plan, code)
    cost = 0
    for k, v in trial.checks.items():
        if v["status"] == "block":
            trial.rejected.append(k + " " + v["detail"])
        if v["status"] == "warn":
            cost += 5
            trial.reasons.append(k + " " + v["detail"])
    trial.diagnostics["review_penalty"] = cost
    trial.score -= cost
