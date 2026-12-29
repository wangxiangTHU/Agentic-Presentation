"""Single registry shared by the planning UI, API, selector and audit."""

import json
import re
from pathlib import Path

_BOOK = json.loads(
    (Path(__file__).parents[1] / "vendor" / "design-research.json").read_text("utf8")
)
GUIDES = {g["id"]: g for g in _BOOK["guidance"]}
CHECKS = {v["id"]: v for v in _BOOK["review"]}
if len(GUIDES) != 20 or set(CHECKS) != {f"V{i:02}" for i in range(1, 13)}:
    raise ValueError("设计决策或评价清单不完整")

# Renderer prototypes are independent of the user palette. Existing variants
# continue to compete on every input. Never attach an unsupported data slot.
NEW = {
    "lead",
    "movement",
    "results",
    "unresolved",
    "actions",
    "drivers",
    "paths",
    "pressure",
    "timeline",
    "funds",
}


def resolve(key, c, mode, kind, tags=()):
    if mode == "annual_review":
        if kind == "balance" and "预算" in c.items[1].heading:
            return "R1"
        if kind == "quarters" and "预算" in c.charts[0].heading and "实际" in c.charts[1].heading:
            return "R2"
        if kind == "variance" and "可加总" in tags:
            return "R3"
        if kind == "deliveries":
            return "R4"
        if key == "compare" and (
            "原因与待查" in tags or re.search("待查|待核|仍需核对", c.items[1].heading)
        ):
            return "R5"
        if key == "focus":
            return "R6"
    if mode == "annual_plan":
        if key == "dual" and "实际" in c.charts[0].heading and "目标" in c.charts[1].heading:
            return "P3" if kind == "quarters" else "P1"
        if key == "focus":
            return "P2"
        if kind == "schedule":
            return "P4"
        if key == "table" and c.table.headers == ["项目", "负责组", "申请金额", "验收标准"]:
            return "P5"
        if kind == "response":
            return "P6"
    if key == "quote" and not c.image:
        return "S1"
    if key == "chart":
        return "S8" if set(tags) & {"层级", "排名", "分类排名", "分层", "树图", "ranking"} else "S2"
    if key == "split" and c.image:
        return "S3"
    if key == "divider":
        return "S4"
    if kind == "scope":
        return "S5"
    if key == "steps":
        return "S6"
    if kind == "acceptance":
        return "S7"


def enrich(advice, key, c, ctx, kind, tags):
    code = resolve(key, c, ctx.occasion, kind, tags)
    if not code:
        return {}
    g = GUIDES[code]
    advice.rule_ids = [code]
    advice.goal = f"{code} {g['question']}。{g['composition']} " + advice.goal
    advice.avoid = g["fallback"] + " " + advice.avoid
    return {"evidence-" + k: code + " · " + g["composition"] for k in g["prefer"] if k in NEW}


def score(code, trial, c):
    if not code:
        return 0
    g = GUIDES[code]
    prefs = g["prefer"]
    if code == "S6":
        prefs = ["index", "steps"] if max(len(i.body) for i in c.items) > 19 else ["path", "steps"]
    if code == "S4":
        prefs = ["chapter-photo"] if c.image else ["chapter-type", "chapter-field", "divider"]
    if code == "S8" and trial.variant.endswith(("donut", "radius", "share")):
        return -24
    if code == "S3" and trial.variant.startswith("bleed-"):
        return -9
    for i, target in enumerate(prefs):
        if trial.variant == target or trial.variant.endswith("-" + target):
            return max(2, 9 - 5 * i)
    return 0


def abnormal_row(table):
    if "状态" not in table.headers:
        return None
    ix = table.headers.index("状态")
    flagged = [
        i
        for i, r in enumerate(table.rows, 1)
        if re.fullmatch(
            r"阻断|停线|拒收|不通过|未通过|不合格|失败|超限|异常|未达标|阻塞", r[ix].strip()
        )
    ]
    return flagged[0] if len(flagged) == 1 else None
