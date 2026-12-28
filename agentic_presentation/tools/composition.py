"""Geometry for alternate projections of a PagePlan. Coordinates are in inches."""

from math import ceil
from unicodedata import east_asian_width

from agentic_presentation.schemas import BarValue, PagePlan, SlideElement, SlideIR

from .workspace import Task


def em(ch: str) -> float:
    if east_asian_width(ch) in ("F", "W"):
        return 1.0
    if ch in "ilI.,:!| '":
        return 0.32
    if ch in "mWM@%":
        return 0.95
    return 0.63


def line_count(text: str, width: float, size: float) -> int:
    """Estimate wrapping in ems before browser layout. Final overflow is checked by Chrome."""
    budget = width * 72 / size * 0.95
    return sum(max(1, ceil(sum(map(em, line)) / budget)) for line in text.split("\n"))


def text_height(size: float, lines: int = 1) -> float:
    # The last line's ink can extend below a 1.2em line box (notably Noto Sans CJK).
    # Reserve the descent once, not once per line. Keep the configured font and leading.
    return (1.2 * lines + 0.25) * size / 72


def clause_width(text: str, width: float, size: float) -> float:
    """Balance short Chinese paragraphs without inserting explicit line breaks."""
    count = line_count(text, width, size)
    if "\n" in text or count < 2:
        return width
    total = sum(map(em, text))
    if count > 2:
        if any(east_asian_width(ch) in ("F", "W") for ch in text):
            return min(width, (ceil(total / (count * 0.95)) + 0.25) * size / 72)
        return width
    for i, ch in enumerate(text):
        if ch in "，。；" and i + 1 < len(text):
            prefix = sum(map(em, text[: i + 1]))
            if 0.49 * total <= prefix <= 0.66 * total:
                target = min(width, max(total / 1.9 + 0.04, prefix + 0.35) * size / 72)
                if line_count(text, target, size) == 2:
                    return target
    return width


