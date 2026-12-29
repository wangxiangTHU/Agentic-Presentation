"""Text and media compositions. Content keys are the atomic catalog bindings."""

from ..academy import mix
from ..atomic import H, W
from ..finance import WHITE
from .system import LEFT as M
from .system import LIVE as S
from .system import RIGHT as R
from .system import Surface


class Editorial(Surface):
    def face(self, mode):
        c = self.c
        opening = mode in {"sweep", "fold"}
        light = (
            (mode == "fold" and not self.isplan)
            or (mode == "sweep" and self.isplan)
            or mode == "coda"
        )
        self.dark = not light
        self.bg = self.field if self.dark else self.paper
        a = self.luminous if self.dark else self.base
        b = WHITE if self.dark else self.ink
        sub = self.light if self.dark else self.muted
        fold = mode == "fold" or (not opening and self.isplan)
        if self.dark:
            self.panel(
                0,
                0,
                W,
                H,
                self.bg,
                stops=[
                    (0, self.field),
                    (0.62, mix(self.field, self.base, 0.22)),
                    (1, mix(self.field, self.base, 0.73)),
                ],
                angle=20,
            )
        if opening:
            self.motif(
                9.64, 3.64, 2.68 if fold else 3.05, "fold" if fold else "sweep", 42 if fold else 50
            )
            self.emblem(M, 0.58, 0.48, a, mix(a, self.bg, 0.5))
            self.label("subtitle", c.subtitle, 1.48, 0.515, 5.8, 0.78, 18, b, True, lines=2)
            if c.kicker:
                self.number(
                    "kicker", c.kicker, M, 2.24, 5.78, 1.09, min(50, 388 / max(7, len(c.title))), a
                )
            self.title(
                M,
                3.39 if c.kicker else 2.15,
                5.92,
                1.60 if len(c.title) <= 7 else 2.45,
                68,
                ink=b,
                lines=1 if len(c.title) <= 7 else 2,
            )
            self.footnote(6.18)
        else:
            # Sign-off: return to the same form at a smaller scale with a wider reading measure.
            self.motif(10.63, 3.62, 2.04 if fold else 2.27, "fold" if fold else "sweep", 28)
            self.emblem(M, 0.61, 0.42, a, mix(a, self.bg, 0.4))
            self.label(
                "section",
                "观点" if mode == "quote" else "研究结论" if self.research else "下一步",
                1.38,
                0.54,
                3.8,
                0.55,
                18,
                a,
                True,
            )
            self.title(M, 1.88, 7.25, 2.22, 53, ink=b, lines=2)
            self.label("subtitle", c.subtitle, M, 4.43, 6.91, 1.89, 23, sub, lines=4)
            self.footnote(7.30)
            self.number("folio", self.page, R - 2, 6.9, 2, 0.35, 14, sub, "right")

    def index(self, mode):
        if mode == "chapter":
            self.bg = self.field
            self.dark = True
            self.number("number", self.c.number, M, 1.06, 4.38, 2.45, 100, self.luminous)
            self.title(5.12, 1.41, 7.19, 2.47, 50, ink=WHITE, lines=2)
            self.label("subtitle", self.c.subtitle, 5.12, 4.16, 7.1, 1.65, 21, self.light, lines=3)
            self.rule(M, 6.37, S, self.luminous, 0.02)
        else:
            self.emblem(M, 0.69, 0.45, self.base, self.flare)
            self.title(M, 2.03, 3.72, 2.88, 44, ink=self.ink, lines=3)
            step = 5.93 / len(self.points)
            for i, it in enumerate(self.points):
                y = 0.73 + i * step
                self.rule(4.89, y, R - 4.89, self.line)
                self.number("n" + str(i), f"{i + 1:02}", 4.89, y + 0.195, 0.83, 0.63, 22, self.base)
                self.label(f"h{i}", it.heading, 6.06, y + 0.17, 6.56, 0.72, 24, self.ink, True)
        self.footnote()

    def photo_page(self):
        self.bg = self.field
        self.dark = True
        self.image(6.36, 0, W - 6.36, H)
        self.emblem(M, 0.58, 0.40, self.luminous, self.light)
        self.label("kicker", self.c.kicker, 1.34, 0.528, 4.62, 0.66, 17, self.light, True, lines=2)
        self.title(M, 1.44, 5.23, 2.32, 38, ink=WHITE, lines=3)
        self.label("subtitle", self.c.subtitle, M, 3.96, 5.17, 2.46, 19, self.light, lines=6)
        self.footnote(5.24)

    def figures(self, mode):
        self.header("年度目标" if self.isplan else "经营表现", mode == "proof")
        a, b, sub = (
            (self.luminous, WHITE, self.light) if self.dark else (self.base, self.ink, self.muted)
        )
        if mode == "proof":
            self.rule(M, 4.67, S, mix(self.field, WHITE, 0.26))
            item = self.points[0]
            self.number("v0", item.value, M, 2.30, 7.10, 1.88, 85, a)
            self.label("h0", item.heading, 8.23, 2.59, 4.22, 0.66, 24, b, True)
            self.label("b0", item.body, 8.23, 3.39, 4.23, 0.92, 19, sub, lines=2)
            for i, it in enumerate(self.points[1:], 1):
                x = M + 6.29 * (i - 1)
                self.label(f"h{i}", it.heading, x, 5.03, 2.42, 0.58, 20, sub, True)
                self.label(f"b{i}", it.body, x, 5.82, 2.83, 0.98, 18, sub, lines=2)
                self.number(f"v{i}", it.value, x + 2.91, 5.22, 2.72, 1.1, 38, b, "right")
        else:
            # One number with a high-contrast baseline, peers presented as a pair.
            q = self.points[0]
            self.label("h0", q.heading, M, 2.57, 6.06, 0.56, 22, self.muted, True)
            self.number("v0", q.value, M, 3.21, 6.58, 1.91, 92, a)
            self.rule(M, 5.30, 6.08, self.line, 0.018)
            self.label("b0", q.body, M, 5.67, 6.06, 0.83, 20, sub, lines=2)
            self.panel(
                7.54,
                2.28,
                W - 7.54,
                4.23,
                self.field,
                stops=[(0, self.field), (1, self.base)],
                angle=40,
            )
            self.rule(8.02, 4.36, 4.53, mix(self.field, WHITE, 0.41), 0.011)
            for i, it in enumerate(self.points[1:], 1):
                y = 2.62 + 2.04 * (i - 1)
                self.label(f"h{i}", it.heading, 8.02, y, 2.26, 0.56, 19, WHITE, True)
                self.number(
                    f"v{i}", it.value, 10.36, y - 0.045, 2.24, 0.74, 31, self.luminous, "right"
                )
                self.label(f"b{i}", it.body, 8.02, y + 0.88, 4.51, 0.81, 18, self.light, lines=2)
        self.footnote()

    def peers(self, mode):
        is_metric = mode in {"triptych", "ledger"}
        two = len(self.points) == 2
        self.header("成果回顾" if is_metric else "对照" if two else "要点")
        n = len(self.points)
        if mode == "ledger":
            for i, it in enumerate(self.points):
                y = 2.26 + i * 1.46
                self.rule(M, y, S, self.line, 0.013)
                self.number(f"v{i}", it.value, M, y + 0.22, 3.38, 1.12, 49, self.base)
                self.label(f"h{i}", it.heading, 4.49, y + 0.40, 2.74, 0.77, 22, self.ink, True)
                self.label(f"b{i}", it.body, 7.36, y + 0.25, 5.14, 1.02, 18, self.ink, lines=2)
        else:
            edge = (S + 0.44) / n
            # Reserve a source line below the actual text boxes, including their padding.
            lift = 0.31 if self.row.source_note else 0
            if is_metric:
                self.panel(
                    0,
                    2.48 - lift / 2,
                    W,
                    2.18 - lift / 2,
                    self.field,
                    stops=[(0, self.field), (1, self.base)],
                    angle=0,
                )
            for i, it in enumerate(self.points):
                x = M + i * edge
                width = edge - 0.46
                if is_metric:
                    self.number(
                        f"v{i}", it.value, x, 2.89 - lift * 0.75, width, 1.35, 58, self.luminous
                    )
                    if i:
                        self.paint(
                            x - 0.29, 2.96 - lift * 0.75, 0.012, 1.24, mix(self.field, WHITE, 0.41)
                        )
                else:
                    self.number(f"n{i}", f"{i + 1:02}", x, 2.43, width, 0.8, 25, self.base)
                    self.rule(x, 3.36, width, self.line, 0.014)
                    self.rule(x, 3.31, 0.78, self.base, 0.042)
                y = (5.0 if is_metric else 3.90) - lift
                self.label(
                    f"h{i}", it.heading, x, y, width, 0.65, 23 if is_metric else 27, self.ink, True
                )
                self.label(
                    f"b{i}",
                    it.body,
                    x,
                    y + (0.79 if is_metric else 1.00),
                    width,
                    1.30 if is_metric else 2.09,
                    18 if is_metric else 20,
                    self.muted,
                    lines=3 if is_metric else 5,
                )
        self.footnote()

    def argument(self, mode):
        if mode == "thesis":
            self.banner("研究重点" if self.research else "行动原则", True)
            self.title(M, 1.36, S, 0.58, 21, ink=self.light)
            self.label(
                "subtitle", self.c.subtitle, M, 2.03, S, 1.55, 52, self.luminous, True, lines=2
            )
            step = (S + 0.28) / len(self.points)
            for i, it in enumerate(self.points):
                x = M + step * i
                self.rule(x, 4.08, step - 0.31, mix(self.field, WHITE, 0.38))
                self.number("n" + str(i), f"{i + 1:02}", x, 4.44, 0.68, 0.53, 18, self.luminous)
                self.label(f"h{i}", it.heading, x + 0.73, 4.39, step - 1.07, 0.65, 22, WHITE, True)
                self.label(f"b{i}", it.body, x, 5.31, step - 0.42, 1.46, 18, self.light, lines=3)
        else:
            self.banner(
                "主要判断" if self.c.subtitle else "研究要点" if self.research else "行动安排"
            )
            if self.c.subtitle:
                self.title(M, 1.78, 4.67, 1.05, 22, ink=self.muted, lines=2)
                self.label(
                    "subtitle", self.c.subtitle, M, 3.14, 4.77, 2.79, 37, self.base, True, lines=4
                )
            else:
                self.title(M, 1.56, 4.32, 3.12, 42, ink=self.ink, lines=3)
            step = 5.26 / len(self.points)
            for i, it in enumerate(self.points):
                y = 1.26 + step * i
                self.rule(5.79, y, R - 5.79, self.line)
                self.label(f"h{i}", it.heading, 5.79, y + 0.18, 6.7, 0.54, 21, self.base, True)
                self.label(
                    f"b{i}", it.body, 5.79, y + 0.78, 6.7, step - 0.79, 18, self.ink, lines=2
                )
        self.footnote()

    def steps_page(self):
        self.header("行动安排")
        # Each interval has the same visual duration. Date, owner and action stay together.
        w = (S + 0.34) / len(self.points)
        for i, it in enumerate(self.points):
            x = M + w * i
            self.number(f"n{i}", f"{i + 1:02}", x, 2.44, w - 0.33, 1.14, 31, self.base)
            self.rule(x, 3.89, w - 0.31, self.base, 0.023)
            self.path(
                "tip" + str(i),
                [(x + w - 0.54, 3.80), (x + w - 0.31, 3.9), (x + w - 0.54, 4.00)],
                self.base,
            )
            self.label(f"h{i}", it.heading, x, 4.31, w - 0.43, 0.66, 25, self.ink, True)
            self.label(f"b{i}", it.body, x, 5.21, w - 0.49, 1.56, 18, self.muted, lines=4)
        self.footnote()
