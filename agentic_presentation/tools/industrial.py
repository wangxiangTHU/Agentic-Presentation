"""Photo essays and relation diagrams. The reference profile contains only proportions."""

import json
import re
from math import sqrt
from pathlib import Path

from pydantic import Field

from agentic_presentation.schemas import PagePlan, StrictModel

from .academy import ink_color, mix, underlays
from .artboard import Spread, fmt
from .atomic import H, W
from .atomic_catalog import LAYOUTS

PROFILE = json.loads(
    (Path(__file__).parents[1] / "vendor" / "industrial.json").read_text(encoding="utf8")
)
NAMES = {
    "rail": "总指标与分步照片并排，图文逐列对应",
    "ribbon": "通栏组图，指标在上，解释在下",
    "mosaic": "两幅横图和一幅竖图构成现场总览，旁列数据",
    "bridge": "主图与标题并排，关键结果跨区排列",
    "satellite": "核心判断与三条依据左右展开",
    "orbit": "围绕共同主题，左右排列关联因素",
    "loop": "双侧分组与中心概念，等距标出关联位置",
    "columns": "同轴序号与短文，等宽分栏",
    "field": "文字分区，重点与说明逐项对齐",
    "opening": "沿主题色渐变衔接主图和标题",
    "cut": "摄影与文字按阅读轴分栏",
    "readout": "共同比例尺的条形与数值就近标注",
    "register": "等距对照表，单位单列标注，突出指定行",
    "statement": "整页大字结论，行动另起一行",
}


class Relation(StrictModel):
    heading: str = Field(min_length=1, max_length=10, pattern=r"\S")
    body: str = Field(min_length=1, max_length=22, pattern=r"\S")


class Metric(StrictModel):
    label: str = Field(min_length=1, max_length=12, pattern=r"\S")
    value: str = Field(min_length=1, max_length=9, pattern=r"\S")


def assets(row):
    return ([row.content.image] if row.content.image else []) + (row.gallery or [])


def extended(row):
    return bool(row.relations or row.gallery or row.metric)


def validate(key, row):
    if not extended(row):
        return
    c = row.content
    if row.relations:
        if (
            row.gallery
            or row.metric
            or key not in {"quote", "cover", "closing"}
            or c.image
            or c.kicker
            or not c.subtitle
            or len(c.subtitle) > 10
        ):
            raise ValueError("关联图请提供主标题、最多 10 字的共同主题与 4 至 6 组关联项")
        return
    if key not in {"cards", "steps", "kpi", "compare"} or c.image:
        raise ValueError("组图和总指标适用于并列要点、步骤、指标、双栏对照")
    if row.gallery and len(row.gallery) not in {1, len(c.items)}:
        raise ValueError("组图需要一张共同主图，或按条目顺序各提供一张图")
    if row.gallery and len(set(row.gallery)) != len(row.gallery):
        raise ValueError("组图中存在重复文件，若为共用主图仅传一次")


def options(key, row, direction):
    c = row.content
    if not extended(row) and direction != "industrial":
        return {}
    candidates = []
    if row.relations:
        candidates = ["orbit", "loop"]
    elif row.gallery:
        if len(row.gallery) == 1:
            candidates = ["bridge"]
        else:
            candidates = ["ribbon"]
            if row.metric and key != "kpi" and len(c.items) >= 3:
                candidates.insert(0, "rail")
            if key == "kpi" and len(row.gallery) == 3 and not row.metric:
                candidates.insert(0, "mosaic")
    elif key == "focus":
        candidates = ["satellite", "field"] if len(c.subtitle) <= 12 else ["field"]
    elif key in {"steps", "cards", "kpi", "compare"}:
        candidates = ["columns", "field"]
    elif key == "table":
        candidates = ["register"]
    elif c.image and key in {"cover", "split", "closing"}:
        candidates = ["cut", "opening"] if key == "split" else ["opening", "cut"]
    elif key in {"quote", "cover", "closing"}:
        candidates = ["statement"]
    elif (
        key == "chart"
        and len(c.charts[0].points) <= 6
        and all(v.value >= 0 for v in c.charts[0].points)
    ):
        candidates = ["readout"]
    return {"industrial-" + n: NAMES[n] for n in candidates}


