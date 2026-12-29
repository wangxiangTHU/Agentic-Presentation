"""Re-run the same sequence optimizer with and without the logged visual term, read only."""

import argparse
import json
from pathlib import Path

from .tools.automatic import AutoResult
from .tools.planner import Option, judge, optimize


def ablation(folder):
    result = AutoResult.model_validate_json((folder / "selection.json").read_bytes())
    review = json.loads((folder / "visual-review.json").read_text(encoding="utf8"))
    if not review.get("model") or result.repairs or any(p.manual for p in result.pages):
        raise ValueError("需使用未手选、未替换故障页且有本地图文评审的工作区")
    options = []
    rows = []
    for page in result.pages:
        intent = page.design_brief["intent"]
        viable = [t for t in page.trials if t.candidate and not t.rejected and t.score is not None]
        row = []
        for t in viable:
            # The occupancy vector depends only on the saved geometry. Reuse observed
            # pixels and measurements verbatim to avoid contamination by a fresh render.
            _, vector = judge(t.candidate, intent, None, "screen", 1, 4.5, 1, 0, None)
            row.append(Option(t.score, intent, t.diagnostics, vector, page.layout))
        rows.append(row)
        options.append([t.variant for t in viable])

    def path():
        indices, _ = optimize(rows)
        return [row[j] for row, j in zip(options, indices, strict=True)]

    original = path()
    if original != review["initial_selection"]:
        raise ValueError("复算与工作区初选不符，请核对代码和数据版本")
    for row in rows:
        for item in row:
            item.score = round(item.score - item.factors.get("template_vote", 0), 3)
    without_templates = path()
    for row in rows:
        for item in row:
            item.score = round(
                item.score
                + item.factors.get("template_vote", 0)
                - item.factors.get("case_vote", 0),
                3,
            )
    without_cases = path()
    for row in rows:
        for item in row:
            f = item.factors
            item.score = round(
                f["geometry"]
                + f.get("small_text_penalty", 0)
                + f.get("clip_vote", 0)
                + f.get("preference_vote", 0),
                3,
            )
    without_business = path()
    for row in rows:
        for item in row:
            f = item.factors
            item.score = round(
                f["geometry"]
                + f.get("small_text_penalty", 0)
                + f.get("clip_vote", 0)
                + f.get("business_vote", 0),
                3,
            )
    without_head = path()
    for row in rows:
        for item in row:
            f = item.factors
            item.score = round(f["geometry"] + f.get("small_text_penalty", 0), 3)
    without = path()

    def changed(a, b):
        return [i for i, (x, y) in enumerate(zip(a, b, strict=True), 1) if x != y]

    final = [p.selected for p in result.pages]
    return {
        "without_templates": without_templates,
        "templates_changed": changed(without_templates, original),
        "without_cases": without_cases,
        "cases_changed": changed(without_cases, original),
        "without_business": without_business,
        "business_changed": changed(without_business, original),
        "without_model": without,
        "without_preference_head": without_head,
        "head_changed": changed(without_head, original),
        "with_model_initial": original,
        "with_review_final": final,
        "ranking_changed": changed(without, original),
        "review_changed": changed(original, final),
        "net_changed": changed(without, final),
        "measured_alternatives": sum(map(len, options)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    print(json.dumps(ablation(parser.parse_args().folder), ensure_ascii=False, indent=2))
