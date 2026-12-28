"""Recombinable presentation motifs. Content contracts remain in atomic_catalog."""

from math import cos, sin, tau
from pathlib import Path

from pydantic import Field

from agentic_presentation.references import catalog
from agentic_presentation.schemas import PagePlan, StrictModel

from .atomic import H, Page, W
from .atomic_catalog import LAYOUTS
from .atomic_themes import ThemeTokens, fonts, palettes
from .freeform import contrast


def mix(a, b, weight):
    pairs = zip(bytes.fromhex(a[1:]), bytes.fromhex(b[1:]), strict=True)
    return "#" + "".join(f"{round(x * (1 - weight) + y * weight):02X}" for x, y in pairs)


def ink_color(ink, paper):
    goal = max(["#FFFFFF", "#15121A"], key=lambda v: contrast(v, paper))
    for i in range(21):
        code = mix(ink, goal, i / 20)
        if contrast(code, paper) >= 5.5:
            return code
    return goal


def palette(style):
    stat = style["stats"]
    accent = stat["accent"]
    t = palettes()["consulting"]
    sans, serif, latin, roman = fonts()
    t.title_font = serif if style["front"] in {"seal", "window", "frame"} else sans
    t.number_font = roman if t.title_font == serif else latin
    t.body_font = sans
    t.margin = 0.73
    t.gap = 0.28
    t.radius = 0
    t.heading_pt = 31
    t.display_pt = 49
    t.label_pt = 15
    t.body_pt = 19
    if (stat["body_dark"] or 0) > 0.64:
        t.background = mix(accent, "#180D20", 0.42)
        t.foreground = "#FFFDFB"
        t.accent = mix(accent, t.foreground, 0.74)
    else:
        t.background = "#FFFFFF"
        t.foreground = mix(accent, "#16141A", 0.88)
        t.accent = ink_color(accent, t.background)
    t.on_accent = ink_color(t.background, t.accent)
    t.surface = mix(t.background, t.accent, 0.085)
    t.secondary = ink_color(mix(t.foreground, t.background, 0.25), t.background)
    t.neutral_bar = mix(t.accent, t.background, 0.52)
    return t


class StyleQuery(StrictModel):
    include_sample_colors: bool = False
    tag: str | None = Field(None, min_length=1, max_length=30)


class ReferenceStyle(StrictModel):
    id: str
    label: str
    tags: list[str]
    note: str
    observed: str
    nav: str
    front: str
    chapter: str
    flow: str
    chart: str
    sha256: str
    theme: ThemeTokens | None = None


class StyleList(StrictModel):
    styles: list[ReferenceStyle]


def get_reference_styles(root: Path, request: StyleQuery) -> StyleList:
    """Find reviewed style IDs by scene or name. Pass id as style in compose_deck. Observed diagram cues are descriptive, not a list of available components."""
    rows = []
    for entry in catalog():
        if request.tag and request.tag not in " ".join(
            [entry["id"], entry["label"], *entry["tags"]]
        ):
            continue
        rows.append(
            ReferenceStyle(
                **{k: entry[k] for k in ReferenceStyle.model_fields if k != "theme"},
                theme=palette(entry) if request.include_sample_colors else None,
            )
        )
    return StyleList(styles=rows)


def outline(kind):
    if kind == "ring":
        return [
            (0.5 + r * cos(tau * i / 72), 0.5 + r * sin(tau * i / 72))
            for r, indices in ((0.5, range(73)), (0.491, range(72, -1, -1)))
            for i in indices
        ]
    if kind == "disc":
        return [(0.5 + 0.5 * cos(tau * i / 80), 0.5 + 0.5 * sin(tau * i / 80)) for i in range(80)]
    if kind in {"arc", "wave"}:
        edge = [(i / 60) for i in range(61)]
        return (
            [(0, 0)]
            + [
                (
                    (0.97 - 0.12 * sin(y * 3.14159))
                    if kind == "arc"
                    else (0.862 + 0.098 * cos(3.3 * 3.14159 * y)),
                    y,
                )
                for y in edge
            ]
            + [(0, 1)]
        )
    if kind in {"bank", "crest"}:
        return [
            (
                x,
                0.14
                + 0.115
                * sin(
                    (x * 1.65 - 0.38) * 3.14159 if kind == "crest" else (x * 1.3 + 0.22) * 3.14159
                ),
            )
            for x in (i / 80 for i in range(81))
        ] + [(1, 1), (0, 1)]
    return {
        "cap": [(0, 0.25), (0.5, 0), (1, 0.25), (0.5, 0.54)],
        "gown": [(0, 0), (0.5, 0.36), (1, 0), (1, 0.64), (0.5, 1), (0, 0.64)],
        "arrow": [(0, 0), (0.78, 0), (1, 0.5), (0.78, 1), (0, 1)],
        "slant": [(0, 0), (1, 0), (0.83, 1), (0, 1)],
        "kite": [(0, 0.5), (0.5, 0), (1, 0.5), (0.5, 1)],
    }[kind]


