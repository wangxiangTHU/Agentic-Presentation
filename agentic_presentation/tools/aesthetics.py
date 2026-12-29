"""Measured candidate ranking. No product, template, variant or source ID affects visual merit."""

import re
from collections import Counter
from math import dist
from statistics import median


def bounded(x, high=1.0):
    return min(high, max(0, x))


def geometry(nodes, plan, photo=0):
    # Character rectangles are the final browser coordinates after font substitution and reflow.
    cells = {}
    for e in nodes:
        rs = e["rows"]
        if not rs or e["id"] in ("source", "folio"):
            continue
        x = min(v["x"] for v in rs) / 1280
        y = min(v["y"] for v in rs) / 720
        w = max(v["r"] for v in rs) / 1280 - x
        h = max(v["b"] for v in rs) / 720 - y
        cells[e["id"]] = (x, y, w, h, e["pt"], len(rs))
    boxes = list(cells.values())
    title = cells.get("title", (0, 0, 1, 1, 1, 1))
    main = [
        v
        for k, v in cells.items()
        if k not in {"number", "kicker"} and not re.fullmatch("n[0-9]+", k)
    ]
    hero = max(main or boxes, key=lambda v: v[4])
    shapes = [r for r in plan.canvas.layers if r.kind == "rect"] if plan.canvas else []
    flat = [
        r for r in shapes if not r.contour and (r.material is None or r.material.geometry == "rect")
    ]
    blocks = [r for r in flat if r.height * r.width > 10]
    # Recognise true bars from geometry even if they were emitted as plain rectangles.
    vertical = [r for r in flat if 0.10 < r.width < 1.45 and r.height > 0.08]
    horizontal = [r for r in flat if 0.06 < r.height < 0.60 and r.width > 0.12]
    column_group = max(
        Counter(
            (round(r.width, 2), round(y, 2)) for r in vertical for y in (r.y, r.y + r.height)
        ).values(),
        default=0,
    )
    bar_group = max(
        Counter(
            (round(r.height, 2), round(x, 2)) for r in horizontal for x in (r.x, r.x + r.width)
        ).values(),
        default=0,
    )
    rail = any(r.height >= 5.4 and r.width < 10 for r in blocks)
    contiguous = any(
        abs(a.x + a.width - b.x) < 0.01
        and abs(a.y - b.y) < 0.01
        and abs(a.height - b.height) < 0.005
        and a.width + b.width > 8
        and a.height > 0.15
        for a in horizontal
        for b in horizontal
        if a != b
    )
    if photo > 0.05:
        family = "photo-left" if title[0] > 0.35 else "photo-right"
    elif any(r.id.startswith("sector") and r.contour for r in shapes):
        family = "radial"
    elif any(r.id.startswith("join") for r in shapes) and "net" in cells:
        family = "waterfall"
    elif len([r for r in shapes if r.contour and r.material]) >= 10:
        family = "sculpture"
    elif contiguous:
        family = "segmented"
    elif (
        title[2] < 0.34
        and (title[5] > 1 or title[1] > 0.17)
        and title[1] < 0.37
        and len(boxes) > 6
        and not rail
    ):
        family = "side-title"
    elif rail:
        family = "left-field" if blocks[0].x < 1 else "right-field"
    elif sum(k.startswith("span") for k in cells) >= 2 and bar_group >= 2:
        family = "timeline"
    elif column_group >= 3:
        family = "columns"
    elif bar_group >= 3:
        family = "horizontal-bars"
    elif any(r.height > 3 and r.width > 4.5 and r.width < 10 for r in blocks):
        family = "feature-panel"
    elif len(boxes) >= 12:
        family = "ledger"
    elif len(boxes) <= 4:
        family = "centered" if abs(title[0] + title[2] / 2 - 0.5) < 0.06 else "statement"
    else:
        points = [v for k, v in cells.items() if re.fullmatch("h[0-9]+", k)]
        family = (
            "parallel"
            if len(points) >= 2 and max(v[1] for v in points) - min(v[1] for v in points) < 0.08
            else "ranked"
            if hero[4] > 1.16 * title[4]
            else "list"
        )

    # Alignment includes right-aligned amounts and centered comparisons.
    def aligned(i, v):
        return any(
            i != j
            and (
                abs(v[0] - b[0]) < 0.009
                or abs(v[0] + v[2] - b[0] - b[2]) < 0.009
                or abs(v[0] + v[2] / 2 - b[0] - b[2] / 2) < 0.011
                or abs(v[1] - b[1]) < 0.013
            )
            for j, b in enumerate(boxes)
        )

    alignment = sum(aligned(i, v) for i, v in enumerate(boxes)) / len(boxes)
    left = min(v[0] for v in boxes)
    right = max(v[0] + v[2] for v in boxes)
    bottom = max(v[1] + v[3] for v in boxes)
    top = min(v[1] for v in boxes)
    body = [v[4] for v in boxes if v != hero and v[4] < 30]
    base = median(body or [19])
    contrast = hero[4] / max(14, base)
    hierarchy = bounded((contrast - 1.05) / 1.05)
    focal_weight = sum(v[4] >= hero[4] * 0.90 for v in main)
    # A single main claim and repeated equal peers are both legitimate.
    competing = max(0, focal_weight - 1) if hero == title else max(0, focal_weight - 3)
    return family, {
        "align": round(alignment, 3),
        "focus": round(hierarchy, 3),
        "font_ratio": round(contrast, 2),
        "rivals": competing,
        "spread_x": round(right - left, 3),
        "spread_y": round(bottom - top, 3),
        "title_lines": title[5],
        "primary_pt": round(hero[4], 2),
        "zone": round(hero[0] + hero[2] / 2, 3),
        "fields": len(blocks),
        "marks": len(shapes),
        "visual_lines": sum(v[5] for v in boxes),
    }