class Board(Spread):
    def __init__(self, row, t):
        super().__init__(row.content, t, row.placement, row.subject)
        self.row = row
        self.a, self.f, self.s, self.o = t.accent, t.foreground, t.secondary, t.on_accent
        self.m = max(W * PROFILE["inner_margin"], min(0.65, t.margin))
        self.w = W - 2 * self.m
        self.deep = mix(self.a, "#061021", 0.55)
        self.pale = mix(self.bg, self.a, 0.067)
        self.line = mix(self.bg, self.f, 0.22)
        self.shadow = mix(self.a, "#132442", 0.65)
        self.paper = mix(self.bg, self.o, 0.54)
        self.points = row.relations or self.c.items or []

    def panel(
        self,
        x,
        y,
        w,
        h,
        fill,
        *,
        stops=None,
        angle=0,
        shape="rect",
        raised=False,
        radius=0,
        ident=None,
    ):
        mat = {
            "geometry": shape,
            "stops": stops,
            "angle": angle,
            "shadow": self.shadow if raised else None,
        }
        self.box(
            ident or "surface" + str(len(self.layers)),
            "rect",
            x,
            y,
            w,
            h,
            fill=fill,
            material=mat,
            radius=radius,
        )

    def canvas(self):
        self.panel(
            0, 0, W, H, self.bg, stops=[(0, self.bg), (0.52, self.bg), (1, self.pale)], angle=55
        )

    def txt(self, k, v, x, y, w, h, pt=18, col=None, b=False, lines=1, align="left", number=False):
        self.text(
            k,
            v,
            x,
            y,
            w,
            h,
            pt,
            ink=col or self.f,
            bold=b,
            lines=lines,
            align=align,
            face=self.t.number_font if number else self.t.body_font,
        )

    def rule(self, x, y, w, col=None, h=0.016):
        self.paint(x, y, w, h, col or self.line)

    def disc(self, cx, cy, d, color, **kw):
        self.panel(cx - d / 2, cy - d / 2, d, d, color, shape="ellipse", **kw)

    def ring(self, cx, cy, d):
        self.panel(cx - d / 2, cy - d / 2, d, d, mix(self.bg, self.a, 0.42), shape="orbit")

    def mark(self, index, count, light=False):
        m = self.m
        color = "#FFFFFF" if light else self.s
        if light and self.row.gallery:
            self.panel(W - m - 1.32, 0.22, 1.48, 0.48, self.deep, radius=0.1)
        self.txt(
            "folio",
            f"{index:02}    /    {count:02}",
            W - m - 1.2,
            0.30,
            1.2,
            0.34,
            14,
            color,
            True,
            align="right",
            number=True,
        )
        self.txt("source", self.row.source_note, m, 6.98, self.w, 0.38, 13, color)

    def top(self, with_metric=False, center=False):
        m, w = self.m, self.w
        self.rule(m, 0.435, 0.52, self.a, 0.068)
        self.rule(m + 0.60, 0.435, w - 2, self.line, 0.012)
        self.title(
            m,
            0.79,
            w - (3.8 if with_metric else 0),
            1.04,
            33,
            align="center" if center else "left",
            lines=2,
        )
        if with_metric:
            self.stat(W - m - 3.55, 0.66, 3.55, False)

    def emphasize(self, mode):
        # Only style a substring already present. Keep a single editable text frame.
        value = self.c.title
        amount = re.search(
            r"(?:\d+(?:\.\d+)?\s*(?:小时|天|分钟|个|人|万元|%|家|笔)|[一二两三四五六七八九十]+(?:小时|周|天|次|个环节|项调整|段等待|方))",
            value,
        )
        phrase = re.match(r"[^，。？！、：]{2,9}(?=[，：])", value)
        hit = amount or phrase
        if hit and len(value) > len(hit.group()) + 1:
            tone = mix(self.a, "#FFFFFF", 0.63) if mode in {"opening", "statement"} else self.a
            title = next(v for v in self.layers if v["id"] == "title")
            title["emphasis"] = (hit.group(), tone)

    def stat(self, x, y, w, vertical):
        a = self.row.metric
        self.txt(
            "hero",
            a.value,
            x,
            y,
            w,
            1.03 if vertical else 0.82,
            50 if vertical else 44,
            self.o if vertical else self.a,
            True,
            align="left" if vertical else "right",
            number=True,
        )
        self.txt(
            "metricLabel",
            a.label,
            x,
            y + 1.08 if vertical else y + 0.87,
            w,
            1.25 if vertical else 0.49,
            18,
            self.o if vertical else self.s,
            lines=3 if vertical else 1,
            align="left" if vertical else "right",
        )

    def asset(self, j, x, y, w, h):
        k = f"photo{j}"
        self.box(k, "image", x, y, w, h, fit="cover")
        self.values[k] = self.row.gallery[j]

    def sphere(self, x, y, d, caption):
        a = ink_color(self.a, "#FFFFFF")
        start = mix(a, "#051731", 0.77)
        mid = mix(a, "#071b38", 0.52)
        end = mix(a, "#ffffff", 0.94)
        self.disc(
            x,
            y,
            d,
            a,
            stops=[
                (0, start),
                (0.30, mid),
                (0.50, mix(mid, a, 0.28)),
                (0.72, mix(a, "#ffffff", 0.39)),
                (1, end),
            ],
            angle=315,
            raised=True,
            ident="core",
        )
        self.layers[-1]["material"]["radial"] = True
        self.txt(
            "subtitle",
            caption,
            x - d * 0.36,
            y - 0.24 if len(caption) <= int(d * 0.72 * 72 / 28) else y - 0.45,
            d * 0.72,
            1.17,
            28,
            "#FFFFFF",
            True,
            2,
            "center",
        )

    def relation(self, mode):
        self.top(center=True)
        x, y = W / 2, 4.26
        orbit = mode == "orbit"
        d = min(4.1, H * PROFILE["orbit_diameter"]) if orbit else H * PROFILE["loop_diameter"]
        r = 2.31 if orbit else 2.06
        self.ring(x, y, 2 * r)
        if not orbit:
            self.disc(x, y, d + 0.52, self.pale, raised=True)
            self.ring(x, y, d + 0.82)
        self.sphere(x, y, d, self.c.subtitle)
        left = (len(self.points) + 1) // 2
        for i, it in enumerate(self.points):
            side = 1 if i >= left else -1
            n = left if side < 0 else len(self.points) - left
            j = i if side < 0 else i - left
            dy = (j - (n - 1) / 2) * (1.52 if n == 3 else 2.22)
            px = x + side * sqrt(r * r - dy * dy)
            self.disc(px, y + dy, 0.17, self.a)
            L = self.m if side < 0 else x + r + 0.35
            w = x - r - 0.35 - self.m
            align = "right" if side < 0 else "left"
            self.txt(f"h{i}", it.heading, L, y + dy - 0.50, w, 0.48, 21, self.a, True, 1, align)
            self.txt(f"b{i}", it.body, L, y + dy + 0.045, w, 0.89, 18, self.f, False, 2, align)

    def satellite(self):
        self.top()
        m = self.m
        y = 4.23
        x = 3.48
        self.ring(x, y, 4.76)
        self.disc(x, y, 4.15, self.pale)
        self.sphere(x, y, H * PROFILE["satellite_diameter"], self.c.subtitle)
        for i, it in enumerate(self.points):
            yy = y + (i - 1) * 1.55
            px = x + sqrt(2.38**2 - (yy - y) ** 2)
            self.disc(px, yy, 0.49, self.a, raised=True)
            self.txt(
                f"n{i}",
                f"{i + 1}",
                px - 0.21,
                yy - 0.145,
                0.42,
                0.34,
                15,
                self.o,
                True,
                1,
                "center",
                True,
            )
            self.txt(f"h{i}", it.heading, 6.52, yy - 0.54, W - m - 6.52, 0.5, 22, self.a, True)
            self.txt(f"b{i}", it.body, 6.52, yy + 0.015, W - m - 6.52, 0.81, 18, self.f, lines=2)
            if i < 2:
                self.rule(6.52, yy + 0.86, W - m - 6.52)

    def ribbon(self, rail):
        m, w = self.m, self.w
        self.top(bool(self.row.metric and not rail))
        top = 2.11
        gap = w * PROFILE["rail_gap"] if rail else 0
        if rail:
            side = w * PROFILE["rail_width"]
            self.panel(
                m,
                top,
                side,
                4.54,
                self.a,
                stops=[(0, self.a), (1, mix(self.a, self.f, 0.42))],
                angle=90,
                raised=True,
                radius=0.1,
            )
            self.stat(m + 0.18, top + 0.48, side - 0.36, True)
            self.rule(m + 0.18, top + 3.68, side - 0.36, mix(self.a, self.o, 0.58), 0.016)
            self.txt(
                "count",
                f"{len(self.points):02}  项",
                m + 0.18,
                top + 3.87,
                side - 0.36,
                0.5,
                18,
                self.o,
                True,
            )
            w -= side + gap
            m += side + gap
        n = len(self.points)
        width = (w - gap * (n - 1)) / n
        imh = 1.60 if rail else H * PROFILE["strip_height"]
        for i, it in enumerate(self.points):
            x = m + i * (width + gap)
            self.asset(i, x, top, width, imh)
            if rail:
                self.panel(
                    x, top + imh + 0.13, width, 4.4 - imh, self.paper, raised=True, radius=0.06
                )
                self.txt(
                    f"n{i}",
                    f"{i + 1:02}",
                    x + 0.14,
                    3.99,
                    width - 0.23,
                    0.65,
                    30,
                    self.a,
                    True,
                    number=True,
                )
                self.txt(f"h{i}", it.heading, x + 0.14, 4.72, width - 0.24, 0.53, 20, self.f, True)
                self.txt(f"b{i}", it.body, x + 0.14, 5.39, width - 0.24, 1.17, 18, self.s, lines=3)
            else:
                self.paint(x, top, width, imh, self.deep, opacity=0.95, fade="bottom")
                self.txt(
                    f"h{i}",
                    it.heading,
                    x + 0.19,
                    top + imh - 0.67,
                    width - 0.29,
                    0.52,
                    21,
                    "#FFFFFF",
                    True,
                )
                if i:
                    self.paint(x - 0.008, top, 0.016, imh, self.bg)
                if it.value:
                    self.txt(
                        f"v{i}",
                        it.value,
                        x + 0.09,
                        4.83,
                        width - 0.18,
                        0.81,
                        34,
                        self.a,
                        True,
                        number=True,
                    )
                else:
                    self.rule(x + 0.09, 4.99, 0.39, self.a, 0.043)
                self.txt(
                    f"b{i}",
                    it.body,
                    x + 0.09,
                    5.67 if it.value else 5.27,
                    width - 0.27,
                    1.09 if it.value else 1.50,
                    18,
                    self.f,
                    lines=3 if it.value else 4,
                )

    def mosaic(self):
        a = W * PROFILE["mosaic_width"]
        left = self.m
        h = 5.68
        half = (a - left - 0.17) / 2
        self.panel(0, 0.84, left - 0.18, h, self.a)
        self.asset(0, left, 0.84, half, (h - 0.15) / 2)
        self.asset(1, left, 0.84 + (h + 0.15) / 2, half, (h - 0.15) / 2)
        self.asset(2, left + half + 0.17, 0.84, half, h)
        x = a + 0.48
        w = W - self.m - x
        self.title(x, 0.83, w, 1.34, 31, lines=2)
        for i, it in enumerate(self.points):
            y = 2.36 + i * 1.43
            self.rule(x, y - 0.11, w)
            self.txt(f"v{i}", it.value, x, y + 0.14, w * 0.42, 0.9, 37, self.a, True, number=True)
            self.txt(f"h{i}", it.heading, x + w * 0.435, y, w * 0.565, 0.47, 21, self.f, True)
            self.txt(
                f"b{i}", it.body, x + w * 0.435, y + 0.55, w * 0.565, 0.74, 18, self.s, lines=2
            )

    def panels(self, mode, key):
        items = self.points
        n = len(items)
        m, w = self.m, self.w
        bridge = mode == "bridge"
        upper = H * PROFILE["bridge_top"] if bridge else 2.02
        if bridge:
            self.asset(0, W * 0.52, 0, W * 0.48, upper + 0.18)
            self.paint(W * 0.52, 0, W * 0.48, upper + 0.18, self.deep, opacity=0.49, fade="top")
            self.rule(m, 0.61, 0.59, self.a, 0.07)
            self.title(m, 0.97, W * 0.49 - m, 1.49, 35, lines=2)
            if self.row.metric:
                self.stat(m, 2.55, 4.62, False)
            upper -= 0.54
        else:
            self.top(bool(self.row.metric))
        if self.c.subtitle:
            self.txt("subtitle", self.c.subtitle, m, 1.97, w, 1.16, 35, self.a, True, lines=2)
            upper = 3.5
        gap = w * PROFILE["column_gap"] if not bridge else 0.17
        width = (w - gap * (n - 1)) / n
        for i, it in enumerate(items):
            x = m + i * (width + gap)
            h = 6.59 - upper
            alt = mode == "field" and i == 0 and key == "steps"
            col = self.o if alt else self.f
            color = self.o if alt else ink_color(mix(self.f, self.a, (i + 1) / n), self.paper)
            if mode != "field" or alt:
                self.panel(
                    x,
                    upper,
                    width,
                    h,
                    self.a if alt else self.paper,
                    raised=True,
                    radius=min(self.t.radius, 0.11),
                )
            else:
                self.rule(x, upper, width, self.a, 0.025)
            pad = 0.18 if bridge else 0.235
            sx = x + pad
            sw = width - 2 * pad
            has = bool(it.value)
            val = it.value if has else f"{i + 1:02}"
            lead = "v" if has else "n"
            self.txt(
                f"{lead}{i}",
                val,
                sx,
                upper + 0.22,
                sw,
                0.89,
                39 if has else 32,
                color,
                True,
                number=True,
            )
            yy = upper + (1.13 if bridge else 1.32)
            self.txt(f"h{i}", it.heading, sx, yy, sw, 0.62, 21, col, True)
            if not bridge and h > 3.2:
                self.rule(sx, yy + 0.78, sw, self.line)
                self.rule(sx, yy + 0.78, sw * 0.22, color, 0.047)
                yy += 0.48
            self.txt(
                f"b{i}",
                it.body,
                sx,
                yy + 0.66,
                sw,
                6.53 - yy - 0.66,
                18,
                self.o if alt else self.s,
                lines=2 if bridge else 5,
            )

    def front(self, mode):
        c, m = self.c, self.m
        if mode == "opening":
            self.image(W * 0.40, 0, W * 0.60, H)
            self.paint(W * 0.4, 0, W * 0.6, H, self.deep, opacity=0.42, fade="top")
            self.paint(0, 0, W * 0.40, H, self.deep)
            self.paint(W * 0.4, 0, W * 0.38, H, self.deep, fade="left")
            x = m
            w = W * 0.54 - m
            ink = "#FFFFFF"
            accent = mix(self.a, "#ffffff", 0.68)
        elif mode == "cut":
            self.image(0, 0, W * 0.47, H)
            self.paint(W * 0.47, 0.89, 0.11, 5.72, self.a)
            x = W * 0.47 + 0.65
            w = W - m - x
            ink = self.f
            accent = self.a
        else:
            self.panel(
                0,
                0,
                W,
                H,
                self.a,
                stops=[(0, self.deep), (1, mix(self.deep, self.a, 0.93))],
                angle=325,
            )
            x, w = m, self.w
            ink = "#FFFFFF"
            accent = mix(self.a, "#ffffff", 0.66)
        self.txt("kicker", c.kicker, x, 1.24, w, 0.6, 19, accent, True)
        self.rule(x, 2.03, 0.64, accent, 0.056)
        self.title(x, 2.25, w, 1.91, 47 if mode != "statement" else 54, ink=ink, lines=2)
        self.txt("subtitle", c.subtitle, x, 4.52, w, 2.23, 20, ink, lines=5)

    def register(self):
        self.top()
        t = self.c.table
        rows = [t.headers, *t.rows]
        count = len(t.headers)
        numeric = [
            all(re.match(r"^[+−-]?[0-9]", r[j].strip()) for r in t.rows) for j in range(count)
        ]
        top = 1.90
        row_h = (6.69 - top) / len(rows)
        step = self.w / count
        if self.c.unit:
            self.txt(
                "unit",
                "单位  /  " + self.c.unit,
                W - self.m - 2.45,
                6.9,
                2.45,
                0.43,
                15,
                self.s,
                align="right",
            )
        for i, values in enumerate(rows):
            y = top + row_h * i
            selected = i == t.highlight_row
            total = values[0] in {"合计", "总计", "汇总"}
            if selected:
                self.panel(
                    self.m,
                    y,
                    self.w,
                    row_h,
                    self.a,
                    stops=[(0, self.a), (1, mix(self.a, self.f, 0.13))],
                )
            else:
                self.rule(
                    self.m,
                    y,
                    self.w,
                    self.a if total or not i else self.line,
                    0.026 if not i or total else 0.012,
                )
            for j, v in enumerate(values):
                self.txt(
                    f"r{i}c{j}",
                    v,
                    self.m + step * j + 0.16,
                    y + (row_h - 0.42) / 2 - 0.035,
                    step - 0.32,
                    0.49,
                    19 if selected else 18,
                    self.o if selected else self.f if i else self.a,
                    selected or total or i == 0,
                    align="right" if numeric[j] else "left",
                )
        self.rule(self.m, 6.70, self.w, self.line)

    def readout(self):
        self.top()
        serie = self.c.charts[0]
        points = serie.points
        peak = max(pt.value for pt in points)
        if peak <= 0:
            raise ValueError("没有可比较的正值")
        self.txt(
            "chartHeading",
            serie.heading + "  /  " + self.c.unit,
            self.m,
            2.02,
            7.15,
            0.47,
            18,
            self.s,
            True,
        )
        step = 3.95 / len(points)
        for i, pt in enumerate(points):
            y = 2.68 + i * step
            self.txt(f"l{i}", pt.label, self.m, y, 2.16, 0.5, 18, self.f)
            if pt.value:
                self.panel(
                    self.m + 2.3,
                    y + 0.036,
                    3.89 * pt.value / peak,
                    0.246,
                    self.a if pt.value == peak else mix(self.a, self.bg, 0.52),
                    radius=0.035,
                    ident=f"track{i}",
                )
            self.txt(
                f"v{i}",
                fmt(pt.value),
                self.m + 6.27,
                y - 0.034,
                1.16,
                0.52,
                21,
                self.a,
                True,
                align="right",
                number=True,
            )
        self.panel(
            8.68,
            2.0,
            W - 8.68 - self.m,
            4.48,
            self.a,
            stops=[(0, self.deep), (1, ink_color(self.a, "#FFFFFF"))],
            angle=315,
            raised=True,
            radius=0.13,
        )
        self.txt(
            "subtitle",
            self.c.subtitle,
            9.03,
            2.59,
            W - 9.4 - self.m,
            3.5,
            23,
            "#FFFFFF",
            True,
            lines=8,
        )


