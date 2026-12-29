"""Learned business deck preference and text layout signals, separate from data integrity."""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

WEIGHTS = Path(__file__).resolve().parent.parent / "vendor" / "business.json"


def placement(boxes):
    """Normalized frames only. The same function is used for source annotations and live layouts."""
    a = np.asarray(boxes, dtype=float)
    x, y, w, h = a.T
    n = len(a)

    def closest(edge):
        return np.min(np.abs(edge[:, None] - edge[None, :]) + np.eye(n) * 10, axis=1)

    # Count near misses, not an intentional change of column.
    a1 = np.minimum.reduce([closest(x), closest(x + w), closest(x + w / 2)])
    a2 = np.minimum.reduce([closest(y), closest(y + h / 2)])
    edge = np.minimum(a1, a2)
    return np.array(
        [
            (a1 < 0.004).mean(),
            (a2 < 0.006).mean(),
            (edge < 0.005).mean(),
            ((a1 > 0.005) & (a1 < 0.027)).mean(),
            ((a2 > 0.006) & (a2 < 0.03)).mean(),
            np.minimum(0.06, edge).mean(),
            (closest(w) < 0.008).mean(),
            (closest(h) < 0.008).mean(),
        ]
    )


@lru_cache(maxsize=1)
def load():
    data = json.loads(WEIGHTS.read_text(encoding="utf8"))
    if data["version"] != 1:
        raise ValueError("Unknown layout predictor")
    return tuple(np.asarray(v, dtype=float) for v in data["design"])


def predict(x):
    center, scale, weight = load()
    out = np.clip((x - center) / scale, -3, 3) @ weight
    if not np.isfinite(out):
        raise ValueError("Non-finite business prediction")
    return round(float(out), 6)
