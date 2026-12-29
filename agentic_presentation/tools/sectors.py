"""Content gates shared by the planner, the UI and the actual candidate renderer."""

import re
from decimal import Decimal

from pydantic import field_validator

from agentic_presentation.schemas import PagePlan, StrictModel

from . import annual_layouts, playbook, year_pages
from .academy import mix, underlays
from .artboard import Spread
from .atomic_catalog import LAYOUTS
from .body import marks
from .decisions import evidence_pair
from .guidebook import INDUSTRIES, PURPOSES
from .scenarios import SCENARIOS


class Context(StrictModel):
    industry: str | None = None
    occasion: str | None = None

    @field_validator("industry", "occasion")
    @classmethod
    def known(cls, value, info):
        options = INDUSTRIES if info.field_name == "industry" else PURPOSES
        if value is not None and value not in options:
            raise ValueError("Choose from " + ", ".join(options))
        return value


LABELS = {
    **{k: x[0] for k, x in year_pages.NOTES.items()},
    "variance": "预算差额",
    "quartiles": "四分位区间",
    "acceptance": "责任与验收",
    "priority": "处置矩阵",
    "channels": "渠道分镜表",
    "still": "原幅产品摄影",
    "scope": "证据与边界",
    "protocol": "实验条件",
}
# Stronger relevance when a matching task is declared. No sector supplies numbers,
# status or causal links. Require content evidence even in the preferred sector.
RULES = {
    **{k: ("", year_pages.BOTH, x[1]) for k, x in year_pages.NOTES.items()},
    "variance": (
        "finance retail energy public logistics",
        "review decision fundraising annual_review",
        "并排保留原数，用同一零线比较实际值与预算的差额。",
    ),
    "quartiles": (
        "research health education",
        "defense review",
        "横线为下四分位至上四分位，圆点标记中位数，各行共用标尺。",
    ),
    "acceptance": (
        "manufacturing logistics built software energy",
        "pitch incident decision review",
        "突出用户指定的核对项，保留要求、实测、责任和状态。",
    ),
    "priority": (
        "manufacturing software logistics energy",
        "incident pitch decision training",
        "按行列标注处置方式，突出明确标为阻断的条件。",
    ),
    "channels": (
        "retail culture",
        "launch story pitch",
        "把渠道、画面和规格逐行对照，突出指定渠道的视觉任务。",
    ),
    "still": (
        "retail culture built",
        "launch story pitch",
        "以原图比例确定版心，主体和环境完整保留，说明放在图外。",
    ),
    "scope": (
        "research health education",
        "defense review policy",
        "把证据支持的判断与尚待验证的部分并列，避免暗示选择关系。",
    ),
    "protocol": (
        "research education health",
        "defense training",
        "按输入顺序展开观察对象、条件和记录方法，保留样本信息。",
    ),
}


