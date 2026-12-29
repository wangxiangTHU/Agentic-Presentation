"""Optional art direction for the same five slot contracts. See docs/style-research.md."""

from pathlib import Path
from typing import Literal

from agentic_presentation.engines.validation import font_available
from agentic_presentation.schemas import StrictModel

from .atomic_themes import ThemeTokens, fonts
from .workspace import Empty

W, H = 40 / 3, 7.5
Treatment = Literal["report", "poster", "folio"]
PAGES = ("cover", "chart", "split", "kpi", "closing")


class Directions(StrictModel):
    palettes: dict[str, ThemeTokens]
    treatments: dict[Treatment, str]
    layouts: tuple[str, ...]


def get_art_directions(root: Path, request: Empty) -> Directions:
    """Return independent theme-token objects and layout treatments. Send any palette object as theme and any treatment key to compose_atomic_slide. Photo openings and closings require an image. Optional source_note, 48 characters."""
    sans, serif, latin, roman = fonts()
    kai = next((name for name in ("KaiTi", "Kaiti SC", "STKaiti") if font_available(name)), serif)
    heavy = "Arial Black" if font_available("Arial Black") else latin

    def tokens(colors, faces, sizes, space):
        return ThemeTokens(
            **dict(
                zip(
                    (
                        "background",
                        "foreground",
                        "accent",
                        "on_accent",
                        "surface",
                        "secondary",
                        "neutral_bar",
                    ),
                    colors.split(),
                    strict=True,
                )
            ),
            title_font=faces[0],
            body_font=faces[1],
            number_font=faces[2],
            display_pt=sizes[0],
            heading_pt=sizes[1],
            body_pt=sizes[2],
            label_pt=sizes[3],
            margin=space[0],
            gap=space[1],
            radius=0,
        )

    return Directions(
        palettes={
            "cobalt": tokens(
                "#FFFFFF #051C2C #004DE0 #FFFFFF #DBEBFE #3E495B #8CC6FF",
                (serif, sans, roman),
                (46, 32, 19, 14),
                (0.64, 0.23),
            ),
            "vermilion": tokens(
                "#F7F5EE #121212 #CA2718 #FFFFFF #E7E3D9 #3B3835 #65615C",
                (sans, sans, heavy),
                (60, 35, 20, 15),
                (0.55, 0.18),
            ),
            "paper": tokens(
                "#FAF6EA #25291F #863019 #FFF9EB #EEE6D6 #585548 #9E9078",
                (kai, serif, roman),
                (49, 32, 19, 15),
                (0.76, 0.3),
            ),
        },
        treatments={
            "report": "咨询简报。先给结论，图表标明单位，页脚标明来源。",
            "poster": "瑞士海报。十二列非对称构图，优先展示标题和主数字。",
            "folio": "中文书页。短中文标题自上而下，混排标题横排，正文宽松。",
        },
        layouts=PAGES,
    )


class Grid:
    """A span includes its internal gutters and excludes both outer gutters."""

    def __init__(self, page):
        self.m, self.g = page.m, page.g
        self.pitch = (page.w + page.g) / 12

    def x(self, i):
        return self.m + i * self.pitch

    def width(self, n):
        return n * self.pitch - self.g


def vertical(page, key, value, right, top, height, pt, face, color):
    # One editable East Asian text frame. Reserve extra room for font substitutions.
    size = min(pt, int(72 * height / (len(value) * 1.15 + 0.32)))
    if size < 13:
        raise ValueError("Use a shorter vertical heading")
    width = size * 1.45 / 72
    page.box(
        key,
        "text",
        right - width,
        top,
        width,
        height,
        size=size,
        color=color,
        font_family=face,
        vertical=True,
        tracking_em=0.125,
        bold=False,
    )
    if key != "title":
        page.values[key] = value
    return right - width


def short_cjk(value):
    return value and len(value) <= 9 and all("\u3400" <= c <= "\u9fff" for c in value)


