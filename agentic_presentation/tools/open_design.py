"""Offline adapters for AntV Infographic and Slidev. See vendor/SOURCES.md."""

import itertools
from pathlib import Path
from typing import Literal

from agentic_presentation.schemas import PagePlan

from . import artboard, decisions, finance, industrial
from .academy import AcademicPage, mix, underlays
from .atomic import H, W
from .atomic_catalog import LAYOUTS
from .composition import line_count, text_height
from .press.brief import LABELS as STUDIO_LABELS

VENDOR = Path(__file__).resolve().parents[1] / "vendor"
Direction = Literal[
    "auto",
    "editorial",
    "diagram",
    "minimal",
    "briefing",
    "journal",
    "keynote",
    "industrial",
    "annual",
]
DIRECTIONS = {
    "智能选择": "auto",
    "经营年报": "annual",
    "科技画册": "industrial",
    "摄影画册": "editorial",
    "图形叙事": "diagram",
    "简洁汇报": "minimal",
    **{name: key for key, name in artboard.PROFILES.items()},
}
ANTV = {
    "antv-steps": "sequence-ascending-steps",
    "antv-route": "sequence-zigzag-steps-underline-text",
    "antv-column": "chart-column-simple",
}
SLIDEV = {
    "apple-photo": "apple-basic/intro-image",
    "apple-right": "apple-basic/intro-image-right",
    "bricks-stage": "bricks/page-1.svg",
    "bricks-index": "bricks/page-2.svg",
    "bricks-chapter": "bricks/page-2.svg",
    "bricks-quote": "bricks/page-4.svg",
}
LABELS = {
    **STUDIO_LABELS,
    **{"report-" + k: v for k, v in finance.SPEC.items()},
    **{"industrial-" + k: v for k, v in industrial.NAMES.items()},
    **artboard.MODES,
    **decisions.LABELS,
    "antv-steps": "阶梯流程",
    "antv-route": "折线节点",
    "antv-column": "重点柱图",
    "apple-photo": "通栏摄影",
    "apple-right": "等分留边",
    "bricks-stage": "几何扉页",
    "bricks-index": "图形目录",
    "bricks-chapter": "章节图标",
    "bricks-quote": "留白引言",
}
NOTES = {
    "antv-steps": "按顺序逐级展开，说明与步骤一一对应",
    "antv-route": "用折线串起交接节点，沿路径读取编号",
    "antv-column": "柱高使用同一零线，最高项与右侧解读呼应",
    "apple-photo": "让场景占满画面，标题放在明暗稳定的一侧",
    "apple-right": "文字与照片等宽分栏，正文和图片分别留边",
    "bricks-stage": "图形与标题分区，章节共用字级和对齐线",
    "bricks-index": "每章对应一个形状，下方对齐编号和名称",
    "bricks-chapter": "放大目录中对应章节的图形，编号和标题保持对齐",
    "bricks-quote": "观点居中，图形留在四角",
}


def propose(key, c, tags=(), ratio=None, direction="auto"):
    """Ordered preferences. The existing layout contract is checked before this call."""
    if direction == "minimal":
        return []
    if key == "steps":
        if "交接" in tags or direction == "diagram":
            return ["antv-route", "antv-steps"]
        return ["antv-steps", "antv-route"]
    if key == "chart" and all(pt.value > 0 for pt in c.charts[0].points):
        return ["antv-column"]
    if c.image and key in ("cover", "closing", "split"):
        if key == "split" and len(c.subtitle) > 38:
            return ["apple-right"]
        right_first = key == "split" or (ratio and ratio < 1.16) or direction == "diagram"
        return ["apple-right", "apple-photo"] if right_first else ["apple-photo", "apple-right"]
    if direction == "editorial":
        return []
    if not c.image and key in ("divider", "cover", "closing"):
        if key == "divider" and c.number.isdecimal() and 1 <= int(c.number) <= 4:
            return ["bricks-chapter", "bricks-stage"]
        return ["bricks-stage"]
    if key == "agenda" and len(c.items) <= 4 and max(len(x.heading) for x in c.items) <= 10:
        return ["bricks-index"]
    if key == "quote":
        return ["bricks-quote"]
    return []


