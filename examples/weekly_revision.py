"""Replay a change of leader using simulated order counts. No approval is generated."""

import argparse
import json
from pathlib import Path

from agentic_presentation.tools.api import invoke


def run(root: Path):
    def call(name, **kwargs):
        result = invoke(root, name, kwargs)
        if not result.ok:
            raise ValueError(f"{name}: {result.error.message}")
        return result.data

    context = {
        "industry": "logistics",
        "purpose": "review",
        "audience": "leaders",
        "relationship": "ranking",
    }
    counts = [{"label": k, "value": v} for k, v in zip(("华东", "华南", "华北"), (80, 60, 40))]
    content = {
        "title": "本周各区新增订单",
        "unit": "单",
        "charts": [{"heading": "新增订单", "points": counts}],
        "subtitle": "深色条形标出订单最多的区域。",
    }
    # Use an explicit theme for repeatable output, regardless of prior examples.
    source = {
        "slide_id": "orders",
        "purpose": "比较区域订单",
        "theme": "consulting",
        "content": content,
        "tags": ["条形图"],
    }
    suggestions = call("find_design_cases", context=context, content=content, tags=source["tags"])
    plan = call("compose_atomic_slide", **source).plan
    book = call("create_presentation_workspace", slide_count=1, language="zh-CN")
    ws = {"workspace_id": book.workspace_id}
    page = dict(**ws, position=1)
    original = call("put_slide", **page, plan=plan.model_dump())
    first = call("render_slide", **page)
    path = Path(book.path)
    (path / "before.png").write_bytes(Path(first.images[0]).read_bytes())
    counts[1]["value"] = 100
    proposal = call(
        "propose_slide_revision",
        **page,
        expected_revision=original.revision,
        edits={"bar0_1": counts[1]},
        repair=True,
    )
    if not proposal.ready:
        raise ValueError(proposal.blockers)
    # Rebuilding the component independently must yield the same visual emphasis.
    rebuilt = call("compose_atomic_slide", **source)
    if proposal.plan != rebuilt.plan:
        raise ValueError("Proposal diverged from a fresh composition")
    changed = call(
        "put_slide",
        **page,
        plan=proposal.plan.model_dump(),
        expected_revision=proposal.expected_revision,
    )
    bars = {el.id: el for el in changed.slide.elements if el.role == "bar"}
    theme = call("get_theme_tokens", theme=source["theme"]).themes[source["theme"]]
    if {key for key, bar in bars.items() if bar.fill == theme.accent} != {"bar0_1"}:
        raise ValueError("Highlight did not move to the new leader")
    final = call("render_slide", **page)
    exported = call("export_pptx", **ws)
    state = call("validate_deck", **ws)
    return {
        "workspace_id": book.workspace_id,
        "suggestions": suggestions.model_dump(),
        "changed_elements": proposal.changed_elements,
        "before": str(path / "before.png"),
        "after": final.images[0],
        "export": exported.path,
        "renderer": exported.renderer,
        "comparisons": exported.images,
        "blockers": state.blockers,
        "complete": state.complete,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(".presentation-workspaces"))
    print(json.dumps(run(parser.parse_args().root), ensure_ascii=False, indent=2))
