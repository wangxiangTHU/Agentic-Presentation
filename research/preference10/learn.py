"""Deck-supervised business preference. Split by complete topic, not by slides or pairs."""

import csv
import hashlib
import json
import time
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import Image

from agentic_presentation.tools import business, local_clip, preference

data = Path("../v10-data")
rev = "642d490b7c1d2e78a50a631bfd359433397f3ecf"


def audit():
    base = data / "SlideAudit" / "data"
    groups = defaultdict(list)
    for row in csv.DictReader((base / "metadata.csv").open(encoding="utf8")):

        def load(directory, identifier=row["id"]):
            return json.loads((base / directory / f"slide_{identifier}.json").read_text("utf8"))

        issue = next(
            a
            for a in load("annotations")["annotations"]
            if a["design_deficiency"] == "Content Alignment Issues"
        )
        if not issue["has_strong_agreement"]:
            continue
        texts = [
            (str(e["textContent"]).strip(), e["positionAndSize"]["normalized"])
            for e in load("descriptions")["elements"]
            if e.get("textContent")
        ]
        if len(texts) < 3:
            continue
        frames = [[v[k] for k in ("x", "y", "width", "height")] for _, v in texts]
        if any(w <= 0 or h <= 0 for x, y, w, h in frames):
            continue
        groups[tuple(sorted(t for t, _ in texts))].append(
            (issue["response"], business.placement(frames))
        )
    out = []
    for key, records in groups.items():
        for a, b in combinations(records, 2):
            if a[0] == b[0] or np.allclose(a[1], b[1]):
                continue
            x, y = (b, a) if a[0] else (a, b)
            out.append((hashlib.sha256(repr(key).encode()).hexdigest(), x[1], y[1], 0))
    return out


def read_corpus():
    entries = json.loads((data / "manifest.json").read_text(encoding="utf8"))
    cache = data / "feature-v1"
    cache.mkdir(exist_ok=True)
    ids = sorted({key for row in entries for key in row.get("body", [])})
    model = local_clip.load("required")
    start = time.monotonic()
    while True:
        left = 0
        for key in ids:
            f = cache / (key + ".npy")
            if f.exists():
                continue
            pic = data / "slides" / key
            if not pic.exists():
                left += 1
                continue
            with Image.open(pic) as img:
                v = model.encode(img)
                q = preference.predict(img, v)
                score = (
                    0.70 * q["preference"] + 0.18 * q["layout_quality"] + 0.12 * q["style_quality"]
                )
                np.save(f, np.r_[v, preference.appearance(img), score])
        if not left:
            break
        if time.monotonic() - start > 600:
            raise ValueError("incomplete sample")
        print("waiting for", left, flush=True)
        time.sleep(12)
    groups = defaultdict(list)
    for row in entries:
        if "body" not in row:
            continue
        samples = np.stack(
            [np.load(cache / (key + ".npy"), allow_pickle=False) for key in row["body"]]
        )
        groups[row["topic"]].append((row["rank"], samples.mean(0)))
    out = []
    for topic, records in groups.items():
        for (ra, a), (rb, b) in combinations(sorted(records, key=lambda t: t[0]), 2):
            if ra < rb:
                out.append((topic, a[:-1], b[:-1], a[-1] - b[-1]))
    return out, {
        "topics": len(groups),
        "ranked": len(entries),
        "mapped": sum(map(len, groups.values())),
        "unique_images": len(ids),
        "categories": {
            c: sum("body" in r and r["difficulty"] == c for r in entries)
            for c in ("business_plan", "work_report")
        },
        "topics_by_size": {k: len(v) for k, v in groups.items()},
    }


def fit(pairs):
    groups, a, b, _ = map(np.asarray, zip(*pairs, strict=True))
    stack = np.vstack([a, b])
    mean = stack.mean(0)
    scale = np.maximum(stack.std(0), 0.002)
    diff = np.clip((a - mean) / scale, -3, 3) - np.clip((b - mean) / scale, -3, 3)
    dims = diff.shape[1]
    factor = (
        np.ones(dims) / np.sqrt(dims)
        if dims < 512
        else np.r_[np.ones(512) / np.sqrt(512), np.ones(dims - 512) / np.sqrt(dims - 512)]
    )
    diff *= factor
    weight = np.zeros(dims)
    # Equal total mass for every topic, irrespective of the number of submitted decks.
    weight_per_pair = np.array([1 / np.sum(g == groups) for g in groups])
    weight_per_pair /= sum(weight_per_pair)
    for _ in range(200):
        residual = 1 / (1 + np.exp(np.clip(diff @ weight, -35, 35)))
        weight += 1.5 * ((weight_per_pair * residual) @ diff - 0.02 * weight)
    return mean, scale, weight * factor


def evaluate(pairs):
    stats = []
    for group in sorted({p[0] for p in pairs}):
        train = [p for p in pairs if p[0] != group]
        test = [p for p in pairs if p[0] == group]
        mean, scale, w = fit(train)
        scores = [
            (np.clip((a - mean) / scale, -3, 3) - np.clip((b - mean) / scale, -3, 3)) @ w
            for _, a, b, _ in test
        ]
        stats.append(
            {
                "group": group,
                "n": len(test),
                "hits": sum(int(s > 0) for s in scores),
                "ties": sum(int(s == 0) for s in scores),
                "prior_hits": sum(int(p[3] > 0) for p in test),
            }
        )
    return [a.tolist() for a in fit(pairs)], {
        "groups": len(stats),
        "pairs": len(pairs),
        "correct": sum(p["hits"] for p in stats),
        "ties": sum(p["ties"] for p in stats),
        "macro": round(float(np.mean([p["hits"] / p["n"] for p in stats])), 5),
        "v9_correct": sum(p["prior_hits"] for p in stats),
        "folds": stats,
    }


if __name__ == "__main__":
    frames, fa = evaluate(audit())
    fa.pop("v9_correct")
    print({k: v for k, v in fa.items() if k != "folds"}, flush=True)
    items, summary = read_corpus()
    design, da = evaluate(items)
    print({k: v for k, v in da.items() if k != "folds"}, flush=True)
    record = {
        "frames": fa,
        "design": da,
        "summary": summary,
        "slideaudit": rev,
        "slides_align": "2f50ac6674a506acb245275e58c8a452c00e6a14",
    }
    (data / "validation.json").write_text(json.dumps(record, indent=2), encoding="utf8")
    if len(da["folds"]) != 21 or da["correct"] <= da["v9_correct"]:
        raise ValueError("No improvement on held-out topics")
    # Coordinate-only predictions failed validation. Never ship these parameters.
    (data / "business.json").write_text(
        json.dumps(
            {
                "version": 1,
                "design": design,
                "report": {
                    k: {a: b for a, b in v.items() if a != "folds"} if isinstance(v, dict) else v
                    for k, v in record.items()
                },
            },
            separators=(",", ":"),
        ),
        encoding="utf8",
    )
