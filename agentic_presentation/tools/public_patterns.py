"""Independent content components informed by cross-site statistical ranges."""

import json
import re
from decimal import Decimal
from pathlib import Path

from agentic_presentation.schemas import PagePlan

from .academy import mix, underlays
from .artboard import Spread, fmt
from .atomic import W
from .atomic_catalog import LAYOUTS
from .office_grid import quarterly

PROFILE = json.loads(
    (Path(__file__).parents[1] / "vendor" / "web-profile.json").read_text(encoding="utf8")
)
LABEL = {
    "opening": "年报扉页，季度趋势与主标题分栏",
    "photo": "杂志侧图，标题与说明沿同一轴排布",
    "readout": "主指标与两项对照，先总额再看口径",
    "peers": "横向并列，数值对齐，口径紧随其下",
    "brief": "结论先行，三条依据沿上沿对齐",
    "timeline": "按时间先后读取，节点间距相同",
    "contrast": "同口径双栏，分别标出证据和结论",
    "reconcile": "已核实与待核实，按缺口金额等比显示",
    "ledger": "申请总额、明细占比与验收条件并列",
    "statement": "大字结论与行动说明",
}


def scene(key):
    return {
        "cover": "opening",
        "split": "photo",
        "kpi": "metrics",
        "focus": "narrative",
        "cards": "columns",
        "steps": "columns",
        "compare": "parallel",
        "dual": "evidence",
        "chart": "evidence",
        "table": "evidence",
        "closing": "statement",
        "quote": "statement",
        "divider": "statement",
    }.get(key, "all")


def measure(key, k):
    local = PROFILE.get(scene(key), {})
    return local[k] if local.get(k + "_sites", 0) >= 3 else PROFILE["all"][k]


def verified_parts(c, note):
    match = re.search(r"预算缺口(\d+(?:\.\d+)?)([^，。]+)，已确认和待核分别列示", note or "")
    if not match or len(c.items or []) != 2:
        return None
    unit = match[2]
    amounts = []
    for item in c.items:
        captures = re.findall(
            r"(?<![\d.,+\-−])(\d+(?:\.\d+)?)\s*" + re.escape(unit), item.body or ""
        )
        if len(captures) != 1:
            return None
        amounts.append(Decimal(captures[0]))
    if min(amounts) <= 0 or sum(amounts) != Decimal(match[1]):
        return None
    return amounts, unit


def options(key, c, code, ctx, note=None):
    if getattr(ctx, "direction", "auto") not in {
        "auto",
        "briefing",
        "annual",
        "journal",
        "editorial",
        "keynote",
    }:
        return {}
    modes = []
    if c.image:
        if key in {"cover", "split", "closing"}:
            modes = ["photo"]
    elif key == "cover" and quarterly(ctx):
        modes = ["opening"]
    elif key == "kpi" and len(c.items) == 3:
        modes = ["readout"] if "全年" in c.items[0].heading else ["peers"]
    elif key in {"cards", "focus"}:
        modes = ["brief"]
    elif key == "steps":
        modes = ["timeline"]
    elif key == "compare":
        modes = ["contrast"]
        if code == "R5" and verified_parts(c, note):
            modes.insert(0, "reconcile")
    elif key in {"quote", "closing"}:
        modes = ["statement"]
    elif (
        key == "table"
        and code == "P5"
        and len(c.table.headers) == 4
        and 2 <= len(c.table.rows) <= 5
    ):
        modes = ["ledger"]
    return {"study-" + k: LABEL[k] for k in modes}