class AcademicPage(Page):
    def paint(self, x, y, w, h, fill, shape=None, opacity=1, fade=None, radius=0):
        self.box(
            "ink" + str(len(self.layers)),
            "rect",
            x,
            y,
            w,
            h,
            fill=fill,
            contour=outline(shape) if shape else None,
            opacity=opacity,
            fade_from=fade,
            strength=1,
            radius=radius,
        )

    def lineframe(self, x, y, w, h, color, d=0.016):
        for u, v, a, b in [(x, y, w, d), (x, y + h - d, w, d), (x, y, d, h), (x + w - d, y, d, h)]:
            self.paint(u, v, a, b, color)

    def photo(self, x, y, w, h):
        if self.c.image:
            self.image(x, y, w, h)
        else:
            self.paint(x, y, w, h, self.t.surface)
            self.paint(x, y, w, h, self.t.accent, opacity=0.82, fade="right")
            self.paint(
                x + w * 0.28, y + h * 0.18, w * 0.65, h * 0.7, self.t.background, "kite", 0.18
            )

    def medallion(self, x, y, size, a, p):
        for i, ratio in enumerate([1, 0.972, 0.81, 0.795, 0.48, 0.465]):
            d = size * ratio
            self.paint(x - d / 2, y - d / 2, d, d, a if i % 2 == 0 else p, "disc")
        self.paint(x - size * 0.17, y - size * 0.17, size * 0.34, size * 0.34, a, "kite")

    def front(self, kind):
        t, c = self.t, self.c
        a, p, f, o = t.accent, t.background, t.foreground, t.on_accent
        mid = mix(a, p, 0.38)

        # Title bounds and relative baselines for three independent slots.
        def block(
            x,
            w,
            y,
            h,
            ink,
            align="left",
            ey=None,
            sy=None,
            sub=None,
            eyink=None,
            pt=None,
            subh=1.04,
        ):
            self.text(
                "kicker",
                c.kicker,
                x,
                ey if ey is not None else y - 0.61,
                w,
                0.44,
                t.label_pt,
                ink=eyink or ink,
                bold=True,
                align=align,
            )
            self.title(x, y, w, h, pt or t.display_pt, ink=ink, align=align, lines=2)
            self.text(
                "subtitle",
                c.subtitle,
                x,
                sy if sy is not None else y + h + 0.15,
                w,
                subh,
                t.body_pt,
                ink=sub or ink,
                lines=2,
                align=align,
            )

        if kind == "mist":
            if c.image:
                self.photo(7.6, 0, W - 7.6, H)
            self.paint(0, 0, W, H, p, opacity=0.68)
            self.paint(0, 0, 5.5, H, a)
            self.paint(5.5, 0, W - 5.5, H, a, fade="left")
            self.paint(10.54, 0.92, 1.75, 1.75, a, "disc", fade="left")
            self.paint(9.1, 3.75, 3.05, 3.05, mid, "ring", 0.89)
            block(0.86, 6.6, 2.35, 1.98, o, ey=1.03, sy=4.8)
        elif kind in {"arc", "wave"}:
            self.photo(6.16, 0, W - 6.16, H)
            self.paint(0, 0, 9.08, H, a, kind)
            self.paint(0, 0, 8.86, H, p, kind)
            if kind != "arc" or not c.kicker:
                self.paint(0.78, 1.51, 1.08, 0.064, a)
            if kind == "arc" and c.kicker:
                self.paint(0.78, 0.73, 3.99, 0.61, a, radius=0.3)
                self.text(
                    "kicker",
                    c.kicker,
                    0.95,
                    0.825,
                    3.65,
                    0.42,
                    t.label_pt,
                    ink=o,
                    bold=True,
                    align="center",
                )
                self.title(0.78, 2.23, 6.31, 2.03, t.display_pt, ink=a, lines=2)
                self.text("subtitle", c.subtitle, 0.78, 4.66, 6.3, 1.4, t.body_pt, ink=f, lines=3)
            else:
                block(0.78, 5.84, 2.31, 2.05, a, ey=0.84, sy=4.68, sub=f, subh=1.44)
        elif kind == "seal":
            if c.image:
                self.photo(8.05, 0, W - 8.05, H)
                self.paint(8.05, 0, W - 8.05, H, p, opacity=0.93)
            self.paint(0, 1.92, 0.19, 2.9, a)
            self.medallion(10.45, 3.56, 5.56, mix(p, a, 0.19), p)
            if c.image:
                for layer in self.layers[-7:]:
                    layer["opacity"] = 0.7 if layer["fill"] != p else 0.18
            block(0.94, 6.69, 2.28, 1.96, a, ey=1.23, sy=4.72, sub=f)
        elif kind in {"plinth", "base", "ribbon", "band"}:
            if kind == "band":
                self.photo(0, 1.85, W, 3.76)
                self.paint(0, 1.85, W, 3.76, a, opacity=0.84)
                block(0.7, W - 1.4, 2.41, 2.43, o, "center", 0.83, 6.06, f, a)
            elif kind == "plinth":
                if c.image:
                    self.photo(0, 0, W, 5.53)
                self.paint(0, 0, W, 5.53, a, opacity=0.89 if c.image else 1)
                self.paint(6.05, 1.93, 1.22, 0.032, o)
                block(0.82, W - 1.64, 2.36, 1.75, o, "center", 1.09, 6.13, f)
            else:
                if c.image:
                    self.photo(0, 0, W, 4.96)
                    self.paint(0, 0, W, 4.96, p, opacity=0.9)
                if kind == "base":
                    self.paint(0, 4.99, W, 0.025, a)
                    self.paint(0, 5.19, W, H - 5.19, a)
                    block(0.76, W - 1.52, 1.94, 1.85, a, "center", 1.02, 5.97, o)
                else:
                    self.paint(0, 4.84, 6.8, 1.2, a)
                    self.paint(6.8, 4.84, 5.3, 1.2, a, fade="left")
                    self.paint(11.65, 4.84, 1.2, 1.2, a)
                    self.text(
                        "kicker",
                        c.kicker,
                        0.77,
                        1.08,
                        W - 1.54,
                        0.46,
                        t.label_pt,
                        ink=a,
                        bold=True,
                        align="center",
                    )
                    self.title(
                        0.76, 2, W - 1.52, 1.89, t.display_pt, ink=a, align="center", lines=2
                    )
                    self.text(
                        "subtitle", c.subtitle, 0.9, 5.1, 6.18, 0.89, t.label_pt, ink=o, lines=2
                    )
        elif kind in {"bank", "crest"}:
            self.photo(0, 0, W, 4.2)
            self.paint(0, 2.87, W, 4.43, p if kind == "bank" else a, kind)
            self.paint(0, 3.03, W, 4.47, a if kind == "bank" else p, kind)
            if kind == "bank":
                block(0.88, W - 1.76, 4.83, 1.09, o, "center", 4.34, 6.16, pt=43)
            else:
                self.medallion(2.06, 4.05, 1.91, a, p)
                block(3.41, 9.2, 4.61, 1.18, a, "right", 4.14, 5.95, f, pt=42)
        elif kind == "frame":
            self.photo(0.23, 0.23, 6.5, 7.04)
            self.paint(1.48, 0.23, 5.25, 7.04, p, fade="right")
            self.paint(5.75, 0.23, 1.11, 7.04, p)
            self.lineframe(0, 0, W, H, a, 0.22)
            self.paint(11.65, 0.82, 0.63, 0.055, a)
            self.paint(12.225, 0.82, 0.055, 0.42, a)
            self.paint(6.25, 4.45, 5.9, 0.018, a)
            block(5.48, 6.69, 2.12, 2.14, a, "right", 1.32, 4.86, f)
        elif kind in {"wash", "window"}:
            self.photo(0, 0, W, H)
            if kind == "wash":
                self.paint(0, 0, W, H, a, opacity=0.72)
                self.paint(0, 0, W, H, a, opacity=0.38, fade="top")
                self.lineframe(0.32, 0.32, W - 0.64, H - 0.64, o)
                self.paint(5.68, 4.63, 1.98, 0.023, o)
                block(0.9, W - 1.8, 2.29, 2, o, "center", 1.45, 5)
            else:
                self.lineframe(0.26, 0.26, W - 0.52, H - 0.52, p)
                self.paint(0.26, 2.86, 8.72, 3.81, p)
                self.paint(0.78, 5.3, 2.38, 0.07, a)
                block(0.79, 7.75, 3.78, 1.42, f, ey=3.27, sy=5.57, eyink=a, pt=42, subh=0.89)
        elif kind in {"slant", "arrow"}:
            self.photo(4.84, 1.06, W - 4.84, 5.19)
            self.paint(0, 1.06, 8.88, 5.19, a, kind, 0.34)
            self.paint(0, 1.06, 8.51, 5.19, a, kind)
            self.paint(0.76, 4.48, 1.56, 0.03, o)
            block(0.76, 5.73, 2.13, 2.13, o, ey=1.52, sy=4.83, subh=1.32)
        elif kind == "split":
            self.photo(6.69, 0.48, W - 7.16, H - 0.96)
            self.paint(0, 0, 6.85, H, a)
            self.paint(0.77, 4.51, 1.27, 0.04, o)
            block(0.77, 5.71, 2.08, 2.25, o, ey=0.84, sy=4.98, subh=1.31)
        elif kind == "night":
            self.photo(6.69, 1.18, 5.71, 4.51)
            self.paint(6.12, 3.55, 5.4, 2.78, a, opacity=0.24)
            self.paint(0.78, 1.09, 0.12, 0.46, a)
            block(0.78, 5.19, 2.21, 2.13, f, ey=1.11, sy=5.07, sub=a, subh=1.52)
            if c.kicker:
                self.layers[-3].update(x=1.09, y=1.11, width=4.91)
        elif kind == "collage":
            self.lineframe(0.54, 1.16, W - 1.32, 4.97, a, 0.038)
            self.paint(6.41, 1.09, 5.31, 5.78, a)
            self.photo(5.86, 0.69, 5.38, 5.62)
            self.paint(0.55, 1.83, 6.12, 3.94, p)
            for j in range(3):
                self.paint(0.96 + j * 0.39, 5.99, 0.27, 0.27, [mid, a, mid][j])
            block(0.94, 5.38, 2.44, 1.95, a, ey=1.88, sy=4.55, sub=f, subh=1.17)
        elif kind == "cap":
            if c.image:
                self.photo(0, 0, W, H)
            self.paint(0, 0, W, H, a, opacity=0.95)
            self.paint(5.39, 0.2, 7.77, 5.32, o, "cap", 0.12)
            self.paint(6.71, 2.14, 5.16, 1.98, o, "gown", 0.12)
            self.medallion(1.99, 3.65, 2.23, o, a)
            self.paint(3.65, 4.28, 8.04, 0.026, o)
            block(3.65, 8.69, 2.26, 1.9, o, ey=1.53, sy=4.66)
        else:
            raise ValueError(kind)

    def chapter(self, kind):
        t, c = self.t, self.c
        p, a, f, o = t.background, t.accent, t.foreground, t.on_accent

        def number(x, y, w, h, ink, pt=108):
            self.text(
                "number",
                c.number,
                x,
                y,
                w,
                h,
                pt,
                ink=ink,
                bold=True,
                align="center",
                face=t.number_font if c.number.isascii() else t.title_font,
            )

        def words(x, y, w, ink, align="left"):
            self.title(x, y, w, 1.66, t.display_pt - 6, lines=2, ink=ink, align=align)
            self.text(
                "subtitle",
                c.subtitle,
                x,
                y + 1.91,
                w,
                1.17,
                t.body_pt,
                lines=2,
                ink=ink,
                align=align,
            )

        if c.image and kind in {
            "arc",
            "wave",
            "block",
            "arrow",
            "collage",
            "night",
            "seal",
            "book",
        }:
            if kind in {"arc", "wave", "arrow"}:
                self.photo(0, 0, 6.33, H)
                for x, fill in [(4.71, a), (4.91, p)]:
                    self.paint(x, 0, W - x, H, fill)
                    self.layers[-1]["contour"] = [(1 - u, v) for u, v in outline(kind)]
            else:
                self.paint(0, 0, 4.95, H, a)
                self.photo(0.51, 0.77, 5.5, 5.96)
            number(6.53, 1.18, 2.12, 1.36, a, 55)
            words(6.68, 2.73, 5.98, f)
        elif c.image:
            self.photo(0, 0, W, H)
            self.paint(0, 0, W, H, a, opacity=0.83)
            self.lineframe(0.32, 0.32, W - 0.64, H - 0.64, o)
            number(0.8, 2.42, 3.66, 2.42, o)
            words(5.06, 2.24, 7.32, o)
        elif kind in {"wave", "arc", "block", "arrow", "seal", "book"}:
            if kind in {"wave", "arc", "arrow"}:
                self.paint(0, 0, 6.33, H, mix(a, p, 0.54), kind)
                self.paint(0, 0, 6.15, H, a, kind)
            elif kind == "seal":
                self.paint(0, 1.3, 0.19, 4.9, a)
                self.medallion(2.94, 3.69, 4.87, mix(p, a, 0.09), p)
            elif kind == "book":
                self.paint(0.24, 0.54, W - 0.48, H - 1.08, a)
                self.paint(0.24, 0.48, 5.13, H - 0.96, f, opacity=0.27)
                self.paint(0.99, 1.79, 3.94, 3.94, p, "disc")
            else:
                self.paint(0, 0, 5.78, H, a)
            number(0.76, 2.6, 4.12, 2.44, a if kind in {"book", "seal"} else o)
            words(6.47, 2.44, 6.14, o if kind == "book" else a)
        elif kind in {"band", "ribbon"}:
            self.paint(0, 1.71, W, 4.11, a)
            if kind == "ribbon":
                self.paint(0, 1.71, 5.21, 4.11, p, opacity=0.13, fade="left")
            number(0.51, 2.46, 3.4, 2.33, o)
            self.paint(4.41, 2.67, 0.025, 2.16, o)
            words(5.07, 2.12, 7.44, o)
        elif kind in {"base", "crest"}:
            self.paint(0, 4.14, W, 3.36, a, "crest" if kind == "crest" else None)
            self.medallion(W / 2, 2.02, 3.02, mix(p, a, 0.16), p)
            number(5.24, 1.18, 2.85, 1.78, a, 74)
            self.title(0.9, 5.06, W - 1.8, 1.08, 40, ink=o, align="center")
            self.text(
                "subtitle",
                c.subtitle,
                0.84,
                6.33,
                W - 1.68,
                0.89,
                t.body_pt,
                lines=2,
                ink=o,
                align="center",
            )
        elif kind == "window":
            self.bg = a
            self.lineframe(0.35, 0.35, W - 0.7, H - 0.7, o)
            self.paint(0.35, 2.54, 11.39, 3.86, p)
            number(0.72, 3.22, 2.91, 2.3, a, 91)
            words(3.93, 2.99, 7.45, f)
        elif kind == "collage":
            self.lineframe(0.92, 1.82, 5.38, 3.92, a, 0.045)
            self.paint(1.55, 2.19, 4.09, 4.06, mix(a, p, 0.41))
            self.paint(1.24, 1.34, 4.1, 4.16, a)
            number(1.34, 2.24, 3.9, 2.44, o)
            words(6.83, 2.52, 5.98, a)
        else:
            if kind == "night":
                self.paint(0.75, 1.29, 0.59, 0.59, a)
                self.paint(6.12, 1.26, 6, 4.93, a, opacity=0.13)
                number(0.49, 2.5, 4.57, 2.65, f)
                words(6.57, 2.39, 5.28, f)
            else:
                self.bg = a
                if kind == "rise":
                    self.paint(0, 0, W, 3.29, p, opacity=0.48, fade="top")
                else:
                    self.lineframe(0.34, 0.34, W - 0.68, H - 0.68, o)
                number(4.8, 1.57, 3.73, 1.57, o, 66)
                words(0.98, 3.18, W - 1.96, o, "center")

    def index(self, style):
        t = self.t
        n = len(self.c.items)
        if style["nav"] in {"tabs", "foot", "solid"} and n <= 4:
            self.title(0.76, 0.99, 11.83, 1.2, 41, ink=t.accent)
            self.paint(0.8, 3.75, W - 1.6, 0.024, t.neutral_bar)
            for j, item in enumerate(self.c.items):
                w = (W - 1.6) / n
                x = 0.8 + j * w
                self.paint(x, 3.63, 0.27, 0.27, t.accent, "disc")
                self.text(
                    f"order{j}",
                    f"{j + 1:02}",
                    x,
                    2.58,
                    w - 0.12,
                    0.87,
                    32,
                    ink=t.accent,
                    bold=True,
                    face=t.number_font,
                )
                self.text(f"item{j}", item.heading, x, 4.27, w - 0.14, 1.6, 24, bold=True, lines=3)
        else:
            self.paint(0, 0, 4.16, H, t.accent, "slant" if style["front"] == "slant" else None)
            self.agenda()
            next(k for k in self.layers if k["id"] == "title").update(
                color=t.on_accent, x=0.59, width=3.12, y=3.02, height=1.5
            )

    def process(self, mode):
        t, c, m = self.t, self.c, self.m
        a, o = t.accent, t.on_accent
        self.top()
        n = len(c.items)
        col = (self.w - 0.22 * (n - 1)) / n
        if mode == "alternate":
            self.paint(m, 4.11, self.w, 0.026, t.neutral_bar)
        if mode == "spine":
            self.paint(m + 0.42, 2.29, 0.024, 4.22 - 4.22 / n, a)
        for i, item in enumerate(c.items):
            x = m + i * (col + 0.22)
            label = item.heading
            num = f"{i + 1:02}"

            def step(x, y, w, ink=a, align="left", i=i, num=num, pt=20):
                self.text(
                    f"n{i}",
                    num,
                    x,
                    y,
                    w,
                    0.73,
                    pt,
                    bold=True,
                    face=t.number_font,
                    ink=ink,
                    align=align,
                )

            def heading(x, y, w, ink=t.foreground, i=i, label=label, align="left", pt=22):
                self.text(f"h{i}", label, x, y, w, 0.64, pt, ink=ink, align=align, bold=True)

            def body(x, y, w, h, align="left", i=i, item=item):
                self.text(f"b{i}", item.body, x, y, w, h, 17, lines=4, align=align, ink=t.secondary)

            if mode in {"rows", "spine"}:
                y = 2.01 + i * 4.22 / n
                if mode == "spine":
                    self.paint(m + 0.05, y - 0.06, 0.76, 0.76, a, "disc")
                    step(m + 0.05, y + 0.098, 0.76, o, "center", pt=17)
                else:
                    self.paint(m, y - 0.07, 1.03, 0.78, a)
                    step(m, y + 0.08, 1.03, o, "center", pt=18)
                    self.paint(m + 1.24, y + 0.77, self.w - 1.24, 0.012, t.neutral_bar, opacity=0.5)
                heading(m + 1.33, y + 0.08, 3.02, pt=20)
                body(m + 4.71, y + 0.04, self.w - 4.73, 0.73)
            elif mode == "stairs":
                left = m + i * (3.22 / (n - 1))
                y = 1.92 + i * 4.65 / n
                self.paint(left, y, 4.56, 0.91, a, "arrow")
                step(left + 0.27, y + 0.22, 0.67, o, pt=18)
                heading(left + 1.07, y + 0.214, 2.76, o, pt=18)
                body(left + 4.81, y + 0.045, W - m - left - 4.81, 0.96)
            elif mode == "columns":
                self.paint(x, 2.26, col, 0.046, a)
                step(x, 2.62, col, pt=32)
                heading(x, 3.82, col, a)
                body(x, 4.74, col, 1.78)
            elif mode == "alternate":
                self.paint(x + col / 2 - 0.39, 3.73, 0.78, 0.78, a, "disc")
                step(x, 3.923, col, o, "center", pt=16)
                y = 4.87 if i % 2 else 1.83
                heading(x, y, col, a, align="center", pt=20)
                body(x, y + 0.64, col, 1.21, "center")
            elif mode == "arrows":
                self.paint(x, 2.62, col, 1.07, a, "arrow")
                step(x + 0.07, 2.83, col * 0.78, o, "center", pt=26)
                heading(x, 4.16, col)
                body(x, 5.1, col, 1.59)
            else:
                raise ValueError(mode)

    def analysis(self, mode):
        self.chart()
        frame = self.layers.pop()
        if mode != "plain":
            x = frame["x"]
            t = self.t
            if mode == "rule":
                self.paint(x, 2.11, 1.07, 0.055, t.accent)
                frame.update(y=2.56)
            elif mode in {"quote", "inset"}:
                solid = mode == "inset"
                self.paint(
                    x - 0.17, 1.92, frame["width"] + 0.25, 4.71, t.accent if solid else t.surface
                )
                frame.update(
                    x=x + 0.17,
                    y=2.76,
                    width=frame["width"] - 0.43,
                    color=t.on_accent if solid else t.accent,
                    size=min(21, frame["size"]),
                )
        self.layers.append(frame)

    def series(self, key, style):
        t = self.t
        self.top()
        n = len(self.c.items)
        w = self.w / n
        mark = {"flag": "arrow", "marker": "kite", "rule": "slant"}.get(style["nav"], "disc")
        if key == "steps":
            self.paint(self.m + w / 2, 2.82, self.w - w, 0.028, t.neutral_bar)
        for i, item in enumerate(self.c.items):
            left = self.m + i * w
            mid = left + w / 2
            x, b = left + 0.14, w - 0.28
            if key == "steps":
                self.paint(mid - 0.5, 2.33, 1, 1, t.accent, mark)
                self.text(
                    f"n{i}",
                    f"{i + 1:02}",
                    mid - 0.38,
                    2.62,
                    0.76,
                    0.49,
                    19,
                    ink=t.on_accent,
                    align="center",
                    bold=True,
                    face=t.number_font,
                )
                self.text(
                    f"h{i}", item.heading, x, 3.77, b, 0.8, 22, bold=True, align="center", lines=2
                )
                self.text(
                    f"b{i}",
                    item.body,
                    x,
                    4.83,
                    b,
                    1.64,
                    17,
                    ink=t.secondary,
                    align="center",
                    lines=4,
                )
            else:
                if i:
                    self.paint(left, 2.46, 0.016, 3.46, t.neutral_bar, opacity=0.65)
                number = item.value if key == "kpi" else f"{i + 1:02}"
                self.text(
                    f"v{i}",
                    number,
                    x,
                    2.41,
                    b,
                    1.27,
                    t.display_pt,
                    ink=t.accent,
                    bold=True,
                    align="center",
                    face=t.number_font if number.isascii() else t.title_font,
                )
                self.text(f"h{i}", item.heading, x, 3.92, b, 0.73, 22, bold=True, align="center")
                self.text(
                    f"b{i}",
                    item.body,
                    x,
                    4.98,
                    b,
                    1.76,
                    17,
                    ink=t.secondary,
                    align="center",
                    lines=4,
                )

    def nav(self, style, sections, active, i, total):
        kind = style["nav"]
        t = self.t
        a, p, o = t.accent, t.background, t.on_accent
        if len(sections) > 5 or any(len(k) > 8 for k in sections):
            sections = [sections[active]] if active >= 0 else []
            active = 0
        if kind == "side":
            # Scale the bounds together. Keep bar label and value columns separate.
            for layer in self.layers:
                layer["x"] = 1.92 + 0.85 * layer["x"]
                layer["width"] *= 0.85
                if layer["kind"] in ("text", "bar"):
                    layer["size"] = max(13, int(0.87 * layer["size"]))
            self.paint(0, 0, 1.96, H, a)
            self.text(
                "folio",
                f"{i:02} / {total:02}",
                0.16,
                0.67,
                1.64,
                0.41,
                15,
                ink=o,
                align="center",
                face=t.number_font,
            )
            for j, value in enumerate(sections):
                y = 1.82 + 1.01 * j
                if j == active:
                    self.paint(0.12, y - 0.13, 1.84, 0.93, p)
                self.text(
                    f"nav{j}",
                    value,
                    0.21,
                    y,
                    1.62,
                    0.75,
                    15,
                    ink=a if j == active else o,
                    bold=j == active,
                    lines=2,
                    align="center",
                )
            return
        if kind == "corner":
            self.paint(0, 0, 0.31, 1.12, a, "wave")
            self.paint(W - 0.34, H - 0.31, 0.34, 0.31, a, "disc")
        elif kind == "foot":
            self.paint(0, H - 0.065, W, 0.065, a)
        elif kind == "marker":
            self.paint(0.26, 0.76, 0.18, 0.47, a)
        elif kind == "flag":
            self.paint(0, 0.04, 2.39, 0.47, a, "arrow")
        elif kind == "tick":
            self.paint(0.75, 0.22, 0.19, 0.19, a)
        elif kind == "rule":
            self.paint(0, 0.12, 7.2, 0.26, a, fade="left")
        elif kind in {"tabs", "solid"}:
            self.paint(0.73, 0.5, W - 1.46, 0.012, t.neutral_bar, opacity=0.68)
        self.text(
            "folio",
            f"{i:02} / {total:02}",
            W - 1.96,
            0.108,
            1.28,
            0.35,
            13,
            ink=t.secondary,
            align="right",
            face=t.number_font,
        )
        if not sections:
            return
        w = min(2.16, (W - 3.35) / len(sections))
        x = (W - w * len(sections)) / 2 if kind == "center" else W - 2.52 - w * len(sections)
        if kind in {"flag", "rule"}:
            if kind == "rule":
                self.layers[-2].update(width=1.92)
            x = 2.58
            w = min(w, (W - x - 2.21) / len(sections))
        for j, value in enumerate(sections):
            left = x + j * w
            chosen = j == active
            if chosen:
                self.paint(left, 0.035, w - 0.04, 0.44, a, radius=0.2 if kind == "center" else 0)
            self.text(
                f"nav{j}",
                value,
                left + 0.04,
                0.103,
                w - 0.12,
                0.34,
                13,
                ink=o if chosen else t.secondary,
                align="center",
                bold=chosen,
            )


