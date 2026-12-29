"""One decision pass for typed and desktop decks. Scores see geometry, content and pixels only."""

import math
import re
from dataclasses import dataclass
from statistics import median

import numpy as np
from PIL import Image

from . import local_clip
from .treatments import choices


def intent(key, c, code=None):
    if key in ("cover", "closing", "divider"):
        return "closing" if key == "closing" else "opener"
    if key == "table":
        from .press.compositions import quartiles

        if quartiles(c):
            return "interval"
    if c.image:
        return "photo"
    roles = {
        "R1": "headline",
        "R2": "variance",
        "R3": "bridge",
        "R4": "peers",
        "R5": "parts",
        "P1": "growth",
        "P3": "trend",
        "P4": "duration",
        "P5": "parts",
        "P6": "rows",
    }
    if code in roles:
        return roles[code]
    if key == "kpi" and c.items and re.search("全年|总计|总额", c.items[0].heading or ""):
        return "headline"
    return {
        "compare": "comparison",
        "kpi": "peers",
        "steps": "sequence",
        "agenda": "sequence",
        "matrix": "comparison",
        "focus": "argument",
        "quote": "argument",
        "chart": "growth",
        "dual": "trend",
        "table": "rows",
    }.get(key, "body")


def alternatives(key, photo, pin=None):
    available = choices(key, photo)
    if pin is not None:
        if pin not in available:
            raise ValueError(f"{key} supports only {', '.join(available)} for this input")
        return [pin]
    return available


def clip(x):
    return min(1.0, max(0.0, float(x)))


def pixel_stats(pic):
    small = np.asarray(
        pic.convert("L").resize((96, 54), Image.Resampling.LANCZOS), dtype=np.float32
    )
    mass = np.abs(np.diff(small, axis=0, prepend=small[:1])) + np.abs(
        np.diff(small, axis=1, prepend=small[:, :1])
    )
    mass = np.minimum(mass, 105)
    total = max(float(mass.sum()), 1)
    mx = float(mass.sum(0) @ np.linspace(0, 1, 96)) / total
    my = float(mass.sum(1) @ np.linspace(0, 1, 54)) / total
    color = np.asarray(pic.convert("RGB").resize((96, 54)), dtype=np.float32) / 255
    # Chromatic contrast against the page's own field, including gradients and native marks.
    chroma = color - color.mean(axis=2, keepdims=True)
    saturation = np.linalg.norm(chroma - np.median(chroma, axis=(0, 1)), axis=2)
    return {
        "color_area": round(float((saturation > 0.19).mean()), 4),
        "balance": round(1 - clip(2 * math.hypot(mx - 0.5, my - 0.5)), 4),
        "brightness": round(float(small.mean()) / 255, 4),
        "activity": round(float((mass > 14).mean()), 4),
        "ink_spread": round(float(small.std()) / 128, 4),
    }


@dataclass
class Option:
    score: float
    kind: str
    factors: dict
    vector: tuple
    layout: str


