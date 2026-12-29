"""Page-level preference head. Only the rendered image and its frozen embedding enter here."""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

WEIGHTS = Path(__file__).resolve().parents[1] / "vendor" / "slide-preference.json"
FEATURE_VERSION = 1


def appearance(image):
    # All candidates, including nonstandard training pages, use the same fixed canvas.
    im = image.convert("RGB").resize((320, 180), Image.Resampling.LANCZOS)
    rgb = np.asarray(im, dtype=float) / 255
    gray = rgb @ np.array([0.299, 0.587, 0.114])
    hsv = np.asarray(im.convert("HSV"), dtype=float) / 255
    h, s, v = np.moveaxis(hsv, 2, 0)
    dx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    dy = np.abs(np.diff(gray, axis=0, prepend=gray[:1]))
    edge = np.minimum(1, dx + dy)
    cells = edge.reshape(9, 20, 16, 20).mean((1, 3))
    # Saturation-weighted circular concentration detects related hues across the wrap point.
    angle = h * 2 * np.pi
    weight = s * v
    out = [abs((weight * np.exp(1j * k * angle)).sum()) / max(1, weight.sum()) for k in (1, 2, 3)]
    for ar in (s, gray, weight, edge, cells):
        out.extend([ar.mean(), ar.std(), *np.quantile(ar, [0.1, 0.5, 0.9])])
    out.extend(
        [
            (s > 0.7).mean(),
            (gray > 0.95).mean(),
            (gray < 0.1).mean(),
            (edge > 0.2).mean(),
            (cells < 0.006).mean(),
            (cells > 0.085).mean(),
            dx.mean(),
            dy.mean(),
        ]
    )
    for a in (cells.mean(0), cells.mean(1)):
        e = a / max(0.000001, a.sum())
        x = np.linspace(-1, 1, len(a))
        out.extend(
            [
                abs(e @ x),
                e @ (x * x),
                np.linalg.norm(e - e[::-1]),
                e.max(),
                e.std(),
                e[:2].sum(),
                e[-2:].sum(),
                np.abs(np.diff(e)).sum(),
            ]
        )
    return np.array(out)


@lru_cache(maxsize=1)
def weights():
    data = json.loads(WEIGHTS.read_text(encoding="utf8"))
    if data["version"] != FEATURE_VERSION:
        raise ValueError("偏好模型的特征版本不匹配")
    return tuple(np.asarray(data[k], dtype=float) for k in ("center", "scale", "coef"))


def predict(im, embedding, *, commercial=False):
    center, scale, coef = weights()
    feature = np.concatenate((embedding, appearance(im)))
    scores = np.clip((feature - center) / scale, -4, 4) @ coef
    if not np.isfinite(scores).all():
        raise ValueError("无效偏好预测")
    result = {
        key: round(float(value), 6)
        for key, value in zip(
            ("preference", "layout_quality", "style_quality"), scores, strict=True
        )
    }
    if commercial:
        from .consensus import assess

        result.update(assess(feature))
    return result
