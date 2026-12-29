"""One editable source for two different annual conversations. No authored slide geometry."""

import re
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from .tools.automatic import Story
from .tools.guidebook import PURPOSES

MODES = {k: PURPOSES[k].name for k in ("annual_review", "annual_plan")}
HEADER = "# 年度底稿"
FIELDS = {
    "用途",
    "年度",
    "团队",
    "行业",
    "指标",
    "单位",
    "预算单位",
    "口径",
    "本年预算",
    "本年实际",
    "来年目标",
    "分项",
    "成果",
    "差距",
    "原因",
    "待查",
    "复盘结论",
    "核心判断",
    "改进",
    "总结行动",
    "总结安排",
    "项目",
    "预警",
    "首季",
    "决策",
    "执行",
}
MANY = {"分项", "成果", "项目", "预警", "改进", "首季"}


def fmt(v):
    return format(v.normalize(), "f") if v else "0"


def signed(v):
    return ("+" if v > 0 else "") + fmt(v)


def named_amount(body, unit):
    hits = re.findall(r"(?<![\d.,+\-])([0-9]+(?:\.[0-9]+)?)\s*" + re.escape(unit), body)
    return Decimal(hits[0]) if len(hits) == 1 else None


def pct(amount, base):
    if not base:
        raise ValueError("基数为零，不能推算比例")
    return fmt((amount * 100 / base).quantize(Decimal(".1"), rounding=ROUND_HALF_UP)) + "%"


def number(s):
    if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,2})?", s):
        raise ValueError(f"请输入非负数字，最多两位小数，不带分隔符或单位。收到 {s}")
    return Decimal(s)


