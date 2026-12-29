"""Within-page agreement, distinct from the generic aesthetic predictor."""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

MODEL = Path(__file__).resolve().parents[1] / "vendor" / "business-ensemble.json"
N = 31
LIMIT = 0.06


@lru_cache(maxsize=1)
def load():
    d = json.loads(MODEL.read_text("utf8"))
    center, scale, coefs = (np.asarray(d[k], float) for k in ("center", "scale", "coefs"))
    if (
        d["version"] != 1
        or center.shape != (564,)
        or scale.shape != center.shape
        or coefs.shape != (N, 564)
        or not (scale > 0).all()
        or not all(np.isfinite(v).all() for v in (center, scale, coefs))
    ):
        raise ValueError("Invalid business ensemble")
    return center, scale, coefs


def assess(feature):
    mu, sd, coefs = load()
    scores = coefs @ np.clip((feature - mu) / sd, -3, 3)
    if not np.isfinite(scores).all():
        raise ValueError("Non-finite business prediction")
    return {
        "business_value": round(float(np.median(scores)), 6),
        "_members": scores.round(6).tolist(),
    }


def margin(delta):
    """A one-sided order statistic. Even the 7th weakest member must clear the dead band."""
    d = np.asarray(delta, float)
    if d.shape[-1] != N or not np.isfinite(d).all():
        raise ValueError("Expected 31 finite scores per alternative")
    lo, hi = np.sort(d, axis=-1)[..., [6, -7]].T
    return np.where(lo > LIMIT, lo, np.where(hi < -LIMIT, hi, 0.0))


def votes(rows, enabled):
    raw = [r.pop("_members", None) for r in rows]
    if not enabled or not all(v is not None for v in raw) or len(rows) < 2:
        for r in rows:
            r["business_vote"] = 0.0
        return
    a = np.asarray(raw)
    delta = a - np.median(a, axis=0)
    for r, d, m in zip(rows, delta, margin(delta), strict=True):
        r["business_support"] = int(max(np.sum(d > LIMIT), np.sum(d < -LIMIT)))
        r["business_spread"] = round(float(np.std(d)), 5)
        r["business_abstain"] = int(m == 0)
        r["business_vote"] = round(float(np.clip(m * 1.6, -2, 2)), 4)