def judge(plan, goal, pic, medium, wrap, contrast, retained, warnings, model, source_note=None):
    """No producer, trial, layer naming convention, or fixed palette is available here."""
    layers = plan.canvas.layers
    txt = [f for f in layers if f.kind == "text"]
    if not txt:
        raise ValueError("Missing editable text")
    sizes = [f.size for f in txt]
    lead = max(sizes)
    normal = median(sizes)
    target = {"stage": 22, "screen": 18, "handout": 16}.get(medium, 18)
    book = goal in ("opener", "closing")
    bounded = goal in (
        "interval",
        "rows",
        "duration",
        "parts",
        "trend",
        "growth",
        "bridge",
        "variance",
    )
    # Discover the running head from a page count, including the label on its baseline.
    folio = next(
        (
            f
            for f in txt
            if re.fullmatch(r"\s*\d{1,2}\s*/\s*\d{1,2}\s*", str(plan.content.get(f.id, "")))
        ),
        None,
    )
    main = [
        f
        for f in txt
        if not (folio and f.size <= folio.size + 1 and abs(f.y - folio.y) < 0.12)
        and not (source_note and plan.content.get(f.id) == source_note)
        and not (
            bounded and f.size >= 14 and re.fullmatch(r"Q[1-4]", str(plan.content.get(f.id, "")))
        )
    ]
    main = main or txt
    small = sum(clip((target - 1 - f.size) / 6) for f in main) / len(main)
    title = next(
        (f for f in txt if plan.content.get(f.id) == plan.title or f.id not in plan.content),
        max(txt, key=lambda f: f.size),
    )
    # Alignment is relative to other objects on the same slide.
    xs = [
        (f.x if f.align == "left" else f.x + f.width if f.align == "right" else f.x + f.width / 2)
        for f in txt
    ]
    ys = [f.y + f.height / 2 for f in txt]
    aligned = sum(
        any(
            i != j and (abs(xs[i] - xs[j]) < 0.075 or abs(ys[i] - ys[j]) < 0.086)
            for j in range(len(txt))
        )
        for i in range(len(txt))
    ) / len(txt)
    occupants = [
        f
        for f in layers
        if f.kind in ("rect", "bar", "image")
        and f.width * f.height > 0.025
        and f.width * f.height < 80
    ]
    # Compare a common baseline and data variation, independent of the drawing library.
    marks = [
        f
        for f in occupants
        if f.kind != "image"
        and f.height > 0.064
        and f.width > 0.064
        and f.width < 10
        and f.height < 5
    ]

    def supports_bars(horizontal):
        buckets = {}
        for f in marks:
            length, weight = (f.width, f.height) if horizontal else (f.height, f.width)
            if weight > 1.15:
                continue
            for edge in (f.x, f.x + f.width) if horizontal else (f.y, f.y + f.height):
                buckets.setdefault((round(edge * 9), round(weight * 11)), []).append(length)
        return max(
            [0] + [len(a) for a in buckets.values() if len(a) >= 2 and max(a) - min(a) > 0.085]
        )

    horizontal, vertical = supports_bars(True), supports_bars(False)
    # Count data-bearing intervals, not a style name. The data audit independently
    # verifies the anchors and their values before any such option can be ranked.
    dots = [
        f
        for f in occupants
        if getattr(f, "material", None) and f.material.geometry == "ellipse" and f.width < 0.4
    ]
    spans = [
        f
        for f in marks
        if f.height <= 0.31
        and f.width > 0.18
        and any(
            f.x - 0.02 <= d.x + d.width / 2 <= f.x + f.width + 0.02
            and abs((f.y + f.height / 2) - (d.y + d.height / 2)) < 0.025
            for d in dots
        )
    ]
    if goal == "interval":
        evidence = clip(len(spans) / 2)
    elif goal in ("growth", "variance", "trend", "duration"):
        evidence = clip((horizontal if goal == "growth" else max(horizontal, vertical)) / 3)
        if goal == "variance":
            # Signed differences straddle the same zero line. A paired series does not.
            negative = any(re.match(r"^[−-][0-9]", str(v)) for v in plan.content.values())
            shared = any(
                abs(f.y - g.y - g.height) < 0.035
                and abs(f.width - g.width) < 0.02
                and abs(f.x - g.x) > 0.2
                for f in marks
                for g in marks
            )
            if negative and not shared:
                evidence *= 0.45
        elif goal == "trend":
            evidence *= clip(max(horizontal, vertical) / 6)
        if goal in ("growth", "trend", "variance") and len(spans) >= 2 and len(dots) >= 4:
            evidence = 1.0
    elif goal == "headline":
        values = [
            f.size
            for f in txt
            if re.search(r"\d", str(plan.content.get(f.id, ""))) and f.size >= target + 4
        ]
        values.sort(reverse=True)
        evidence = (
            clip((values[0] / max(values[1] if len(values) > 1 else normal, 1) - 1) / 0.9)
            if values
            else 0
        )
    elif goal == "parts":
        evidence = clip(
            sum("%" in str(plan.content.get(f.id, "")) for f in txt) / 2
        ) * 0.6 + 0.4 * clip(len(marks) / 3)
    elif goal == "photo":
        evidence = clip(sum(f.width * f.height for f in occupants if f.kind == "image") / 35)
    elif goal == "bridge":
        evidence = clip(sum(1 for f in marks if f.height > 0.18 and f.width > 0.24) / 4)
    elif goal == "peers":
        values = [
            f.size
            for f in txt
            if re.search(r"\d", str(plan.content.get(f.id, ""))) and f.size >= 24
        ]
        evidence = clip(len(values) / 3) * clip(min(values, default=0) / 40)
    else:
        evidence = aligned
    from .encoding import data_support, editorial

    # A target tick can be narrower than the area cutoff for visual mass.
    data_shapes = [f for f in layers if f.kind in ("bar", "rect")]
    encoded = data_support(goal, data_shapes, txt, plan.content)
    if encoded and goal in ("trend", "growth", "variance", "parts", "bridge"):
        evidence = 1.0
    stats = (
        pixel_stats(pic)
        if pic
        else {"brightness": 0.7, "balance": 0.7, "activity": 0.15, "ink_spread": 0.45}
    )
    if model and pic:
        stats.update(model.measure(pic, goal))
    stats.update(
        type_floor=int(min(f.size for f in main) >= 16),
        large_field=round(max((f.width * f.height for f in occupants), default=0) / 100, 3),
        title_x=round(title.x / 13.333, 4),
        title_y=round(title.y / 7.5, 4),
        title_size=title.size,
        folio_x=round(folio.x / 13.333, 4) if folio else -1.0,
        folio_y=round(folio.y / 7.5, 4) if folio else -1.0,
        lead=lead,
        aligned=round(aligned, 3),
        support=round(evidence, 4),
        body_size=normal,
    )
    size_groups = len({round(v / 3) for v in sizes})
    # Penalize a second reading of the same categorical key. A numeral, unit or
    # repeated entry in the primary data is not a legend. Count only extra labels.
    names = [str(plan.content.get(t.id, "")).strip() for t in main]
    repeated = sum(
        names.count(v) - 1
        for v in set(names)
        if len(v) >= 2
        and not re.search(r"\d", v)
        and any(
            t.id.startswith(("tag", "name", "col")) and plan.content.get(t.id) == v for t in main
        )
    )
    # Soft targets have diminishing returns. User-selected direction and factual validity
    # are enforced outside this function, not priced into the utility.
    scales = {
        "redundant_keys": -min(4, repeated * 1.25) if goal == "parts" else 0,
        "quantitative_encoding": 4.0 * encoded,
        "reading_groups": 3.75 * editorial(goal, main, occupants),
        "readability": 19 * (1 - small) + 4 * clip((contrast - 3) / 4),
        "hierarchy": 8 * clip((lead / normal - 1) / (0.62 if bounded else 1.05))
        + 6 * clip(lead / (48 if book else 34)),
        "axes": 7 * aligned,
        "message": (12 if bounded or goal in ("peers", "headline") else 5) * evidence,
        "mass": 8 * stats["balance"] + 4 * clip(stats["ink_spread"] / 0.45),
        "coverage": 7 * clip(stats["activity"] / (0.097 if book else 0.17))
        - 8 * clip((stats["activity"] - 0.46) / 0.25),
        "typography": 6
        - 1.2 * max(0, size_groups - 6)
        - min(5, 1.8 * max(0, wrap - (3 if book else 2))),
        "range_support": 3.5 * clip(len(spans) / 3)
        if goal in ("interval", "growth", "trend", "variance")
        else 0.0,
        "crop": -12 * (1 - retained),
        "warnings": -10 * warnings,
        # Reserve the opening for a visual focal point. Sparse introductions do not
        # compete with dense tables on column alignment or a count of text boxes.
        "focus": (
            5 * clip(stats.get("color_area", 0) / 0.11)
            + 5 * clip((lead - 38) / 21)
            - 0.7 * max(0, len(main) - 5)
        )
        if book
        else 0.0,
    }
    stats.update({k: round(v, 4) for k, v in scales.items()})
    from .encoding import signed_columns
    from .page_preference import measure

    stats.update(
        measure(
            goal,
            main,
            data_shapes,
            plan.content,
            title,
            encoded,
            goal in ("variance", "trend") and signed_columns(data_shapes, txt, plan.content),
        )
    )
    stats["geometry"] = round(sum(scales.values()) + stats["case_vote"], 4)
    # A coarse occupancy signature derived from actual geometry, independent of style name.
    vector = np.zeros((2, 3, 4))
    for f in txt + occupants:
        col = min(3, max(0, int((f.x + 0.5 * f.width) / 3.334)))
        row = min(2, max(0, int((f.y + 0.5 * f.height) / 2.5)))
        vector[int(f.kind != "text"), row, col] += (
            f.size**1.3 if f.kind == "text" else f.width * f.height
        )
    for plane in vector:
        plane /= max(0.01, plane.sum())
    stats["anchor_x"] = round(min(f.x for f in txt if f.size >= 0.95 * lead) / 13.333, 3)
    stats["anchor_y"] = round(min(f.y for f in txt if f.size >= 0.95 * lead) / 7.5, 3)
    return stats, tuple(vector.ravel().tolist())


