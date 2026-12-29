"""Offline fitting from the pinned CC BY 4.0 AeSlides-Reward-Bench. Never read/execute candidate HTML."""

import hashlib
import json
import time
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
from PIL import Image

from agentic_presentation.tools import local_clip
from agentic_presentation.tools.preference import FEATURE_VERSION, appearance

home = Path("../v9-data")
rev = home.joinpath("hfrev.txt").read_text().strip()
assert rev == "d7fccfc98f6dfa74bb01ffb79f80e51a74c72d61"
db = duckdb.sql(
    "select group_id, preference_label, current_page, prefix_pages, labels from '../v9-data/train.parquet' where preference_label in ('chosen','rejected') order by group_id, preference_label"
)
rows = db.fetchall()
assert len(rows) == 1864
feats = home / "features-v1"
feats.mkdir(exist_ok=True)
model = local_clip.load("required")


def cache():
    start = time.monotonic()
    while True:
        left = 0
        count = 0
        for group, choice, path, prefix, labels in rows:
            f = home / "photos" / Path(path).name
            out = feats / (f.stem + ".npy")
            if out.is_file():
                continue
            if not f.exists():
                left += 1
                continue
            with Image.open(f) as img:
                ratio = img.width / img.height
                emb = model.encode(img)
                features = appearance(img)
                np.save(out, np.r_[ratio, emb, features])
            count += 1
        print("new", count, "remaining", left, flush=True)
        if left:
            raise RuntimeError("Missing training images. Run the verified download first.")
        print("Feature extraction took", time.monotonic() - start, "s")
        break


def loss(labels, keys):
    # Positive "not applicable" states do not count as better than defect-free.
    return sum(min(v, 0) for k, v in labels.items() if k.split("_")[0] in keys)


def dataset():
    paired = defaultdict(dict)
    for group, choice, path, prefix, labels in rows:
        out = feats / (Path(path).stem + ".npy")
        if not out.exists():
            continue
        paired[group][choice] = (prefix, np.load(out, allow_pickle=False), labels)
    data = []
    for group, pair in paired.items():
        if len(pair) != 2:
            continue
        p, a, l = pair["chosen"]
        q, b, r = pair["rejected"]
        assert p == q
        # First pages do not have deck identifiers. Keep them out of fitting and evaluation.
        if not p:
            continue
        y = [1.0]
        for keys in (("layout",), ("vision", "element")):
            y.append(np.sign(loss(l, keys) - loss(r, keys)))
        fold = int(hashlib.sha256(p[0].encode()).hexdigest()[:8], 16) % 5
        data.append(
            (a[1:], b[1:], y, fold, p[0], abs(a[0] - 16 / 9) < 0.02 and abs(b[0] - 16 / 9) < 0.02)
        )
    return [np.array(col) for col in zip(*data, strict=True)]


def train(a, b, labels):
    # L2-regularized pairwise logistic regression. No intercept or input side indicator.
    x = np.vstack([a, b])
    center = x.mean(0)
    scale = np.maximum(x.std(0), 0.005)

    def norm(v):
        return np.clip((v - center) / scale, -4, 4)

    diff = norm(a) - norm(b)
    diff = diff.copy()
    factors = np.where(
        np.arange(len(center)) < 512, 1 / np.sqrt(512), 1.2 / np.sqrt(len(center) - 512)
    )
    diff *= factors
    coef = np.zeros((len(center), 3))
    target = (labels + 1) / 2
    for _ in range(320):
        err = 1 / (1 + np.exp(-np.clip(diff @ coef, -40, 40))) - target
        coef -= 1.6 * (diff.T @ err / len(diff) + 0.009 * coef)
    return center, scale, coef * factors[:, None]


def fit():
    a, b, y, folds, decks, wide = dataset()
    scores = np.zeros_like(y)
    logs = []
    for f in range(5):
        test = folds == f
        assert not set(decks[test]).intersection(decks[~test])
        center, scale, coef = train(a[~test], b[~test], y[~test])

        preferred = np.clip((a[test] - center) / scale, -4, 4) @ coef
        rejected = np.clip((b[test] - center) / scale, -4, 4) @ coef
        scores[test] = preferred - rejected
        logs.append([int(test.sum()), int((scores[test, 0] > 0).sum())])
    tags = list(local_clip.QUERIES)

    def vec(k):
        return model.labels[tags.index(k)]

    ref = 0.55 * vec("body") + 0.45 * vec("clean") - 0.5 * (vec("clutter") + vec("empty"))
    clip = (a[:, :512] - b[:, :512]) @ ref

    def metric(x):
        return {
            "pairs": len(x),
            "hits": int((x > 0).sum()),
            "ties": int((x == 0).sum()),
            "accuracy": round(float(((x > 0) + 0.5 * (x == 0)).mean()), 4) if len(x) else None,
        }

    report = {
        "source": "https://huggingface.co/datasets/ympan/aeslides-reward-bench/tree/" + rev,
        "license": "CC BY 4.0",
        "revision": rev,
        "table_sha256": hashlib.sha256((home / "train.parquet").read_bytes()).hexdigest(),
        "encoder": local_clip.MODEL,
        "encoder_revision": local_clip.REVISION,
        "available_pairs": len(rows) // 2,
        "groups": len(set(decks)),
        "folds": logs,
        "held_out": metric(scores[:, 0]),
        "fixed_clip_reference": metric(clip),
        "wide": metric(scores[wide, 0]),
        "wide_reference": metric(clip[wide]),
        "layout_agreement": metric((scores[:, 1] * y[:, 1])[y[:, 1] != 0]),
        "style_agreement": metric((scores[:, 2] * y[:, 2])[y[:, 2] != 0]),
    }
    print(json.dumps(report), flush=True)
    if len(a) != 841:
        raise RuntimeError("incomplete dataset")
    center, scale, coef = train(a, b, y)
    payload = {
        "version": FEATURE_VERSION,
        "fit": report,
        "center": center.tolist(),
        "scale": scale.tolist(),
        "coef": coef.tolist(),
    }
    (home / "slide-preference.json").write_text(
        json.dumps(payload, separators=(",", ":")), encoding="utf8"
    )
    (home / "validation.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    cache()
    fit()
