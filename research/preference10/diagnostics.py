"""Verify group boundaries and quantify uncertainty by resampling entire topics."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np


def summarize(folds):
    counts = np.array([[row[k] for k in ("hits", "prior_hits", "n")] for row in folds])
    rng = np.random.default_rng(208)
    samples = counts[rng.integers(0, len(folds), size=(20000, len(folds)))].sum(1)
    changes = (samples[:, 0] - samples[:, 1]) / samples[:, 2]
    new, old, n = map(int, counts.sum(0))
    return {
        "topics": len(folds),
        "pairs": n,
        "business": new,
        "general": old,
        "delta_pp": round((new - old) * 100 / n, 3),
        "interval_pp": list(np.round(100 * np.quantile(changes, [0.025, 0.975]), 3)),
    }


def measure(data):
    records = json.loads((data / "manifest.json").read_text(encoding="utf8"))
    folds = json.loads((data / "validation.json").read_text(encoding="utf8"))["design"]["folds"]
    topic_map = {}
    hashes = defaultdict(set)
    for row in records:
        topic_map[row["topic"]] = row["difficulty"]
        for sha in row.get("body", []):
            hashes[sha].add(row["topic"])
    if any(len(group) > 1 for group in hashes.values()):
        raise ValueError("Exact duplicate across topics")
    combined = {
        "overall": summarize(folds),
        "unique": len(hashes),
        "slots": sum(len(r.get("body", [])) for r in records),
        "excluded": [
            {key: r[key] for key in ("topic", "product", "difficulty")}
            for r in records
            if "body" not in r
        ],
    }
    for category in sorted(set(topic_map.values())):
        combined[category] = summarize([f for f in folds if topic_map[f["group"]] == category])
    return combined


if __name__ == "__main__":
    folder = Path("../v10-data")
    report = measure(folder)
    print(report)
    (folder / "diagnostics.json").write_text(json.dumps(report, indent=2), encoding="utf8")