def parse(text, mode=None):
    d = defaultdict(list)
    if text.strip().splitlines()[:1] != [HEADER]:
        raise ValueError("首行应为 # 年度底稿")
    for no, line in enumerate(text.strip().splitlines()[1:], 2):
        if not line.strip() or line.lstrip().startswith("//"):
            continue
        k, eq, v = line.partition("=")
        k = k.strip()
        if not eq or k not in FIELDS or (k not in MANY and k in d):
            raise ValueError(f"底稿第 {no} 行的字段有误或重复。{k}")
        parts = [x.strip() for x in v.split("|")]
        if not all(parts):
            raise ValueError(f"底稿第 {no} 行有空项")
        d[k].append(parts)

    def rows(k, width, lo=1, hi=1):
        if not lo <= len(d[k]) <= hi or any(len(r) != width for r in d[k]):
            raise ValueError(f"请检查“{k}”。需要 {lo} 至 {hi} 行，每行 {width} 项，用 | 分开。")
        return d[k]

    def one(k):
        return rows(k, 1)[0][0]

    if not mode:
        label = one("用途")
        mode = next((k for k, v in MODES.items() if label in (k, v)), None)
    if mode not in MODES:
        raise ValueError("年度底稿可选年终总结或年初规划")
    plan = mode == "annual_plan"
    if not re.fullmatch(r"[12]\d{3}", one("年度")):
        raise ValueError("年度需填四位数")
    year = int(one("年度"))
    unit, metric = one("单位"), one("指标")
    if re.search(r"[%％‰]|百分点|比例|百分比|平均|均价|率$|占比", metric + unit) or metric.endswith(
        "率"
    ):
        raise ValueError("请使用可相加的总量，不能把比例相加")
    groups = rows("分项", 5, 2, 5)
    labels = [g[0] for g in groups]
    if len(set(labels)) != len(labels):
        raise ValueError("分项名称不能重复")
    prev, budget, actual, target = ([number(g[j]) for g in groups] for j in range(1, 5))
    quarters = {}
    for k, v in [("本年预算", budget), ("本年实际", actual), ("来年目标", target)]:
        if k not in d and ((plan and k == "本年预算") or (not plan and k == "来年目标")):
            continue
        q = list(map(number, rows(k, 4)[0]))
        if sum(q) != sum(v):
            raise ValueError(
                f"{k}的季度合计 {fmt(sum(q))}{unit} 与分项合计 {fmt(sum(v))}{unit} 不一致"
            )
        quarters[k] = q

    total = sum(actual)
    goal = sum(target)
    expected = sum(budget)
    base = sum(prev)
    pages = []

    def page(key, title, *, note=None, items=None, tags=(), **slots):
        if items:
            slots["items"] = [dict(zip(("heading", "body", "value"), x)) for x in items]
        pages.append(
            {"tags": [key, *tags], "source_note": note, "content": dict(title=title, **slots)}
        )

    def pair(title, keys):
        page(
            "dual",
            title,
            unit=unit,
            note=f"单位为{unit}，各季度按单季数值比较。",
            charts=[
                {
                    "heading": {
                        "本年实际": f"{year}实际",
                        "本年预算": f"{year}预算",
                        "来年目标": f"{year + 1}目标",
                    }[k],
                    "points": [
                        {"label": f"Q{i}", "value": float(n)} for i, n in enumerate(quarters[k], 1)
                    ],
                }
                for k in keys
            ],
        )

    def amount(n):
        return fmt(n) + unit

    def vs(n, b):
        if not b:
            return "无可比基数"
        if n == b:
            return "持平"
        return ("增长" if n > b else "下降") + pct(abs(n - b), b)

    def gap(n, b):
        return (
            ("超出" if n > b else "低于") + "预算" + amount(abs(n - b)) if n != b else "与预算持平"
        )

    page(
        "cover",
        "年度工作规划" if plan else "年度工作总结",
        kicker=str(year + int(plan)),
        subtitle=one("团队"),
        note=one("口径"),
    )
    if not plan:
        page(
            "kpi",
            f"全年{metric}{gap(total, expected)}",
            items=[
                ["全年" + metric, "上年" + amount(base), amount(total)],
                ["预算完成率", "全年预算" + amount(expected), pct(total, expected)]
                if expected
                else ["全年预算", "未计算完成率", amount(expected)],
                [
                    "同比变化",
                    f"比{year - 1}年"
                    + ("增加" if total >= base else "减少")
                    + amount(abs(total - base)),
                    vs(total, base),
                ],
            ],
            note=one("口径"),
        )
        diffs = [a - b for a, b in zip(quarters["本年实际"], quarters["本年预算"], strict=True)]
        best = diffs.index(max(diffs)) + 1
        pair(
            f"{'一二三四'[best - 1]}季度超出预算{amount(max(diffs))}"
            if max(diffs) > 0 and diffs.count(max(diffs)) == 1
            else "各季度实际与预算对照",
            ["本年预算", "本年实际"],
        )
        delta = [a - b for a, b in zip(actual, budget, strict=True)]
        focus = delta.index(min(delta) if min(delta) < 0 else max(delta))
        title = labels[focus] + gap(actual[focus], budget[focus])
        page(
            "table",
            title,
            table={
                "headers": ["分项", "上年实际", "预算", "实际"],
                "rows": [
                    [label, *map(fmt, nums)]
                    for label, *nums in zip(labels, prev, budget, actual, strict=True)
                ],
                "highlight_row": focus + 1,
            },
            tags=["可加总"],
            note=f"单位为{unit}。实际减预算，全年净差{signed(total - expected)}{unit}。",
        )
        if "成果" in d:
            page("kpi", "三项工作的实际成果", items=rows("成果", 3, 3, 3))
        if {"差距", "原因", "待查"} & d.keys():
            pair_rows = [rows("原因", 2)[0], rows("待查", 2)[0]]
            matches = [i for i, name in enumerate(labels) if name in one("差距") and delta[i] < 0]
            note = None
            parts = [named_amount(body, unit) for _, body in pair_rows]
            if len(matches) == 1 and None not in parts:
                shortfall = -delta[matches[0]]
                if sum(parts) != shortfall:
                    raise ValueError("V01 已确认和待核金额之和与该分项的预算缺口不符")
                note = f"{labels[matches[0]]}预算缺口{amount(shortfall)}，已确认和待核分别列示。"
            page("compare", one("差距"), items=pair_rows, note=note, tags=["原因与待查"])
        if {"改进", "核心判断", "复盘结论"} & d.keys():
            page("focus", one("复盘结论"), subtitle=one("核心判断"), items=rows("改进", 2, 3, 3))
        page("closing", one("总结行动"), subtitle=one("总结安排"))
    else:
        if goal <= 0:
            raise ValueError("年度规划的目标合计应为正数")
        diff = goal - total
        title = (
            f"{metric}目标比上年" + ("增加" if diff > 0 else "减少") + amount(abs(diff))
            if diff
            else f"{metric}目标与上年持平"
        )
        page(
            "kpi",
            title,
            items=[
                ["全年目标", str(year + 1) + "年" + metric, amount(goal)],
                ["上年实际", str(year) + "年" + metric, amount(total)],
                ["同比变化", f"按{year}年实际值计算", vs(goal, total)],
            ],
            note=one("口径"),
        )
        increments = [v - old for v, old in zip(target, actual, strict=True)]
        peak = max(increments)
        idx = increments.index(peak)
        scale = target.index(max(target))
        title = (
            f"{labels[idx]}增量最大，目标比上年多{amount(peak)}"
            if peak > 0 and increments.count(peak) == 1
            else "分项目标与上年实际对照"
        )
        if len(title) > 23:
            title = labels[idx] + "增量最大"
        scale_note = (
            f"{labels[scale]}目标最高，占全年目标的{pct(target[scale], goal)}。"
            if target.count(max(target)) == 1
            else "最高目标有多项并列。"
        )
        page(
            "dual",
            title,
            unit=unit,
            tags=["增量"],
            charts=[
                {
                    "heading": heading,
                    "points": [
                        {"label": k, "value": float(v)} for k, v in zip(labels, values, strict=True)
                    ],
                }
                for heading, values in [("上年实际", actual), ("年度目标", target)]
            ],
            note=scale_note + "增量按目标减上年实际计算。",
        )
        q = quarters["来年目标"]
        j = q.index(max(q))
        pair(f"{'一二三四'[j]}季度占全年目标的{pct(q[j], goal)}", ["本年实际", "来年目标"])
        projects = rows("项目", 6, 2, 5)
        for project, _, a, b, _, _cost in projects:
            if not all(re.fullmatch("Q[1-4]", x) for x in [a, b]) or a > b:
                raise ValueError(f"{project}的起止季度应按先后顺序填写 Q1 至 Q4")
        if len({p[0] for p in projects}) != len(projects):
            raise ValueError("项目名称不能重复")
        page(
            "table",
            "各项目何时交付，由谁负责",
            table={
                "headers": ["项目", "负责组", "开始", "结束", "验收标准"],
                "rows": [r[:5] for r in projects],
                "highlight_row": 1,
            },
        )
        costs = [number(p[-1]) for p in projects]
        cost_unit = one("预算单位")
        if sum(costs):
            page(
                "table",
                f"申请项目预算{fmt(sum(costs))}{cost_unit}",
                unit=cost_unit,
                table={
                    "headers": ["项目", "负责组", "申请金额", "验收标准"],
                    "rows": [
                        [r[0], r[1], fmt(v), r[4]] for r, v in zip(projects, costs, strict=True)
                    ],
                    "highlight_row": costs.index(max(costs)) + 1,
                },
                note=f"单位为{cost_unit}。金额为申请数，尚未获批。验收标准与项目排期一致。",
            )
        if "预警" in d:
            page(
                "table",
                "触发以下条件时，各组如何应对",
                table={
                    "headers": ["触发条件", "负责人", "应对动作"],
                    "rows": rows("预警", 3, 2, 6),
                    "highlight_row": 1,
                },
            )
        if "首季" in d:
            page("steps", "第一季度的三次检查", items=rows("首季", 2, 3, 3))
        page("closing", one("决策"), subtitle=one("执行"))
    return Story(
        pages=pages,
        industry=one("行业") if "行业" in d else "general",
        occasion=mode,
        theme="consulting" if plan else "ink",
        accent="#164D96" if plan else "#006353",
        direction="annual",
    )