def describe(idea, key, c, tags=(), ratio=None, direction="auto"):
    modes = propose(key, c, tags, ratio, direction)
    additions = artboard.modes(key, c, tags, direction) if direction != "minimal" else []
    if direction not in artboard.PROFILES and key != "dual" and "构成" not in tags:
        additions, modes = modes, additions
    if key == "chart" and not decisions.distinct([v.value for v in c.charts[0].points]):
        additions = [a for a in additions if not a.endswith("-donut")]
    matches = decisions.retrieve(key, c, tags, ratio, direction)
    idea.alternatives = {mode: decisions.rule_for(mode)["reason"] for mode, _ in matches}
    idea.alternatives.update(
        {
            name: (artboard.note(name) if name in artboard.MODES else NOTES[name])
            for name in additions + modes
        }
    )
    # Keep the established hand-off / staircase recommendation in automatic mode.
    # Both systems still contribute candidates to the rendered selection.
    if direction == "auto" and key == "steps":
        top = (additions + modes)[0]
        idea.alternatives = {top: idea.alternatives[top], **idea.alternatives}
    return idea


def geometry(browser, *, page=None, template=None, items=None, palette=None):
    """Separate JS realm, no network. Never inject the user's slide as markup."""
    from playwright.sync_api import Error

    tab = None
    try:
        tab = browser.context.browser.new_page(offline=True)
        tab.set_content('<!doctype html><body style="margin:0"><div id="mount"></div>')
        if template:
            tab.add_script_tag(path=str(VENDOR / "antv-0.2.20.min.js"))
        asset = (VENDOR / page).read_text(encoding="utf8") if page else None
        return tab.evaluate(
            (VENDOR / "geometry.js").read_text(encoding="utf8"),
            {"svg": asset, "template": template, "items": items, "palette": palette},
        )
    except (OSError, Error) as exc:
        raise ValueError("未能加载图形组件 " + str(exc)[:120]) from exc
    finally:
        if tab:
            tab.close()


def vector(p, points, fill):
    """Map the source coordinates to one editable shape, never a bitmap."""
    if len(points) < 3:
        raise ValueError("图形缺少轮廓")
    xs, ys = zip(*points, strict=True)
    x, y = min(xs), min(ys)
    w, h = max(xs) - x, max(ys) - y
    if min(w, h) <= 0:
        raise ValueError("图形面积为零")
    p.box(
        "vector" + str(len(p.layers)),
        "rect",
        x,
        y,
        w,
        h,
        fill=fill,
        contour=[((a - x) / w, (b - y) / h) for a, b in points],
    )


def photograph(p, mode, key, amount):
    # Port Slidev Apple Basic intro-image and intro-image-right's 2-column layout.
    # Its 56px edge inset on the 980px reference width becomes a slide proportion.
    t, c = p.t, p.c
    margin = W * 56 / 980
    full = mode == "apple-photo"
    if full:
        if p.placement.fit != "cover" or key == "split" and len(c.subtitle) > 38:
            raise ValueError("保留原图或长文时使用分栏")
        p.image(0, 0, W, H)
        dark = mix(t.accent, "#070C13", 0.76)
        p.paint(0, 0, W, H, dark, opacity=0.19 + amount * 0.23)
        p.paint(0, 0, W, H, dark, opacity=0.52 + amount * 0.44, fade="left")
        main = secondary = "#FFFFFF"
        width = 10.85
        y = 2.58
    else:
        p.image(W / 2, margin, W / 2 - margin, H - 2 * margin)
        main, secondary = t.foreground, t.secondary
        width = W / 2 - 2 * margin
        y = 1.64
    p.text(
        "kicker", c.kicker, margin, 0.78, width, 0.52, 17, ink=main if full else t.accent, bold=True
    )
    p.title(
        margin,
        y,
        width,
        2.38,
        min(68, t.display_pt + 13) if full else t.display_pt,
        lines=2,
        ink=main,
    )
    title = p.layers[-1]
    lines = line_count(c.title, title["width"], title["size"])
    bottom = title["y"] + text_height(title["size"], lines)
    sub_y = min(y + 2.43, bottom + 0.21)
    title["height"] = min(title["height"], sub_y - title["y"] - 0.04)
    p.text(
        "subtitle",
        c.subtitle,
        margin,
        sub_y,
        width,
        1.64 if full else 2.48,
        23 if full else 19,
        lines=3 if full else 6,
        ink=secondary,
    )


