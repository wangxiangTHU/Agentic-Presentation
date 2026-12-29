"""Deck-wide design tokens and native vector primitives. Geometry is in inches."""

from colorsys import hls_to_rgb, rgb_to_hls
from math import cos, sin, tau

from ..academy import ink_color, mix
from ..atomic import W
from ..finance import WHITE, Report
from ..freeform import contrast

LEFT = 0.66
RIGHT = W - LEFT
LIVE = RIGHT - LEFT


def hsl(h, s, l):
    return "#" + "".join(f"{round(v * 255):02X}" for v in hls_to_rgb(h % 1, l, s))


def palette(theme):
    color = theme.accent
    h, _l, s = rgb_to_hls(*(v / 255 for v in bytes.fromhex(color[1:])))
    # Keep the user's hue as the spine and use the neighboring hue only on highlights.
    green = 0.22 < h < 0.51
    warm = h < 0.13 or h > 0.90
    adjacent = h - (0.222 if green else 0.096) if not warm else h + 0.089
    ink = ink_color(mix(color, "#0B1420", 0.82), WHITE)
    night = hsl(h + 0.022, min(0.85, s * 0.64 + 0.18), 0.093 if green else 0.132)
    highlight = hsl(adjacent, 0.79 if s > 0.08 else 0.055, 0.711 if green else 0.742)
    light = mix(color, WHITE, 0.955)
    paper = mix(theme.background, WHITE, 0.62)
    if contrast(ink, paper) < 8:
        paper = mix(color, WHITE, 0.987)
    base = ink_color(color, paper)
    return {
        "base": base,
        "field": night,
        "ink": ink,
        "muted": ink_color(mix(ink, WHITE, 0.25), light),
        "luminous": ink_color(highlight, night),
        "flare": hsl(h - 0.024, min(s + 0.20, 0.85) if s > 0.08 else 0.04, 0.53),
        "paper": paper,
        "soft": light,
        "line": mix(base, WHITE, 0.76),
        "light": mix(night, WHITE, 0.78),
        "pending": ink_color("#99600B" if not warm else "#4141AC", light),
        "negative": ink_color("#BC4128" if not warm else "#613C99", light),
    }