def photo(page, key, style):
    """Cover, split photo essay and closing frame. All keep the original copy."""
    t, c, m = page.t, page.c, page.m
    g = Grid(page)
    closing = key == "closing"
    cover = key == "cover"
    if not c.image:
        raise ValueError(
            "This photo treatment requires an image. Omit treatment for a text-only version"
        )
    if style == "report":
        if cover:
            page.bg = t.foreground
            page.image(g.x(6), 0, W - g.x(6), H)
            width = g.width(6)
            page.text(
                "kicker", c.kicker, m, 0.75, width, 0.5, t.label_pt + 1, ink=t.background, bold=True
            )
            page.title(m, 2.08, width, 2.07, t.display_pt, ink=t.background, lines=2)
            page.text(
                "subtitle", c.subtitle, m, 4.71, width, 1.55, t.body_pt, ink=t.background, lines=3
            )
        elif closing:
            page.image(0, 0, W, 3.82)
            page.title(m, 4.29, page.w, 0.96, t.heading_pt + 4)
            page.text(
                "subtitle", c.subtitle, m, 5.59, page.w, 1.02, t.body_pt, lines=2, ink=t.secondary
            )
        else:
            page.top()
            page.image(m, 1.82, g.width(8), 4.61)
            x, w = g.x(8) + 0.12, g.width(4) - 0.12
            page.text("kicker", c.kicker, x, 2.05, w, 0.67, t.body_pt, bold=True, ink=t.accent)
            page.text(
                "subtitle", c.subtitle, x, 2.99, w, 3.28, t.body_pt, lines=8, ink=t.foreground
            )
    elif style == "poster":
        if cover:
            # The large heading remains a single editable word or sentence.
            page.image(g.x(5), 0, W - g.x(5), H)
            w = g.width(5)
            page.text("kicker", c.kicker, m, 0.61, w, 0.54, t.label_pt + 1, bold=True)
            page.title(m, 1.74, w, 3.41, min(168, 2.8 * t.display_pt), ink=t.accent, lines=2)
            page.text("subtitle", c.subtitle, m, 5.54, w, 1.11, t.body_pt - 1, lines=3, bold=True)
        elif closing:
            page.bg = t.foreground
            page.image(0, 0, W, 4.36)
            page.title(m, 4.81, g.width(7), 1.7, t.display_pt - 6, ink=t.background, lines=2)
            page.text(
                "subtitle",
                c.subtitle,
                g.x(8),
                5,
                g.width(4),
                1.6,
                t.body_pt - 1,
                ink=t.background,
                lines=4,
            )
        else:
            page.image(g.x(4), m, g.width(8), H - 2 * m - 0.27)
            w = g.width(4) - 0.14
            page.text("kicker", c.kicker, m, m, w, 0.58, t.label_pt, bold=True, ink=t.accent)
            page.title(m, 1.45, w, 2.43, t.display_pt, lines=2)
            page.text("subtitle", c.subtitle, m, 4.12, w, 2.49, t.body_pt - 2, lines=7)
    else:
        if closing:
            page.image(m, 1.87, page.w, 3.82)
            page.title(m, 0.54, page.w, 0.95, t.heading_pt + 6, align="center")
            page.text("subtitle", c.subtitle, m, 5.99, page.w, 0.69, t.body_pt, align="center")
        elif cover:
            page.image(m, m, g.width(8), H - 2 * m - 0.14)
            x = g.x(8) + 0.12
            w = W - m - x
            if short_cjk(c.title) and (not c.kicker or short_cjk(c.kicker)):
                vertical(
                    page,
                    "title",
                    c.title,
                    W - m - 0.14,
                    0.74,
                    4.39,
                    min(t.display_pt * 2.45, (w - 0.77 - page.g) * 72 / 1.45),
                    t.title_font,
                    t.foreground,
                )
            else:
                page.title(x, 2.08, w, 2.79, t.display_pt, lines=3)
            if short_cjk(c.kicker) and short_cjk(c.title):
                vertical(
                    page,
                    "kicker",
                    c.kicker,
                    x + 0.63,
                    1.19,
                    3.92,
                    t.body_pt + 2,
                    t.body_font,
                    t.accent,
                )
            else:
                page.text("kicker", c.kicker, x, 0.84, w, 1.02, t.label_pt, ink=t.accent, lines=2)
            page.text(
                "subtitle",
                c.subtitle,
                x,
                5.39,
                w,
                1.18,
                t.label_pt + 1,
                lines=3,
                ink=t.secondary,
                align="right",
            )
        else:
            page.image(m, 1.11, g.width(7), 4.98)
            x, w = g.x(7) + 0.16, g.width(5) - 0.16
            page.text("kicker", c.kicker, x, 1.12, w, 0.66, t.label_pt, ink=t.accent)
            page.title(x, 1.94, w, 1.75, t.heading_pt + 6, lines=2)
            page.text("subtitle", c.subtitle, x, 3.95, w, 2.38, t.body_pt, lines=6)