def distance(a, b):
    return min(1, sum(abs(x - y) for x, y in zip(a.vector, b.vector, strict=True)) / 2.35)


def consistency(a, b):
    """Mismatch between two inferred title systems. No preferred coordinate or font."""

    def delta(key):
        return abs(a[key] - b[key])

    return (
        3 * clip((delta("title_y") - 0.014) / 0.085)
        + 1.6 * clip((delta("title_x") - 0.01) / 0.08)
        + 1.5 * clip((delta("title_size") - 2) / 10)
        + 3 * clip((delta("folio_y") + delta("folio_x") - 0.025) / 0.45)
    )


def transition(a, b, prev, first, last):
    # Semantic equals need consistency. Unrelated claims benefit from a change of composition.
    d = distance(a, b)
    structure = {"opener", "closing"}
    anchor = min(
        1,
        abs(a.factors["anchor_x"] - b.factors["anchor_x"])
        + abs(a.factors["anchor_y"] - b.factors["anchor_y"]),
    )
    cost = 0.0
    if a.kind not in structure and b.kind not in structure:
        if a.factors.get("briefing_grid") and b.factors.get("briefing_grid") and a.kind != b.kind:
            cost += 7
        cost += 1.5 * anchor + consistency(a.factors, b.factors)
        if a.kind != b.kind:
            cost += 4 * clip((0.46 - d) / 0.46)
        else:
            cost += 1.4 * d
        if prev and d < 0.33 and distance(prev, a) < 0.33:
            cost += 5
        # A large repeated panel is visually dominant even when text density changes.
        # Retain the option when the next page continues the same comparison.
        if a.kind != b.kind:
            area = b.factors.get("large_field", 0)
            if area > 0.18 and abs(area - a.factors.get("large_field", 0)) < 0.012 and d < 0.62:
                cost += 5
            if (
                a.factors.get("quantitative_encoding")
                and b.factors.get("quantitative_encoding")
                and d < 0.52
            ):
                cost += 4.5
    if last and first.kind == "opener" and b.kind == "closing":
        # Keep graphic and purely typographic bookends from being paired accidentally.
        first_area = first.factors.get("color_area", 0)
        last_area = b.factors.get("color_area", 0)
        cost += 5 * abs(clip(first_area / 0.065) - clip(last_area / 0.065))
        cost += 7 * clip(
            abs(first.factors.get("color_area", 0) - b.factors.get("color_area", 0)) / 0.13
        )
        cost += 4 * distance(first, b) + 8 * abs(
            first.factors["brightness"] - b.factors["brightness"]
        )
    return round(cost, 3)