def build(key, row, name, t, record, index, count, ctx):
    c = row.content
    p = Spread(c, t, row.placement, row.subject)
    mode = name.removeprefix("study-")
    accent, ink, muted = t.accent, t.foreground, t.secondary
    line = mix(p.bg, ink, 0.24)

    def txt(k, v, x, y, w, h, pt, col=None, bold=False, lines=1, align="left", number=False):
        p.text(
            k,
            v,
            x,
            y,
            w,
            h,
            pt,
            ink=col or ink,
            bold=bold,
            lines=lines,
            align=align,
            face=t.number_font if number else t.body_font,
        )

    def num(k, v, x, y, w, h, pt, col=None, align="left"):
        txt(k, v, x, y, w, h, pt, col or accent, True, 1, align, True)

    m = max(t.margin, min(0.94, W * measure(key, "margin")))
    w = W - 2 * m
    gap = max(t.gap, min(0.70, w * measure(key, "gap")))
    body = max(18, min(21, round(measure(key, "body"))))
    head = min(37, max(t.heading_pt, round(measure(key, "headline"))))

    def headline():
        p.title(m, 0.52, w, 1.01, head)

    def rule(x, y, d, color=None, height=0.014):
        p.paint(x, y, d, height, color or line)

    page_ink = muted
    if mode == "opening":
        series, unit = quarterly(ctx)
        # One column carries the topic, the other is a labelled quantitative axis.
        rule(m, 0.51, w, ink, 0.026)
        txt("subtitle", c.subtitle, m, 0.74, w * 0.57, 0.61, 18, ink, True)
        txt(
            "chartHeading",
            series.heading + "  /  " + unit,
            m + w * 0.59,
            0.74,
            w * 0.41,
            0.61,
            18,
            muted,
            True,
            align="right",
        )
        d = w * max(0.37, min(0.48, measure("cover", "photo")))
        col = d / 4
        start = m + w - d
        hero = w - d - gap
        txt("kicker", c.kicker, m, 2.03, hero, 0.94, 36, accent, True, number=True)
        p.title(m, 3.04, hero, 2.12, round(measure("cover", "headline")), lines=2)
        peak = max(q.value for q in series.points)
        for j, q in enumerate(series.points):
            x = start + j * col
            height = 3.27 * q.value / peak
            dark = q.value == peak
            if height > 0.008:
                p.paint(
                    x + 0.15 * col,
                    5.54 - height,
                    0.7 * col,
                    height,
                    accent if dark else mix(p.bg, accent, 0.43),
                )
            num(
                f"coverV{j}",
                fmt(q.value),
                x,
                5.54 - height - 0.59,
                col,
                0.53,
                19,
                accent if dark else ink,
                "center",
            )
            txt(f"coverL{j}", q.label, x, 5.68, col, 0.45, 16, muted, True, align="center")
        rule(m, 6.56, w, ink, 0.02)
    elif mode == "photo":
        # Real user asset only. No textures or sample media are stored.
        d = w * max(0.34, min(0.55, measure("split", "photo")))
        usable = w - d - gap
        p.image(m + w - d, 0.55, d, 5.99)
        rule(m, 0.55, usable, accent, 0.04)
        txt("kicker", c.kicker, m, 0.84, usable, 0.7, 19, accent, True)
        p.title(m, 1.60, usable, 2.22, min(54, round(measure("split", "headline"))), lines=2)
        txt("subtitle", c.subtitle, m, 4.06, usable, 2.37, body, muted, False, 5)
    elif mode == "readout":
        headline()
        rule(m, 1.66, w, accent, 0.035)
        primary = c.items[0]
        txt("h0", primary.heading, m, 2.04, w * 0.36, 0.65, 20, muted, True)
        num("v0", primary.value, m, 2.82, w * 0.64, 1.80, 83)
        txt("b0", primary.body, m, 4.97, w * 0.55, 1.18, 20, ink, False, 2)
        d = w * 0.326
        x = m + w - d
        for j, it in enumerate(c.items[1:], 1):
            y = 2.0 + 2.36 * (j - 1)
            if j == 2:
                rule(x, y - 0.23, d)
            txt(f"h{j}", it.heading, x, y, d, 0.52, 18, muted, True)
            num(f"v{j}", it.value, x, y + 0.57, d, 0.89, 34, ink)
            txt(f"b{j}", it.body, x, y + 1.49, d, 0.62, 18, muted)
        rule(m, 6.47, w)
    elif mode in {"brief", "peers", "timeline"}:
        n = len(c.items)
        d = (w - (n - 1) * gap) / n
        if c.subtitle:
            p.title(m, 0.58, w, 0.69, 23, ink=muted)
            txt("subtitle", c.subtitle, m, 1.53, w, 1.74, 45, ink, True, 2)
            y = 3.88
        else:
            headline()
            y = 2.03
        if mode == "timeline":
            rule(m, y + 0.48, w, line, 0.025)
        for j, it in enumerate(c.items):
            x = m + j * (d + gap)
            if mode == "peers":
                rule(x, y, d, accent, 0.035)
                txt(f"h{j}", it.heading, x, y + 0.28, d, 0.67, 21, ink, True)
                num(f"v{j}", it.value, x, y + 1.17, d, 1.55, 62)
                txt(f"b{j}", it.body, x, y + 3.02, d, 1.43, body, muted, False, 3)
            elif mode == "timeline":
                p.paint(x, y, 0.97, 0.97, accent)
                num(f"n{j}", f"{j + 1:02}", x, y + 0.15, 0.97, 0.67, 24, t.on_accent, "center")
                txt(f"h{j}", it.heading, x, y + 1.44, d, 0.94, 26, ink, True, 2)
                txt(f"b{j}", it.body, x, y + 2.60, d, 1.95, body, muted, False, 4)
            else:
                rule(x, y, d, accent, 0.033)
                if not c.subtitle:
                    num(f"n{j}", f"{j + 1:02}", x, y + 0.2, d, 1.13, 41)
                top = y + (0.24 if c.subtitle else 1.64)
                txt(f"h{j}", it.heading, x, top, d, 0.68, 21, ink, True)
                txt(
                    f"b{j}",
                    it.body,
                    x,
                    top + 0.87,
                    d,
                    1.65 if c.subtitle else 2.05,
                    body,
                    muted,
                    False,
                    3 if c.subtitle else 4,
                )
    elif mode in {"contrast", "reconcile"}:
        headline()
        d = (w - gap) / 2
        split = verified_parts(c, row.source_note) if mode == "reconcile" else None
        if split:
            amounts, unit = split
            cut = w * float(amounts[0] / sum(amounts))
            if min(cut, w - cut) < 0.02:
                raise ValueError("比例过小")
            p.box("amountBar0", "rect", m, 1.78, cut, 0.56, fill=accent)
            p.box("amountBar1", "rect", m + cut, 1.78, w - cut, 0.56, fill=muted)
            if min(cut, w - cut) >= 1.38:
                for j, value in enumerate(amounts):
                    pct = fmt(
                        (value * 100 / sum(amounts)).quantize(
                            Decimal(".1"), rounding="ROUND_HALF_UP"
                        )
                    )
                    num(
                        f"segment{j}",
                        pct + "%",
                        m + (cut if j else 0),
                        1.905,
                        w - cut if j else cut,
                        0.42,
                        18,
                        p.bg if j else t.on_accent,
                        "center",
                    )
        for j, it in enumerate(c.items):
            x = m + j * (d + gap)
            color = accent if not j else muted
            if split:
                txt(f"state{j}", ["已确认", "待核实"][j], x, 2.48, d, 0.58, 19, color, True)
                num(f"amount{j}", fmt(amounts[j]) + " " + unit, x, 3.09, d, 1.23, 46, color)
                y = 4.50
            else:
                rule(x, 1.9, d, color, 0.035)
                y = 2.34
            txt(f"h{j}", it.heading, x, y, d, 0.61, 21 if split else 24, ink, True)
            txt(
                f"b{j}",
                it.body,
                x,
                y + 0.75,
                d,
                1.52 if split else 2.58,
                18,
                muted,
                False,
                3 if split else 5,
            )
    elif mode == "ledger":
        rows = c.table.rows
        if not all(re.fullmatch(r"\d+(?:\.\d+)?", r[2]) for r in rows):
            raise ValueError("预算口径不符")
        amounts = [Decimal(r[2]) for r in rows]
        total = sum(amounts)
        if total <= 0:
            raise ValueError("预算总额不为正数")
        headline()
        amt = fmt(total)
        rule(m, 1.65, w, ink, 0.018)
        txt(
            "status",
            "待审批" if "尚未获批" in (row.source_note or "") else "申请总额",
            m,
            1.95,
            w * 0.14,
            0.62,
            20,
            ink,
            True,
        )
        tw = min(w * 0.25, 0.32 * len(amt) + 0.10)
        num("total", amt, m + w * 0.15, 1.77, tw, 1.02, 39)
        txt("unit", c.unit, m + w * 0.15 + tw + 0.06, 1.97, w * 0.1, 0.55, 18, muted)
        cols = [0, 0.16, 0.305, 0.45, 0.77, 1]
        for j, r in enumerate([c.table.headers, *rows]):
            y = 2.86 + j * 3.34 / len(rows)
            if j:
                rule(m, y - 0.07, w, accent if j == 1 else line)
                v = amounts[j - 1]
                if v:
                    width = w * 0.14 * float(v / max(amounts))
                    if width < 0.012:
                        raise ValueError("明细条形过短")
                    p.box(
                        f"amountBar{j - 1}",
                        "rect",
                        m + w * 0.595,
                        y + 0.032,
                        width,
                        0.245,
                        fill=accent if v == max(amounts) else mix(p.bg, accent, 0.56),
                    )
            for k, val in enumerate(r):
                u = k + int(k == 3)
                txt(
                    f"v{j}x{k}",
                    val,
                    m + w * cols[u],
                    y,
                    w * (cols[u + 1] - cols[u]) - 0.08,
                    0.54,
                    18,
                    muted if not j else accent if k == 2 else ink,
                    bool(j and k == 2),
                    align="right" if k == 2 else "left",
                )
            pct = (
                "占比"
                if not j
                else fmt(
                    (amounts[j - 1] * 100 / total).quantize(Decimal(".1"), rounding="ROUND_HALF_UP")
                )
                + "%"
            )
            txt(
                f"pct{j - 1}" if j else "shareHeading",
                pct,
                m + w * 0.45,
                y,
                w * 0.125,
                0.54,
                18,
                muted,
                align="right",
            )
    elif mode == "statement":
        m = max(m, min(1.08, measure("closing", "margin") * W))
        w = W - 2 * m
        rule(m, 0.76, w, accent, 0.045)
        p.title(
            m, 1.67, w, 2.22, min(57, round(measure("closing", "headline")) + 6), ink=ink, lines=2
        )
        txt("subtitle", c.subtitle, m, 4.51, w * 0.86, 1.47, 22, accent, False, 3)
        rule(m, 6.47, w)
    else:
        raise ValueError(name)
    txt("source", row.source_note, m, 6.94, w - 1.59, 0.40, 13, page_ink)
    txt(
        "folio",
        f"{index:02}   /   {count:02}",
        W - m - 1.31,
        6.94,
        1.31,
        0.37,
        13,
        page_ink,
        align="right",
        number=True,
    )
    underlays(p.layers)
    record.native_shapes = sum(r["kind"] == "rect" for r in p.layers)
    record.source = "公开样本统计 · " + LABEL[mode]
    record.diagnostics.update(study_margin=m, study_gutter=gap)
    return PagePlan(
        slide_id=row.slide_id,
        title=c.title,
        purpose=row.purpose,
        role=LAYOUTS[key].role,
        content=p.values,
        canvas={"background": p.bg, "layers": p.layers},
        evidence=row.evidence,
        source_claim_ids=row.source_claim_ids,
    )
