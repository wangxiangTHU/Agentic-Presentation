"""Compile anonymous page geometry into native candidates. Never imports a source object."""

import itertools
from statistics import median

from .. import distill
from ..schemas import PagePlan
from .academy import mix, underlays
from .atomic_catalog import LAYOUTS
from .finance import D, fmt, signed
from .press.board import bands
from .press.system import LEFT, LIVE, RIGHT, WHITE, Surface, W

NAMES = {
    "columns": "并列分栏",
    "rows": "纵向分组",
    "chart-split": "图表与数据并读",
    "photo-split": "图文分区",
    "title": "标题定位",
    "matrix": "分栏明细",
}


def eligible(index, key, row, intent):
    if not index or index.get("revision") != 15:
        return {}
    c = row.content
    role = distill.ALIAS.get(intent, intent)
    items = c.items or []
    if row.gallery or c.axes or c.number:
        return {}
    if c.image:
        if items or c.table or c.charts:
            return {}
        role = "photo"
        wanted = ("photo-split",)
    elif key in ("cover", "closing") and not items:
        wanted = ("title",)
    elif key == "dual" and len(c.charts or []) == 2:
        a, b = c.charts
        if (
            not c.unit
            or not 2 <= len(a.points) <= 5
            or [x.label for x in a.points] != [x.label for x in b.points]
        ):
            return {}
        wanted = ("chart-split",)
    elif key == "table" and intent == "rows" and c.table and len(c.table.rows) <= 5:
        wanted = ("columns",)
    elif key in ("kpi", "compare", "focus", "steps", "cards") and 2 <= len(items) <= 4:
        wanted = ("columns", "rows")
    else:
        return {}
    found = {}
    art = {x["ref"]: x for x in index["art"]}
    for p in index["layout"]:
        if p["role"] != role:
            continue
        for r in p.get("arrangements", []):
            kind = r["kind"]
            if kind not in wanted:
                continue
            if kind in ("columns", "rows"):
                if r["count"] != (len(c.table.headers) if c.table else len(items)):
                    continue
                if kind == "columns" and min(x[2] for x in r["boxes"]) < 15:
                    continue
                if kind == "rows" and min(x[2] for x in r["boxes"]) < 27:
                    continue
            if kind == "title" and (c.image or not 12 <= r["boxes"][0][1] <= 54):
                continue
            name = "learned-" + ("matrix" if c.table else kind)
            score = p["score"] + 3 * (p["ref"] in art) - 0.35 * abs(p["title"][1] - 11)
            if name not in found or found[name][0] < score:
                found[name] = (score, p, r, art.get(p["ref"]))
    return dict(sorted(found.items(), key=lambda z: -z[1][0])[:2])


def limit(lo, v, hi):
    return min(hi, max(lo, v))


def tracks(boxes, axis, begin, end, gutter):
    """Rescale the original axes. Preserve sizes while preventing overlap and crop."""
    start = boxes[0][axis]
    extent = boxes[-1][axis] + boxes[-1][axis + 2] - start
    if extent <= 0:
        raise ValueError("槽位范围无效")
    scale = (end - begin) / extent
    mids = [begin + (b[axis] + b[axis + 2] / 2 - start) * scale for b in boxes]
    cuts = [begin] + [(l + r) / 2 for l, r in itertools.pairwise(mids)] + [end]
    return [
        (
            l + (0 if i == 0 else gutter / 2),
            r - l - (gutter / 2 if i in (0, len(boxes) - 1) else gutter),
        )
        for i, (l, r) in enumerate(itertools.pairwise(cuts))
    ]


