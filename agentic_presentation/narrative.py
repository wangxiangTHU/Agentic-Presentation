"""Evidence joins and speaker text. A bridge must be entailed by the linked source pages."""

import re
from collections import Counter
from decimal import InvalidOperation

from .insights import D, fmt, rate, series
from .tools.guidebook import INDUSTRIES, PURPOSES


def reconcile(left, right):
    # dbt-utils equality applied in both directions, preserving repeated records.
    a, b = Counter(map(tuple, left)), Counter(map(tuple, right))
    return {
        "left_only": list((a - b).elements()),
        "right_only": list((b - a).elements()),
        "ok": bool(a) and a == b,
    }


def connect(raw, edited, report):
    from .tools.automatic import inputs

    pages = report["pages"]
    roles = [(x["analysis"] or {}).get("role") for x in pages]
    if not any(roles):
        return
    checks = []
    industry = INDUSTRIES.get(raw.industry)
    purpose = PURPOSES.get(raw.occasion)
    report["narrative"] = {
        "checks": checks,
        "roles": roles,
        "focus": industry.question if industry else None,
        "purpose": purpose.goal if purpose else None,
    }
    solo = {k: roles.index(k) for k in set(roles) if k and roles.count(k) == 1}

    def find(field):
        hits = [
            i for i, p in enumerate(pages) if field in (p["analysis"] or {}).get("calculation", {})
        ]
        return hits[0] if len(hits) == 1 else None

    def calc(i):
        return pages[i]["analysis"]["calculation"]

    def join(name, i, j, a, b):
        outcome = reconcile(a, b)
        checks.append(dict(name=name, positions=[i + 1, j + 1], **outcome))
        return outcome["ok"]

    def record(i, refs, body, *, message=None, amounts=None, field="title", rewrite=False):
        """Leave evidence in speaker notes even when there is no printable space."""
        if i is None or not body or any(j is None for j in refs):
            return
        entry = pages[i]
        fact = entry["analysis"]
        if not fact:
            return
        ref_ids = [j + 1 for j in refs]
        entry.setdefault("connections", []).append({"pages": ref_ids, "text": body})
        fact["evidence"] += [
            f"page[{j + 1}].content"
            for j in refs
            if j != i and f"page[{j + 1}].content" not in fact["evidence"]
        ]
        if amounts:
            fact["calculation"].update(amounts)
        if rewrite:
            old = fact["explanation"]
            if old:
                entry["notes"] = entry["notes"].replace(old, body, 1)
            fact["explanation"] = body
        else:
            entry["notes"] = (entry["notes"] + "\n" + body).strip()
        if not message:
            return
        row = edited.pages[i].model_copy(deep=True)
        if field == "title":
            if any(x["title"] == message for a, x in enumerate(pages) if a != i):
                return
            row.content.title = message
        elif field == "subtitle":
            row.content.subtitle = message
        elif field == "source":
            if len(message) > 48 or (
                raw.pages[i].source_note and raw.pages[i].source_note not in message
            ):
                return
            row.source_note = message
        else:
            row.content.items[field].body = message
        try:
            inputs(None, [row])
        except (KeyError, ValueError, IndexError):
            return
        edited.pages[i] = row
        entry["title"] = row.content.title
        if field == "title":
            fact["claim"] = message

    plan = raw.occasion == "annual_plan"
    review = raw.occasion == "annual_review"
    brief = raw.direction == "briefing"
    closing = solo.get("收束")
    k = solo.get("经营")
    lane = solo.get("增长" if plan else "归因")
    time = solo.get("节奏" if plan else "转折")
    gap = solo.get("缺口")
    # One annual measure may appear under two partitions. Require totals AND units to match.
    if (plan or review) and None not in (lane, time, k):
        try:
            q = raw.pages[time].content
            segments = raw.pages[lane].content
            first = raw.pages[k].content.items
            _, q0, q1, _ = series(q)
            u = q.unit
            if plan:
                _, s0, s1, _ = series(segments)
                unit = segments.unit
                headline = [first[1].value, first[0].value]
            else:
                unit = re.search(r"单位为([^，。]+)", raw.pages[lane].source_note or "")[1]
                s0, s1 = ([D(r[j]) for r in segments.table.rows] for j in (2, 3))
                headline = [first[1].body.removeprefix("全年预算"), first[0].value]
            quarterly = [("基准", fmt(sum(q0)) + u), ("当年", fmt(sum(q1)) + u)]
            segment = [("基准", fmt(sum(s0)) + unit), ("当年", fmt(sum(s1)) + unit)]
            checked = join("季度与分项", time, lane, quarterly, segment)
            aligned = join(
                "年度与季度", k, time, [("基准", headline[0]), ("当年", headline[1])], quarterly
            )
            if checked and aligned:
                diff = sum(q1) - sum(q0)
                if plan and diff > 0:
                    goal = fmt(sum(q1)) + u
                    where = calc(lane)["difference"]
                    idx = where.index(max(where))
                    leader = segments.charts[0].points[idx].label
                    part = fmt(where[idx]) + u
                    extra = fmt(diff) + u
                    who = (
                        "一二三四"[calc(time)["difference"].index(max(calc(time)["difference"]))]
                        + "季度"
                    )
                    record(
                        k,
                        [lane, time],
                        f"全年目标为{goal}，需增加{extra}。按渠道看，{leader}增量最大，为{part}。按时间看，增量最多的是{who}。这两个维度不能相加。",
                    )
                    share = rate(where[idx], diff) if min(where) >= 0 else None
                    if share:
                        record(
                            lane,
                            [k, time],
                            f"{leader}的年度目标为{fmt(s1[idx])}{u}，占全年目标的{rate(s1[idx], sum(s1))}。增量份额以新增的{extra}为分母。",
                            message=f"{leader}需新增{part}，占增量的{share}",
                            amounts={"target_share": rate(s1[idx], sum(s1))},
                        )
                    change = q1[-1] - q0[-1]
                    if change > 0 and sum(q0) > q0[-1] and q0[-1] > 0:
                        h = rate(diff - change, sum(q0[:-1]))
                        q4 = rate(change, q0[-1])
                        record(
                            time,
                            [k, lane],
                            f"第四季度的目标增幅为{q4}，前三季度合计的目标增幅为{h}。两者均与上年同期比较。",
                            amounts={"q4_growth": q4, "through_q3_growth": h},
                        )
                if review:
                    prior = sum(D(r[1]) for r in segments.table.rows)
                    net = sum(s1) - prior
                    deltas = [D(r[3]) - D(r[1]) for r in segments.table.rows]
                    top = max(deltas)
                    if (
                        prior > 0
                        and top > 0
                        and deltas.count(top) == 1
                        and first[0].body == "上年" + fmt(prior) + u
                    ):
                        lead = segments.table.rows[deltas.index(top)][0]
                        record(
                            k,
                            [time, lane],
                            f"与上年相比，{lead}增量最大，增加{fmt(top)}{u}。预算差额另按本年实际减预算计算。",
                            amounts={"by_segment_year_change": deltas, "annual_change": net},
                        )
                    if gap is not None:
                        subject = (raw.pages[gap].source_note or "").split("预算缺口")[0]
                        expected = [
                            (r[0], fmt(D(r[2]) - D(r[3])) + unit)
                            for r in segments.table.rows
                            if r[0] == subject
                        ]
                        actual = [(subject, fmt(calc(gap)["total"]) + u)]
                        if join("分项与缺口", lane, gap, expected, actual):
                            code = calc(gap)
                            pending = fmt(code["pending"]) + u
                            rest = rate(code["pending"], code["total"])
                            known = fmt(code["known"]) + u
                            record(
                                lane,
                                [gap],
                                f"{subject}缺口中，已查明原因的金额为{known}，其余{pending}待核。",
                            )
                            record(
                                gap,
                                [lane],
                                f"待核金额占{subject}预算缺口的{rest}。在核实前，不能把这部分也归入{raw.pages[gap].content.items[0].heading}。",
                                amounts={"pending_share": rest},
                            )
                            if closing is not None:
                                old = raw.pages[closing].content
                                text = f"{subject}{pending}待核。" + (old.subtitle or "")
                                record(
                                    closing,
                                    [lane, gap],
                                    f"{subject}的{pending}仍待查明原因。"
                                    + (old.subtitle or old.title),
                                    message=text if len(text) <= 36 else None,
                                    field="subtitle",
                                    rewrite=True,
                                )
        except (ValueError, TypeError, KeyError, AttributeError, InvalidOperation, IndexError):
            checks.append({"name": "合计所需字段不完整", "ok": False})

    funding, schedule, risk = find("requested"), find("active"), find("conditions")
    if plan and None not in (funding, schedule):
        budget = raw.pages[funding].content
        timeline = raw.pages[schedule].content.table.rows
        amounts = budget.table.rows
        projects = [(r[0], r[1], r[4]) for r in timeline]
        partners = [(r[0], r[1], r[3]) for r in amounts]
        if join("项目、负责组与验收标准", funding, schedule, partners, projects) and len(
            {r[0] for r in projects}
        ) == len(projects):
            byname = {r[0]: D(r[2]) for r in amounts}
            early = [r[0] for r in timeline if r[2] == "Q1"]
            amount = sum(byname[name] for name in early)
            total = calc(funding)["requested"]
            unit = budget.unit
            if 0 < len(early) < len(timeline) and total > 0:
                n = len(early)
                share = rate(amount, total)
                text = f"一季度启动的{n}个项目合计申请{fmt(amount)}{unit}，占全年申请额的{share}。这是项目全期的申请额，不能当作一季度支出。"
                record(
                    schedule,
                    [funding],
                    text,
                    message=f"首季启动{n}个项目，全期共申请{fmt(amount)}{unit}。起止季度均计入排期。",
                    field="source",
                    amounts={
                        "first_quarter_starts": early,
                        "whole_project_request": amount,
                        "share": share,
                    },
                )
                record(funding, [schedule], text)
            if closing is not None and "审议" in raw.pages[closing].content.title:
                text = f"请审议{len(projects)}个项目的排期和{fmt(total)}{unit}预算申请。"
                record(
                    closing,
                    [schedule, funding],
                    text,
                    message=f"请审议{fmt(total)}{unit}预算与项目排期",
                )
            if risk is not None:
                warning = raw.pages[risk].content.table.rows
                owners = {r[1] for r in projects}
                unmapped = sorted({r[1] for r in warning} - owners)
                checks.append(
                    {
                        "name": "预警负责人对应项目组",
                        "ok": not unmapped,
                        "unknown": unmapped,
                        "positions": [risk + 1, schedule + 1],
                    }
                )
                if not unmapped:
                    threshold = [r for r in warning if re.search(r"\d+[%％]", r[0])]
                    if threshold:
                        rule = threshold[0]
                        record(
                            risk,
                            [schedule],
                            f"例如，若{rule[0]}，由{rule[1]}{rule[2]}。",
                            message=f"若{rule[0]}，由{rule[1]}{rule[2]}。",
                            field="source",
                        )

    # Condition statements instead of unsupported causal explanations.
    quality = find("percentage_points")
    if quality is not None:
        orig = raw.pages[quality].content
        pp = calc(quality)["percentage_points"]
        for j, item in enumerate(orig.items):
            if (
                not item.body
                or not item.heading.endswith("率")
                or not pages[quality]["title"].startswith(item.heading)
            ):
                continue
            m = re.fullmatch(
                r"(.{1,12})，原(?:[\u4e00-\u9fff]{0,8})率为\s*([\d.]+)\s*[%％]。?", item.body
            )
            if not m:
                continue
            action = re.sub(r"(?<=\d)\s+(?=\D)", "", m[1])
            txt = f"{action}。原值{m[2]}%，{'下降' if pp < 0 else '上升'}{fmt(abs(pp))}个百分点。"
            if len(txt) <= 22:
                record(
                    quality,
                    [quality],
                    f"{item.heading}的变化以百分点计。同期动作和结果不能直接解释为因果关系。",
                    message=txt,
                    field=j,
                    rewrite=True,
                )
    focus = solo.get("行动")
    if focus is not None:
        c = raw.pages[focus].content
        if brief and c.subtitle and gap is not None:
            record(focus, [gap], "尚待核对的差额与今后的改进措施分开跟进。")
        if quality is not None:
            for idx, action in enumerate(c.items):
                if not action.body or not action.heading:
                    continue

                # Require two independent lexical anchors. Repeat the source KPI verbatim.
                def linked(metric, action=action):
                    if not metric.heading or not metric.value:
                        return False
                    heading = metric.heading
                    mention = heading in (action.heading + action.body)
                    shared = any(
                        heading[:p] in action.heading and heading[p:] in action.body
                        for p in range(2, len(heading) - 1)
                    )
                    label = any(
                        heading[:q] in action.body and action.heading[-4:] in (metric.body or "")
                        for q in range(2, len(heading) + 1)
                        if len(action.heading) >= 4
                    )
                    return mention or shared or label

                found = [it for it in raw.pages[quality].content.items if linked(it)]
                if len(found) == 1:
                    metric = found[0]
                    baseline = metric.heading + metric.value.strip() + "。"
                    copy = baseline + action.body
                    if len(copy) <= 30 and metric.value.strip() not in action.body:
                        record(focus, [quality], baseline + action.body, message=copy, field=idx)
    for i, row in enumerate(raw.pages):
        if roles[i] == "执行" and "steps" in row.tags and (row.content.items or []):
            for j, it in enumerate(row.content.items):
                if not it.body:
                    continue
                m = re.fullmatch(r"([\u4e00-\u9fff]{1,6}组)([^，。]+)，(.+)。", it.body)
                if m and risk is not None:
                    conditions = [r for r in raw.pages[risk].content.table.rows if r[1] == m[1]]
                    if len(conditions) == 1:
                        condition, team, action = conditions[0]
                        record(i, [risk], f"{it.heading}由{team}跟进。若{condition}，则{action}。")
                        if "据此" in m[3] and m[3].count("据此") == 1:
                            actor, decision = m[3].split("据此")
                            if actor and decision:
                                msg = f"{m[1]}{m[2]}，由{actor}根据结果{decision}。"
                                if len(msg) <= 28:
                                    record(i, [i], f"{actor}负责{decision}。", message=msg, field=j)
    if raw.occasion == "defense":
        size, method = solo.get("测量"), solo.get("方法")
        if size is not None and method is not None:
            table = raw.pages[size].content.table
            counts = {D(r[1]) for r in table.rows}
            m = re.match(r"(\d+)位", pages[method]["title"])
            if m and counts == {D(m[1])} and "同一组" in (raw.pages[size].source_note or ""):
                record(
                    method,
                    [size],
                    f"各条件下的样本量均为{m[1]}。同一组人重复参加测量，人数不能跨行相加。",
                    message=f"同一组{m[1]}位参与者重复测量，各组样本量不可相加。",
                    field="source",
                )
                record(
                    size, [method], f"各行都是同一组{m[1]}位参与者，比较的是不同条件下的中位数。"
                )
    if industry:
        report["narrative"]["checklist"] = list(industry.evidence)
        report["narrative"]["avoid"] = industry.mistake