def decimal(s):
    if not re.fullmatch(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?", s.strip()):
        raise ValueError("Expected a single, unit-free decimal")
    return Decimal(s.replace(",", ""))


def budget_pair(c):
    """Identify the measure using paired headers and the claim, never column order."""
    headers = c.table.headers
    pairs = []
    if len(set(headers)) != len(headers):
        return None
    for i, h in enumerate(headers[1:], 1):
        if h.count("预算") != 1:
            continue
        metric = h.replace("预算", "").strip()
        matches = [
            j for j, k in enumerate(headers) if j and k in {"实际" + metric, metric + "实际"}
        ]
        if len(matches) == 1:
            pairs.append((metric, i, matches[0]))
    if len(pairs) > 1:
        pairs = [v for v in pairs if v[0] and v[0] in c.title]
    if len(pairs) != 1:
        return None
    metric, b, a = pairs[0]
    values = [decimal(r[a]) - decimal(r[b]) for r in c.table.rows]
    if not any(values):
        return None
    return metric, values


def distribution(c):
    headers = c.table.headers
    aliases = [
        {"下四分位", "下四分位数", "Q1", "P25"},
        {"中位数", "中位值", "Q2", "P50"},
        {"上四分位", "上四分位数", "Q3", "P75"},
    ]
    positions = [[j for j, h in enumerate(headers) if h in group] for group in aliases]
    if any(len(p) != 1 for p in positions) or len(headers) != 5:
        return None
    order = [p[0] for p in positions]
    n = next(
        (j for j, h in enumerate(headers) if h in {"人数", "样本数", "样本量", "n", "N"}), None
    )
    if not n or 0 in order:
        return None
    points = []
    for row in c.table.rows:
        if not re.fullmatch("[1-9][0-9]*", row[n]):
            return None
        a, b, d = (decimal(row[j]) for j in order)
        if not a <= b <= d:
            return None
        points.extend([a, b, d])
    if min(points) == max(points):
        return None
    return [0, n, *order], points


def blocked(c):
    return next(
        (i for i, v in enumerate(c.axes.rows) if re.match("^(阻断|停线|停产|中断|阻塞)", v)), None
    )


def match(key, c, ctx, ratio):
    specific = year_pages.choose(key, c, ctx.occasion)
    if specific:
        return specific
    if key == "table":
        h = c.table.headers
        if len(h) != len(set(h)):
            return
        if (
            "状态" in h
            and set(h) & {"负责人", "责任组", "责任人", "责任部门"}
            and set(h) & {"实测", "实绩", "实际", "完成值"}
        ):
            return "acceptance"
        if (
            len(h) == 3
            and h[0] in {"渠道", "触点", "媒介", "平台"}
            and re.search("任务|画面|内容|诉求", h[1])
            and re.search("交付|格式|规格|载体", h[2])
        ):
            return "channels"
        try:
            if distribution(c):
                return "quartiles"
            if budget_pair(c):
                return "variance"
        except ValueError:
            return
    if key == "compare" and evidence_pair(c):
        return "scope"
    if (
        key == "matrix"
        and blocked(c) is not None
        and sum(bool(re.match("^(阻断|停线|停产|中断|阻塞)", s)) for s in c.axes.rows) == 1
    ):
        return "priority"
    if (
        key == "cards"
        and sum(
            bool(re.search("样本|参与者|测试|实验|测量|对照|观察|记录|试验", x.heading + x.body))
            for x in c.items
        )
        >= 2
        and (ctx.industry in {"research", "health", "education"} or ctx.occasion == "defense")
    ):
        return "protocol"
    if (
        key == "split"
        and c.image
        and ratio
        and 1.05 <= ratio <= 2.25
        and (ctx.occasion in {"launch", "story"} or ctx.industry in {"retail", "culture", "built"})
    ):
        return "still"


def advise(advice, key, c, ctx, ratio, tags=()):
    example = SCENARIOS.get(ctx.industry, {}).get(ctx.occasion)
    if ctx.industry or ctx.occasion:
        note = (
            example.key_page
            if example
            else (INDUSTRIES[ctx.industry].visual if ctx.industry else PURPOSES[ctx.occasion].goal)
        )
        advice.goal += " " + note
    kind = match(key, c, ctx, ratio)
    option = playbook.enrich(advice, key, c, ctx, kind, tags)
    if kind:
        option["evidence-" + kind] = RULES[kind][2]
    from .office_grid import options

    grids = options(key, c, next(iter(advice.rule_ids), None), ctx)
    from . import public_patterns

    studies = public_patterns.options(key, c, next(iter(advice.rule_ids), None), ctx)
    advice.alternatives = {**option, **advice.alternatives, **grids, **studies}
    return option


def preference(name, ctx, trial):
    kind = name.removeprefix("evidence-")
    if kind not in RULES:
        return 0
    industries, purposes, _ = RULES[kind]
    return 0.5 * int(ctx.industry in industries.split()) + 0.5 * int(
        ctx.occasion in purposes.split()
    )


def line(p, y):
    p.paint(p.m, y, p.w, 0.014, mix(p.bg, p.t.foreground, 0.21))


def measure_table(p, kind):
    t, m, c = p.t, p.m, p.c
    table = c.table
    n = len(table.rows)
    p.header("briefing")
    col = list(range(len(table.headers)))
    order = None
    if kind == "variance":
        metric, values = budget_pair(c)
        order = [abs(float(v)) for v in values]
        span = 0.115 * p.w
        label = (metric + "差额" if metric else "差额") + "（实际减预算）"
    else:
        col, values = distribution(c)
        order = [float(v - min(values)) for v in values]
        span = 0.345 * p.w
        label = "四分位区间与中位数"
    spec = marks(p, "position", n=n, start=2.46, end=6.50, values=order, span=span)
    x = m + 0.635 * p.w
    p.text("scale", label, x, 1.76, 0.365 * p.w, 0.47, 18, ink=t.accent, bold=True, align="center")
    line(p, 2.34)
    for j, y in enumerate(spec["rows"]):
        if j + 1 == table.highlight_row:
            p.paint(m, y - spec["size"] / 2, p.w, spec["size"], mix(p.bg, t.accent, 0.095))
    for i, row in enumerate([table.headers, *table.rows]):
        y = spec["rows"][i - 1] if i else 2
        active = i == table.highlight_row
        for k, ix in enumerate(col):
            cw = 0.60 * p.w / len(col)
            p.text(
                f"v{i}x{k}",
                row[ix],
                m + 0.055 + cw * k,
                y - 0.23,
                cw - 0.10,
                0.46,
                18,
                bold=active or not i or (kind == "quartiles" and k == 3),
                ink=t.accent if active else (t.foreground if i else t.secondary),
                align="left" if not k else "center",
            )
    if kind == "variance":
        zero = x + span
        p.paint(zero - 0.009, 2.42, 0.018, 4.11, t.secondary)
        for i, v in enumerate(values):
            y = spec["rows"][i]
            length = spec["lengths"][i]
            color = t.accent if i + 1 == table.highlight_row else t.secondary
            if length >= 0.008:
                p.paint(zero - length if v < 0 else zero, y - 0.089, length, 0.178, color)
            p.text(
                f"diff{i}",
                format(v, "+f") if v else "0",
                zero + span + 0.05,
                y - 0.24,
                0.135 * p.w - 0.14,
                0.48,
                19,
                bold=True,
                ink=color,
                align="right",
            )
    else:
        for i, y in enumerate(spec["rows"]):
            left, mid, right = spec["lengths"][3 * i : 3 * i + 3]
            x0 = x + 0.010 * p.w
            color = t.accent if i + 1 == table.highlight_row else t.foreground
            if right - left >= 0.008:
                p.paint(x0 + left, y - 0.034, right - left, 0.068, color)
            for j in (left, right):
                p.paint(x0 + j - 0.011, y - 0.115, 0.022, 0.23, color)
            p.paint(x0 + mid - 0.127, y - 0.127, 0.254, 0.254, p.bg, "disc")
            p.paint(x0 + mid - 0.097, y - 0.097, 0.194, 0.194, color, "disc")
    line(p, 6.64)


def ledger(p, kind):
    t, m, c = p.t, p.m, p.c
    table = c.table
    scene = kind == "channels"
    p.header("journal" if scene else "briefing")
    n = len(table.rows)
    step = 4.18 / n
    left = 0.85 if scene else 0.17
    cw = (p.w - left - 0.15) / len(table.headers)
    for i, row in enumerate([table.headers, *table.rows]):
        active = i == (
            (playbook.abnormal_row(table) or table.highlight_row)
            if not scene
            else table.highlight_row
        )
        y = 2.35 + step * (i - 0.5) if i else 1.96
        if i:
            if active and not scene:
                p.paint(m, y - step / 2, p.w, step, t.accent)
            if scene:
                p.text(
                    f"no{i}",
                    f"{i:02}",
                    m,
                    y - 0.22,
                    0.73,
                    0.44,
                    16,
                    face=t.number_font,
                    ink=t.accent,
                )
            if not active or scene:
                line(p, y + step / 2)
        else:
            line(p, 2.35)
        for j, item in enumerate(row):
            ink = t.secondary
            if i:
                if active:
                    ink = t.accent if scene else t.on_accent
                else:
                    ink = t.foreground if j == 0 or scene else t.secondary
            pt = 16 if not i else (25 if scene and j < 2 else 19)
            p.text(
                f"c{i}x{j}",
                item,
                m + left + j * cw,
                y - 0.29,
                cw - 0.1,
                0.58,
                pt,
                ink=ink,
                bold=bool(i and (active or j == 0)),
                align="left" if not j else ("right" if scene and j == 2 else "center"),
            )


def triage(p):
    t, c, m = p.t, p.c, p.m
    p.header("briefing")
    axis = p.w * 0.195
    w = (p.w - axis) / 2
    for j, v in enumerate(c.axes.columns):
        p.text(
            f"axis{j}",
            v,
            m + axis + j * w + 0.12,
            1.75,
            w - 0.25,
            0.49,
            18,
            ink=t.secondary,
            bold=True,
        )
    line(p, 2.43)
    for i, label in enumerate(c.axes.rows):
        y = 2.45 + i * 2.06
        active = i == blocked(c)
        if active:
            p.paint(m, y, p.w, 2.04, mix(p.bg, t.accent, 0.10))
        p.text(
            f"category{i}",
            label,
            m + 0.15,
            y + 0.36,
            axis - 0.3,
            0.58,
            19,
            bold=True,
            ink=t.accent if active else t.foreground,
        )
        line(p, y + 2.04)
        for j in range(2):
            k = 2 * i + j
            x = m + axis + j * w + 0.12
            p.text(
                f"h{k}",
                c.items[k].heading,
                x,
                y + 0.28,
                w - 0.32,
                0.66,
                23,
                ink=t.accent if active else t.foreground,
                bold=True,
            )
            p.text(f"b{k}", c.items[k].body, x, y + 1.01, w - 0.32, 0.94, 18, lines=2)


def plate(p, ratio):
    _t, c, m = p.t, p.c, p.m
    w = min(p.w * 0.647, 6.12 * ratio)
    h = w / ratio
    p.image(m, (7.04 - h) / 2, w, h)
    x = m + w + 0.41
    text_w = p.w - w - 0.41
    p.caption("kicker", c.kicker, x, 1.09, text_w, pt=16)
    p.title(x, 1.63, text_w, 1.90, 35, lines=3)
    p.text("subtitle", c.subtitle, x, 3.86, text_w, 2.75, 19, lines=7)


def findings(p, kind):
    t, c, m = p.t, p.c, p.m
    p.header("briefing")
    if kind == "scope":
        w = (p.w - 0.69) / 2
        for j, row in enumerate(c.items):
            x = m + j * (w + 0.69)
            limited = evidence_pair(c.model_copy(update={"items": [row]}))
            color = t.secondary if limited else t.accent
            p.paint(x, 2.53, w, 0.033, color)
            p.text(f"h{j}", row.heading, x, 2.86, w, 1.11, 29, bold=True, ink=color, lines=2)
            p.text(f"b{j}", row.body, x, 4.18, w, 2.39, 20, lines=6)
    else:
        for j, item in enumerate(c.items):
            y = 1.96 + 1.55 * j
            if j:
                line(p, y - 0.22)
            p.text(
                f"n{j}", f"{j + 1:02}", m, y + 0.04, 1, 0.79, 28, face=t.number_font, ink=t.accent
            )
            p.text(
                f"h{j}", item.heading, m + 1.25, y + 0.1, p.w * 0.27, 0.88, 21, bold=True, lines=2
            )
            p.text(f"b{j}", item.body, m + p.w * 0.40, y + 0.05, p.w * 0.60, 1.16, 18, lines=3)


def build(key, row, name, theme, lab, trial, i, total, ratio):
    kind = name.split("-")[1]
    p = Spread(row.content, theme, row.placement, row.subject)
    p.lab = lab
    if kind not in playbook.NEW:
        trial.source = "场景判断 · " + LABELS[kind]
        trial.reasons.append(RULES[kind][2])
    if kind in playbook.NEW:
        annual_layouts.build(p, kind, row.source_note)
    elif kind in year_pages.NOTES:
        if kind == "quarters":
            trial.source += " · D3"
        year_pages.build(p, kind)
    elif kind in {"variance", "quartiles"}:
        trial.source += " · D3"
        measure_table(p, kind)
    elif kind in {"acceptance", "channels"}:
        ledger(p, kind)
    elif kind == "priority":
        triage(p)
    elif kind == "still":
        plate(p, ratio)
    elif kind in {"scope", "protocol"}:
        findings(p, kind)
    else:
        raise ValueError("Unknown evidence rule")
    p.folio(i, total)
    p.text("source", row.source_note, p.m, 6.96, p.w - 1.52, 0.37, 13, ink=theme.secondary)
    trial.native_shapes = sum(f["kind"] == "rect" for f in p.layers)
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