class Page(Surface):
    def add_header(self, role):
        self.label(
            "section",
            {
                "comparison": "数据对比",
                "argument": "行动重点",
                "sequence": "实施计划",
                "peers": "关键指标",
                "rows": "执行明细",
                "trend": "变化分析",
            }.get(role, distill.ROLES[role]),
            LEFT,
            0.25,
            2.26,
            0.4,
            15,
            self.base,
            True,
        )
        self.rule(3.18, 0.445, 7.79, self.line, 0.012)
        self.label(
            "folio",
            self.page,
            RIGHT - 1.58,
            0.25,
            1.58,
            0.4,
            14,
            self.muted,
            True,
            "right",
            num=True,
        )
        self.title(LEFT, self.ty, LIVE, 0.9, self.head_size, ink=self.ink)
        self.top = max(2.05, self.ty + 1.11)
        if self.c.subtitle:
            self.label(
                "subtitle", self.c.subtitle, LEFT, self.top - 0.06, LIVE, 0.56, 22, self.base, True
            )
            self.top += 0.8
        self.footnote()

    def leadin(self):
        x, y, w, _ = self.boxes[0]
        m = limit(0.68, x * W / 100, 1.5)
        y = limit(1.8, y * 0.075, 3.46)
        width = limit(8, w * W / 100, W - m - 0.56)
        self.bg = self.field if self.dense else self.paper
        self.dark = self.dense
        a = self.luminous if self.dark else self.base
        b = WHITE if self.dark else self.ink
        self.rule(m, y - 0.33, width, mix(a, self.bg, 0.61), 0.014)
        self.rule(m, y - 0.33, width * 0.13, a, 0.054)
        if self.c.kicker:
            self.label("kicker", self.c.kicker, m, y - 1.19, width, 0.77, 31, a, True)
        if not self.row.source_note and y + 3.24 < 7.3:
            # Keep the lower edge quiet; use the title inset as the start of the rule.
            self.rule(m, 6.72, width, mix(a, self.bg, 0.72), 0.014)
            self.rule(m, 6.72, width * 0.13, a, 0.04)
        self.title(m, y, width, 1.25, 55, ink=b)
        if self.c.subtitle:
            self.label("subtitle", self.c.subtitle, m, y + 1.57, width, 1.16, 23, b, lines=2)
        self.footnote()

    def columns(self):
        c = self.c
        values = bool(all(item.value for item in c.items))
        y = limit(self.top, self.boxes[0][1] * 0.075, 3.12 if values else 3.4)
        gap = median(r[0] - l[0] - l[2] for l, r in zip(self.boxes, self.boxes[1:]))
        groups = tracks(self.boxes, 0, LEFT, RIGHT, limit(0.28, gap * 0.1, 0.58))
        if values and self.dense:
            self.panel(0, y - 0.12, W, 1.32, self.field)
        for i, (item, (x, w)) in enumerate(zip(c.items, groups, strict=True)):
            if w < 2.25:
                raise ValueError("分栏过窄")
            if values:
                self.number(
                    f"v{i}",
                    item.value,
                    x,
                    y,
                    w,
                    1.04,
                    44 if w > 3.3 else 34,
                    self.luminous if self.dense else self.base,
                )
                if not self.dense:
                    self.rule(x, y + 1.21, w, self.line)
                    self.rule(x, y + 1.21, 0.52, self.base, 0.045)
            else:
                self.number(f"tag{i}", f"{i + 1:02}", x, y, w, 0.75, 31, self.base)
                self.rule(x, y + 0.95, w, self.line)
                self.rule(x, y + 0.95, 0.48, self.base, 0.048)
            start = y + (1.48 if values else 1.18)
            self.label(f"h{i}", item.heading, x, start, w, 0.6, 22, self.ink, True)
            self.label(
                f"b{i}",
                item.body,
                x,
                start + 0.74,
                w,
                min(1.74, 6.74 - start - 0.74),
                18,
                self.muted,
                lines=4,
            )

    def rows(self):
        items = self.c.items
        use_values = all(item.value for item in items)
        y = limit(self.top, self.boxes[0][1] * 0.075, self.top + 0.18)
        rows = tracks(self.boxes, 1, y, 6.61, 0.12)
        col = limit(2.65, self.boxes[0][2] * 0.041, 3.65)
        for i, (item, (start, h)) in enumerate(zip(items, rows, strict=True)):
            if h < 0.84:
                raise ValueError("行距不足")
            cy = start + h * 0.5
            primary = i == 0 and self.role_name == "headline" and use_values
            if primary:
                self.panel(0, start, W, h, self.field)
            else:
                self.rule(
                    LEFT, start, LIVE, self.base if not i else self.line, 0.02 if not i else 0.01
                )
            self.label(
                f"h{i}",
                item.heading,
                LEFT,
                cy - 0.3,
                col - 0.1,
                0.6,
                21,
                WHITE if primary else self.ink,
                True,
            )
            x = LEFT + col + 0.25
            if use_values:
                self.number(
                    f"v{i}",
                    item.value,
                    x,
                    cy - 0.57,
                    3.94,
                    1.14,
                    52 if primary else 27,
                    self.luminous if primary else self.base,
                )
                x += 4.22
            height = min(h - 0.16, 0.54 if len(item.body or "") < 14 else 0.95)
            self.label(
                f"b{i}",
                item.body,
                x,
                cy - height / 2,
                RIGHT - x,
                height,
                18,
                self.light if primary else self.muted,
                lines=2,
            )

    def comparison(self):
        a, b = self.c.charts
        left, width = self.boxes[0][0], self.boxes[0][2]
        split = (
            limit(6.25, (left + width + 1) * W / 100, 7.56)
            if left < 27
            else limit(6.25, (100 - left) * W / 100, 7.56)
        )
        lo = LEFT + 1.57
        hi = split - 0.37
        diff = [D(r.value) - D(l.value) for l, r in zip(a.points, b.points, strict=True)]
        maxval = max(0, *diff)
        minval = min(0, *diff)
        if maxval == minval:
            raise ValueError("没有可绘制差额")
        unit = (hi - lo) / float(maxval - minval)
        zero = lo - float(minval) * unit
        t = self.top + 0.15
        # The left bar and every value at right share a row; no decoration encodes data.
        self.panel(LEFT - 0.14, t - 0.11, LIVE + 0.28, 0.72, self.field)
        self.label("unit", self.c.unit, LEFT, t, 1.48, 0.48, 18, self.light)
        self.label("measure", b.heading + " − " + a.heading, lo, t, hi - lo, 0.48, 18, WHITE, True)
        gap = 0.14
        cw = (RIGHT - split - gap * 3) / 3
        for j, title in enumerate((a.heading, b.heading, "差额")):
            self.label(
                f"col{j}",
                title,
                split + gap + j * (cw + gap),
                t,
                cw,
                0.48,
                18,
                WHITE,
                True,
                "right",
            )
        self.rule(LEFT, t + 0.63, LIVE, self.line)
        rows = bands(len(diff), t + 0.81, 6.51, 0.085)
        self.panel(zero - 0.008, t + 0.73, 0.016, 6.57 - t - 0.73, self.muted, ident="axis")
        for i, ((top, h), l, r, v) in enumerate(zip(rows, a.points, b.points, diff, strict=True)):
            y = top + h / 2
            self.label(f"l{i}", l.label, LEFT, y - 0.3, 1.48, 0.6, 19, self.ink, True)
            color = self.negative if v < 0 else self.base
            length = abs(float(v)) * unit
            if v and length < 0.016:
                raise ValueError("柱长小于可见阈值")
            if length:
                self.panel(
                    zero - length if v < 0 else zero,
                    y - 0.165,
                    length,
                    0.33,
                    color,
                    ident=f"bar{i}",
                )
            for j, number in enumerate((fmt(l.value), fmt(r.value), signed(v))):
                k = f"v{j}_{i}" if j < 2 else f"diff{i}"
                self.label(
                    k,
                    number,
                    split + gap + j * (cw + gap),
                    y - 0.3,
                    cw,
                    0.6,
                    21 if j == 2 else 19,
                    color if j == 2 else self.ink,
                    bool(j),
                    "right",
                    num=True,
                )
        self.scale = unit

    def matrix(self):
        tab = self.c.table
        cols = tracks(self.boxes, 0, LEFT, RIGHT, 0.27)
        start = self.top + 0.12
        self.panel(LEFT, start, LIVE, 0.68, self.field)
        for j, (x, w) in enumerate(cols):
            self.label(
                f"c0x{j}", tab.headers[j], x + 0.11, start + 0.05, w - 0.21, 0.54, 18, WHITE, True
            )
        rows = bands(len(tab.rows), start + 0.78, 6.66, 0.045)
        for i, (r, (y, h)) in enumerate(zip(tab.rows, rows, strict=True), 1):
            for j, (value, (x, w)) in enumerate(zip(r, cols, strict=True)):
                self.label(
                    f"c{i}x{j}",
                    value,
                    x + 0.11,
                    y + 0.04,
                    w - 0.21,
                    h - 0.08,
                    18,
                    self.base if j == 0 else self.ink,
                    j == 0,
                    lines=2,
                )
            self.rule(LEFT, y + h, LIVE, self.line)

    def photo(self):
        a, _, w, _ = self.boxes[0]
        span = limit(4.15, w * W / 100, 7.1)
        x = LEFT if a < 30 else RIGHT - span
        tx = LEFT + span + 0.56 if a < 30 else LEFT
        width = LIVE - span - 0.56
        self.image(x, 0.52, span, 6.11)
        self.label("kicker", self.c.kicker, tx, 0.83, width, 0.63, 18, self.base, True)
        self.title(tx, 1.73, width, 1.9, 36, ink=self.ink, lines=3)
        self.rule(tx, 3.98, width * 0.15, self.base, 0.055)
        self.label("subtitle", self.c.subtitle, tx, 4.45, width, 1.76, 19, self.muted, lines=4)
        self.footnote()