def underlays(layers):
    # Only presentation surfaces and photos can sit behind content. Text collisions
    # remain visible to the ordinary preflight checks.
    back = []
    for layer in layers:
        layer["over"] = [
            a["id"]
            for a in back
            if all(
                min(a[k] + a[d], layer[k] + layer[d]) - max(a[k], layer[k]) > 1e-6
                for k, d in (("x", "width"), ("y", "height"))
            )
        ]
        if layer["kind"] in ("rect", "image"):
            back.append(layer)


def build(style, sources, i, t):
    key, row = sources[i - 1]
    p = AcademicPage(row.content, t, row.placement, row.subject)
    if key in ("cover", "closing"):
        p.front(style["front"])
    elif key == "agenda":
        p.index(style)
    elif key == "divider":
        p.chapter(style["chapter"])
    else:
        if key == "steps" and style["flow"] != "rail":
            p.process(style["flow"])
        elif key == "chart":
            p.analysis(style["chart"])
        elif key in {"kpi", "steps", "cards"}:
            p.series(key, style)
        else:
            getattr(p, key)()
        sections = [r.content.title for k, r in sources if k == "divider"]
        active = sum(k == "divider" for k, _ in sources[:i]) - 1
        p.nav(style, sections, active, i, len(sources))
    if row.source_note:
        # Isolate the source from photographs and the main text region.
        left = 2.52 if style["nav"] == "side" else 0.74
        p.paint(left - 0.11, 6.93, W - left - 0.49, 0.43, t.background)
        p.text("source", row.source_note, left, 6.99, W - left - 0.65, 0.34, 13, ink=t.secondary)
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