class Canvas:
    def __init__(self, plan: PagePlan, spec: Task):
        self.plan = plan
        self.t = spec.design.tokens
        self.w = 40 / 3 if spec.aspect == "16:9" else 10
        self.h = 7.5
        self.m, self.g = self.t.margin, self.t.gap
        self.area = self.w - 2 * self.m
        self.bottom = self.h - self.m
        self.items = plan.components
        self.n = len(self.items)
        self.elements: list[SlideElement] = []
        self.lines: dict[str, int] = {}

    def text(self, key, role, value, x, y, width, height, size, color=None, align="left"):
        if width <= 0 or height <= 0:
            raise ValueError(f"{key}: no remaining space")
        count = line_count(value, width, size)
        if count * size * 1.2 / 72 > height + 1e-6:
            raise ValueError(
                f"{key}: needs about {count} lines in {width:.1f} in, shorten or split"
            )
        self.lines[key] = count
        self.elements.append(
            SlideElement(
                id=key,
                type="text",
                role=role,
                text=value,
                x=x,
                y=y,
                width=width,
                height=height,
                font_size=size,
                color=color or self.t.foreground,
                align=align,
            )
        )

    def rect(self, key, role, x, y, w, h, fill):
        self.elements.append(
            SlideElement(id=key, type="rect", role=role, x=x, y=y, width=w, height=h, fill=fill)
        )

    def item(self, item, x, y, w, h, scale=1):
        value = self.plan.content[item.bind]
        if item.kind == "image":
            self.elements.append(
                SlideElement(
                    id=item.id, type="image", role="image", asset=value, x=x, y=y, width=w, height=h
                )
            )
        else:
            metric = item.kind == "metric"
            if not metric:
                w = clause_width(value, w, self.t.body_size * scale)
            self.text(
                item.id,
                item.kind,
                value,
                x,
                y,
                w,
                h,
                self.t.title_size if metric else self.t.body_size * scale,
                self.t.accent if metric else None,
            )

    def heading(self):
        size = self.t.title_size
        lines = line_count(self.plan.title, self.area, size)
        height = text_height(size, lines)
        if lines > 2:
            raise ValueError("title: needs more than two lines, shorten it or use a wider page")
        self.text("title", "title", self.plan.title, self.m, self.m, self.area, height, size)
        return self.m + height + max(0.55, 2 * self.g)

    def opening(self, display):
        t = self.t
        if display:
            # A solid ground needs a contrasting foreground, even on a light accent.
            rgb = [int(t.accent[i : i + 2], 16) / 255 for i in (1, 3, 5)]
            linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
            luminance = sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722), strict=True))
            ink = "#FFFFFF" if luminance < 0.179 else "#000000"
            self.t = t.model_copy(update={"background": t.accent, "foreground": ink})
        size = t.title_size * (1.65 if display else 1.25)
        lines = line_count(self.plan.title, self.area, size)
        if lines > (2 if display else 3):
            raise ValueError("title: too long for opening typography")
        height = text_height(size, lines)
        sub_height = 0
        if self.items:
            sub = self.items[0]
            sub_height = text_height(
                t.body_size, line_count(self.plan.content[sub.bind], self.area, t.body_size)
            )
        gap = max(0.38, self.g) if self.items else 0
        y = (self.h - height - gap - sub_height) / 2
        if y < self.m:
            raise ValueError("title and supporting copy exceed the opening area")
        self.text(
            "title",
            "title",
            self.plan.title,
            self.m,
            y,
            self.area,
            height,
            size,
            None if display else t.accent,
        )
        if self.items:
            self.item(sub, self.m, y + height + gap, self.area, sub_height)

    def prose(self, layout):
        m, g, t, n = self.m, self.g, self.t, self.n
        x, w = m, self.area
        if layout == "rail":
            title_w = (w - g) * 0.37
            title_size = t.title_size * 1.14
            measure = title_w
            # Balance full-width headings without inserting breaks into the authored string.
            if all(east_asian_width(ch) in ("F", "W") for ch in self.plan.title):
                lines = line_count(self.plan.title, title_w, title_size)
                if lines > 1:
                    measure = min(
                        title_w, (ceil(len(self.plan.title) / lines) + 1.22) * title_size / 72
                    )
            self.text(
                "title",
                "title",
                self.plan.title,
                m,
                m,
                measure,
                self.bottom - m,
                title_size,
            )
            x += title_w + 2 * g
            w -= title_w + 2 * g
            top = m
        else:
            top = self.heading()
        remaining = self.bottom - top
        if layout in ("index", "rail"):
            step = remaining / n
            marker = t.body_size * 1.2
            marker_w = marker * 1.65 / 72
            for i, item in enumerate(self.items):
                y = top + i * step
                self.rect(
                    item.id + ".rule",
                    "rule",
                    x,
                    y,
                    w,
                    t.line_pt / 72,
                    t.accent if not i else t.muted,
                )
                pad = min(step * 0.23, g)
                h = step - pad - 0.035
                self.text(
                    item.id + ".ordinal",
                    "ordinal",
                    f"{i + 1:02}",
                    x,
                    y + pad,
                    marker_w,
                    h,
                    marker,
                    t.accent,
                )
                self.item(
                    item,
                    x + marker_w + g,
                    y + pad,
                    w - marker_w - g,
                    h,
                    1.18 if layout == "rail" and n <= 3 else 1,
                )
        else:
            cols = n if layout == "spread" else (2 if n <= 4 else 3)
            rows = ceil(n / cols)
            step = (remaining + g) / rows
            slot = (w + g) / cols
            for i, item in enumerate(self.items):
                y = top + (i // cols) * step
                left = x + (i % cols) * slot
                self.rect(item.id + ".rule", "rule", left, y, slot - g, t.line_pt / 72, t.accent)
                start = y + g
                if item.kind == "text":
                    number = t.title_size * 1.17
                    nh = text_height(number)
                    self.text(
                        item.id + ".ordinal",
                        "metric",
                        f"{i + 1:02}",
                        left,
                        start,
                        slot - g,
                        nh,
                        number,
                        t.accent,
                    )
                    start += nh + g
                self.item(item, left, start, slot - g, step - g - (start - y))

    def media(self, layout):
        top = self.heading()
        m, w, g, h = self.m, self.area, self.g, self.bottom - top
        if layout == "media-pair":
            slot = (w + g) / 2
            for i, item in enumerate(self.items):
                self.item(item, m + i * slot, top, slot - g, h)
        elif self.n == 1:
            self.item(self.items[0], m, top, w, h)
        elif layout == "media-top":
            label_h = h * 0.28
            self.item(self.items[0], m, top, w, h - label_h - g)
            self.item(self.items[1], m, self.bottom - label_h, w, label_h)
        else:
            picture_w = w * 0.62
            self.item(self.items[0], m, top, picture_w, h)
            self.item(self.items[1], m + picture_w + g, top, w - picture_w - g, h)

    def bars(self, layout):
        top = self.heading()
        m, w, g, h, t = self.m, self.area, self.g, self.bottom - top, self.t
        values = [self.plan.content[i.bind] for i in self.items]
        peak = max(v.value for v in values)
        label_size = t.body_size
        value_size = t.body_size * (1.4 if layout == "columns" else 1)
        label_h = text_height(label_size)
        value_h = text_height(value_size)
        step = h / self.n
        labels = [str(int(v.value)) if v.value.is_integer() else str(v.value) for v in values]
        number_w = min(w * 0.24, max(1.05, max(map(len, labels)) * value_size * 0.74 / 72))
        if layout == "columns":
            slot = w / self.n
            baseline = self.bottom - label_h - g
            self.rect("chart.baseline", "rule", m, baseline, w, 0.015, t.muted)
        for i, (item, datum) in enumerate(zip(self.items, values, strict=True)):
            assert isinstance(datum, BarValue)
            key = item.id
            color = t.accent if datum.value == peak else t.muted
            ratio = datum.value / peak
            value = labels[i]
            if layout == "columns":
                left = m + i * slot
                bar_h = (baseline - top - value_h - g) * ratio
                bar_w = slot * 0.56
                self.text(
                    key + ".label",
                    "label",
                    datum.label,
                    left,
                    baseline + g,
                    slot,
                    label_h,
                    label_size,
                    align="center",
                )
                if ratio:
                    self.rect(
                        key, "bar", left + (slot - bar_w) / 2, baseline - bar_h, bar_w, bar_h, color
                    )
                self.text(
                    key + ".value",
                    "metric",
                    value,
                    left,
                    baseline - bar_h - g - value_h,
                    slot,
                    value_h,
                    value_size,
                    t.accent if ratio == 1 else t.foreground,
                    "center",
                )
            else:
                y = top + step * i
                if layout == "bars-inline":
                    label_w = w * 0.22
                    bar_x = m + label_w + g
                    bar_h = min(0.48, step * 0.56)
                    bar_y = y + (step - bar_h) / 2
                    text_y = y + (step - label_h) / 2
                    if label_h > step:
                        raise ValueError("labels: not enough space between bars")
                else:
                    label_w = w - number_w - g
                    bar_x = m
                    text_y = y
                    bar_y = y + label_h + 0.08
                    bar_h = min(0.24, step - label_h - 0.16)
                    if bar_h < 0.06:
                        raise ValueError("bars: not enough vertical space below labels")
                self.text(
                    key + ".label", "label", datum.label, m, text_y, label_w, label_h, label_size
                )
                span = m + w - bar_x - number_w - g if layout == "bars-inline" else w
                if ratio:
                    self.rect(key, "bar", bar_x, bar_y, span * ratio, bar_h, color)
                nx = bar_x + span * ratio + g if layout == "bars-inline" else m + w - number_w
                self.text(
                    key + ".value",
                    "metric",
                    value,
                    nx,
                    text_y,
                    number_w,
                    value_h,
                    value_size,
                    t.foreground,
                    "left" if layout == "bars-inline" else "right",
                )

    def project(self, layout):
        if layout in ("display", "opening"):
            self.opening(layout == "display")
        elif layout.startswith("media-"):
            self.media(layout)
        elif layout in ("columns", "bars-inline", "bars-stacked"):
            self.bars(layout)
        else:
            self.prose(layout)
        return SlideIR(
            slide_id=self.plan.slide_id,
            title=self.plan.title,
            purpose=self.plan.purpose,
            width=self.w,
            height=self.h,
            tokens=self.t,
            role=self.plan.role,
            plan=self.plan,
            elements=self.elements,
            source_claim_ids=self.plan.source_claim_ids,
        )
