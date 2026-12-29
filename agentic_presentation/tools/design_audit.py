"""Persist provenance without duplicating the binary candidate gallery."""

import json
from collections import Counter
from hashlib import sha256
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .design_checks import normalized
from .playbook import CHECKS, GUIDES


def export_trace(folder, result, pptx, renderer, source=None):
    pages = []
    with ZipFile(pptx) as z:
        for i, page in enumerate(result.pages, 1):
            trial = next(t for t in page.trials if t.variant == page.selected)
            ids = page.advice.rule_ids if page.advice else []
            root = ET.fromstring(z.read(f"ppt/slides/slide{i}.xml"))
            actual = Counter(
                normalized("".join(p.itertext())) for p in root.findall(".//{*}txBody")
            )
            # Text shapes may be split into multiple runs. Compare the full
            # text of each shape, including repeated values. Office raster
            # round-trip is a separate stage in engines.office.
            expect = Counter(
                normalized(x)
                for x in [page.plan.title, *page.plan.content.values()]
                if isinstance(x, str)
            )
            if page.plan.canvas:
                images = {r.id for r in page.plan.canvas.layers if r.kind == "image"}
                expect.subtract(
                    normalized(page.plan.content[k]) for k in images if k in page.plan.content
                )
            missing = list((expect - actual).elements())
            pages.append(
                {
                    "page": i,
                    "title": page.plan.title,
                    "brief": page.design_brief,
                    "layout": page.layout,
                    "variant": trial.variant,
                    "family": trial.family,
                    "origin": trial.source,
                    "score": trial.score,
                    "metrics": trial.metrics,
                    "diagnostics": trial.diagnostics,
                    "preference": trial.preference,
                    "manual": page.manual,
                    "decisions": ids,
                    "checks": trial.checks,
                    "text_shapes": sum(n for v, n in actual.items() if v),
                    "pictures": len(root.findall(".//{*}pic")),
                    "unmatched_text": missing,
                    "contrast_min": trial.contrast_min,
                    "trials": [
                        {
                            "variant": t.variant,
                            "family": t.family,
                            "preference": t.preference,
                            "metrics": t.metrics,
                            "diagnostics": t.diagnostics,
                            "score": t.score,
                            "renders": t.attempts,
                            "decision_fit": t.diagnostics.get("decision_fit", 0),
                            "penalty": t.diagnostics.get("review_penalty", 0),
                            "rejected": t.rejected,
                            "flags": {
                                k: v["status"]
                                for k, v in t.checks.items()
                                if v["status"] in {"warn", "block"}
                            },
                        }
                        for t in page.trials
                    ],
                }
            )
    data = {
        "decision_owner": "playbook.resolve / sectors.advise",
        "review_owner": "design_checks.review",
        "selection_owner": "planner.Engine / geometry + optional CLIP"
        if any(p.design_brief for p in result.pages)
        else "aesthetics.evaluate + automatic.sequence",
        "export_owner": "engines.office",
        "input_sha256": sha256((folder / "input.json").read_bytes()).hexdigest(),
        "source_sha256": source,
        "renderer": renderer,
        "render_attempts": result.renders,
        "manual_pages": sum(p.manual for p in result.pages),
        "office_reflows": result.repairs,
        "decisions": GUIDES,
        "review": CHECKS,
        "pages": pages,
    }
    (folder / "design-audit.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8"
    )
    return data
