"""Page evidence for TemplateLab. Text exists only for local classification."""

import math
import re
from collections import Counter
from statistics import median

from .pattern_digest import quality
from .tools.planner import pixel_stats

# Stable, allow-listed concepts. A match is a topic, never evidence of an outcome.
TOPICS = {
    "retail": {
        "进店与成交": "到店|门店|零售|客流|retail|footfall",
        "退换货": "退货|退换|退款|refund",
        "渠道收入": "复购|渠道|销售额|revenue|店铺|sales channel",
    },
    "research": {
        "研究条件": "实验|试验|研究方法|条件组|experiment",
        "样本与分布": "样本量|参与者|中位数|分位数|sample size|median",
    },
    "manufacturing": {
        "产能": "产能|停机|工厂|production capacity|downtime",
        "质量": "良率|产线|合格率|返工|defects?",
    },
    "logistics": {
        "履约": "仓储|拣货|交货|交付周期|物流|warehouse|logistics",
        "时效": "时效|入库|出库|运输|交期|lead time",
    },
    "software": {
        "产品使用": "软件|激活率|活跃用户|留存率|software|saas",
        "订阅": "续费|订阅|流失率|subscription|churn",
    },
    "finance": {
        "资金": "现金流|回款|投资收益|cash flow|融资|净利润",
        "风险": "逾期率|坏账|资本充足|杠杆率|资产负债",
    },
    "energy": {"能耗": "电耗|用能|发电量|千瓦时|能源|electricity", "排放": "排放|碳强度|emissions"},
    "education": {
        "课程": "课时|教学|授课|课程|curriculum",
        "学习效果": "出勤|考试|学生|学员|students",
    },
    "health": {"样本口径": "入组|受试者|患者|patients", "观察窗口": "临床|随访|观察期|clinical"},
    "public": {"服务覆盖": "公共服务|居民|政务|public service", "办理过程": "办件|审批时限|办结"},
    "built": {
        "建设进度": "工期|施工|工程进度|construction",
        "空间规模": "建筑面积|建筑设计|建筑物|architecture",
    },
    "culture": {"受众": "博物馆|参观|票房|展览|museum", "参与": "场次|演出|观众|audience"},
    "general": {
        "预算与实际": "预算|实际值|budget|actuals",
        "目标与增量": "增量|年度目标|季度目标|target|objective",
        "项目与验收": "项目|验收|里程碑|project|milestone",
        "风险与条件": "风险|触发|预警|risk|threshold",
        "成本与收益": "费用|成本|利润|costs?|profit",
    },
}
JOBS = [
    ("决策", "请审议|请批准|请求|立项|decision|approval"),
    ("风险", "风险|预警|问题|挑战|缺口|risk|challenge|issue"),
    ("资源", "申请金额|项目预算|投入|资源|funding|resources|investments?"),
    (
        "行动",
        "行动|实施|排期|计划|举措|策略|方案|actions?|strategy|steps?|initiatives?|roadmap|milestone",
    ),
    ("目标", "目标|规划|指标分解|targets?|objectives?|goals?"),
    ("解释", "归因|原因|分析|构成|差异|驱动|analysis|breakdown|drivers?"),
    ("结果", "业绩|增长|同比|结果|成果|完成|results?|performance|growth|revenue|sales|highlights?"),
    ("背景", "现状|概况|背景|overview|context|introduction"),
]
SUPPORT = {
    "比例": r"\d\s*[%％]|百分点|\bpercent",
    "基准": "预算|实际|上年|同比|环比|对照|budget|compared|baseline|actual",
    "时间": r"季度|月度|年度|同期|Q[1-4]|quarter|year|20\d\d",
    "口径": "来源|口径|单位|样本|条件|source|sample size",
    "责任": "负责|验收|责任|owner|assigned",
    "金额": "万元|亿元|收入|成本|金额|revenue|cost|million|\\$\\d",
}
FILLER = r"单击.*添加|点击.*输入|此处.*(内容|标题)|请输入|占位符|示例文本|添加标题|lorem ipsum|your (text|title|content|logo)|click to|insert (your|text)|placeholder|sample text|add your|text here|xxxx|xxx万"
RESOURCE = r"instructions for use|alternative resources|icon packs?|thank you for downloading|fonts (&|and) colors|terms of use|credits$|copyright notice|版权声明|模板使用说明|配套图标|素材下载|版权须知|使用须知|备用素材"


def topics(text):
    return {
        k: found
        for k, d in TOPICS.items()
        if (found := [label for label, r in d.items() if re.search(r, text, re.IGNORECASE)])
    }


def role(text):
    return next((label for label, pat in JOBS if re.search(pat, text, re.IGNORECASE)), "陈述")


def clean(x):
    return re.sub(r"\s+", " ", x).strip()