def bricks(p, mode, browser):
    c, t = p.c, p.t
    art = geometry(browser, page=SLIDEV[mode].split("/")[-1])
    if not art:
        raise ValueError("缺少图形")
    if mode == "bricks-chapter":
        p.bg = t.accent
        shape = sorted(art, key=lambda a: a["box"][0])[int(c.number) - 1]
        a, b, w, h = shape["box"]
        scale = min(5.05 / w, 4.62 / h)
        vector(
            p,
            [
                (3.46 + (u - a - w / 2) * scale, 3.72 + (v - b - h / 2) * scale)
                for u, v in shape["points"]
            ],
            mix(t.accent, t.on_accent, 0.57),
        )
        x, w = 6.96, W - 6.96 - p.m
        p.text("number", c.number, x, 1.4, w, 1.16, 49, ink=t.on_accent, face=t.number_font)
        p.title(x, 2.6, w, 1.91, 53, lines=2, ink=t.on_accent)
        p.text("subtitle", c.subtitle, x, 4.62, w, 1.78, 21, lines=4, ink=t.on_accent)
        return
    if mode == "bricks-index":
        p.top()
        n = len(c.items)
        col = p.w / n
        for i, (shape, item) in enumerate(zip(sorted(art, key=lambda a: a["box"][0]), c.items)):
            a, b, w, h = shape["box"]
            scale = min(1.75 / w, 1.57 / h)
            x = p.m + i * col
            vector(
                p,
                [(x + (u - a) * scale, 4.04 + (v - b - h) * scale) for u, v in shape["points"]],
                mix(t.accent, t.background, 0.12 * (i % 3)),
            )
            p.text(
                f"index{i}",
                f"{i + 1:02}",
                x,
                4.55,
                col - 0.16,
                0.58,
                21,
                face=t.number_font,
                ink=t.accent,
            )
            p.text(f"label{i}", item.heading, x, 5.22, col - 0.15, 1.34, 28, bold=True, lines=2)
        return
    if mode == "bricks-quote":
        for s in art:
            vector(p, [(0.47 + u / 130, 0.42 + v / 142) for u, v in s["points"]], t.accent)
        p.title(1.56, 2.11, W - 3.12, 2.77, 54, align="center", lines=3)
        p.text(
            "subtitle",
            c.subtitle,
            1.68,
            5.06,
            W - 3.36,
            1.12,
            19,
            align="center",
            lines=2,
            ink=t.secondary,
        )
        return
    chapter = c.number is not None
    if chapter:
        p.bg = t.accent
    main = t.on_accent if chapter else t.foreground
    minor = main if chapter else t.secondary
    pigment = main if chapter else t.accent
    mapping = {"#F07A6B": 0.03, "#F9D56E": 0.44, "#72A6E2": 0.67, "#E29B94": 0.23}
    for s in art:
        vector(
            p,
            [(0.36 + u / 134, 0.10 + v / 134) for u, v in s["points"]],
            mix(pigment, p.bg, mapping[s["color"]]),
        )
    x = 6.97
    w = W - p.m - x
    p.text("number", c.number, x, 0.89, w, 1.53, 77, ink=main, face=t.number_font)
    p.text("kicker", c.kicker, x, 1.18, w, 0.67, 18, ink=t.accent, bold=True)
    p.title(x, 2.43, w, 2.03, 51, lines=2, ink=main)
    p.text("subtitle", c.subtitle, x, 4.83, w, 1.70, 20, lines=4, ink=minor)


def verify_slots(data, items):
    # Reject mismatched, omitted or duplicate slots instead of silently dropping copy.
    for i, item in enumerate(items):
        for role, field in (("item-label", "label"), ("item-desc", "desc")):
            if not item.get(field):
                continue
            matches = [s for s in data["slots"] if s["index"] == i and s["role"] == role]
            if len(matches) != 1 or matches[0]["text"].split() != item[field].split():
                raise ValueError(f"图解内容不完整，第 {i + 1} 项 {role}")


