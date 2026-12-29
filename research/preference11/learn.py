"""Cluster bootstrap ranker. Compare predictions under omitted training topics."""

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import json
from pathlib import Path

import numpy as np

from agentic_presentation.tools.consensus import MODEL, N, margin
from research.preference10.learn import read_corpus


def fit(items):
    group, x, y, _ = map(np.asarray, zip(*items, strict=True))
    z = np.vstack([x, y])
    mu, sd = z.mean(0), np.maximum(z.std(0), 0.002)
    f = np.r_[np.ones(512) / np.sqrt(512), np.ones(52) / np.sqrt(52)]
    D = (np.clip((x - mu) / sd, -3, 3) - np.clip((y - mu) / sd, -3, 3)) * f
    # Adapt sklearn.ensemble._bagging._generate_indices to resample topics, never pairs.
    ids, inv, counts = np.unique(group, return_inverse=True, return_counts=True)
    k = len(ids)
    rng = np.random.default_rng(202611)
    draws = rng.integers(0, k, size=(N, k))
    repetitions = np.vstack([np.ones(k), *[np.bincount(row, minlength=k) for row in draws]])
    mass = repetitions[:, inv] / (counts[inv] * k)
    # Row zero reproduces v10. The other rows optimize bootstrapped rankers in parallel.
    w = np.zeros((N + 1, len(f)))
    for _ in range(200):
        r = mass / (1 + np.exp(np.clip(w @ D.T, -35, 35)))
        w += 1.5 * (r @ D - 0.02 * w)
    return mu, sd, w * f


def score(train, test):
    mu, sd, w = fit(train)
    _, x, y, _ = map(np.asarray, zip(*test, strict=True))
    diff = (np.clip((x - mu) / sd, -3, 3) - np.clip((y - mu) / sd, -3, 3)) @ w.T
    # Two candidates are centered at their midpoint, as in production.
    return (
        np.sign(diff[:, 0]),
        np.sign(margin(diff[:, 1:] / 2)),
        np.sign(np.median(diff[:, 1:], axis=1)),
    )


def validate(items):
    topics = np.unique([r[0] for r in items])
    if len(topics) < 3:
        raise ValueError("Missing groups")
    folds = []
    for i, t in enumerate(topics):
        test = [p for p in items if p[0] == t]
        train = [p for p in items if p[0] != t]
        base, gate, raw = score(train, test)
        v = gate != 0
        row = {
            "topic": t,
            "n": len(test),
            "v10": int((base > 0).sum()),
            "consensus": int((raw > 0).sum()),
            "covered": int(v.sum()),
            "hits": int((gate > 0).sum()),
            "v10_covered_hits": int((v & (base > 0)).sum()),
        }
        for key in (
            "cases",
            "v10_flip",
            "median_flip",
            "gate_flip",
            "withdrawn",
            "v10_matched_flip",
            "matched",
        ):
            row[key] = 0
        # Same test pairs. Rotate 5 deterministic training-topic omissions.
        for delta in (1, 5, 9, 13, 17):
            omit = topics[(i + delta) % len(topics)]
            b, g, m = score([p for p in train if p[0] != omit], test)
            both = v & (g != 0)
            row["cases"] += len(test)
            row["v10_flip"] += int((base * b < 0).sum())
            row["median_flip"] += int((raw * m < 0).sum())
            row["gate_flip"] += int((gate * g < 0).sum())
            row["withdrawn"] += int((v & (g == 0)).sum())
            row["matched"] += int(both.sum())
            row["v10_matched_flip"] += int((both & (base * b < 0)).sum())
        folds.append(row)
        print(t, row["covered"], row["n"], flush=True)
    return {
        "total": {k: sum(r[k] for r in folds) for k in folds[0] if k != "topic"},
        "folds": folds,
    }


if __name__ == "__main__":
    items, summary = read_corpus()
    result = validate(items)
    print(result["total"])
    mu, sd, w = fit(items)
    from agentic_presentation.tools.business import load

    for val, old in zip((mu, sd, w[0]), load(), strict=True):
        np.testing.assert_allclose(val, old, atol=1e-9)
    result.update(summary=summary, seed=202611, members=N)
    Path(__file__).with_name("validation.json").write_text(
        json.dumps(result, indent=2), encoding="utf8"
    )
    MODEL.write_text(
        json.dumps(
            {"version": 1, "center": mu.tolist(), "scale": sd.tolist(), "coefs": w[1:].tolist()},
            separators=(",", ":"),
        ),
        encoding="utf8",
    )