def inspect(card, tokens, idx, total):
    """Only named labels, counts and relative sizes survive; never save strings from the source."""
    live = [t for t in tokens if t[0] != "shape"]
    words = [t for t in live if t[0] == "text"]
    head = next((t for t in words if t[4]), None)
    if head is None and words:
        head = max(words, key=lambda t: (t[2] or t[3][3] * 130) * (1 if t[3][1] < 0.36 else 0.39))
    title = clean(head[1]) if head else ""
    body = " ".join(clean(t[1]) for t in live if t is not head)
    full = title + " " + body
    tags = topics(full)
    topic = role(title)
    if topic == "陈述":
        topic = role(body)
    placeholder = bool(re.search(FILLER, full, re.IGNORECASE))
    support = [n for n, p in SUPPORT.items() if re.search(p, body, re.IGNORECASE)]
    form = card["writing"][0]
    if form == "主题":
        if re.search(
            "increas|decreas|higher|lower|improv|vs\\.|versus|compared", title, re.IGNORECASE
        ):
            form = "比较"
        elif re.search(
            "prioriti|deploy|launch|deliver|implement|increase|reduce|促成|推进|整合|拓展",
            title,
            re.IGNORECASE,
        ):
            form = "行动"
        elif re.search(r"\d+(?:\.\d+)?[%％]|[$￥]\d", title):
            form = "量化"
        elif re.search("分析|构成|来源|贡献|breakdown|analysis", title, re.IGNORECASE):
            form = "分析"
    numeric = sum(bool(re.search(r"\d", t[1])) for t in words if t is not head and t[2] >= 21)
    # A page with a native chart or series is not necessarily a cover or an appendix.
    kinds = Counter(t[0] for t in live)
    if kinds["table"]:
        card["role"] = "rows"
    elif kinds["chart"]:
        card["role"] = "trend" if "时间" in support else "comparison"
    elif card["role"] not in ("opener", "closing"):
        if re.search(
            r"路线图|时间轴|里程碑|roadmap|timeline|milestones?|step [1-9]", full, re.IGNORECASE
        ):
            card["role"] = "sequence"
        elif re.search("份额|占比|构成|distribution|share of|breakdown", title, re.IGNORECASE):
            card["role"] = "parts"
        elif numeric >= 3 and len(words) <= 18:
            card["role"] = "peers"
        elif re.search("变化|趋势|季度|growth|quarter|trend", title, re.IGNORECASE):
            card["role"] = "trend"
        elif numeric == 1 and len(words) <= 14:
            card["role"] = "headline"
    flags = []
    if re.search(RESOURCE, title, re.IGNORECASE) or re.search(
        "instructions for use|terms of use|模板使用说明|版权声明", full, re.IGNORECASE
    ):
        flags.append("资源说明")
    if not title or len(title) > 115:
        flags.append("标题缺失或过长")
    if len(words) > 65 or len(body) > 2600:
        flags.append("文字过密")
    if len(words) < 2 and not (kinds["table"] or kinds["chart"] or kinds["photo"]):
        flags.append("内容过少")
    sizing = [w[2] for w in words if w is not head and w[2] and len(w[1]) > 5 and w[3][1] < 0.88]
    if len(sizing) > 2 and median(sizing) < 11:
        flags.append("正文字号偏小")
    # Count common left edges, not decorative vectors.
    axes = Counter(round(t[3][0] * 50) for t in words)
    align = sum(n for n in axes.values() if n > 1) / max(1, len(words))
    tsize = head[2] if head else 0
    tier = round(tsize / median(sizing), 2) if sizing and tsize else None
    card.update(
        {
            "quality_flags": flags,
            "placeholder": placeholder,
            "concepts": tags,
            "job": topic,
            "form": form,
            "lang": "zh" if re.search("[一-龥]", title) else "other",
            "length": 5 * ((len(title) + 4) // 5),
            "support": support,
            "has_body": len(body) >= 12,
            "align": round(align, 3),
            "ratio_type": tier,
            "body_pt": round(median(sizing), 1) if sizing else None,
        }
    )
    from .page_learning import writing_features

    writing_features(title, body, card)
    q = quality(card)
    if q:
        card["quality_flags"].append(q)


def image_features(pic, model, kind):
    import numpy as np
    from PIL import Image

    gray = np.array(pic.convert("L").resize((17, 8), Image.Resampling.LANCZOS))
    signature = hex(
        int("".join("1" if b else "0" for b in (gray[:, 1:] > gray[:, :-1]).flatten()), 2)
    )
    stats = pixel_stats(pic)
    visual = model.measure(pic, kind)
    for k in ("design_value", "style_quality", "clip_margin", "layout_quality", "business_value"):
        stats[k] = round(float(visual[k]), 5)
    colors = pic.convert("RGB").resize((96, 54)).quantize(colors=5)
    palette = colors.getpalette()
    stats["colors"] = [
        "#{:02X}{:02X}{:02X}".format(*tuple(palette[3 * i : 3 * i + 3]))
        for count, i in sorted(colors.getcolors(), reverse=True)
        if count >= 38
    ]
    stats["dhash"] = signature
    return stats


def grade(card, visual):
    """Separate non-negotiable defects, aesthetic/geometry scores and editorial invitations."""
    fails = list(card["quality_flags"])
    if not visual:
        return {"flags": fails + ["缺少实图复评"], "art": 0, "grid": 0, "overall": 0}
    if visual["activity"] < 0.012 or visual["ink_spread"] < 0.075:
        fails.append("近空白或反差不足")
    if visual["activity"] > 0.56:
        fails.append("高频细节过密")

    if visual.get("text_samples", 0) >= 3 and visual.get("faint_fraction", 0) >= 0.6:
        fails.append("缩略图中文字区反差过低")

    def squash(v):
        return 0.5 + 0.5 * math.tanh(v)

    # Soft factors. These are retrieval heuristics, not probabilities of human preference.
    art = 100 * (
        0.32 * squash(visual["design_value"] + 0.4)
        + 0.22 * squash(visual["style_quality"])
        + 0.24 * visual["balance"]
        + 0.22 * squash(visual["clip_margin"] * 28)
    )
    hierarchy = min(1, (card["ratio_type"] or 1.3) / 1.7)
    grid = 100 * (
        0.3 * card["align"]
        + 0.35 * hierarchy
        + 0.2 * min(1, (card["body_pt"] or 14) / 17)
        + 0.15 * squash(visual["layout_quality"] + 0.2)
    )
    if visual.get("text_samples", 0) >= 3:
        art -= min(8, visual["faint_fraction"] * 10)
    return {
        "flags": fails,
        "art": round(art, 2),
        "grid": round(grid, 2),
        "overall": round(0.60 * art + 0.4 * grid, 2),
    }
