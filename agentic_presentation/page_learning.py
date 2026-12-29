"""Decompose each page into measurable constraints, without storing example text."""

import itertools
import re
from statistics import median


def visible_type(pic, card):
    """Robust range inside text boxes after downsampling, not WCAG or OCR."""
    import numpy as np
    from PIL import Image

    arr = np.array(pic.convert("L").resize((640, 360), Image.Resampling.LANCZOS))
    signals = []
    for kind, x, y, w, h, *_ in card["slots"]:
        if kind not in ("title", "text", "number", "caption") or y >= 89 or min(w, h) < 3:
            continue
        crop = arr[round(y * 3.6) : round((y + h) * 3.6), round(x * 6.4) : round((x + w) * 6.4)]
        if crop.size < 90:
            continue
        low, high = np.percentile(crop, [0.75, 99.25])
        signals.append(float(high - low))
    return {
        "text_samples": len(signals),
        "faint_fraction": round(sum(x < 34 for x in signals) / max(len(signals), 1), 3),
        "text_range": round(median(signals), 1) if signals else None,
    }


def writing_features(title, body, card):
    """Capture order and rhetorical function. Template figures never survive."""
    text = title + " " + body
    if re.search(
        r"your (company|name|product)|enter (a |the )?(title|text)|edit master|dummy text|样例数据|示例数据|某某公司|待填写|此处填写|XXX|20XX",
        text,
        re.IGNORECASE,
    ):
        card["placeholder"] = True
    # Labels are a closed vocabulary. Preserve order but not exact offsets.
    parts = {
        "基准": r"较上|同比|环比|相对|预算|compared|vs\.?|baseline|budget",
        "时间": r"年|月|季|quarter|year|q[1-4]",
        "方向": r"增长|提高|下降|下滑|持平|提升|增加|减少|上升|降至|达到|increas|declin|decreas|grew|growth|improv",
        "数值": r"\d+(?:[.,]\d+)?\s*(?:亿元|万元|元|%|％|倍|million|billion)|[$¥￥]\d",
        "行动": r"推进|落实|调整|启动|核实|核对|完成|执行|launch|reduce|deliver|implement|execute",
        "责任": r"负责人|负责|owner|assigned|由.{1,6}组",
        "条件": r"如果|仅当|若|超过|触发|unless|when|threshold",
        "原因": r"源于|原因|受制于|归因|due to|because|driven by",
        "问题": r"如何|为何|哪些|怎样|\b(?:how|why|what)\b|[?？]",
    }

    def labels(s):
        hits = sorted(
            (m.start(), k) for k, p in parts.items() if (m := re.search(p, s, re.IGNORECASE))
        )
        return [k for _, k in hits]

    head = labels(title)
    if card["form"] == "提问" and "问题" not in head:
        card["form"] = "主题"
    if "条件" in head and "行动" in head:
        card["form"] = "条件行动"
    elif "方向" in head and "数值" in head:
        card["form"] = "量化"
    elif "原因" in head:
        card["form"] = "归因"
    elif card["form"] == "主题" and "行动" in head:
        card["form"] = "行动"
    sequence = labels(body)
    card.update(
        syntax=head,
        body_order=sequence,
        has_number=bool(re.search(r"\d+(?:\.\d+)?\s*(?:%|％|万元|亿元|倍|户|天|元)|[$￥]\d", text)),
    )
    # Reject decorative headings that do not say anything about the page.
    card["copy_ok"] = bool(
        card["form"] != "主题"
        and (head or card["form"] in ("分析", "行动", "比较", "边界"))
        and len(body.strip()) >= 12
        and not re.fullmatch(
            r"[\d\s.\-]+|part\s*\d+|contents|thank you|目录|结束语", title, re.IGNORECASE
        )
    )


