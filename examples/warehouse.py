"""Ten-slide Chinese pilot proposal. All values are illustrative and photos are synthetic."""

import argparse
import json
import shutil
from pathlib import Path

MEDIA = Path(__file__).with_name("warehouse_media")


def page(key, role, title, purpose, *items, tone="base", layout=None):
    return {
        "slide_id": key,
        "title": title,
        "purpose": purpose,
        "role": role,
        "tone": tone,
        "layout_id": layout,
        "content": {name: value for name, _, value, _ in items},
        "components": [
            {"id": name, "kind": kind, "bind": name, **placement}
            for name, kind, _, placement in items
        ],
    }


def photo(key, x=0.5, y=0.5):
    return key, "image", f"{key}.jpg", {"fit": "cover", "focus_x": x, "focus_y": y}


def text(key, value):
    return key, "text", value, {}


def metric(key, value):
    return key, "metric", value, {}


def plans():
    return [
        page(
            "cover",
            "cover",
            "把订单等待时间\n缩短一天",
            "提出试点目标",
            photo("aisle", y=0.65),
            text("subtitle", "单仓两周试点方案\n示例数据与模拟场景"),
            tone="contrast",
        ),
        page(
            "breakdown",
            "chart",
            "每笔订单平均要等 48 小时",
            "按四个环节比较等待时长",
            *(
                (name, "bar", {"label": label, "value": hours}, {})
                for name, label, hours in (
                    ("queue", "等待拣货", 28),
                    ("pack", "打包复核", 4),
                    ("pickup", "等待揽收", 12),
                    ("transfer", "转运交接", 4),
                )
            ),
        ),
        page(
            "share",
            "case",
            "等待拣货的时间占比",
            "识别主要等待环节",
            photo("pick", x=0.48),
            metric("share", "58%"),
            text("cause", "从订单进入仓库系统到开始拣货，平均要等 28 小时。"),
        ),
        page(
            "constraint",
            "statement",
            "如果只调整拣货排班，拣货前能等多久？",
            "说明单一措施面临的时间约束",
            metric("allowance", "4 小时"),
            text(
                "reason",
                "其他三个环节合计要等 20 小时。要把总等待时间压到 24 小时，拣货前的等待就得从 28 小时降到 4 小时。",
            ),
            tone="contrast",
        ),
        page(
            "targets",
            "comparison",
            "拣货和揽收各要缩短多久？",
            "分解试点目标",
            metric("pickTarget", "28 → 8 小时"),
            text("pickChange", "拣货组每小时分配一次任务，目标是少等 20 小时。"),
            metric("dockTarget", "12 → 8 小时"),
            text("dockChange", "仓库与承运商增加一班揽收，目标是再少等 4 小时。"),
        ),
        page(
            "timestamps",
            "process",
            "两段等待时间怎么记？",
            "统一现场记录口径",
            photo("scan"),
            photo("dock", y=0.53),
            text("picking", "从订单进入系统到拣货员首次扫码，计为等待拣货的时间。"),
            text("collection", "从打包复核完成到承运商扫码接货，计为等待揽收的时间。"),
        ),
        page(
            "controls",
            "statement",
            "同一个仓库，\n两组订单做对照",
            "给出可执行的对照方法",
            photo("plan", x=0.52),
            text("sample", "按班次和商品件数分层，把每层订单随机分成两组。"),
            text("separate", "对照组沿用原排班和揽收班次。试验组单独派单，使用新增的揽收班次。"),
        ),
        page(
            "calendar",
            "timeline",
            "两周内完成分组、试运行和核对",
            "明确试点节奏与责任人",
            metric("prepare", "第 1–2 天"),
            text("prep", "仓库主管划分两组作业区，与承运商敲定新增班次。"),
            metric("run", "第 3–12 天"),
            text("ops", "班组长按规则分单，每天核对扫码时间和错发记录。"),
            metric("finish", "第 13–14 天"),
            text("follow", "数据员核对所有订单，等最后一单完成交接再汇总。"),
        ),
        page(
            "gate",
            "conclusion",
            "两项条件都满足，再扩大试点",
            "约定验收标准",
            metric("faster", "至少缩短 24 小时"),
            text("speed", "试验组每笔订单的平均等待总时长要比对照组短一天或更多。"),
            metric("quality", "错发率不升高"),
            text("error", "两组都用错发单数除以订单总数。试验组的比例不得高于对照组。"),
            tone="contrast",
        ),
        page(
            "ask",
            "closing",
            "请批准在一个仓库试行两周",
            "申请试点资源",
            photo("truck", y=0.59),
            text("owner", "仓库主管负责调整拣货排班，运输主管负责落实新增揽收班次。"),
        ),
    ]


def demo(root: Path, *, theme="harbor", assets=MEDIA):
    from agentic_presentation.engines.validation import font_available
    from agentic_presentation.tools.api import invoke

    def call(tool, **args):
        result = invoke(root, tool, args)
        if not result.ok:
            raise RuntimeError(f"{tool}: {result.error.message}")
        return result.data

    fonts = ("Microsoft YaHei", "Noto Sans CJK SC", "PingFang SC", "WenQuanYi Zen Hei")
    font = next((f for f in fonts if font_available(f)), None)
    if not font:
        raise RuntimeError("Install a Chinese font such as Noto Sans CJK SC")
    design = call("get_design_system", theme=theme)
    design.tokens.font_family = font
    pages = plans()
    task = call(
        "create_presentation_workspace",
        slide_count=len(pages),
        language="zh-CN",
        design=design.model_dump(),
    )
    workspace = Path(task.path)
    for plan in pages:
        for item in plan["components"]:
            if item["kind"] == "image":
                name = plan["content"][item["bind"]]
                shutil.copyfile(assets / name, workspace / "assets" / name)
    deck = {"workspace_id": task.workspace_id}
    assignment = call("allocate_deck_layouts", **deck, plans=pages, measure_text=True, seed=7)
    if not assignment.ready:
        raise ValueError(
            [(r.position, r.rejected) for r in assignment.pages if not r.candidates]
            or assignment.blockers
        )
    for plan, row in zip(pages, assignment.pages, strict=True):
        saved = call(
            "put_slide", **deck, position=row.position, plan=plan | {"layout_id": row.selected}
        )
        if not saved.validation.passed:
            raise ValueError(saved.validation.summary)
    preview = call("render_deck", **deck)
    if preview.overflow:
        raise ValueError(preview.overflow)
    exported = call("export_pptx", **deck)
    status = call("validate_deck", **deck)
    return {
        **deck,
        "theme": theme,
        "layouts": [row.selected for row in assignment.pages],
        "image_fit": [
            c.image_fit
            for row in assignment.pages
            for c in row.candidates
            if c.layout_id == row.selected and c.image_fit
        ],
        "pptx": exported.path,
        "renderer": exported.renderer,
        "comparison": exported.images,
        "complete": status.complete,
        "blockers": status.blockers,
    }


if __name__ == "__main__":
    from agentic_presentation.tools.themes import PRESETS

    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(".presentation-workspaces"))
    parser.add_argument("--theme", choices=sorted(PRESETS), default="harbor")
    parser.add_argument("--assets", type=Path, default=MEDIA)
    print(json.dumps(demo(**vars(parser.parse_args())), ensure_ascii=False, indent=2))