def build(name, recipe, key, row, theme, trial, index, count, ctx):
    _, pattern, layout, art = recipe
    p = Page(row, theme, ctx, index, count)
    p.boxes = layout["boxes"]
    p.role_name = pattern["role"]
    p.ty = limit(0.78, pattern["title"][1] * 0.075, 1.09)
    p.head_size = limit(31, round(19 * (pattern.get("ratio_type") or 1.8)), 37)
    p.dense = bool(art and (art["color_area"] > 0.1 or art["brightness"] < 0.68))
    kind = name.removeprefix("learned-")
    if kind == "title":
        p.leadin()
    elif kind == "photo-split":
        p.photo()
    else:
        p.add_header(pattern["role"])
        {"columns": p.columns, "rows": p.rows, "chart-split": p.comparison, "matrix": p.matrix}[
            kind
        ]()
    underlays(p.layers)
    trial.source = "单页蒸馏 · " + NAMES[kind] + " · " + pattern["ref"]
    trial.reasons.append("沿用入选页的" + NAMES[kind] + "关系，重新绑定当前底稿")
    trial.native_shapes = sum(el["kind"] == "rect" for el in p.layers)
    trial.diagnostics["learned_slots"] = len(p.boxes)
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


def bars_consistent(charts, plan):
    """Verify sign, origin and one common unit against the final, repaired shapes."""
    a, b = charts
    shapes = {s.id: s for s in plan.canvas.layers if s.kind == "rect"}
    axis = shapes.get("axis")
    if not axis:
        return False
    origin = axis.x + axis.width / 2
    ratios = []
    for i, (l, r) in enumerate(zip(a.points, b.points, strict=True)):
        v = float(D(r.value) - D(l.value))
        bar = shapes.get(f"bar{i}")
        if not v:
            if bar:
                return False
            continue
        if not bar or abs((bar.x if v > 0 else bar.x + bar.width) - origin) > 0.008:
            return False
        ratios.append(bar.width / abs(v))
    return bool(ratios and min(ratios) > 0 and max(ratios) <= min(ratios) * 1.01)
