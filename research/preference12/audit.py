"""External, source-held-out diagnosis. Never imported by the selection pipeline."""

import csv
import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np

targets = [
    "Cluttered Layout",
    "Poor Visual Hierarchy",
    "Unbalanced Space Distribution",
    "Excessive Text Volume",
]


def geometry(frames):
    # No text tokens or English/Chinese character lengths in training.
    v = np.array(frames, dtype=float)
    if len(v) < 3 or not np.isfinite(v).all() or (v[:, 2:] <= 0).any():
        return None
    x, y, w, h = v.T
    cx, cy = x + w / 2, y + h / 2
    a = w * h
    common = np.maximum(0, np.minimum.outer(x + w, x + w) - np.maximum.outer(x, x)) * np.maximum(
        0, np.minimum.outer(y + h, y + h) - np.maximum.outer(y, y)
    )
    np.fill_diagonal(common, 0)
    return [
        np.log1p(len(v)),
        a.sum(),
        a.max(),
        np.median(a),
        np.std(a),
        a.max() / a.sum(),
        h.max(),
        np.median(h),
        np.std(cy),
        np.std(cx),
        abs(np.average(cx, weights=a) - 0.5),
        abs(np.average(cy, weights=a) - 0.5),
        common.sum() / a.sum(),
        len(set(np.round(x, 2))) / len(v),
        len(set(np.round(y, 2))) / len(v),
    ]


def fit(x, y):
    mu = x.mean(0)
    sd = x.std(0) + 1e-6
    a = np.column_stack([np.ones(len(y)), np.clip((x - mu) / sd, -4, 4)])
    coef = np.zeros(a.shape[1])
    reg = np.eye(len(coef)) * 4
    reg[0, 0] = 0
    weights = np.where(y, 0.5 / max(y.mean(), 0.001), 0.5 / max(1 - y.mean(), 0.001))
    for _ in range(16):
        p = 1 / (1 + np.exp(-np.clip(a @ coef, -24, 24)))
        grad = a.T @ (weights * (p - y)) + reg @ coef
        coef -= np.linalg.solve((a.T * (weights * p * (1 - p))) @ a + reg, grad)
    return [v.tolist() for v in (mu, sd, coef)]


def score(model, x):
    mu, sd, c = map(np.array, model)
    return np.clip((x - mu) / sd, -4, 4) @ c[1:] + c[0]


def learn(root):
    root = Path(root)
    rows = []
    for rec in csv.DictReader((root / "metadata.csv").open(encoding="utf8")):

        def read(which, rec=rec):
            return json.loads((root / which / f"slide_{rec['id']}.json").read_text("utf8"))

        labels = {
            d["design_deficiency"]: int(d["response"])
            for d in read("annotations")["annotations"]
            if d.get("has_strong_agreement")
        }
        elements = [
            e for e in read("descriptions")["elements"] if str(e.get("textContent") or "").strip()
        ]
        frames = [
            list(map(e["positionAndSize"]["normalized"].get, ("x", "y", "width", "height")))
            for e in elements
        ]
        v = geometry(frames)
        if v is not None:
            rows.append(
                (
                    rec["source_type"],
                    "".join(sorted("".join(e["textContent"].lower().split()) for e in elements)),
                    v,
                    labels,
                )
            )
    report = {
        "source": "Zhang et al., SlideAudit (UIST 2025), CC BY 4.0",
        "eligible": len(rows),
        "targets": {},
    }
    for t in targets:
        data = [(s, key, v, y[t]) for s, key, v, y in rows if t in y]
        x = np.array([v for s, key, v, y in data])
        y = np.array([y for s, key, v, y in data])
        folds = {}
        for g in sorted({s for s, *_ in data}):
            keys = {key for s, key, *_ in data if s == g}
            train = np.array([key not in keys for s, key, *_ in data])
            test = np.array([s == g for s, *_ in data])
            p = score(fit(x[train], y[train]), x[test])
            pos, neg = p[y[test] == 1], p[y[test] == 0]
            auc = (
                float(((pos[:, None] > neg) + 0.5 * (pos[:, None] == neg)).mean())
                if len(pos) and len(neg)
                else None
            )
            folds[g] = {
                "n": len(pos) + len(neg),
                "pos": len(pos),
                "auc": round(auc, 4) if auc is not None else None,
            }
        allowed = all(
            min(f["pos"], f["n"] - f["pos"]) >= 12 and (f["auc"] or 0) >= 0.65
            for f in folds.values()
        )
        report["targets"][t] = {
            "folds": folds,
            "n": len(y),
            "positive": int(y.sum()),
            "model": fit(x, y) if allowed else None,
        }
        print(t, len(y), int(y.sum()), [v["auc"] for v in folds.values()], allowed)
    Path(__file__).with_name("validation.json").write_text(
        json.dumps(report, indent=2), encoding="utf8"
    )


def audit(folder):
    root = Path(folder)
    validation = json.loads(Path(__file__).with_name("validation.json").read_text("utf8"))
    models = {t: x["model"] for t, x in validation["targets"].items() if x["model"] is not None}
    if not models:
        return
    with (root / "核验" / "独立结构复测.csv").open("w", encoding="utf-8-sig", newline="") as out:
        w = csv.writer(out)
        w.writerow(["文件", "页码", "有效文字框", *models])
        for f in sorted(root.glob("*.pptx")):
            with ZipFile(f) as z:
                sz = ET.fromstring(z.read("ppt/presentation.xml")).find("{*}sldSz")
                width, height = map(int, [sz.get("cx"), sz.get("cy")])
                i = 1
                while (name := f"ppt/slides/slide{i}.xml") in z.namelist():
                    frames = []
                    for sp in ET.fromstring(z.read(name)).findall(".//{*}sp"):
                        if not "".join(x.text or "" for x in sp.findall(".//{*}t")).strip():
                            continue
                        r = sp.find("{*}spPr/{*}xfrm")
                        a, b = r.find("{*}off"), r.find("{*}ext")
                        frames.append(
                            [
                                int(a.get("x")) / width,
                                int(a.get("y")) / height,
                                int(b.get("cx")) / width,
                                int(b.get("cy")) / height,
                            ]
                        )
                    v = geometry(frames)
                    w.writerow(
                        [
                            f.stem,
                            i,
                            len(frames),
                            *[
                                round(float(score(m, np.array(v))), 4) if v is not None else None
                                for m in models.values()
                            ],
                        ]
                    )
                    i += 1


if __name__ == "__main__":
    if sys.argv[1] == "train":
        learn(sys.argv[2])
    else:
        audit(sys.argv[1])
