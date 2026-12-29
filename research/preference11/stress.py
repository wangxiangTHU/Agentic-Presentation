"""Test both business signals on identical, eligible alternatives without touching deck selection."""

import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from agentic_presentation.tools import business, consensus, local_clip, preference


def evaluate(im, model):
    v = np.concatenate((model.encode(im), preference.appearance(im)))
    return business.predict(v), consensus.assess(v)["_members"]


def audit(folder):
    folder = Path(folder)
    model = local_clip.load("required")
    rows = []
    for mode in ("annual_review", "annual_plan", "briefing"):
        (f,) = (folder / mode).glob("*/selection.json")
        d = json.loads(f.read_text("utf8"))
        for i, page in enumerate(d["pages"][1:-1], 2):
            originals = []
            compressed = []
            for t in page["trials"]:
                if t.get("score") is None or t["rejected"] or not t.get("candidate"):
                    continue
                with Image.open(io.BytesIO(base64.b64decode(t["thumbnail"]))) as im:
                    originals.append(evaluate(im, model))
                    buf = io.BytesIO()
                    im.save(buf, format="JPEG", quality=85)
                with Image.open(io.BytesIO(buf.getvalue())) as again:
                    compressed.append(evaluate(again, model))
            if len(originals) < 2:
                continue

            def compare(items):
                base = np.array([v[0] for v in items])
                matrix = np.array([v[1] for v in items])
                ix, iy = np.triu_indices(len(items), 1)
                return (
                    np.sign(base[ix] - base[iy]),
                    np.sign(consensus.margin((matrix[ix] - matrix[iy]) / 2)),
                    np.sign(consensus.margin(matrix - np.median(matrix, axis=0))),
                )

            b, a, first = compare(originals)
            bb, aa, second = compare(compressed)
            both = (a != 0) & (aa != 0)
            rows.append(
                {
                    "mode": mode,
                    "page": i,
                    "candidates": len(first),
                    "pairs": len(b),
                    "v10_flip": int((b * bb < 0).sum()),
                    "v10_tied": int(((b == 0) | (bb == 0)).sum()),
                    "v11_initial_vote": int((a != 0).sum()),
                    "v11_both_vote": int(both.sum()),
                    "v10_flip_matched": int((both & (b * bb < 0)).sum()),
                    "v11_flip": int((a * aa < 0).sum()),
                    "v11_vote_to_abstention": int(((a != 0) & (aa == 0)).sum()),
                    "v11_abstention_to_vote": int(((a == 0) & (aa != 0)).sum()),
                    "candidate_votes": int((first != 0).sum()),
                    "candidate_flips": int((first * second < 0).sum()),
                }
            )
    total = {k: sum(r[k] for r in rows) for k in rows[0] if k not in ("mode", "page")}
    print(total)
    report = {"total": total, "pages": rows, "quality": 85}
    Path(__file__).with_name("stress.json").write_text(
        json.dumps(report, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    audit(sys.argv[1])