def relevance(row, code, cells):
    # Evaluate the evidence actually printed. A chart which omits the requested
    # comparison or a ledger losing its state cannot win on typography alone.
    c = row.content
    keys = cells.keys()
    if code in {"R2", "P3", "R3", "P1"}:
        n = len(c.charts[0].points) if c.charts else len(c.table.rows)
        ok = all(f"diff{i}" in keys for i in range(n))
        if code == "P1" and not all(f"pct{i}" in keys for i in range(n)):
            ok = False
        return 1 if ok else 0
    if code == "P4":
        return float(all(f"span{i}" in keys for i in range(len(c.table.rows))))
    if code == "P5":
        return float("total" in keys and "status" in keys and "pct0" in keys)
    if code == "R5" and row.source_note:
        return float("amount0" in keys and "amount1" in keys)
    if code in {"R6", "P2"}:
        return float(cells.get("subtitle", 0) > cells.get("title", 0))
    if code == "R1" or (c.items and "全年" in c.items[0].heading and c.items[0].value):
        return float(cells.get("v0", 0) > max(cells.get("v1", 0), cells.get("v2", 0)) * 1.18)
    if c.kicker and c.kicker.isdigit():
        return float(cells.get("title", 0) >= cells.get("kicker", 0))
    return None


def evaluate(trial, nodes, row, plan, code):
    from .public_patterns import PROFILE, measure, scene

    family, metrics = geometry(nodes, plan, trial.photo_fraction)
    trial.family = family
    trial.metrics.update(metrics)
    # Edge occupancy comes from the screenshot, not desired object bounds.
    sig = trial.signature
    changes = [
        abs(a - b)
        for i, a in enumerate(sig)
        for b in ([sig[i + 1]] if i % 8 < 7 else []) + ([sig[i + 8]] if i < 32 else [])
    ]
    edges = sum(v > 17 for v in changes) / max(1, len(changes))
    density = trial.metrics.get("text_area", 0)
    target = 0.04 if trial.group == "structure" else 0.09
    coverage = bounded(1 - abs(density - target) / (0.17 if trial.group != "structure" else 0.10))
    distribution = bounded(min(metrics["spread_x"] / 0.80, metrics["spread_y"] / 0.72))
    salience = bounded(edges / 0.225) * bounded((0.9 - edges) / 0.24)
    annotations = {e["id"]: e["pt"] for e in nodes}
    evidence = relevance(row, code, annotations)
    label_cost = 0
    if evidence is not None:
        label_cost = 0 if evidence else 12
    old = trial.score
    typography = bounded(
        1 - (max(0, trial.metrics.get("type_sizes", 4) - 4) * 0.125 + metrics["rivals"] * 0.13)
    )
    clear = bounded(
        1 - 0.16 * trial.metrics.get("tight_pairs", 0) - 0.25 * max(0, metrics["title_lines"] - 2)
    )
    # Never wash out overflow, contrast or actual short-line penalties.
    measured = bounded((old - 42) / 29)
    unbound = (
        0
        if row.content.charts
        or row.content.table
        or row.content.items
        or getattr(row, "relations", None)
        or "coverV0" in annotations
        else max(0, metrics["marks"] - 2)
    )
    # An annual opening can preview a complete, verified trend in a second visual channel.
    # Require exact labels, a scale and an explicit unit. No credit for unrelated ornament.
    trend = trial.layout == "cover" and all(
        trial.checks.get(k, {}).get("status") == "pass" for k in ("V01", "V04")
    )
    # Compare every implementation to the same publisher-balanced ranges. Reference
    # activity is measured on actual PowerPoint output, at the same downsampled size.
    observed = trial.diagnostics.get("visual_activity")
    match = 0
    if observed is not None:
        cohort = PROFILE.get(scene(trial.layout), {})
        if cohort.get("active_sites", 0) < 3:
            cohort = PROFILE["all"]
        target_activity = measure(trial.layout, "active")
        evidence_label = f"参考 {cohort['sites']} 个来源共 {cohort['pages']} 页"
        if trial.variant.startswith("industrial-"):
            from .industrial import PROFILE as industrial_profile

            goal = industrial_profile["activity"].get(trial.variant.split("-", 1)[1])
            if goal is not None:
                target_activity = goal
                trial.diagnostics["industrial_activity_target"] = goal
                evidence_label = "参考同构图的用户样图"
        target_ratio = measure(trial.layout, "ratio")
        trial.diagnostics.update(
            reference_activity=target_activity,
            reference_ratio=target_ratio,
            reference_pages=cohort["pages"],
            reference_sites=cohort["sites"],
        )
        content_density = bounded(1 - max(0, abs(observed - target_activity) - 0.08) / 0.36)
        emphasis = bounded(metrics["font_ratio"] / target_ratio)
        match = (
            5 * content_density
            + 2 * emphasis
            + 2 * bounded(metrics["align"] / measure(trial.layout, "align"))
        )
        trial.reasons.append(
            f"{evidence_label}，画面活跃区域{observed:.0%}，参考值{target_activity:.0%}"
        )
    ratio_valid = (
        code in {"P5", "R5"}
        and trial.checks.get("V02", {}).get("status") == "pass"
        and any(r.kind == "rect" and r.id.startswith("amountBar") for r in plan.canvas.layers)
    )
    components = {
        "reference_fit": match,
        "quantitative_link": 4 if ratio_valid else 0,
        "alignment": 11 * metrics["align"],
        "hierarchy": 15 * metrics["focus"],
        "field_balance": 9 * distribution + 6 * coverage,
        "edge_structure": 8 * salience,
        "type_discipline": 9 * typography,
        "separation": 10 * clear,
        "legibility": 18 * measured,
        "task_loss": -label_cost,
        "decoration": -min(8, unbound * 1.5),
        "trend": 4 if trend else 0,
    }
    trial.diagnostics.update({k: round(v, 3) for k, v in components.items()})
    if trial.variant.startswith("industrial-"):
        # Use measured crop loss after score normalization, not just as an input to
        # the legibility component, where it could be lost to clipping.
        if trial.photo_fraction:
            loss = max(0, 0.72 - trial.diagnostics.get("photo_retained", 1))
            components["crop_loss"] = -min(10, 24 * loss)
        if trial.layout == "steps" and getattr(row, "gallery", None):
            numbered = all(f"n{i}" in annotations for i in range(len(row.content.items)))
            components["sequence_cues"] = 3 if numbered else 0
        if any(
            getattr(r, "material", None) and r.material.geometry == "orbit"
            for r in plan.canvas.layers
        ):
            trial.family = "radial"
        if getattr(row, "gallery", None):
            photos = [layer for layer in plan.canvas.layers if layer.kind == "image"]
            trial.family = (
                "photo-split"
                if len(photos) == 1
                else "photo-grid"
                if "h0" in annotations and "n0" in annotations
                else "photo-band"
                if photos and all(abs(l.y - photos[0].y) < 0.015 for l in photos)
                else "photo-story"
            )
        trial.diagnostics.update({k: round(v, 3) for k, v in components.items()})
    if trial.variant.startswith("report-"):
        from .finance import preference

        components["visual_fit"] = preference(trial, row)
        trial.diagnostics["visual_fit"] = components["visual_fit"]
    trial.diagnostics.update(old_render_score=old, edge_share=round(edges, 3))
    trial.score = round(sum(components.values()), 2)
    trial.reasons.append(
        f"实测对齐 {metrics['align']:.0%}，主次字号比 {metrics['font_ratio']:.1f}，构图 {trial.family}"
    )


