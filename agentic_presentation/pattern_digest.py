"""Local template features only. Never use customer phrases, numeric readings or media."""

import hashlib
import itertools
import os
import tempfile
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path


def quality(pattern):
    """Reject unmeasurable title boxes and severe collisions between text boxes."""
    if abs(pattern["ratio"] - 16 / 9) >= 0.04:
        return "非宽屏"
    if not pattern.get("title") or min(pattern["title"][2:]) <= 0:
        return "标题不可测"
    text = [
        s
        for s in pattern["slots"]
        if s[0] in {"number", "text", "title"} and s[-1] and min(s[3:5]) > 0
    ]
    for i, (_, x, y, w, h, *_) in enumerate(text):
        for _, a, b, c, d, *_ in text[i + 1 :]:
            area = max(0, min(x + w, a + c) - max(x, a)) * max(0, min(y + h, b + d) - max(y, b))
            if area >= 0.55 * min(w * h, c * d):
                return "文字框大面积相交"
    return ""


def rank(edges):
    """Adapted from jieba TextRank, MIT. Undirected weighted adjacency and ten stable sweeps."""
    neighbors = defaultdict(Counter)
    for (a, b), weight in edges.items():
        if a == b:
            continue
        neighbors[a][b] += weight
        neighbors[b][a] += weight
    nodes = sorted(neighbors)
    mass = {n: 1 / len(nodes) for n in nodes}
    degree = {n: sum(neighbors[n].values()) for n in nodes}
    for _ in range(10):
        for n in nodes:
            incoming = sum(mass[k] * weight / degree[k] for k, weight in neighbors[n].items())
            mass[n] = 0.15 + 0.85 * incoming
    return {n: round(mass[n], 5) for n in nodes}


def index(cards, sequences):
    blocked = Counter()
    for card in cards.values():
        card["exclude"] = quality(card)
        if card["exclude"]:
            blocked[card["exclude"]] += 1
    edges = Counter()
    following = defaultdict(Counter)
    for sequence in sequences:
        for (i, x), (j, y) in itertools.pairwise(sequence):
            a, b = cards[x], cards[y]
            if j != i + 1 or a["exclude"] or b["exclude"]:
                continue
            edges[x, y] += 1
            following[a["role"]][b["role"]] += 1
    ranks = rank(edges)
    for key, c in cards.items():
        c["centrality"] = ranks.get(key, 0)
    return {
        "withheld": blocked,
        "accepted": len(cards) - sum(blocked.values()),
        "transitions": dict(following),
    }


@lru_cache(maxsize=1)
def meter():
    """Use the documented local o200k BPE when already cached. Never initialize by network."""
    cache = os.getenv(
        "TIKTOKEN_CACHE_DIR",
        os.getenv("DATA_GYM_CACHE_DIR", str(Path(tempfile.gettempdir()) / "data-gym-cache")),
    )
    if not cache:
        return None
    vocab = Path(cache) / "fb374d419588a4632f3f557e76b4b70aebbca790"
    try:
        if not vocab.is_file() or vocab.stat().st_size != 3613922:
            return None
        if (
            hashlib.sha256(vocab.read_bytes()).hexdigest()
            != "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"
        ):
            return None
        import tiktoken

        encoding = tiktoken.get_encoding("o200k_base")
        return lambda text: len(encoding.encode_ordinary(text))
    except (OSError, ImportError, ValueError, KeyError):
        return None


def digest(data, role, count=None, budget=160, limit=3, *, exact=False):
    """Reserve whole clauses under a hard cap. Never trim JSON or split a sentence."""
    from .distill import ROLES, retrieve

    measure = meter() if exact else None
    unit = "o200k_base" if measure else "UTF-8 字节"
    size = measure or (lambda t: len(t.encode("utf8")))
    selected = retrieve(data, role, count, limit)
    msg = ""
    used = 0

    def offer(clause):
        nonlocal msg
        proposed = (msg + "\n" + clause).strip()
        if size(proposed) > budget:
            return False
        msg = proposed
        return True

    if selected:
        key = selected[0]["role"]
        if offer(ROLES[key] + "｜标题框按左、上、宽、高的百分比表示。"):
            for p in selected:
                dims = ",".join(map(str, p["title"]))
                forms = Counter(p.get("title_forms", {})).most_common(1)
                form = forms[0][0] if forms else "主题"
                proof = "、".join(k for k, _ in Counter(p.get("evidence", {})).most_common(2))
                hint = f"{form}式标题({dims})，{p['text_count']}个文本框"
                if p["large_count"]:
                    hint += f"，{p['large_count']}个大数字"
                if p["photo_count"]:
                    hint += f"，{p['photo_count']}处配图"
                if proof:
                    hint += "，依据含" + proof
                if offer(hint + "。"):
                    used += 1
            follow = Counter(data["stats"].get("transitions", {}).get(key, {})).most_common(1)
            if follow and follow[0][1] >= 2:
                offer("样本常接" + ROLES[follow[0][0]] + "页。")
    if not used:
        msg = ""
    return {"text": msg, "cost": size(msg), "unit": unit, "limit": budget, "examples": used}
