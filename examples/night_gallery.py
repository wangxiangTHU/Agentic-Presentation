"""Render the same simulated opening hours as a report, a poster and a Chinese folio."""

import argparse
import json
import shutil
from pathlib import Path

from agentic_presentation.tools.api import invoke

PAIRINGS = {"report": "cobalt", "poster": "vermilion", "folio": "paper"}
PLACEMENTS = {"hall.png": (0.37, 0.56), "queue.png": (0.63, 0.54), "exit.png": (0.5, 0.66)}

SUBJECTS = {
    "hall.png": {"left": 0.27, "top": 0.42, "right": 0.66, "bottom": 0.88},
    "queue.png": {"left": 0.37, "top": 0.17, "right": 0.91, "bottom": 0.63},
    "exit.png": {"left": 0.23, "top": 0.47, "right": 0.87, "bottom": 0.74},
}


def samples(style):
    def phrase(report, poster, folio):
        return {"report": report, "poster": poster, "folio": folio}[style]

    def page(layout, tag, source, **content):
        req = {
            "slide_id": layout,
            "purpose": tag,
            "tags": [tag],
            "content": content,
            "treatment": style,
            "source_note": source,
        }
        if asset := content.get("image"):
            x, y = PLACEMENTS[asset]
            req["subject"] = SUBJECTS[asset]
            req["placement"] = {"fit": "cover", "focus_x": x, "focus_y": y}
        return req

    yield page(
        "cover",
        "开场",
        "模拟案例",
        kicker="美术馆周五夜场",
        image="hall.png",
        title=phrase("夜场检票优化方案", "夜游", "夜游"),
        subtitle=phrase(
            "建议在开馆首小时增开一条检票通道",
            "周五傍晚六点，展厅亮灯。",
            "傍晚六点，灯光落在展厅里。",
        ),
    )
    yield page(
        "chart",
        "分布",
        "模拟数据涵盖四个周五，共 2,000 人次。",
        unit="人次",
        title=phrase("62% 的观众在开馆首小时入场", "62%", "入夜时分"),
        subtitle=phrase(
            "每晚平均接待 500 人，首小时就有 310 人入馆。建议六点到七点加派人手。",
            "每晚平均有 500 人入馆，其中 310 人在七点前到达。",
            "每晚平均有五百人入馆。六点到七点就来了三百一十人，占全晚的 62%。",
        ),
        charts=[
            {
                "heading": "每晚分时段平均入场量",
                "points": [
                    {"label": f"{hour}–{hour + 1}时", "value": value}
                    for hour, value in enumerate((310, 120, 70), 18)
                ],
            }
        ],
    )
    yield page(
        "split",
        "现场",
        "模拟等候时间从排到队尾算起，至完成检票为止。",
        image="queue.png",
        kicker=phrase("人员安排", "18:00–19:00", "人群渐密"),
        title=phrase("首小时平均要排队 12 分钟", "12 分钟", "门前的队伍"),
        subtitle=phrase(
            "安排一名工作人员在六点前到岗，增开一条检票通道。七点后恢复原有安排。",
            "这是开馆后第一小时的平均等候时间。下一场，我们想多开一条检票通道。",
            "六点刚过，队伍缓缓向前挪动。首小时平均要等十二分钟。下周五，我们想多开一条检票通道。",
        ),
    )
    yield page(
        "kpi",
        "目标",
        "模拟方案中的 8 分钟是目标值，效果有待验证。",
        title=phrase("试行目标是让观众平均少等四分钟", "少等四分钟", "给看展多留四分钟"),
        items=[
            {"heading": "当前等候（分钟）", "value": "12", "body": "过去四个周五的首小时平均值"},
            {"heading": "目标等候（分钟）", "value": "8", "body": "试行期间按同一口径计算"},
            {"heading": "试行次数（场）", "value": "4", "body": "接下来连续四个周五夜场"},
        ],
    )
    yield page(
        "closing",
        "决策",
        "模拟试行方案",
        image="exit.png",
        title=phrase("建议从下周五开始试行", "下个周五见", "灯亮时再见"),
        subtitle="若四场首小时平均等候不超过 8 分钟，今后每周五首小时都加开通道。",
    )


def demo(root: Path, assets: Path, only=None):
    def call(name, **args):
        result = invoke(root, name, args)
        if not result.ok:
            raise RuntimeError(f"{name}: {result.error.message}")
        return result.data

    directions = call("get_art_directions")
    for style, palette in PAIRINGS.items():
        if only and style != only:
            continue
        tokens = directions.palettes[palette]
        requests = list(samples(style))
        book = call(
            "create_presentation_workspace",
            slide_count=len(requests),
            design={"tokens": {"font_family": tokens.body_font}},
            language="zh-CN",
        )
        path = Path(book.path)
        deck = {"workspace_id": book.workspace_id}
        (path / "edition.txt").write_text(style, encoding="utf8")
        (path / "palette.json").write_text(tokens.model_dump_json(indent=2), encoding="utf8")
        (path / "inputs.json").write_text(
            json.dumps(requests, ensure_ascii=False, indent=2), encoding="utf8"
        )
        plans = []
        for request in requests:
            result = call("compose_atomic_slide", **request, theme=tokens.model_dump())
            if result.layout != request["slide_id"]:
                raise ValueError(result.layout)
            plans.append(result.plan.model_dump())
            if asset := request["content"].get("image"):
                shutil.copyfile(assets / asset, path / "assets" / asset)
        checked = call("preflight_canvas", **deck, plans=plans, repair=False)
        if not checked.ready:
            raise ValueError(
                (style, [(r.plan.slide_id, r.blockers) for r in checked.pages if r.blockers])
            )
        for i, plan in enumerate(plans, 1):
            call("put_slide", **deck, position=i, plan=plan)
        first = call("render_deck", **deck)
        if first.overflow:
            raise ValueError(first.overflow)
        result = call("export_pptx", **deck)
        print(
            style,
            result.path,
            result.renderer,
            [(r.plan.slide_id, r.warnings) for r in checked.pages if r.warnings],
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(".presentation-workspaces"))
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--only", choices=list(PAIRINGS))
    demo(**vars(parser.parse_args()))
