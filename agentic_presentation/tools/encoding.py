"""Identify an additional, verifiable reading of values from actual mark geometry.

The main data checks already reject malformed scales and labels. Here we recognize
relations, regardless of how the components were named or which source produced them.
"""

import re
from itertools import combinations, pairwise


def signed_columns(shapes, text, values):
    marks = []
    for t in text:
        v = str(values.get(t.id, "")).strip().replace("−", "-")
        if not re.fullmatch(r"[+-]\d+(?:\.\d+)?", v) or not float(v):
            continue
        n = float(v)
        hit = [
            s
            for s in shapes
            if not s.contour
            and 0.12 < s.width < 2
            and s.height > 0.02
            and abs(t.x + t.width / 2 - s.x - s.width / 2) < 0.01
            and abs((t.y + t.height - s.y) if n > 0 else (s.y + s.height - t.y)) < 0.1
        ]
        if len(hit) != 1:
            return False
        s = hit[0]
        marks.append((s.y + s.height if n > 0 else s.y, s.height / abs(n)))
    return len(marks) >= 2 and all(
        abs(y - marks[0][0]) < 0.004 and abs(h / marks[0][1] - 1) < 0.005 for y, h in marks
    )


def data_support(goal, shapes, text, values):
    if goal in ("variance", "trend") and signed_columns(shapes, text, values):
        return 1
    if goal in ("variance", "trend", "growth", "bridge", "parts"):
        # A signed horizontal variance or percent strip, directly labelled in the same row.
        refs = []
        for t in text:
            v = str(values.get(t.id, "")).strip().replace("−", "-")
            if not re.fullmatch(r"[+-]\d+(?:\.\d+)?", v) or float(v) == 0:
                continue
            bars = [
                s
                for s in shapes
                if 0.12 < s.height < 0.34
                and s.width > 0.02
                and abs(s.y + s.height / 2 - t.y - t.height / 2) < 0.02
                and s.x + s.width <= t.x
            ]
            if len(bars) == 1:
                b = bars[0]
                refs.append((b.x if float(v) > 0 else b.x + b.width, b.width / abs(float(v))))
        if len(refs) >= 2 and all(
            abs(x - refs[0][0]) < 0.005 and abs(w / refs[0][1] - 1) < 0.005 for x, w in refs
        ):
            return 1
    if goal == "parts":
        # Distinguish magnitude-bearing areas from equally sized containers.
        percents = []
        for t in text:
            match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*%", str(values.get(t.id, "")))
            if match:
                percents.append((t, float(match[1]) / 100))
        if not 2 <= len(percents) <= 5 or abs(sum(p for t, p in percents) - 1) > 0.015:
            return 0
        # Compare actual polygon areas with the complete set of labelled percentages.
        areas = []
        for s in shapes:
            if s.contour and len(s.contour) >= 12:
                pts = list(s.contour)
                a = (
                    abs(sum(x * v - y * u for (x, y), (u, v) in pairwise(pts + pts[:1])))
                    * s.width
                    * s.height
                    / 2
                )
                if a > 0.01:
                    areas.append(a)
        if (
            len(areas) == len(percents)
            and sum(areas) > 1
            and all(
                abs(a / sum(areas) - p) < 0.004
                for a, p in zip(sorted(areas), sorted(p for _, p in percents), strict=True)
            )
        ):
            return 1
        strips = [s for s in shapes if not s.contour and 0.1 < s.height < 0.3 and s.width > 0.025]
        widths = sum(s.width for s in strips)
        if len(strips) == len(percents) and all(
            abs(s.x - strips[0].x) < 0.002
            and abs(s.width / widths - p) < 0.001
            and abs(s.y + s.height / 2 - t.y - t.height / 2) < 0.008
            for s, (t, p) in zip(
                sorted(strips, key=lambda q: q.y),
                sorted(percents, key=lambda q: q[0].y),
                strict=True,
            )
        ):
            return 1
        blocks = []
        for t, p in percents:
            inside = [
                s
                for s in shapes
                if s.width > 1
                and s.height > 0.8
                and not s.contour
                and s.x <= t.x + 0.5 * t.width <= s.x + s.width
                and s.y <= t.y + 0.5 * t.height <= s.y + s.height
            ]
            if inside:
                blocks.append((min(inside, key=lambda s: s.width * s.height), p))
        if len(blocks) == len(percents):
            area = sum(s.width * s.height for s, _ in blocks)
            apart = all(
                min(a.x + a.width, b.x + b.width) - max(a.x, b.x) < 0.004
                or min(a.y + a.height, b.y + b.height) - max(a.y, b.y) < 0.004
                for (a, _), (b, _) in combinations(blocks, 2)
            )
            if (
                apart
                and area > 6
                and all(abs(s.width * s.height / area - p) < 0.006 for s, p in blocks)
            ):
                return 1
        # Parallel ribbon boundaries with level, same-width endpoints.
        ribbons = []
        for s in shapes:
            if not s.contour or len(s.contour) < 12 or s.width < 1 or len(s.contour) % 2:
                continue
            half = len(s.contour) // 2
            top = s.contour[:half]
            bottom = s.contour[half:][::-1]
            if not all(top[i][0] < top[i + 1][0] for i in range(half - 1)):
                continue
            thickness = [(b[1] - a[1]) * s.height for a, b in zip(top, bottom, strict=True)]
            if min(thickness) > 0.06 and max(thickness) - min(thickness) < 0.005:
                ribbons.append(thickness[0])
        if len(ribbons) == len(percents) and all(
            abs(w / sum(ribbons) - p) < 0.006
            for w, p in zip(sorted(ribbons), sorted(p for _, p in percents), strict=True)
        ):
            return 1
    if goal in ("growth", "trend", "variance"):
        targets = []
        for lane in shapes:
            if lane.width < 2 or not 0.2 < lane.height < 0.7:
                continue
            mid = lane.y + lane.height / 2
            group = [
                s
                for s in shapes
                if abs(s.y + s.height / 2 - mid) < 0.006
                and s.x >= lane.x - 0.04
                and s.x + s.width <= lane.x + lane.width + 0.05
            ]
            if any(
                abs(s.x - lane.x) < 0.004
                and s.width > 0.08
                and 0.18 < s.height / lane.height < 0.85
                for s in group
            ) and any(s.width < 0.08 and s.height > lane.height for s in group):
                targets.append(lane)
        if (
            len(targets) >= 2
            and max(s.x + s.width for s in targets) - min(s.x + s.width for s in targets) < 0.01
        ):
            return 1
    if goal == "bridge":
        # A continuous, signed stack with one label per segment, and an exact numeric ledger.
        signed = [
            float(str(v).replace("−", "-"))
            for v in values.values()
            if re.fullmatch(r"[+−-]\d+(?:\.\d+)?", str(v))
        ]
        if len(signed) < 3 or not min(signed) < 0 < max(signed):
            return 0
        for a in shapes:
            row = sorted(
                [
                    s
                    for s in shapes
                    if abs(a.y - s.y) < 0.003
                    and abs(a.height - s.height) < 0.003
                    and s.height > 0.4
                    and s.width > 0.7
                ],
                key=lambda s: s.x,
            )
            if len(row) < 2 or not all(abs(x.x + x.width - y.x) < 0.008 for x, y in pairwise(row)):
                continue
            for subset in combinations(signed[:7], len(row)):
                if not min(subset) < 0 < max(subset):
                    continue
                widths = sorted(s.width for s in row)
                amounts = sorted(map(abs, subset))
                if all(
                    abs(w / sum(widths) - v / sum(amounts)) < 0.003
                    for w, v in zip(widths, amounts, strict=True)
                ):
                    return 1
    return 0


