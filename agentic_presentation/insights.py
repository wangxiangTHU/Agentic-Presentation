"""Local evidence-first editorial pass. Never fetches facts or extrapolates a cause."""

import json
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from itertools import accumulate
from pathlib import Path

from .tools.atomic_catalog import LAYOUTS
from .tools.public_patterns import verified_parts


def D(v):
    d = Decimal(str(v))
    if not d.is_finite():
        raise ValueError("数值无效")
    return d


def fmt(v):
    return format(D(v).normalize(), "f") if v else "0"


def rate(a, b):
    if not b:
        return None
    return fmt((100 * D(a) / abs(D(b))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)) + "%"


def compare(base, current):
    # Superset DIFF, PCT, RATIO on complete aligned vectors (see research/preference13).
    delta = [D(v) - D(u) for u, v in zip(base, current, strict=True)]
    return {
        "difference": delta,
        "cumulative": list(accumulate(delta)),
        "growth": [rate(d, D(x)) for d, x in zip(delta, base, strict=True)],
        "ratio": [
            rate(D(y), D(x)) if D(x) > 0 else None for x, y in zip(base, current, strict=True)
        ],
        "contribution": [rate(x, sum(delta)) if min(delta) >= 0 else None for x in delta],
    }


def series(c):
    if not c.unit or len(c.charts or []) != 2 or re.search("率|%|％|平均|百分点|单价", c.unit):
        return
    left, right = c.charts
    keys = [p.label for p in left.points]
    if keys != [p.label for p in right.points] or len(set(keys)) != len(keys) or len(keys) < 2:
        return
    base, now = ([D(p.value) for p in s.points] for s in (left, right))
    if min(*base, *now) < 0:
        return
    return keys, base, now, compare(base, now)


def intent(story):
    if story.occasion == "annual_review":
        return (
            "先报净结果，再定位差额和未核事项，最后列出需跟进的行动"
            if story.direction == "briefing"
            else "全年业绩、季度转折、分项得失、复盘与下一步"
        )
    if story.occasion == "annual_plan":
        return "目标增幅、增长来源、交付压力、资源申请、预警与审议"
    if story.occasion == "defense":
        return "实验条件、测量结果、适用边界与下一轮验证"
    from .tools.guidebook import PURPOSES

    if story.occasion in PURPOSES:
        return "、".join(PURPOSES[story.occasion].sequence)
    return "依据原始材料组织论点和证据"