def column(p, data):
    c, t, m = p.c, p.t, p.m
    series = c.charts[0]
    rects = data["rects"]
    points = series.points
    n = len(points)
    if len(rects) != n:
        raise ValueError("柱数与数据不符")
    peak = max(item.value for item in points)
    height = max(r[3] for r in rects)
    if height <= 0 or any(
        abs(rect[3] / height - point.value / peak) > 0.001
        for rect, point in zip(rects, points, strict=True)
    ):
        raise ValueError("图形比例与数据不符")
    labels = sorted(
        [s for s in data["slots"] if s["role"] == "item-label"], key=lambda l: l["index"]
    )
    left = labels[0]["box"][0]
    span = labels[-1]["box"][0] + labels[-1]["box"][2] - left
    if span <= 0:
        raise ValueError("柱图宽度异常")
    sx = p.w * 0.54 / span
    base = 5.97
    p.paint(8.12, 0, W - 8.12, H, t.accent)
    p.title(m, 0.59, 7.1, 1.30, t.heading_pt, lines=2)
    p.text("caption", series.heading + "（" + c.unit + "）", m, 2.02, 7, 0.51, 17, ink=t.secondary)
    p.paint(m, base, span * sx, 0.016, t.neutral_bar)
    for i, (point, (x, _, w, h)) in enumerate(zip(points, rects, strict=True)):
        tall = 2.63 * h / height
        if tall < 0.01:
            raise ValueError("数值差异过大，改用带标签的条形图")
        hot = point.value == peak
        p.paint(m + (x - left) * sx, base - tall, w * sx, tall, t.accent if hot else t.neutral_bar)
        wide = span * sx / n
        start = m + (x + w / 2 - left) * sx - wide / 2
        p.text(
            f"v{i}",
            str(point.value).removesuffix(".0"),
            start,
            base - tall - 0.67,
            wide,
            0.63,
            26,
            face=t.number_font,
            align="center",
            bold=True,
            ink=t.accent if hot else t.foreground,
        )
        p.text(
            f"l{i}",
            point.label,
            start,
            base + 0.15,
            wide,
            0.61,
            16,
            align="center",
            ink=t.secondary,
        )
    note_w = W - 8.78 - m
    note_y = max(1.33, (H - text_height(26, line_count(c.subtitle, note_w, 26))) / 2)
    p.text(
        "subtitle", c.subtitle, 8.78, note_y, note_w, 6.85 - note_y, 26, ink=t.on_accent, lines=10
    )


def stairs(p, data, colors):
    p.top()
    t = p.t
    n = len(p.c.items)
    if len(data["steps"]) != n or len(data["arrows"]) != n:
        raise ValueError("阶梯数与步骤数不同")
    left = min(x for a in data["arrows"] for x, y in a)
    right = max(s["box"][0] + s["box"][2] for s in data["steps"])
    sx = (p.w - 0.1) / (right - left)
    sy = 4.76 / 460

    def mapped(x, y):
        return p.m + (x - left) * sx, 1.82 + y * sy

    for i, item in enumerate(p.c.items):
        step = data["steps"][i]
        a, b, w, h = step["box"]
        x, y = mapped(a, b)
        width = w * sx
        stroke = step["stroke"] * sy
        color = colors[i]
        vector(p, [mapped(*pt) for pt in data["arrows"][i]], color)
        p.paint(x - stroke / 2, y - stroke / 2, stroke, h * sy + stroke / 2, color)
        p.paint(x + stroke / 2, y - stroke / 2, width - stroke / 2, stroke, color)
        p.text(
            f"head{i}", item.heading, x + 0.19, y + 0.30, width - 0.23, 1.03, 21, bold=True, lines=2
        )
        # Reserve space for the next step's triangular marker and align copy with its rail.
        body_w = width - 0.24
        if i + 1 < n:
            stop = min(mapped(*point)[0] for point in data["arrows"][i + 1])
            body_w = min(body_w, stop - x - 0.12)
        if body_w < 1.45:
            raise ValueError("步骤间距不足")
        lines = line_count(item.body, body_w, 18)
        area = min(1.36, text_height(18, lines) + 0.03)
        p.text(
            f"body{i}", item.body, x, y - 0.26 - area, body_w, area, 18, lines=4, ink=t.secondary
        )