def prior(trial, code, requested=False):
    if requested:
        return 3
    # One shared budget for relevance, retrieval and user intent. No stacking.
    relevance = trial.diagnostics.get("decision_fit", 0)
    return round(
        max(
            -3,
            min(
                3,
                trial.diagnostics.get("retrieval", 0)
                + trial.diagnostics.get("context", 0)
                + relevance / 6,
            ),
        ),
        2,
    )


def transition(a, b):
    if a.group == "structure" or b.group == "structure":
        return 2 if a.family == b.family else 0
    # Reward a rhythm change, not random rail drift. Preserve grouping on labels.
    dx = abs(a.metrics["title_left"] - b.metrics["title_left"])
    same = a.family == b.family
    mass = abs(a.metrics["zone"] - b.metrics["zone"])
    tone = abs(a.brightness - b.brightness)
    # Compare centered thumbnails: a change of paper alone should not fake variety.
    sig_a = [v - 255 * a.brightness for v in a.signature]
    sig_b = [v - 255 * b.brightness for v in b.signature]
    rms = dist(sig_a, sig_b) / max(1, len(sig_a)) ** 0.5
    return (
        (6.5 if same else 0)
        + (3.5 if rms < 16 and mass < 0.12 else 0)
        + (1.25 if dx > 0.45 else 0)
        + (2 if tone > 0.52 else 0)
    )
