"""Authored art direction for one story, shared by independent and assisted exports.

These are example inputs. The service knows neither the story nor these compositions.
"""

from .warehouse import plans

W = 40 / 3
H = 7.5
PAPER = "#F8F6EF"
INK = "#063A39"
RED = "#BA421D"
BRASS = "#FFB65D"
SEA = "#688B84"


def box(key, kind, x, y, w, h, **style):
    return {"id": key, "kind": kind, "x": x, "y": y, "width": w, "height": h, **style}


def text(key, x, y, w, h, size, *, bold=False, color=INK, over=(), **kwargs):
    return box(
        key,
        "text",
        x,
        y,
        w,
        h,
        size=size,
        bold=bold,
        color=color,
        over=list(over),
        grow=True,
        balance=not bold,
        **kwargs,
    )


def title(*args, **kwargs):
    return text("title", *args, bold=True, **kwargs)


def photo(key, x, y, w, h, focus=(0.5, 0.5), region=None):
    r = {}
    if region:
        r["subject"] = dict(zip(("left", "top", "right", "bottom"), region, strict=True))
    return box(key, "image", x, y, w, h, fit="cover", focus_x=focus[0], focus_y=focus[1], **r)


def surface(key, x, y, w, h, fill, *over):
    return box(key, "rect", x, y, w, h, fill=fill, over=list(over), locked=True)


def canvas(*layers, bg=PAPER, x=(), y=()):
    return {"background": bg, "layers": list(layers), "x_guides": list(x), "y_guides": list(y)}


def drafts():
    pages = plans()
    # All chart labels, units, values, photos and paragraphs come from the shared story.
    charts = pages[1]["content"]
    peak = max(v["value"] for v in charts.values())
    scenes = [
        canvas(
            photo("aisle", W - 6.75, 0, 6.75, H, (0.50, 0.64), (0.40, 0.47, 0.62, 0.76)),
            surface("ground", 0, 0, 7.03, H, INK, "aisle"),
            text("subtitle", 0.72, 0.82, 5.7, 0.78, 17, color=BRASS, over=["ground"]),
            title(0.72, 3.58, 6.18, 2.55, 59, color=PAPER, over=["ground", "aisle"], min_size=54),
            bg=INK,
            x=[0.72],
        ),
        canvas(
            title(0.8, 0.62, 11.9, 0.85, 39),
            *(
                box(
                    key,
                    "bar",
                    0.8,
                    2.20 + i * 1.11,
                    11.7,
                    0.73,
                    size=24,
                    label_width=2.16,
                    value_width=1.12,
                    fill=RED if datum["value"] == peak else SEA,
                    color=INK,
                )
                for i, (key, datum) in enumerate(charts.items())
            ),
        ),
        canvas(
            photo("pick", 0, 0, 7.5, H, (0.5, 0.5), (0.25, 0.10, 0.90, 0.76)),
            text("title", 8.08, 1.18, 4.92, 0.56, 23, bold=True),
            text("share", 8.02, 2.08, 5.05, 2.15, 106, bold=True, color=RED, min_size=91),
            text("cause", 8.08, 4.84, 4.40, 1.15, 20),
            x=[8.08],
        ),
        canvas(
            title(0.8, 0.73, 11.9, 0.92, 33, color=PAPER),
            text("allowance", 0.8, 2.66, 7.08, 2.34, 118, bold=True, color=BRASS, min_size=104),
            text("reason", 8.19, 2.65, 4.32, 2.65, 21, color=PAPER, min_size=19),
            bg=INK,
            y=[2.66],
        ),
        canvas(
            title(0.8, 0.64, 11.8, 1, 38),
            text("pickTarget", 0.8, 2.38, 5.75, 1.24, 54, bold=True, color=RED, min_size=44),
            text("pickChange", 0.8, 4.14, 5.02, 1.43, 22),
            text("dockTarget", 7.02, 2.38, 5.75, 1.24, 54, bold=True, color=RED, min_size=44),
            text("dockChange", 7.02, 4.14, 5.02, 1.43, 22),
        ),
        canvas(
            title(0.74, 0.50, 12, 0.83, 35),
            photo("scan", 0, 1.73, 5.27, 3.86, (0.45, 0.48), (0.20, 0.20, 0.82, 0.73)),
            photo("dock", 5.54, 1.73, W - 5.54, 3.86, (0.54, 0.55), (0.14, 0.30, 0.85, 0.75)),
            text("picking", 0.73, 5.95, 4.43, 1.15, 18),
            text("collection", 5.54, 5.95, 6.7, 1.15, 18),
            x=[0.74, 5.54],
        ),
        canvas(
            photo("plan", W - 7.38, 0, 7.38, H, (0.5, 0.5), (0.17, 0.10, 0.815, 0.90)),
            title(0.70, 0.76, 5.12, 1.90, 40, color=PAPER, min_size=35),
            text("sample", 0.70, 3.45, 4.81, 1.04, 19, color=PAPER),
            text(
                "separate",
                0.70,
                4.99,
                4.81,
                1.70,
                19,
                color=PAPER,
                keep_together=["试验组", "对照组"],
            ),
            bg=INK,
        ),
        canvas(
            title(0.72, 0.76, 12, 0.9, 36),
            *(
                layer
                for i, (date, copy) in enumerate(
                    [("prepare", "prep"), ("run", "ops"), ("finish", "follow")]
                )
                for layer in [
                    text(
                        date,
                        0.72 + i * 4.10,
                        2.80,
                        3.94,
                        0.78,
                        32,
                        bold=True,
                        color=RED,
                        min_size=26,
                    ),
                    text(copy, 0.72 + i * 4.10, 3.99, 3.63, 2.38, 19),
                ]
            ),
        ),
        canvas(
            title(0.78, 0.67, 11.95, 0.97, 37, color=PAPER),
            text("faster", 0.78, 2.42, 5.9, 1.02, 43, color=BRASS, bold=True, min_size=36),
            text(
                "speed", 6.94, 2.41, 5.54, 1.42, 20, color=PAPER, keep_together=["时长", "对照组"]
            ),
            text("quality", 0.78, 4.69, 5.9, 1.02, 43, color=BRASS, bold=True, min_size=36),
            text("error", 6.94, 4.68, 5.54, 1.42, 20, color=PAPER),
            bg=INK,
            y=[2.42, 4.69],
        ),
        canvas(
            photo("truck", 0, 0, W, 4.78, (0.5, 0.59), (0.28, 0.43, 0.799, 0.795)),
            surface("caption", 0, 4.14, 9.44, H - 4.14, PAPER, "truck"),
            title(0.72, 4.73, 8.51, 0.96, 37, over=["caption", "truck"], min_size=33),
            text("owner", 0.72, 5.99, 8.27, 0.9, 18, over=["caption"]),
            bg=PAPER,
        ),
    ]
    return [dict(p, components=[], canvas=c) for p, c in zip(pages, scenes, strict=True)]