def arrangements(card):
    """Recover repeated independent columns, rows and chart/text splits from slot geometry."""
    if not card.get("title") or abs(card["ratio"] - 16 / 9) > 0.04:
        return []
    result = []
    slots = [
        s[:5]
        for s in card["slots"]
        if s[0] in ("number", "text", "caption")
        and s[2] >= 17
        and s[2] < 88
        and s[3] >= 12
        and s[4] >= 2
    ]

    def add(kind, group):
        # Each stored box is in slide-relative percentages.
        result.append({"kind": kind, "boxes": [s[1:5] for s in group], "count": len(group)})

    for axis, kind in [(1, "columns"), (2, "rows")]:
        other = 3 - axis
        for main in slots:
            group = [
                s
                for s in slots
                if s[0] == main[0]
                and abs(s[other] - main[other]) <= 2
                and 0.65 <= s[3] / main[3] <= 1.5
            ]
            group.sort(key=lambda s: s[axis])
            if not 2 <= len(group) <= 6 or group[0] != main:
                continue
            if any(
                b[axis] - a[axis] < max(10, a[axis + 2] - 2) for a, b in itertools.pairwise(group)
            ):
                continue
            if axis == 1 and (
                group[-1][1] + group[-1][3] - group[0][1] < 61 or group[-1][1] + group[-1][3] > 101
            ):
                continue
            if axis == 2 and (group[-1][2] - group[0][2] < 21 or group[0][3] < 19):
                continue
            add(kind, group)
    for s in card["slots"]:
        if s[0] not in ("chart", "photo") or not 26 <= s[3] <= 62 or s[4] < 26:
            continue
        peers = [
            t for t in slots if t[3] >= 16 and (t[1] >= s[1] + s[3] - 1 or t[1] + t[3] <= s[1] + 1)
        ]
        if peers:
            add(s[0] + "-split", [s, *peers[:6]])
    if card["role"] in ("opener", "closing"):
        x, y, w, h = card["title"]
        if w >= 38 and 10 <= y <= 62:
            result.append({"kind": "title", "boxes": [[x, y, w, h]], "count": 1})
    return result


def topics_score(c, topics):
    return min(
        100,
        36
        + 9 * len(c["support"])
        + 9 * len(topics)
        + 6 * c["has_number"]
        + 4 * (c["job"] != "陈述"),
    )


def copy_score(c):
    return min(
        100,
        42
        + min(21, 7 * len(c["syntax"]))
        + min(18, 6 * len(c["support"]))
        + 8 * c["has_number"]
        + 6 * (c["job"] != "陈述"),
    )


def story_score(prev, c):
    return min(
        100,
        42
        + min(24, 6 * len(set(prev["support"] + c["support"])))
        + 12 * bool(prev["support"] and c["support"])
        + 10 * bool(set(prev["support"]) & set(c["support"]))
        + 6 * bool(prev["has_number"] or c["has_number"]),
    )


def question_for(fact, fallback):
    """Select a question only for a calculation already present in the user's brief."""
    prompts = {
        "target_minus_actual": "销售额目标与上年实际相差多少？",
        "known": "缺口中有多少已找到原因，还有多少待核实？",
        "active": "哪些项目同时推进，各季度分别验收哪些项目？",
        "requested": "预算申请主要集中在哪些项目？",
        "percentage_points": "指标变化了多少个百分点？",
        "conditions": "什么情况会触发调整，谁负责处理？",
        "actual_minus_budget": "实际结果和预算相差多少？",
    }
    if "销售额" not in fact.get("claim", ""):
        prompts["target_minus_actual"] = "本年目标比上年实际高还是低，相差多少？"
    return next((v for k, v in prompts.items() if k in fact.get("calculation", {})), fallback)


def check_for(fact, topic, default):
    keys = fact.get("calculation", {})
    if topic == "预算与实际":
        if "审议" in fact.get("claim", ""):
            return "请分别确认申请金额、支出时间和复核安排。"
        if "completion" in keys and "yoy" in keys:
            return "预算完成率以预算为基准，同比增长率以上年实际为基准。"
        if "cumulative" in keys:
            return "逐季看预算差额，再核对累计差额何时改变方向。"
        if "conditions" in keys:
            return "先说明触发条件，再明确责任人和应对动作。"
    if topic == "项目与验收" and "active" in keys:
        return "按项目核对并行时段、责任人和验收条件。"
    return default