def route(p, data, colors):
    p.top()
    items = p.c.items
    groups = data["nodes"]
    if len(groups) != len(items) or any(len(g) != 2 for g in groups) or not data["tracks"]:
        raise ValueError("流程节点缺失")
    centers = []
    for _, face in groups:
        xs, ys = zip(*face, strict=True)
        centers.append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
    gap = p.w / len(items)
    scale = gap / (centers[1][0] - centers[0][0])

    rise = min(0.88 * scale, 1.58 / (max(a[1] for a in centers) - centers[0][1]))

    def project(x, y):
        return p.m + gap / 2 + (x - centers[0][0]) * scale, 2.4 + (y - centers[0][1]) * rise

    nodes = [project(*pt) for pt in centers]
    for (a, b), (u, v) in itertools.pairwise(nodes):
        vector(p, [(a, b - 0.067), (u, v - 0.067), (u, v + 0.067), (a, b + 0.067)], p.t.neutral_bar)
    for i, ((x, y), group, item) in enumerate(zip(nodes, groups, items, strict=True)):
        for shape, color in zip(
            group, [mix(colors[i], p.t.foreground, 0.42), colors[i]], strict=True
        ):
            vector(p, [project(*pt) for pt in shape], color)
        p.text(
            f"num{i}",
            f"{i + 1:02}",
            x - 0.53,
            y - 0.23,
            1.06,
            0.52,
            20,
            align="center",
            bold=True,
            ink=p.t.on_accent,
            face=p.t.number_font,
        )
        start = x - gap * 0.46
        w = gap * 0.92
        p.text(f"head{i}", item.heading, start, y + 0.69, w, 0.54, 20, align="center", bold=True)
        p.text(
            f"body{i}",
            item.body,
            start,
            y + 1.31,
            w,
            1.39,
            16,
            lines=4,
            align="center",
            ink=p.t.secondary,
        )


def infographic(p, mode, browser):
    c, t = p.c, p.t
    if mode == "antv-column":
        items = [{"label": pt.label, "value": pt.value} for pt in c.charts[0].points]
    else:
        items = [{"label": x.heading, "desc": x.body} for x in c.items]
    # The upstream component only receives data. Reject interpreted markup.
    if any("<" in str(v) or ">" in str(v) for row in items for v in row.values()):
        raise ValueError("保留特殊符号，使用原生文本版式")
    colors = [mix(t.accent, t.foreground, 0.09 * i) for i in range(len(items))]
    data = geometry(browser, template=ANTV[mode], items=items, palette=colors)
    verify_slots(data, items)
    if mode == "antv-column":
        column(p, data)
    elif mode == "antv-steps":
        stairs(p, data, colors)
    else:
        route(p, data, colors)


def build(key, row, mode, t, browser, trial):
    p = AcademicPage(row.content, t, row.placement, row.subject)
    trial.reasons.append(NOTES[mode])
    if mode in ANTV:
        trial.source = "@antv/infographic@0.2.20/" + ANTV[mode]
        infographic(p, mode, browser)
    else:
        trial.source = "slidevjs/themes@6bb2889/" + SLIDEV[mode]
        if mode.startswith("apple-"):
            photograph(p, mode, key, 0.78)
        else:
            bricks(p, mode, browser)
    if row.source_note:
        on_dark = (
            mode == "apple-photo"
            or mode in ("bricks-stage", "bricks-chapter")
            and row.content.number
        )
        width = 7.05 if mode == "antv-column" else p.w
        p.text(
            "source",
            row.source_note,
            p.m,
            6.96,
            width,
            0.39,
            13,
            ink="#FFFFFF" if mode == "apple-photo" else t.on_accent if on_dark else t.secondary,
        )
    trial.native_shapes = sum(s["kind"] == "rect" for s in p.layers)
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