def build(key, row, name, t, record, index, count):
    mode = name.removeprefix("industrial-")
    p = Board(row, t)
    if mode not in {"opening", "statement"}:
        p.canvas()
    if mode in {"opening", "cut", "statement"}:
        p.front(mode)
    elif mode in {"rail", "ribbon"}:
        p.ribbon(mode == "rail")
    elif mode in {"orbit", "loop"}:
        p.relation(mode)
    elif mode == "mosaic":
        p.mosaic()
    elif mode == "satellite":
        p.satellite()
    elif mode == "readout":
        p.readout()
    elif mode == "register":
        p.register()
    elif mode in {"bridge", "columns", "field"}:
        p.panels(mode, key)
    else:
        raise ValueError("未知构图")
    p.mark(index, count, mode in {"opening", "statement", "bridge"})
    p.emphasize(mode)
    if mode == "cut" and row.source_note:
        p.layers[-1].update(x=W * 0.47 + 0.65, width=W * 0.53 - 0.65 - p.m)
    if mode == "bridge" and row.source_note:
        p.layers[-1].update(color=t.secondary)
    if mode == "register" and row.source_note and row.content.unit:
        p.layers[-1].update(width=p.w - 2.7)
    underlays(p.layers)
    record.source = "科技画册 · " + NAMES[mode]
    record.native_shapes = sum(s["kind"] == "rect" for s in p.layers)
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
