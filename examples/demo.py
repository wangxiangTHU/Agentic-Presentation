"""A repeatable local demo using illustrative delivery times. No automatic visual sign-off."""

import argparse
import json
from pathlib import Path

from agentic_presentation.engines.validation import font_available
from agentic_presentation.tools.api import invoke


def demo(root: Path, *, classic: bool = False, repeat_chart: bool = False) -> dict:
    def call(tool, **args):
        result = invoke(root, tool, args)
        if not result.ok:
            raise RuntimeError(result.error.message)
        return result.data

    fonts = ("Microsoft YaHei", "Noto Sans CJK SC", "PingFang SC", "WenQuanYi Zen Hei")
    font = next((name for name in fonts if font_available(name)), None)
    if not font:
        raise RuntimeError("Install a Chinese font such as Noto Sans CJK SC")
    task = call(
        "create_presentation_workspace",
        slide_count=3,
        language="zh-CN",
        design={
            "tokens": {
                "font_family": font,
                "background": "#F7F7F2",
                "accent": "#006B62",
                "foreground": "#122D38",
                "muted": "#819DA5",
                "title_size": 34,
                "body_size": 19,
            }
        },
    )
    deck = {"workspace_id": task.workspace_id}
    cover = {
        "slide_id": "lead",
        "role": "cover",
        "purpose": "明确试点目标",
        "title": "把订单等待时间缩短一天",
        "content": {"subtitle": "仓库发货试点方案    /    示例数据"},
        "components": [{"id": "subtitle", "bind": "subtitle"}],
    }
    chart = {
        "slide_id": "timing",
        "role": "chart",
        "purpose": "按环节比较等待时间",
        "title": "订单等待时间分布（小时）",
        "content": {
            "queue": {"label": "等待拣货", "value": 28},
            "pack": {"label": "打包复核", "value": 4},
            "pickup": {"label": "等待揽收", "value": 12},
            "transfer": {"label": "转运交接", "value": 4},
        },
        "components": [
            {"id": key, "bind": key, "kind": "bar"}
            for key in ("queue", "pack", "pickup", "transfer")
        ],
    }
    action = {
        "slide_id": "test",
        "role": "conclusion",
        "purpose": "安排试点与验收",
        "title": "先在一个仓库试行两周",
        "content": {
            "change": "每小时分配一次拣货任务，记录每笔订单的等待时长。",
            "compare": "同一仓库保留原排班作为对照，按订单量分组比较。",
            "decide": "平均等待时间缩短至少 24 小时，且错发率不升高，再扩大试点。",
        },
        "components": [{"id": key, "bind": key} for key in ("change", "compare", "decide")],
    }
    plans = [cover, chart, action]
    if repeat_chart:
        # Stress the allocator with equal inputs on three consecutive pages.
        plans = [chart | {"slide_id": f"timing{i}"} for i in range(1, 4)]
    assignment = None
    if not classic:
        assignment = call("allocate_deck_layouts", **deck, plans=plans, seed=7, measure_text=True)
        if not assignment.ready:
            raise ValueError(assignment.model_dump_json())
        plans = [
            p | {"layout_id": row.selected} for p, row in zip(plans, assignment.pages, strict=True)
        ]
    for pos, plan in enumerate(plans, 1):
        result = call("put_slide", **deck, position=pos, plan=plan)
        if not result.validation.passed:
            raise ValueError(result.validation.summary)
    initial = call("render_deck", **deck)
    previews = initial
    if not repeat_chart:
        # Change one headline while preserving the data and other slide previews.
        current = call("inspect_slide", **deck, position=2)
        call(
            "apply_slide_patch",
            **deck,
            position=2,
            expected_revision=current.revision,
            element_id="title",
            value="等待拣货占了 48 小时中的 28 小时",
        )
        previews = call("render_deck", **deck)
        if [a == b for a, b in zip(initial.evidence_ids, previews.evidence_ids, strict=True)] != [
            True,
            False,
            True,
        ]:
            raise ValueError("Expected only the revised page to require a fresh preview")
    if previews.overflow:
        raise ValueError(f"Text overflow in {previews.overflow}")
    exported = call("export_pptx", **deck)
    status = call("validate_deck", **deck)
    return {
        **deck,
        "layouts": [p.get("layout_id", "classic") for p in plans],
        "candidates": [[c.layout_id for c in row.candidates] for row in assignment.pages]
        if assignment
        else [],
        "pptx": exported.path,
        "previews": previews.images,
        "comparison": exported.images,
        "renderer": exported.renderer,
        "complete": status.complete,
        "blockers": status.blockers,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(".presentation-workspaces"))
    parser.add_argument(
        "--classic", action="store_true", help="Use the original fixed layout for each role"
    )
    parser.add_argument(
        "--repeat-chart",
        action="store_true",
        help="Give the allocator three consecutive charts with identical data",
    )
    print(json.dumps(demo(**vars(parser.parse_args())), indent=2))