def optimize(rows):
    # Exact second-order search, with a bookend and shared chapter state.
    states = {(j, None, j, None): (o.score, [j], [0.0]) for j, o in enumerate(rows[0])}
    for i, row in enumerate(rows[1:], 1):
        nxt = {}
        for (first, older, last, chapter), (value, path, costs) in states.items():
            for j, cand in enumerate(row):
                penalty = transition(
                    rows[i - 1][last],
                    cand,
                    rows[i - 2][older] if older is not None else None,
                    rows[0][first],
                    i == len(rows) - 1,
                )
                anchor = chapter
                if cand.layout == "divider":
                    if anchor is None:
                        anchor = (i, j)
                    else:
                        penalty += 6 * distance(rows[anchor[0]][anchor[1]], cand)
                score = value + cand.score - penalty
                k = (first, last, j, anchor)
                if k not in nxt or score > nxt[k][0]:
                    nxt[k] = (score, [*path, j], [*costs, penalty])
        states = nxt
    return max(states.values(), key=lambda x: x[0])[1:]


class Engine:
    """Both API adapters submit validated plans here before choosing any slide."""

    def __init__(
        self, mode="auto", medium="screen", *, commercial=False, briefing=False, industry=None
    ):
        from ..distill import active

        self.library = active(industry)
        self.briefing = briefing
        self.commercial = commercial
        self.model = local_clip.load(mode)
        self.medium = medium
        self.rows = []

    def add(self, key, goal, items, *, source_note=None):
        row = []
        for plan, pic, wrap, contrast, retained, warnings in items:
            factors, vec = judge(
                plan,
                goal,
                pic,
                self.medium,
                wrap,
                contrast,
                retained,
                warnings,
                self.model,
                source_note,
            )
            # Compact meeting handouts benefit from a light field and sparse highlights.
            # Text and measurement accuracy remain hard constraints for both routes.
            if self.briefing and goal not in ("opener", "closing", "photo") and pic:
                density = max(factors["color_area"], 1 - factors["brightness"])
                # Permit a single focal field. Penalise a full dark sheet, not every accent.
                factors["briefing_ink"] = round(-8 * clip((density - 0.54) / 0.32), 4)
                factors["briefing_grid"] = factors["grid_reading"]
                compact = (
                    0 <= factors["folio_y"] < 0.17
                    and factors["folio_x"] > 0.68
                    and factors["title_y"] < 0.12
                    and factors["title_x"] < 0.1
                )
                lookup = goal in {"rows", "bridge", "interval", "duration"}
                factors["briefing_group"] = round(
                    (2 if lookup else -3) * factors["grid_reading"], 4
                )
                factors["briefing_structure"] = round(
                    (
                        3.5 * int(compact)
                        + 2
                        * max(
                            factors["aligned_peers"],
                            factors["signed_columns"],
                            factors["focal_statement"],
                        )
                    )
                    * factors["type_floor"],
                    4,
                )
                factors["geometry"] = round(
                    factors["geometry"]
                    + factors["briefing_ink"]
                    + factors["briefing_structure"]
                    + factors["briefing_group"],
                    4,
                )
            if self.library:
                from ..distill import affinity

                matches, bonus = affinity(self.library, goal, plan, factors)
                factors["template_matches"] = matches
                factors["template_vote"] = bonus
                factors["geometry"] = round(factors["geometry"] + bonus, 4)
            row.append(Option(factors["geometry"], goal, factors, vec, key))
        # Enforce the projection floor when an equally constrained alternative exists.
        if any(o.factors["type_floor"] for o in row) and self.medium != "handout":
            for o in row:
                o.factors["small_text_penalty"] = 0 if o.factors["type_floor"] else -12
                o.score += o.factors["small_text_penalty"]
        mid = median(x.factors.get("clip_margin", 0) for x in row)
        pref = median(x.factors.get("design_value", 0) for x in row)
        from .consensus import votes

        allow_domain = self.commercial and goal not in ("opener", "closing", "photo")
        votes([o.factors for o in row], allow_domain)
        share = 0.24 if goal in ("opener", "closing") else 0.72
        for o in row:
            delta = o.factors.get("clip_margin", 0) - mid
            learned = o.factors.get("design_value", 0) - pref
            o.factors["clip_vote"] = round(4.5 * (1 - share) * math.tanh(delta / 0.014), 4)
            o.factors["preference_vote"] = round(4.5 * share * math.tanh(learned / 0.75), 4)
            o.factors["visual_vote"] = round(
                o.factors["clip_vote"] + o.factors["preference_vote"], 4
            )
            o.factors["visual_vote"] = round(
                o.factors["visual_vote"] + o.factors["business_vote"], 4
            )
            o.score = round(o.score + o.factors["visual_vote"], 3)
        if self.library and self.library.get("version") == 14:
            from ..library import calibrate

            calibrate(row)
        self.rows.append(row)
        return row

    def choose(self):
        if not self.library or self.library.get("version") != 14:
            return optimize(self.rows)
        from dataclasses import replace

        from ..library import compatible

        base = [
            [replace(o, score=round(o.score - o.factors.get("template_vote", 0), 3)) for o in row]
            for row in self.rows
        ]
        # The control path must not include a learned candidate. Otherwise a new
        # closing slide can change the opening before the visual guard even runs.
        for row in base:
            if any(not item.factors.get("library_compiled") for item in row):
                for item in row:
                    if item.factors.get("library_compiled"):
                        item.score = -math.inf
        baseline, _ = optimize(base)
        guarded = []
        for row, j in zip(self.rows, baseline, strict=True):
            origin = row[j]
            guarded.append(
                [
                    o
                    if o is origin or compatible(origin.factors, o.factors)
                    else replace(o, score=-math.inf)
                    for o in row
                ]
            )
        return optimize(guarded)