def headline(row, story):
    """Yield a proposed assertion, a speaker explanation, evidence pointers and arithmetic."""
    c = row.content
    annual = story.occasion in ("annual_review", "annual_plan")
    plan = story.occasion == "annual_plan"
    brief = story.direction == "briefing"
    research = story.industry == "research" and story.occasion == "defense"
    u = c.unit or ""
    items = c.items or []
    t = c.table

    def out(role, title, body, keys, calc=None, status="计算"):
        return {
            "role": role,
            "claim": title,
            "explanation": body,
            "evidence": keys,
            "calculation": calc or {},
            "status": status,
        }

    if annual and "cover" in row.tags:
        return out(
            "开场",
            "年度经营简报" if brief and not plan else c.title,
            c.subtitle or c.title,
            ["subtitle", "kicker"],
            status="原文",
        )
    if annual and "kpi" in row.tags and len(items) == 3:
        a, b, _k = items
        if plan and a.heading == "全年目标" and b.heading == "上年实际":
            m = re.fullmatch(r"(\d+(?:\.\d+)?)([^\d%％]+)", a.value or "")
            if m and (old := re.fullmatch(r"(\d+(?:\.\d+)?)" + re.escape(m[2]), b.value or "")):
                goal, prev = D(m[1]), D(old[1])
                if prev > 0 and goal > prev and "目标比上年增加" in c.title:
                    g = rate(goal - prev, prev)
                    label = c.title.split("目标比上年增加")[0]
                    return out(
                        "经营",
                        f"{label}目标增长{g}，需新增{fmt(goal - prev)}{m[2]}",
                        f"按上年实际{b.value}计算，达到{a.value}需要增加{fmt(goal - prev)}{m[2]}。这是规划目标，能否实现取决于后续执行。",
                        ["items.0.value", "items.1.value"],
                        {"target_minus_actual": fmt(goal - prev), "relative_growth": g},
                    )
        if not plan and a.heading.startswith("全年") and b.heading == "预算完成率":
            m = re.fullmatch(r"(\d+(?:\.\d+)?)([^\d%％]+)", a.value or "")
            if (
                m
                and (
                    expected := re.fullmatch(
                        r"全年预算(\d+(?:\.\d+)?)" + re.escape(m[2]), b.body or ""
                    )
                )
                and (
                    base := re.fullmatch(
                        "上年" + r"(\d+(?:\.\d+)?)" + re.escape(m[2]), a.body or ""
                    )
                )
            ):
                actual, budget, previous = D(m[1]), D(expected[1]), D(base[1])
                delta = actual - budget
                label = a.heading.removeprefix("全年")
                growth = rate(actual - previous, previous)
                if not budget or rate(actual, budget) != b.value or not previous:
                    return
                word = (
                    ("超预算" if delta > 0 else "低于预算") + fmt(abs(delta)) + m[2]
                    if delta
                    else "与预算持平"
                )
                change = (
                    ("增长" if actual > previous else "下降")
                    + rate(abs(actual - previous), previous)
                    if actual != previous
                    else "持平"
                )
                title = (
                    f"{label}{word}，同比{change}"
                    if brief
                    else f"{label}同比{change}，完成预算的{b.value}"
                )
                return out(
                    "经营",
                    title,
                    f"{a.heading}为{a.value}，{word}。上年实际为{base[1]}{m[2]}，本年同比{change}。",
                    ["items.0", "items.1"],
                    {"actual_minus_budget": fmt(delta), "yoy": growth, "completion": b.value},
                )
        for i, it in enumerate(items):
            if not it.heading.endswith("率"):
                continue
            matches = re.findall(
                r"原(?:[\u4e00-\u9fff]{0,8})率为\s*(\d+(?:\.\d+)?)\s*[%％]", it.body or ""
            )
            after = re.fullmatch(r"(\d+(?:\.\d+)?)\s*[%％]", it.value or "")
            if len(matches) == 1 and after:
                a, b = D(matches[0]), D(after[1])
                if a == b or not 0 <= min(a, b) <= max(a, b) <= 100:
                    continue
                move = "下降" if b < a else "上升"
                return out(
                    "质量",
                    f"{it.heading}{move}{fmt(abs(a - b))}个百分点"
                    if brief
                    else f"{it.heading}从{fmt(a)}%{'降' if b < a else '升'}至{fmt(b)}%",
                    f"按原值{fmt(a)}%与本期{fmt(b)}%比较，变动为{fmt(abs(a - b))}个百分点。同期采取的措施和指标变化需要分开看。",
                    [f"items.{i}.body", f"items.{i}.value"],
                    {"percentage_points": b - a},
                )
    if annual and "dual" in row.tags and (aligned := series(c)):
        keys, base, now, signals = aligned
        a, b = (x.heading for x in c.charts)
        diff = signals["difference"]
        total = sum(diff)
        q = keys == ["Q1", "Q2", "Q3", "Q4"]
        if not plan and q and "预算" in a and "实际" in b:
            h1, ytd = signals["cumulative"][1:3]

            def gap(v):
                return ("超预算" if v > 0 else "低于预算") + fmt(abs(v)) + u if v else "与预算持平"

            headline = c.title
            if ytd == 0 and diff[3] > 0:
                headline = (
                    f"全年超预算的{fmt(total)}{u}全部来自四季度"
                    if brief
                    else "前三季累计持平，四季度拉开差距"
                )
                if h1 < 0 and not brief:
                    headline = "三季度补齐上半年缺口，四季度超预算"
            elif ytd < 0 and total > 0:
                headline = f"前三季累计未达标，全年{gap(total)}"
            elif h1 < 0 and ytd > 0:
                headline = f"三季度末累计转正，全年{gap(total)}"
            elif total <= 0:
                headline = f"全年{gap(total)}，四季度{gap(diff[-1])}"
            elif total > 0:
                headline = (
                    f"全年{gap(total)}，其中四季度{gap(diff[-1])}"
                    if diff[-1] >= 0
                    else f"全年{gap(total)}，四季度{gap(diff[-1])}"
                )
            return out(
                "转折",
                headline,
                f"上半年累计{gap(h1)}，前三季度累计{gap(ytd)}。四季度单季{gap(diff[3])}，全年{gap(total)}。",
                ["charts.0.points", "charts.1.points", "unit"],
                signals,
            )
        if plan and "目标" in b and "实际" in a and (q or "增量" in row.tags):
            peak = max(diff)
            if peak <= 0 or diff.count(peak) != 1:
                return
            j = diff.index(peak)
            who = "一二三四"[j] + "季度" if q else keys[j]
            share = signals["contribution"][j]
            label = f"{who}需新增{fmt(peak)}{u}"
            if share:
                label = f"{who}承担全年增量的{share}"
            if q and sum(now) > 0 and share:
                label = f"{who}需新增{fmt(peak)}{u}，占全年增量的{share}"
            return out(
                "节奏" if q else "增长",
                label,
                f"{who}从{fmt(base[j])}{u}提高到{fmt(now[j])}{u}，需增加{fmt(peak)}{u}。"
                + (
                    f"全年计划增加{fmt(total)}{u}，其中{share}来自{who}。"
                    if share
                    else "分项增减方向不同，应分别核对。"
                ),
                ["charts.0.points", "charts.1.points", "unit"],
                signals,
            )
    if annual and t:
        if not plan and t.headers == ["分项", "上年实际", "预算", "实际"] and "可加总" in row.tags:
            diffs = [D(r[3]) - D(r[2]) for r in t.rows]
            up = sum(x for x in diffs if x > 0)
            down = up - sum(diffs)
            neg = [r[0] for r, x in zip(t.rows, diffs, strict=True) if x < 0]
            unit = re.search(r"单位为([^，。]+)", row.source_note or "")
            if unit and up and len(neg) == 1:

                def amount(v):
                    return fmt(v) + unit[1]

                net = up - down
                result = (
                    ("净超预算" if net > 0 else "仍差") + amount(abs(net))
                    if net
                    else "刚好达到预算"
                )
                name = neg[0]
                title = (
                    f"{name}缺口抵消了{rate(down, up)}的超额"
                    if brief and up >= down
                    else f"{name}差{amount(down)}，其余合计超预算{amount(up)}"
                )
                return out(
                    "归因",
                    title,
                    f"超预算的分项合计多出{amount(up)}。{name}低于预算{amount(down)}，合并后{result}。",
                    ["table.rows"],
                    {"actual_minus_budget": diffs, "positive": up, "negative": -down, "net": net},
                )
        if (
            plan
            and t.headers == ["项目", "负责组", "开始", "结束", "验收标准"]
            and t.rows
            and all(re.fullmatch("Q[1-4]", z) for r in t.rows for z in r[2:4])
            and all(r[2] <= r[3] for r in t.rows)
        ):
            loads = [sum(r[2] <= q <= r[3] for r in t.rows) for q in ["Q1", "Q2", "Q3", "Q4"]]
            ends = [sum(r[3] == q for r in t.rows) for q in ["Q1", "Q2", "Q3", "Q4"]]
            high = max(loads)
            who = "、".join("一二三四"[j] for j, x in enumerate(loads) if x == high) + "季度"
            return out(
                "执行",
                f"{who}{'各有' if loads.count(high) > 1 else '有'}{high}个项目并行",
                f"按起止季度都计入的规则，四个季度的在执行项目数依次为{'、'.join(map(str, loads))}。同期计划结束的项目数依次为{'、'.join(map(str, ends))}。",
                ["table.rows"],
                {"active": loads, "ending": ends},
            )
        if plan and t.headers == ["项目", "负责组", "申请金额", "验收标准"] and u:
            vals = [D(r[2]) for r in t.rows]
            order = sorted(range(len(vals)), key=lambda i: -vals[i])
            if len(vals) > 2 and min(vals) >= 0 and vals[order[1]] > vals[order[2]]:
                pair = order[:2]
                names = "和".join(t.rows[i][0] for i in pair)
                total = sum(vals)
                two = sum(vals[i] for i in pair)
                return out(
                    "资源",
                    f"{names}占申请预算的{rate(two, total)}",
                    f"共申请{fmt(total)}{u}。金额最大的两项是{names}，合计{fmt(two)}{u}。",
                    ["table.rows", "unit"],
                    {"requested": total, "top_two": two, "share": rate(two, total)},
                )
        if plan and t.headers == ["触发条件", "负责人", "应对动作"]:
            n = len({r[1] for r in t.rows})
            actions = [r for r in t.rows if re.search(r"暂停|停产|停工|停止", r[2])]
            claim = f"{len(t.rows)}项预警由{n}个责任方跟进"
            if len(actions) == 1:
                condition, owner, step = actions[0]
                claim = f"若{condition}，{owner}{step}"
            return out(
                "执行",
                claim,
                "触发条件、责任方和应对动作逐项对应。底稿没有说明这些条件已经触发。",
                ["table.rows"],
                {"conditions": len(t.rows), "distinct_owners": n},
            )
    if annual and "原因与待查" in row.tags and (parts := verified_parts(c, row.source_note)):
        (confirmed, pending), unit = parts
        subject = row.source_note.split("预算缺口")[0]
        return out(
            "缺口",
            f"{subject}尚有{fmt(pending)}{unit}缺口待核"
            if brief
            else f"{subject}缺口中有{rate(confirmed, confirmed + pending)}已查明原因",
            f"缺口合计{fmt(confirmed + pending)}{unit}。{items[0].heading}涉及{fmt(confirmed)}{unit}，剩余{fmt(pending)}{unit}的原因尚未确认。",
            ["items.0.body", "items.1.body", "source_note"],
            {
                "known": confirmed,
                "pending": pending,
                "total": confirmed + pending,
                "share": rate(confirmed, confirmed + pending),
            },
        )
    if annual and "focus" in row.tags and c.subtitle and items:
        return out(
            "行动",
            f"下一步的{len(items)}项改进" if brief else c.title,
            c.subtitle + "。" + "".join((it.body or "") for it in items),
            ["subtitle", "items"],
            status="底稿行动",
        )
    if plan and "steps" in row.tags and items and len(items) == 3:
        claim = c.title
        if (
            all(it.body for it in items)
            and "据此确定" in items[-1].body
            and re.fullmatch(r"[一二三四五六七八九十]+月", items[-1].heading)
        ):
            action = items[-1].body.split("据此确定", 1)[-1].strip("。")
            if action:
                claim = f"{items[-1].heading}根据检查结果确定{action}"
        return out(
            "执行",
            claim,
            "".join(f"{it.heading}，{it.body}" for it in items if it.body),
            ["items"],
            status="底稿安排",
        )
    if (
        research
        and t
        and t.headers[1:] == ["样本量", "下四分位", "中位数", "上四分位"]
        and (
            measure := re.match(
                r"([\u4e00-\u9fff]{2,10})单位为(米|毫米|秒|毫秒|分|分钟|小时|厘米)[，。]",
                row.source_note or "",
            )
        )
        and t.rows
        and all(D(r[1]) > 0 and D(r[1]) == int(D(r[1])) for r in t.rows)
    ):
        dimension = t.headers[0]
        metric, unit = measure.groups()
        label = metric.removeprefix("识读") or metric
        if not all(re.fullmatch(r"\d+(?:\.\d+)?\s*mm", r[0]) for r in t.rows):
            return
        heights = [D(r[0].split("mm")[0].strip()) for r in t.rows]
        meds = [D(r[3]) for r in t.rows]
        if (
            len(set(heights)) < 2
            or heights != sorted(heights)
            or len(heights) != len(set(heights))
            or any(not D(r[2]) <= D(r[3]) <= D(r[4]) for r in t.rows)
        ):
            return
        if not 0 < meds[0] < meds[-1]:
            return
        change = meds[-1] - meds[0]
        return out(
            "测量",
            f"{dimension}从{fmt(heights[0])}增至{fmt(heights[-1])}毫米，中位{label}增加{fmt(change)}{unit}",
            f"最小{dimension}下的{metric}中位数为{fmt(meds[0])}{unit}，最大{dimension}下为{fmt(meds[-1])}{unit}。两组中位数相差{fmt(change)}{unit}，不能将其解释为每个人都增加了同样的{label}。",
            ["table.headers", "table.rows", "source_note"],
            {"median_difference": change, "quartile_spans": [D(r[4]) - D(r[2]) for r in t.rows]},
        )
    if (
        research
        and "compare" in row.tags
        and len(items) == 2
        and items[1].heading == "尚未验证"
        and (
            uncertain := re.fullmatch(
                r"([\u4e00-\u9fff]{2,10})和([\u4e00-\u9fff]{2,10})会改变结果，现有记录无法估计幅度。",
                items[1].body or "",
            )
        )
    ):
        return out(
            "边界",
            f"{uncertain[2]}的影响仍需验证",
            (items[0].body or "") + f"现有测量不能确定{uncertain[2]}的影响幅度。",
            ["items.0.body", "items.1"],
            status="待验证",
        )
    if research and "cards" in row.tags:
        for j, it in enumerate(items):
            m = re.search(r"(\d+)\s*位参与者均完成([一二三四五六七八九\d]+)轮测量", it.body or "")
            if m and int(m[1]) > 0:
                return out(
                    "方法",
                    f"{m[1]}位参与者均完成{m[2]}轮测量",
                    it.body,
                    [f"items.{j}.body"],
                    status="原文",
                )
    if (
        research
        and "focus" in row.tags
        and c.subtitle
        and (hypothesis := re.fullmatch(r"下一轮需要验证(.{2,12})的影响[。]?", c.subtitle))
        and any("配对" in it.heading for it in items)
    ):
        return out(
            "边界",
            f"下一轮用配对试验验证{hypothesis[1]}",
            c.subtitle + "。" + "".join((it.body or "") for it in items),
            ["subtitle", "items"],
            status="研究安排",
        )
    if research and "cover" in row.tags:
        return out("开场", c.title, c.subtitle or c.title, ["title", "subtitle"], status="原文")
    if (annual or research) and "closing" in row.tags:
        return out("收束", c.title, c.subtitle or c.title, ["title", "subtitle"], status="原文")

    # A generic, non-additive comparison. No assumption about whether a rise is beneficial.
    if "dual" in row.tags and c.unit and len(c.charts or []) == 2:
        left, right = c.charts
        labels = [p.label for p in left.points]
        if (
            not left.heading
            or not right.heading
            or left.heading == right.heading
            or not labels
            or not all(labels)
            or len(set(labels)) != len(labels)
            or labels != [p.label for p in right.points]
        ):
            return
        if c.unit in ("%", "％"):
            if not all(0 <= D(p.value) <= 100 for chart in c.charts for p in chart.points):
                return
            delta_unit = "个百分点"
        elif re.fullmatch(
            r"(?:万|亿)?(?:元|件|户|单|吨|人|次|台|份|小时|分钟|秒|天|千瓦时|毫秒)", c.unit
        ):
            delta_unit = c.unit
        else:
            return
        gaps = [D(y.value) - D(x.value) for x, y in zip(left.points, right.points, strict=True)]
        top = max(map(abs, gaps))
        if top == 0 or sum(abs(g) == top for g in gaps) != 1:
            return
        i = next(i for i, g in enumerate(gaps) if abs(g) == top)
        title = f"{labels[i]}差距最大，相差{fmt(top)}{delta_unit}"
        note = f"{labels[i]}的{left.heading}为{fmt(left.points[i].value)}{c.unit}，{right.heading}为{fmt(right.points[i].value)}{c.unit}。按绝对差额比较，{right.heading}比{left.heading}{'高' if gaps[i] > 0 else '低'}{fmt(top)}{delta_unit}。"
        return out(
            "对比",
            title,
            note,
            ["charts.0.points", "charts.1.points", "unit"],
            {"differences": gaps, "largest_absolute_difference": top},
        )