def chart(page, style):
    t, c, m = page.t, page.c, page.m
    g = Grid(page)
    s = c.charts[0]
    if style == "poster":
        x, w, y = g.x(5), g.width(7), 1.43
        page.text(
            "title",
            c.title,
            m,
            1.02,
            g.width(5) - 0.1,
            2.77,
            t.display_pt * 2,
            ink=t.accent,
            bold=True,
            lines=2,
            face=t.number_font if c.title.isascii() else t.title_font,
        )
        page.text(
            "subtitle", c.subtitle, m, 4.24, g.width(5) - 0.24, 2.23, t.body_pt, lines=5, bold=True
        )
    elif style == "folio":
        x, w, y = m, g.width(7), 1.33
        if short_cjk(c.title):
            title_left = vertical(
                page,
                "title",
                c.title,
                W - m,
                0.78,
                5.48,
                t.display_pt + 13,
                t.title_font,
                t.foreground,
            )
            caption_x = g.x(7) + 0.21
            page.text(
                "subtitle",
                c.subtitle,
                caption_x,
                2.37,
                min(g.width(5) - 1.65, title_left - caption_x - page.g),
                4.02,
                t.body_pt,
                lines=9,
            )
        else:
            page.title(g.x(7) + 0.22, 1.29, g.width(5) - 0.22, 2.08, t.heading_pt, lines=3)
            page.text(
                "subtitle",
                c.subtitle,
                g.x(7) + 0.22,
                3.5,
                g.width(5) - 0.22,
                2.78,
                t.body_pt,
                lines=6,
            )
    else:
        page.top()
        x, w, y = m, g.width(7), 2.02
        page.text(
            "subtitle",
            c.subtitle,
            g.x(7) + 0.36,
            2.82,
            g.width(5) - 0.36,
            3.58,
            t.body_pt + 5,
            lines=7,
            ink=t.foreground,
            face=t.title_font,
            bold=True,
        )
    page.text("caption", f"{s.heading}（{c.unit}）", x, y, w, 0.54, t.body_pt - 1, bold=True)
    top = y + 0.77
    step = (6.25 - top) / len(s.points)
    peak = max(p.value for p in s.points)
    for j, p in enumerate(s.points):
        key = f"bar{j}"
        page.values[key] = p
        page.box(
            key,
            "bar",
            x,
            top + j * step,
            w,
            step - 0.025,
            series="s0",
            size=min(17, t.label_pt + 2),
            label_width=1.56,
            value_width=1.12,
            font_family=t.body_font,
            fill=t.accent if p.value == peak else t.neutral_bar,
            color=t.foreground,
        )


def metrics(page, style):
    t, c, m = page.t, page.c, page.m
    g = Grid(page)
    n = len(c.items)
    if style == "folio":
        page.title(m, 0.65, page.w, 0.88, t.heading_pt, align="center")
        for j, item in enumerate(c.items):
            y = 1.94 + (3 - n) * 0.76 + j * 1.53
            page.text(
                f"v{j}",
                item.value,
                g.x(1),
                y,
                g.width(3),
                1.24,
                t.display_pt + 4,
                ink=t.accent,
                face=t.number_font if item.value.isascii() else t.title_font,
                align="center",
            )
            page.text(
                f"h{j}", item.heading, g.x(4), y + 0.28, g.width(3), 0.71, t.body_pt, bold=True
            )
            page.text(
                f"b{j}", item.body, g.x(7), y + 0.28, g.width(5), 0.92, t.body_pt - 1, lines=2
            )
        return
    poster = style == "poster"
    if poster:
        page.bg = t.accent
    ink = t.on_accent if poster else t.foreground
    page.title(m, 0.65, page.w, 0.91, t.heading_pt, ink=ink)
    span = 12 // n
    for j, item in enumerate(c.items):
        x, w = g.x(span * j), g.width(span)
        page.text(f"h{j}", item.heading, x, 2.03, w, 0.62, t.body_pt, ink=ink, bold=True)
        page.text(
            f"v{j}",
            item.value,
            x,
            2.76,
            w,
            2.41,
            t.display_pt * 2 if poster else t.display_pt + 43,
            face=t.number_font if item.value.isascii() else t.title_font,
            bold=True,
            ink=t.on_accent if poster else t.accent,
        )
        page.text(
            f"b{j}",
            item.body,
            x,
            5.39,
            w,
            1.21,
            max(18, t.body_pt - 2),
            lines=3,
            ink=t.on_accent if poster else t.secondary,
        )


def apply_treatment(page, key, style: Treatment, note):
    if key not in PAGES:
        raise ValueError("Unsupported treatment layout. Choose one of " + ", ".join(PAGES))
    if key == "chart":
        chart(page, style)
    elif key == "kpi":
        metrics(page, style)
    else:
        photo(page, key, style)
    if note:
        if len(note.splitlines()) != 1 or "\n" in note or "\r" in note:
            raise ValueError("Use a single line for source_note")
        t = page.t
        w = page.w
        ink = t.secondary
        if key == "cover" and style != "folio":
            w = Grid(page).width(6 if style == "report" else 5)
            if len(note) > int(72 * w / 13):
                raise ValueError("Shorten the cover source_note to fit beside the image")
        if (key, style) in (("cover", "report"), ("closing", "poster")):
            ink = t.background
        if (key, style) == ("kpi", "poster"):
            ink = t.on_accent
        page.text("source", note, page.m, 6.89, w, 0.35, 13, ink=ink)