def editorial(goal, main, panels):
    if goal not in ("argument", "rows", "comparison", "body", "sequence", "peers", "headline"):
        return 0.0
    # A visible statement with a separate aligned evidence column, or a rhythm
    # of large peer figures with matching baselines for the explanations.
    large = [t for t in main if t.size >= 32 and t.y > 1.55]
    matched = [t for t in main if t.x > 6 and t.size >= 17 and t.y >= 1.15]
    if any(t.x + t.width < 6 and t.height > 1.55 for t in large) and any(
        sum(abs(t.x - u.x) < 0.03 for u in matched) >= 4 for t in matched
    ):
        return 1.0
    if goal == "peers" and len(large) >= 3:
        anchors = [
            t for t in large if sum(abs(t.x - u.x) < 0.27 and u.size >= 17 for u in main) >= 3
        ]
        if len(anchors) >= 3 and max(t.y for t in anchors) - min(t.y for t in anchors) < 0.06:
            return 0.85
    if goal == "rows":
        paths = [s for s in panels if s.contour and s.width >= 1 and 0.40 < s.height < 1.7]
        if len(paths) >= 3 and all(
            any(
                t.x + t.width / 2 > s.x + s.width
                and abs(t.y + t.height / 2 - s.y - s.height / 2) < 0.05
                for t in main
            )
            and any(
                t.x + t.width / 2 < s.x and abs(t.y + t.height / 2 - s.y - s.height / 2) < 0.05
                for t in main
            )
            for s in paths
        ):
            return 0.9
    return 0.0