def enrich(story):
    """Draft -> retrieve bounded evidence for each section -> validate -> polish once."""
    from .tools.automatic import inputs

    source = story.model_copy(deep=True)
    policy = json.loads((Path(__file__).parent / "vendor/editorial.json").read_text("utf8"))
    report = {"direction": intent(story), "industry": story.industry, "pages": []}
    seen = set()
    for i, (row, edit) in enumerate(zip(story.pages, source.pages, strict=True), 1):
        fact = None
        if story.engine == "auto" and not story.style and not row.content.image:
            try:
                fact = headline(row, story)
            except (ValueError, InvalidOperation, IndexError, TypeError):
                fact = None
        title = row.content.title
        note = ""
        if fact:
            question = fact["role"]
            claim = fact["claim"]
            kind = next((k for k in row.tags if k in LAYOUTS), None)
            if kind and len(claim) <= LAYOUTS[kind].slots["title"].max_chars and claim not in seen:
                edit.content.title = claim
            calc = fact["calculation"]
            detail = ""
            if "cumulative" in calc:
                if question == "转折":
                    detail = (
                        "季末累计差额为"
                        + "、".join(("+" if v > 0 else "") + fmt(v) for v in calc["cumulative"])
                        + row.content.unit
                        + "。"
                    )
                elif question == "节奏":
                    amounts = [D(x.value) for x in row.content.charts[1].points]
                    mark = calc["difference"].index(max(calc["difference"]))
                    if sum(amounts) > 0:
                        detail = f"{'一二三四'[mark]}季度目标占全年的{rate(amounts[mark], sum(amounts))}。"
            if question == "资源" and "top_two" in calc:
                detail = f"两项合计{fmt(calc['top_two'])}{row.content.unit}。"
            if question == "经营":
                if "actual_minus_budget" in calc:
                    delta = D(calc["actual_minus_budget"])
                    unit = re.search(r"[^0-9.]+$", row.content.items[0].value)[0]
                    actual = D(row.content.items[0].value.removesuffix(unit))
                    if delta and actual - delta > 0:
                        detail = f"实际比预算{'高' if delta > 0 else '低'}{rate(abs(delta), actual - delta)}。"
                        msg = edit.content.items[1]
                        gap = ("超" if delta > 0 else "差") + fmt(abs(delta)) + unit
                        if msg.body and len(msg.body + gap) < 22:
                            msg.body += "，" + gap
                elif "target_minus_actual" in calc and edit.content.items[2].heading == "同比变化":
                    gap = calc["target_minus_actual"]
                    unit = re.search(r"[^0-9.]+$", row.content.items[0].value)[0]
                    annotation = "需新增" + gap + unit
                    item = edit.content.items[2]
                    if item.body and len(item.body + annotation) < 22:
                        item.body += "，" + annotation
            if question == "增长" and "difference" in calc:
                detail = f"增量最大的一项为{fmt(max(calc['difference']))}{row.content.unit}。"
            if question == "执行" and "active" in calc:
                detail = (
                    "各季度按期应完成的项目数为"
                    + "、".join(map(str, calc["ending"]))
                    + "，起止季度均计入排期。"
                )
            if question == "执行" and "conditions" in calc:
                detail = f"{calc['conditions']}项预警由{calc['distinct_owners']}个责任方跟进，表中列出启动条件。"
            if question == "归因" and calc.get("positive"):
                loss = abs(calc["negative"])
                if story.direction == "briefing":
                    unit = re.search(r"单位为([^，。]+)", row.source_note)[1]
                    detail = f"超预算分项合计多出{fmt(calc['positive'])}{unit}。"
                elif loss < calc["positive"]:
                    detail = f"缺口抵消了超额的{rate(loss, calc['positive'])}。"
            if question == "质量" and calc.get("percentage_points"):
                detail = "指标变化与同期措施的因果关系仍需验证。"
            if question == "测量" and "quartile_spans" in calc:
                detail = "中位数之差不代表每位参与者的变化。"
            if detail and len((row.source_note or "") + detail) <= 48:
                edit.source_note = (row.source_note or "") + detail
            if question == "质量" and "percentage_points" in calc:
                for item in edit.content.items:
                    if item.heading.endswith("率") and claim.startswith(item.heading) and item.body:
                        add = (
                            ("下降" if calc["percentage_points"] < 0 else "上升")
                            + fmt(abs(calc["percentage_points"]))
                            + "个百分点。"
                        )
                        new_text = (
                            re.sub(r"(?<=\d)\s+(?=[%％款])|(?<=为)\s+(?=\d)", "", item.body).rstrip(
                                "。"
                            )
                            + "，"
                            + add
                        )
                        if story.direction != "briefing" and len(new_text) <= 22:
                            item.body = new_text
            if question == "边界" and fact["status"] == "待验证":
                for item in edit.content.items or []:
                    if (
                        item.heading == "尚未验证"
                        and item.body
                        and "会改变结果，现有记录无法估计幅度" in item.body
                    ):
                        subjects = item.body.split("会改变结果")[0]
                        metric = next(
                            (
                                m[1]
                                for p in story.pages
                                if (
                                    m := re.match(
                                        r"([\u4e00-\u9fff]{2,10})单位为", p.source_note or ""
                                    )
                                )
                            ),
                            "结果",
                        )
                        item.body = f"尚不清楚{subjects}会使{metric}改变多少。"
            text = row.model_dump_json(exclude_none=True)
            ideas = policy.get(story.industry, []) + policy["general"]
            advice = next(
                (
                    tip
                    for pattern, role, tip in ideas
                    if role == question and re.search(pattern, text) and tip not in seen
                ),
                "",
            )
            if advice:
                seen.add(advice)
            if not advice and question == "对比":
                from .tools.guidebook import INDUSTRIES

                guide = INDUSTRIES.get(story.industry)
                if guide and guide.question not in seen:
                    advice = guide.question
                    seen.add(advice)
            fact["guidance"] = advice
            note = fact["explanation"]
            if claim != edit.content.title:
                note = claim + "。" + note
            if advice:
                note += "\n" + advice
            if row.source_note and row.source_note not in note:
                note += "\n" + row.source_note
            if edit != row:
                try:
                    inputs(None, [edit])
                except (ValueError, KeyError):
                    edit.content.items = row.content.items
                    try:
                        inputs(None, [edit])
                    except (ValueError, KeyError):
                        edit.content.title = title
        seen.add(edit.content.title)
        report["pages"].append(
            {
                "position": i,
                "original": title,
                "title": edit.content.title,
                "notes": note,
                "analysis": fact,
            }
        )
    from .narrative import connect

    connect(story, source, report)
    from .distill import active

    index = active(story.industry)
    if index and index.get("version") == 14:
        from .library import advise

        advise(source, report, index)
    return source, json.loads(json.dumps(report, ensure_ascii=False, default=fmt))
