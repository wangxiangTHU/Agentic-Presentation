"""Twelve host-authored examples. All values and photographs are simulated."""

import argparse
import json
import shutil
from pathlib import Path

from agentic_presentation.engines.validation import font_available
from agentic_presentation.tools.api import invoke

from .art_direction import H, W, box, photo
from .warehouse import MEDIA

# First eight pages hold the brief constant. The remaining pages use the top recommendation.
STYLES = (
    "briefing",
    "journal",
    "technical",
    "editorial",
    "cinema",
    "poster",
    "minimal",
    "teaching",
)
CASES = [
    ("finance", "review", "leaders", "change", "handout"),
    ("research", "defense", "experts", "ranking", "handout"),
    ("manufacturing", "incident", "frontline", "change", "screen"),
    ("education", "training", "learners", "sequence", "screen"),
]


def brief(i):
    if i < 8:
        return {
            "industry": "logistics",
            "purpose": "review",
            "audience": "leaders",
            "relationship": "ranking",
            "medium": "screen",
            "image_count": 6,
            "evidence_complete": True,
            "style": STYLES[i],
        }
    return dict(
        zip(
            ("industry", "purpose", "audience", "relationship", "medium"), CASES[i - 8], strict=True
        ),
        image_count=0,
        evidence_complete=True,
    )


