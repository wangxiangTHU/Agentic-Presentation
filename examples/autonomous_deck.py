"""Replay the same simulated business brief with and without visual alternatives."""

import argparse
import json
import shutil
from copy import deepcopy
from pathlib import Path

from agentic_presentation.tools.api import invoke
from examples.atomic_examples import PLACEMENTS, SAMPLES, items

BRIEF = {
    "industry": "logistics",
    "purpose": "decision",
    "audience": "leaders",
    "relationship": "ranking",
    "evidence_complete": False,
}


def material():
    pages = []
    for key in ("cover", "kpi", "chart", "split", "compare", "steps", "dual", "cards", "closing"):
        intent, payload = SAMPLES[key]
        page = {
            "slide_id": f"page{len(pages) + 1}",
            "purpose": intent,
            "content": deepcopy(payload),
        }
        if payload.get("image") in PLACEMENTS:
            page["placement"] = PLACEMENTS[payload["image"]]
        pages.append(page)
    pages[0]["content"].update(
        title="订单能早一天出仓吗？",
        kicker="东区仓试点提案",
        subtitle="用两周验证新派单方式，数据与场景均为模拟。",
    )
    pages[1]["content"].update(
        title="试点目标是把出仓时间减半",
        items=[
            {"heading": "当前用时", "value": "48 小时", "body": "从接单到承运方签收"},
            {"heading": "试点目标", "value": "24 小时", "body": "比较同类常规订单的平均用时"},
            {"heading": "试点周期", "value": "14 天", "body": "仅调整东区仓白班"},
        ],
    )
    pages[2]["content"].update(subtitle="48 小时里，有 28 小时在等拣货。先从派单环节入手。")
    pages[3]["content"].update(
        kicker="白班派单",
        title="错过一次派单，就得再等一班",
        subtitle="班组在开工时集中派单。新订单即使备齐了货，也得等到下一班。",
    )
    pages[4]["content"].update(title="改为滚动派单，多做哪些事？")
    pages[5]["tags"] = ["sequence"]
    pages[6]["content"].update(title="拣货少等 20 小时，揽收再省 4 小时")
    pages[7]["content"].update(
        title="两周后，怎样决定是否推广？",
        items=items(
            ("核对时效", "按相同口径对比两周的常规订单，检查平均出仓时间能否降至 24 小时。"),
            ("核对错发率", "错发率高于试点前就暂停推广，逐单检查复核记录。"),
            ("核对人力", "比较两个班组每百单的工时，确认节省的时间是否依赖加班。"),
        ),
    )
    pages[8]["content"].update(
        title="请批准东区仓白班试点", subtitle="本周五前由仓库主管确认班组，两周后提交评估结果。"
    )
    return pages


def run(root, classic=False):
    def call(name, **args):
        response = invoke(root, name, args)
        if not response.ok:
            raise ValueError(f"{name}: {response.error.message}")
        return response.data

    pages = material()
    task = call("create_presentation_workspace", slide_count=len(pages), language="zh-CN")
    folder = Path(task.path)
    ws = {"workspace_id": task.workspace_id}
    for page in pages:
        name = page["content"].get("image")
        if name:
            shutil.copyfile(
                Path(__file__).with_name("warehouse_media") / name, folder / "assets" / name
            )
        if classic:
            page["treatment"] = "classic"
    design = call("design_deck", **ws, brief=BRIEF, pages=pages)
    (folder / "design.json").write_text(design.model_dump_json(indent=2), encoding="utf8")
    for chosen in design.pages:
        call("put_slide", **ws, position=chosen.position, plan=chosen.plan.model_dump())
    call("render_deck", **ws)
    call("export_pptx", **ws)
    review = call("audit_deck_design", **ws)
    (folder / "audit.json").write_text(review.model_dump_json(indent=2), encoding="utf8")
    # Ready for a host to review. Preparing the request never calls a model.
    chosen = design.pages[1]
    source = pages[1] | {
        "theme": design.theme,
        "layout": chosen.layout,
        "treatment": chosen.treatment,
    }
    request = {
        **ws,
        "position": 2,
        "expected_revision": review.pages[1].revision,
        "evidence_id": review.pages[1].evidence_id,
        "goal": "让决策者先看到试点的出仓目标，再比较原始耗时和验证周期。",
        "include_neighbors": True,
        "source": source,
        "max_rounds": 2,
        "auto_sample": False,
    }
    (folder / "vision-request.json").write_text(
        json.dumps(request, ensure_ascii=False, indent=2), encoding="utf8"
    )
    deck_request = {
        **ws,
        "goal": "让决策者看懂试点目标、操作变化和批准条件，保持页面节奏和重点清晰。",
        "evidence_ids": [p.evidence_id for p in review.pages],
        "sources": [
            page
            | {
                "layout": d.layout,
                "theme": design.theme,
                "treatment": d.treatment,
                "placement": d.placement.model_dump() if d.placement else None,
            }
            for page, d in zip(pages, design.pages, strict=True)
        ],
        "max_pages": 3,
        "max_rounds": 2,
        "auto_sample": False,
    }
    (folder / "deck-vision-request.json").write_text(
        json.dumps(deck_request, ensure_ascii=False, indent=2), encoding="utf8"
    )
    return folder


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--classic", action="store_true")
    args = cli.parse_args()
    print(run(args.root, args.classic))