class Surface(Report):
    def __init__(self, row, t, ctx, index, count):
        super().__init__(row, t, ctx, index, count)
        self.__dict__.update(palette(t))
        self.bg = self.paper
        self.research = ctx.occasion == "defense" or ctx.industry == "research"
        self.count = count
        self.dark = False

    def path(self, k, pts, a, b=None, angle=0):
        xs, ys = zip(*pts, strict=True)
        x, y = min(xs), min(ys)
        w, h = max(xs) - x, max(ys) - y
        if min(w, h) < 0.001:
            return
        shape = [((u - x) / w, (v - y) / h) for u, v in pts]
        self.box(
            k,
            "rect",
            x,
            y,
            w,
            h,
            fill=a,
            contour=shape,
            material={"stops": [(0, a), (1, b)], "angle": angle % 360} if b else None,
        )

    def arc(self, k, x, y, r, thickness, start, end, a, b=None):
        if end - start < 0.00015:
            return
        n = max(6, round(78 * (end - start)))
        points = [
            (
                x + radius * cos(tau * (start + (end - start) * j / n)),
                y + radius * sin(tau * (start + (end - start) * j / n)),
            )
            for radius, js in ((r, range(n + 1)), (r - thickness, range(n, -1, -1)))
            for j in js
        ]
        self.path(k, points, a, b, 70)

    def emblem(self, x, y, size, ink, high):
        # The index mark shares the angle used by the dividers and covers.
        for i in range(3):
            dx = x + size * i * 0.35
            self.path(
                "mark" + str(i),
                [
                    (dx, y + size * 0.68),
                    (dx + size * 0.29, y),
                    (dx + size * 0.53, y),
                    (dx + size * 0.24, y + size * 0.68),
                ],
                high if i == 2 else ink,
            )

    def motif(self, cx, cy, r, kind, n=40):
        # One editable gradient polygon per fold. The ribs have no numeric meaning.
        cool = self.luminous
        deep = mix(self.field, self.base, 0.72)
        for i in range(n):
            t = i / (n - 1)
            angle = -1.86 + tau * i / n
            if kind == "sweep":
                # An eccentric aperture. Curved blades turn between two different centers.
                def at(z, j, angle=angle):
                    u = angle + tau * (j / n) + 0.73 * z
                    q = 0.27 + 0.695 * z + 0.034 * sin(3 * u + 0.8) * z
                    return (
                        cx + r * (q * cos(u) + 0.095 * (1 - z)),
                        cy + r * (q * sin(u) + 0.10 * (1 - z)),
                    )

                pts = [at(j / 18, 0) for j in range(19)] + [
                    at(j / 18, 0.80) for j in range(18, -1, -1)
                ]
                a = mix(deep, self.flare, 0.14 + 0.65 * (0.5 + 0.5 * sin(angle * 2 + 0.65)))
                b = mix(self.flare, cool, 0.24 + 0.76 * (0.5 + 0.5 * cos(2 * angle + 1.3)))
                self.path("rib" + str(i), pts, a, b, round((angle + 0.76) * 360 / tau))
            else:
                # A rising pleated fold, with a common vanishing point.
                x = cx + r * (1.74 * t - 0.99)
                top = cy + r * (0.09 - 0.82 * t + 0.27 * sin(5.9 * t - 0.32))
                bot = cy + r * (0.95 - 0.28 * t - 0.19 * cos(5.5 * t + 0.1))
                u = r * 0.39
                w = r * 1.11 / n
                pts = [(x, bot), (x + u, top), (x + u + w, top - w * 0.17), (x + w, bot - w * 0.05)]
                a = mix(deep, self.flare, 0.17 + 0.42 * t)
                b = mix(self.flare, cool, 0.39 + 0.6 * t)
                self.path("rib" + str(i), pts, b, a, round(78 + 24 * t))

    def banner(self, section, dark=False, mark=True):
        self.dark = dark
        if dark:
            self.bg = self.field
        a = self.luminous if dark else self.base
        text = self.light if dark else self.muted
        if mark:
            self.emblem(LEFT, 0.406, 0.29, a, mix(a, self.bg, 0.48))
        x = LEFT + 0.51 if mark else LEFT
        self.label("section", section, x, 0.34, 4.4, 0.40, 14, a, True)
        self.label(
            "folio", self.page, RIGHT - 1.48, 0.338, 1.48, 0.39, 14, text, True, "right", num=True
        )
        self.rule(LEFT, 0.866, LIVE, mix(self.field, WHITE, 0.24) if dark else self.line, 0.009)

    def header(self, section, dark=False):
        self.banner(section, dark)
        self.title(LEFT, 1.045, LIVE, 0.81, 36, ink=WHITE if dark else self.ink)
        import re

        v = re.search(r"[0-9]+(?:[.][0-9]+)?\s*(?:亿元|万元|元|%|万件|户)", self.c.title)
        if v:
            col = (
                self.negative
                if re.search("低于|不足|缺口|下降", self.c.title[: v.start()])
                else self.base
            )
            self.layers[-1]["emphasis"] = (v[0], self.luminous if dark else col)

    def footnote(self, width=LIVE, white=False):
        if self.row.source_note:
            self.label(
                "source",
                self.row.source_note,
                LEFT,
                6.94,
                width,
                0.38,
                13,
                self.light if self.dark or white else self.muted,
            )

    def number(self, k, v, x, y, w, h, pt, col, align="left"):
        self.label(k, v, x, y, w, h, pt, col, True, align, num=True)
        if v and pt >= 27 and k.startswith(("v", "amount")):
            self.layers[-1]["unit_scale"] = max(0.48, min(1, 19 / self.layers[-1]["size"]))

    def circle(self, k, cx, cy, r, col):
        self.panel(cx - r, cy - r, r * 2, r * 2, col, shape="ellipse", ident=k)
