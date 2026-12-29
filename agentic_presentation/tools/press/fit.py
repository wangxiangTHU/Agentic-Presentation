"""One bounded repair pass, preserving every source value and any explicit user selection."""

import json
from itertools import combinations


def inspect(page, boxes):
    if boxes is None or not page.plan.canvas:
        return None
    target = {r.id: r for r in page.plan.canvas.layers if r.kind == "text"}
    if not target.keys() <= boxes.keys():
        return None
    problems = []
    for key, r in target.items():
        x, y, w, h = boxes[key]
        if x < -1.5 or y < -1.5 or x + w > 961.5 or y + h > 541.5:
            problems.append(key + " 越过画布")
        if not r.vertical and y + h > 72 * (r.y + r.height) + max(4, r.size * 0.28):
            problems.append(key + " 文本超框")
    for a, b in combinations(target, 2):
        x, y, w, h = boxes[a]
        i, j, u, v = boxes[b]
        if min(x + w, i + u) - max(x, i) > 3 and min(y + h, j + v) - max(y, j) > 3:
            problems.append(f"{a}/{b} 实际文字相交")
    return problems


def assess(folder, result, renderer):
    file = folder / "qa" / "office-bounds.json"
    if renderer != "powerpoint" or not file.exists():
        return [None] * len(result.pages)
    pages = json.loads(file.read_text(encoding="utf8"))
    if len(pages) != len(result.pages):
        return [None] * len(result.pages)
    return [inspect(page, b) for page, b in zip(result.pages, pages, strict=True)]


def repair(result, issues):
    for i, (page, problems) in enumerate(zip(result.pages, issues, strict=True), 1):
        if not problems or page.manual or not page.design_brief:
            continue
        pool = [
            t
            for t in page.trials
            if t.candidate
            and t.rendered
            and not t.rejected
            and t.score is not None
            and t.variant != page.selected
            and not any(s["status"] in {"warn", "block"} for s in t.checks.values())
        ]
        if not pool:
            continue
        winner = max(pool, key=lambda t: t.score)
        old = next(t for t in page.trials if t.variant == page.selected)
        old.rejected.extend(problems)
        result.repairs.append(
            {
                "page": i,
                "before": page.selected,
                "after": winner.variant,
                "why": "，".join(problems),
            }
        )
        page.selected = winner.variant
        page.plan = winner.candidate
    return len(result.repairs)
