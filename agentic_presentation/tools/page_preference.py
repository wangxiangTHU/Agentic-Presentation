"""Bounded case-based design priors. No ground-truth votes or model labels inferred."""

import json
import re
from functools import lru_cache
from pathlib import Path
from statistics import mean


@lru_cache(maxsize=1)
def examples():
    return json.loads(
        (Path(__file__).parents[1] / "vendor" / "page-decisions.json").read_text("utf-8")
    )["rows"]


def grid(text):
    """Three aligned records containing at least two cells each. Ignore shallow captions."""
    rows = []
    for t in sorted(text, key=lambda t: t.y + t.height / 2):
        mid = t.y + t.height / 2
        if mid < 1.67 or t.width > 8.0 or t.size < 15:
            continue
        if not rows or mid - rows[-1][0] > 0.21:
            rows.append((mid, []))
        rows[-1][1].append(t)
    for y, first in rows:
        if len(first) < 2:
            continue
        hits = []
        for z, other in rows:
            if z < y:
                continue
            common = sum(
                any(abs(t.x - s.x) < 0.13 and abs(t.width - s.width) < 0.32 for s in other)
                for t in first
            )
            if common >= 2:
                hits.append(z)
        if len(hits) >= 3 and hits[-1] - hits[0] > 1.46:
            return 1
    return 0


def measure(goal, main, shapes, content, title, encoded, vertical):
    body = [t for t in main if t is not title and t.y > 1.35]

    def value(t):
        return str(content.get(t.id, "")).strip()

    nums = [t for t in body if re.fullmatch(r"[^\d]{0,3}\d[\d.,\s]*[^\d]{0,4}", value(t))]
    leads = sorted(nums, key=lambda t: -t.size)
    large = [t for t in leads if t.size >= 38]
    parallel = len(large) >= 3 and max(t.y for t in large) - min(t.y for t in large) < 0.38
    table = int(not parallel and grid(body))
    primary = bool(len(leads) >= 3 and leads[0].size >= max(42, 1.43 * leads[1].size))

    def bound(t):
        return any(
            t is not s
            and s.size >= 17
            and not re.search(r"\d", value(s))
            and (
                abs(s.y + s.height / 2 - t.y - t.height / 2) < 0.28
                and min(abs(s.x - t.x - t.width), abs(t.x - s.x - s.width)) < 0.65
                or abs(s.x - t.x) < 0.18
                and min(abs(s.y - t.y - t.height), abs(t.y - s.y - s.height)) < 0.94
            )
            for s in body
        )

    grouped = bool(len(large) >= 3 and all(bound(t) for t in large))
    direct = [t for t in nums if value(t).endswith("%") and bound(t)]
    spine = any(
        s.width > 5
        and s.height < 0.09
        and 2.3 < s.y < 5.5
        and sum(
            abs(m.y + m.height / 2 - s.y) < 0.16
            and 0.14 < m.height < 0.6
            and abs(m.height - m.width) < 0.02
            for m in shapes
        )
        >= 3
        for s in shapes
    )
    focal = any(t.size >= title.size * 1.10 and t.width > 5 for t in body)
    # These are transfer heuristics, not the authors' numerical ratings.
    signals = {
        "signed": 1 if encoded and vertical else 0.5 if encoded else -0.6,
        "compare": 1 if encoded else 0,
        "lead": 1 if primary and not table else -0.35,
        "units": 1 if grouped and parallel else 0.5 if grouped or primary else 0,
        "focus": -1 if table else 1 if primary or focal or vertical else 0.35 if encoded else 0,
        "path": 1 if spine else 0,
        "group": 1 if focal and not table else -0.5 if table else 0,
        "bind": 1 if len(direct) >= 2 and encoded else 0.4 if encoded else 0,
    }
    used = {}
    for row in examples():
        if goal in row["goals"]:
            used.setdefault(row["scope"], {})[row["id"]] = signals[row["proxy"]]

    # Normalize each scope independently. Several chart articles cannot outweigh a slide.
    def support(scope):
        return mean(used[scope].values()) if scope in used else 0.0

    return {
        "grid_reading": table,
        "aligned_peers": int(parallel),
        "focal_statement": int(focal),
        "signed_columns": int(vertical),
        "case_vote": round(5 * support("slide") + 1.5 * support("chart"), 4),
        **{"case_" + k: v for group in used.values() for k, v in group.items()},
    }
