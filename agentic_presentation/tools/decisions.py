"""Content gates first, semantic retrieval second, rendered fit last."""

import itertools
import json
import re
from functools import lru_cache
from pathlib import Path

from .decision_search import BM25

ROOT = Path(__file__).resolve().parents[1] / "vendor"
RULES = {r["id"]: r for r in json.loads((ROOT / "decisions.json").read_text(encoding="utf8"))}
TERMS = json.loads((ROOT / "visual-terms.json").read_text(encoding="utf8"))
DIRECTIONS = {
    "briefing": "咨询 swiss comparison grid",
    "keynote": "发布会 stage oversized bold",
    "journal": "杂志 editorial magazine typography",
}
LABELS = {f"body-{d}-{k}": r["label"] for d in DIRECTIONS for k, r in RULES.items()}


def goal(c):
    ids = [
        i
        for i, x in enumerate(c.items)
        if re.search(r"目标|预期|期望|阈值|target|goal", x.heading, re.IGNORECASE)
    ]
    return ids[0] if len(ids) == 1 and len(c.items) > 1 else None


def distinct(data):
    if not data or min(data) <= 0 or len(data) > 5:
        return False
    items = sorted(data)
    return all(b - a >= sum(items) * 0.05 for a, b in itertools.pairwise(items))


def evidence_pair(c):
    return any(
        re.search("尚未|未验证|局限|限制|不能说明|未知|不确定性|待验证|未证实", x.heading)
        for x in c.items or []
    )


def describe(key, c, tags, ratio):
    gates = set()
    words = []
    if key == "chart":
        v = [x.value for x in c.charts[0].points]
        gates.add("series")
        if "构成" in tags and sum(v) > 0 and max(v) / sum(v) >= 0.4 and v.count(max(v)) == 1:
            gates.add("portion")
            words.append("share proportion")
            if distinct(v):
                gates.add("sectors")
    if key == "dual":
        gates.add("paired")
        if "可加总" in tags:
            gates.add("sum")
            words.append("delta cumulative")
    if key == "kpi":
        if goal(c) is None:
            gates.add("peers")
        else:
            gates.add("goal")
            words.append("goal target")
    if key == "split" and c.image:
        gates.add("photo")
        if ratio and ratio >= 1.16 and len(c.subtitle or "") <= 52:
            gates.add("wide")
            words.append("横图")
    if key == "compare":
        conditional = not evidence_pair(c) and (
            re.search(r"如何|怎么办|怎样|是否|何时|怎么|选择|选哪|该选|哪条|何种方案", c.title)
            or "条件" in tags
        )
        gates.add("question" if conditional else "equal")
        words.append("条件" if conditional else "对比")
    if key == "steps":
        gates.add("brief" if max(len(x.body or "") for x in c.items) <= 23 else "long")
        words.append("process")
    return gates, words


@lru_cache(maxsize=1)
def index():
    engine = BM25()
    engine.fit(
        [" ".join([r["label"], r["words"], *(TERMS[k] for k in r["refs"])]) for r in RULES.values()]
    )
    return engine


def retrieve(key, c, tags=(), ratio=None, direction="auto"):
    if direction not in {*DIRECTIONS, "auto"} or key not in {r["role"] for r in RULES.values()}:
        return []
    d = direction if direction != "auto" else ("journal" if key == "split" else "briefing")
    gates, hints = describe(key, c, tags, ratio)
    query = " ".join(
        [
            DIRECTIONS[d],
            c.title,
            c.kicker or "",
            c.subtitle or "",
            *tags,
            *hints,
            *(x.heading for x in c.items or []),
            *(s.heading for s in c.charts or []),
        ]
    )
    rows = list(RULES.values())
    matches = []
    for i, score in index().score(query):
        rule = rows[i]
        if rule["role"] != key or rule["gate"] not in gates:
            continue
        if rule["id"] == "radius" and d != "keynote":
            continue
        if rule["id"] == "share" and d == "keynote" and "sectors" in gates:
            continue
        if rule["id"] == "plate" and d != "journal":
            continue
        matches.append((f"body-{d}-{rule['id']}", round(score, 3)))
    return matches


def rule_for(name):
    return RULES[name.split("-")[-1]]