def author(i, guide, font, serif, numbers):
    t = guide.design.tokens
    fg, ac = t.foreground, t.accent
    items, content = [], {}

    def put(key, value, frame):
        if key != "title":
            content[key] = value
        items.append(frame)

    def text(key, copy, x, y, w, h, pt, b=False, ink=fg, face=font, align="left", over=()):
        put(
            key,
            copy,
            box(
                key,
                "text",
                x,
                y,
                w,
                h,
                size=pt,
                bold=b,
                color=ink,
                font_family=face,
                align=align,
                over=list(over),
            ),
        )
        return copy

    def title(copy, *args, **kw):
        return text("title", copy, *args, b=True, **kw)

    def picture(name, *args, **kw):
        put(name, name + ".jpg", photo(name, *args, **kw))

    def bars(data, x, y, w, dy, lw, pt):
        for j, (name, value) in enumerate(data):
            key = "bar" + str(j)
            put(
                key,
                {"label": name, "value": value},
                box(
                    key,
                    "bar",
                    x,
                    y + dy * j,
                    w,
                    dy - 0.05,
                    size=pt,
                    label_width=lw,
                    value_width=0.83,
                    fill=ac if j == 0 else t.muted,
                    color=fg,
                ),
            )

    def bridge(data, x, y, w, h):
        put(
            "change",
            data,
            box("change", "bridge", x, y, w, h, size=17, color=fg, fill=ac, total=fg),
        )

    def note(copy, x=0.72, y=0.45, w=11.9, **opts):
        text("note", copy, x, y, w, 0.33, 14, True, **{"ink": ac, **opts})

    if i == 0:
        note("仓储复盘   /   模拟数据与场景")
        head = title("近六成时间花在等待拣货上", 0.72, 1, 11.9, 0.77, t.title_size)
        text(
            "intro", "每笔订单平均耗时 48 小时，拣货前就要等 28 小时。", 0.72, 1.98, 11.9, 0.48, 20
        )
        picture("dock", 8.78, 2.76, 3.93, 3.93, (0.62, 0.55))
        text("axis", "各环节单均耗时（小时）", 0.72, 2.89, 7.5, 0.39, 15, True)
        bars(
            [("等待拣货", 28), ("打包复核", 4), ("等待揽收", 12), ("转运交接", 4)],
            0.72,
            3.49,
            7.38,
            0.82,
            1.83,
            18,
        )
    elif i == 1:
        note("订单时间研究    /    模拟数据与场景", 0.84)
        head = title("订单进入系统后，多久才开始拣货？", 0.84, 1, 11.76, 0.79, 32, face=serif)
        picture("pick", 0.84, 1.85, 7.37, 4.81, (0.52, 0.52))
        text("metric", "28 小时", 8.54, 2.21, 4.53, 1.15, 44, True, ac, serif)
        text("data", "约占全程的 58%。", 8.54, 3.49, 4.5, 0.55, 19, True)
        text(
            "scope",
            "这批订单平均耗时 48 小时。\n等待从系统接单时开始，\n到首次拣货时结束。",
            8.54,
            4.38,
            4.13,
            1.84,
            18,
            face=serif,
        )
        text(
            "caption",
            "图 1    拣货作业示意。场景图仅说明动作，计时依据是系统记录。",
            0.84,
            6.77,
            11.8,
            0.38,
            14,
        )
    elif i == 2:
        note("仓内流程    /    模拟数据与场景")
        head = title("从系统接单到首次拣货，平均相隔 28 小时", 0.72, 1, 12, 0.75, 30)
        picture("scan", 0.72, 1.98, 5.78, 4.79, (0.42, 0.5))
        text("unit", "累计时间（小时）", 7.13, 2, 5.58, 0.45, 16, True, ac)
        for j, (stamp, event) in enumerate(
            [("00", "订单进入系统"), ("28", "首次拣货"), ("48", "完成转运交接")]
        ):
            y = 2.79 + j * 0.94
            text("t" + str(j), stamp, 7.13, y, 1.25, 0.8, 32, True, ac if j == 1 else fg, numbers)
            text("event" + str(j), event, 8.6, y + 0.11, 3.95, 0.59, 20)
        text("result", "拣货前的等待占全程约 58%。", 7.13, 6.13, 5.73, 0.53, 18, True, ac)
    elif i == 3:
        picture("pick", 5.76, 0, W - 5.76, H, (0.52, 0.5))
        note("仓库里的时间  /  模拟案例", 0.69, 0.65, 4.84)
        head = title("包裹还没动，\n一天已过去", 0.65, 1.96, 4.95, 1.99, 41, face=serif)
        text("story", "从接单到第一次拣货，\n每笔订单平均要等 28 小时。", 0.7, 4.57, 4.38, 1.18, 19)
        text("close", "这段等待占全程 48 小时的近六成。", 0.7, 6.35, 4.8, 0.52, 14, True, ac)
    elif i == 4:
        picture("truck", 0, 0, W, 4.98, (0.5, 0.23))
        # Stress case: deliberately dark caption. Only accept a re-rendered improvement.
        note("仓储纪实   /   模拟场景", 0.57, 0.32, 4.6, ink="#172D33", over=["truck"])
        head = title("发车前，时间都花在哪儿？", 0.57, 5.35, 9.42, 0.92, 37)
        text("summary", "平均每单耗时 48 小时，其中 28 小时在等拣货。", 0.6, 6.47, 9.32, 0.54, 19)
        text("metric", "58%", 10.07, 5.44, 2.82, 1.47, 64, True, ac, numbers, "right")
    elif i == 5:
        picture("aisle", 9.95, 0, W - 9.95, H, (0.5, 0.5))
        note("单笔订单耗时分布    /    模拟案例", 0.64, 0.56, 8)
        text("metric", "58%", 0.48, 1.1, 9.25, 3.73, 175, True, fg, numbers)
        head = title("近六成时间，都在等拣货", 0.64, 4.96, 9.1, 0.88, 40)
        text("key", "全程 48 小时，拣货前等待 28 小时。", 0.68, 6.32, 8.94, 0.57, 21)
    elif i == 6:
        picture("aisle", 8.45, 0.71, 3.94, 6.08, (0.5, 0.65))
        note("仓库观察    /    模拟案例", 0.94, 0.87, 7)
        head = title("拣货之前", 0.92, 2.02, 6.5, 0.84, 34)
        text("metric", "28 小时", 0.88, 2.97, 7.14, 1.82, 70, False, ac)
        text(
            "key",
            "这是每笔订单平均要等的时间，\n约占全程 48 小时的 58%。",
            0.98,
            5.52,
            6.86,
            1.14,
            20,
        )
    elif i == 7:
        note("班组练习    /    模拟数据与场景")
        head = title("怎样算出拣货前的等待占比？", 0.72, 1.01, 12, 0.8, 33)
        for j, (image, name, desc) in enumerate(
            [
                ("plan", "1   查接单时间", "从系统接单时开始计时。"),
                ("pick", "2   找到首次拣货记录", "接单后第 28 小时开始拣货。"),
                ("dock", "3   核对交接时间", "接单后第 48 小时完成交接。"),
            ]
        ):
            x = 0.72 + j * 4.04
            picture(image, x, 1.87, 3.78, 3.13)
            text("step" + str(j), name, x, 5.16, 3.79, 0.53, 19, True)
            text("what" + str(j), desc, x, 5.82, 3.79, 0.42, 15)
        text("answer", "用等待时间除以总时间，28 ÷ 48 ≈ 58%。", 0.72, 6.54, 12, 0.55, 21, True, ac)
    elif i == 8:
        note("经营复盘    /    第二季度模拟账目")
        head = title("新客户带来 85 万元，季度收入净增 40 万元", 0.72, 1, 12, 0.78, 29)
        bridge(
            {
                "start": 320,
                "start_label": "一季度收入",
                "end_label": "二季度收入",
                "unit": " 万元",
                "expected_end": 360,
                "steps": [
                    {"label": a, "delta": b}
                    for a, b in [("新增客户", 85), ("合同到期", -30), ("价格调整", -15)]
                ],
            },
            0.48,
            2.05,
            12.35,
            3.93,
        )
        text(
            "memo",
            "两个季度均按人民币确认收入。合同到期和降价合计抵消了 45 万元增量。",
            0.74,
            6.59,
            12,
            0.48,
            17,
        )
    elif i == 9:
        note("科研答辩    /    模拟实验")
        head = title("不同表面处理下，试样能承受多大拉力？", 0.72, 1, 12, 0.93, 34, face=serif)
        text("measure", "各组平均断裂力（牛顿）", 0.74, 2.29, 7.64, 0.45, 17, True)
        bars([("处理 A", 162), ("处理 B", 148), ("未处理", 140)], 0.74, 2.93, 7.13, 0.88, 1.61, 18)
        text("finding", "22 牛顿", 8.57, 2.44, 4.18, 1.12, 41, True, ac, serif)
        text(
            "limits",
            "这是处理 A 组与对照组的均值之差。每组仅 6 件，缺少离散程度数据，差异是否稳定仍未知。",
            8.6,
            3.79,
            4.08,
            2.15,
            17,
            face=serif,
        )
        text(
            "method",
            "图 1    同一批次、相同截面和加载速度，每件试样仅测量一次。条形长度从零起算。",
            0.74,
            6.52,
            12,
            0.51,
            15,
        )
    elif i == 10:
        note("制造异常分析    /    模拟班次记录")
        head = title("本班少交付 60 件，先核查停机记录", 0.72, 1, 12, 0.79, 32)
        bridge(
            {
                "start": 800,
                "start_label": "计划交付",
                "end_label": "实际交付",
                "unit": " 件",
                "expected_end": 740,
                "steps": [
                    {"label": a, "delta": b}
                    for a, b in [("停机影响", -90), ("返工占用", -30), ("加班补产", 60)]
                ],
            },
            0.49,
            2.06,
            12.35,
            4.03,
        )
        text(
            "memo",
            "停机和返工分时段记录，均折算为合格件数。下一班请设备组核对停机时段与工单。",
            0.73,
            6.59,
            12,
            0.48,
            17,
        )
    else:
        note("课堂练习    /    模拟测验记录")
        head = title("两组都答对了 18 人，正确率一样吗？", 0.72, 1, 12, 0.84, 33)
        for j, (group, n, answer) in enumerate([("甲组", 20, "90%"), ("乙组", 30, "60%")]):
            y = 2.37 + j * 1.53
            text("name" + str(j), group, 0.76, y + 0.21, 1.64, 0.62, 24, True)
            text("sample" + str(j), f"{n} 人作答", 2.74, y + 0.21, 2.74, 0.69, 24)
            text("sum" + str(j), f"18 ÷ {n} =", 5.91, y + 0.03, 3.23, 0.95, 35, False, fg, numbers)
            text("ratio" + str(j), answer, 9.39, y - 0.13, 3, 1.39, 53, True, ac, numbers, "right")
        text("hint", "先找出每组有多少人作答，再用答对人数除以作答人数。", 0.78, 5.75, 12, 0.59, 20)
        text(
            "check",
            "换一组数据试试。丙组 24 人作答，18 人答对，正确率是多少？",
            0.78,
            6.53,
            12,
            0.58,
            19,
            True,
            ac,
        )
    return {
        "slide_id": "look" + str(i + 1),
        "title": head,
        "role": "chart" if i in (0, 8, 9, 10) else "case",
        "purpose": guide.goal,
        "content": content,
        "canvas": {"background": t.background, "layers": items},
    }


def demo(root: Path):
    def call(tool, **args):
        result = invoke(root, tool, args)
        if not result.ok:
            raise RuntimeError(f"{tool}: {result.error.message}")
        return result.data

    def choose(*options):
        return next((f for f in options if font_available(f)), None)

    font = choose("Microsoft YaHei", "Noto Sans CJK SC", "PingFang SC", "WenQuanYi Zen Hei")
    if not font:
        raise RuntimeError("Install a Chinese font such as Noto Sans CJK SC")
    serif = choose("SimSun", "Noto Serif CJK SC", "Songti SC") or font
    numbers = choose("Arial", "DejaVu Sans") or font
    guides = [call("recommend_design", **brief(i)) for i in range(12)]
    pages = [author(i, g, font, serif, numbers) for i, g in enumerate(guides)]
    design = guides[4].design.model_copy(deep=True)
    design.tokens.font_family = font
    created = call(
        "create_presentation_workspace",
        slide_count=len(pages),
        language="zh-CN",
        design=design.model_dump(),
    )
    work = Path(created.path)
    deck = {"workspace_id": created.workspace_id}
    for name in MEDIA.glob("*.jpg"):
        shutil.copyfile(name, work / "assets" / name.name)
    for i, g in enumerate(guides, 1):
        (work / f"direction-{i}.json").write_text(g.model_dump_json(indent=2), encoding="utf8")
    proof = call("preflight_canvas", **deck, plans=pages)
    if not proof.ready:
        raise ValueError([(r.plan.slide_id, r.blockers) for r in proof.pages if r.blockers])
    for i, r in enumerate(proof.pages, 1):
        call("put_slide", **deck, position=i, plan=r.plan.model_dump())
    first = call("render_deck", **deck)
    reports = []
    for i, token in enumerate(first.evidence_ids, 1):
        opts = {"opening_style": STYLES[i - 1]} if i <= 8 else {}
        report = call(
            "analyze_render", **deck, position=i, evidence_id=token, repair=i == 5, **opts
        )
        (work / f"visual-{i}.json").write_text(report.model_dump_json(indent=2), encoding="utf8")
        if report.changes:
            if not (i == 5 and report.changes == ["note"]):
                raise ValueError("Unexpected change")
            shutil.copyfile(report.images[0], work / f"before-{i}.png")
            call(
                "put_slide",
                **deck,
                position=i,
                expected_revision=report.revision,
                plan=report.plan.model_dump(),
            )
        reports.append((i, guides[i - 1].visual.name, report.changes, report.warnings))
    final = call("render_deck", **deck)
    if final.overflow:
        raise ValueError(final.overflow)
    exported = call("export_pptx", **deck)
    return {
        "pptx": exported.path,
        "renderer": exported.renderer,
        "readings": reports,
        "complete": call("validate_deck", **deck).complete,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(".presentation-workspaces"))
    print(json.dumps(demo(**vars(parser.parse_args())), ensure_ascii=False, indent=2))
