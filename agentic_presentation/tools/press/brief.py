"""Plan the reading order independently of color, layout and example copy."""

from dataclasses import dataclass

from .. import finance, industrial

# Shared by the desktop, MCP advice, and the live compiler.
CATALOG = {
    "pulse": ("差额跨零线，原值跟随各列", "variance"),
    "overture": ("主指标与两项参照分区", "headline"),
    "fan": ("不同单位的成果并列阅读", "peers"),
    "orbit": ("缺口总量与分项占比", "parts"),
    "decision": ("一项原则与并列行动", "argument"),
    "milestones": ("节点与验收说明一一对应", "sequence"),
    "budget": ("项目、金额与占比同行", "parts"),
    "variance": ("差额共用零线，同行核对原值", "variance"),
    "balance": ("分项差额与合计", "movement"),
    "digest": ("核心指标与两项参照", "headline"),
    "register": ("并行指标与事实明细", "peers"),
    "mandate": ("决策与行动清单", "argument"),
    "splitbar": ("缺口构成与核对说明", "parts"),
    "bullet": ("目标标记与实绩对照", "comparison"),
    "contribution": ("正负贡献与净差", "movement"),
    "atlas": ("指标、释义与依据", "peers"),
    "route": ("条件、负责人和行动", "lookup"),
    "spine": ("主张与分项索引", "argument"),
    "flow": ("总额与分项流向", "parts"),
    "tiles": ("预算面积与验收明细", "parts"),
    "range": ("四分位区间与中位数", "rows"),
    "paired": ("双端点差额对照", "comparison"),
    "phases": ("分阶段行动带", "steps"),
    "growth": ("增量对比与目标份额", "movement"),
    "sweep": ("卷首 · 扇面", "signal"),
    "fold": ("卷首 · 折面", "signal"),
    "signoff": ("收束 · 行动", "signal"),
    "coda": ("收束 · 结论", "signal"),
    "summit": ("主数字与两项参照", "headline"),
    "proof": ("实绩与同期参照", "headline"),
    "triptych": ("等权数据与依据", "peers"),
    "ledger": ("按行查阅的指标", "peers"),
    "turn": ("跨零差额与转折", "variance"),
    "trend": ("季度双序列与差额", "variance"),
    "stream": ("净额与分项瀑布", "movement"),
    "shares": ("分项增量与目标份额", "movement"),
    "reconcile": ("缺口来源与待核比例", "parts"),
    "calendar": ("并行项目与验收", "duration"),
    "funding": ("预算构成与交付条件", "parts"),
    "response": ("触发条件与应对", "lookup"),
    "thesis": ("判断与证据", "argument"),
    "track": ("连续节点与负责人", "steps"),
    "list": ("纵向要点与说明", "rows"),
    "figure": ("三项并列说明", "peers"),
    "duo": ("同权双栏", "peers"),
    "photo": ("跨栏摄影与图注", "photo"),
    "bars": ("类别数值与排序", "comparison"),
    "directory": ("分章目录", "rows"),
    "quote": ("大字引言", "signal"),
    "chapter": ("章节引导", "signal"),
    "matrix": ("四格判断与双轴标签", "lookup"),
    "records": ("表头与明细行", "lookup"),
}
READING_FIELDS = {"variance", "balance", "digest", "register", "mandate"}
for _name in sorted(READING_FIELDS):
    _label, _goal = CATALOG[_name]
    CATALOG[_name + "-tint"] = (_label + " · 分区底色", _goal)
LABELS = {"press-" + k: v[0] for k, v in CATALOG.items()}


def applicable(ctx):
    return (
        getattr(ctx, "engine", "auto") != "classic"
        and not getattr(ctx, "style", None)
        and ctx.direction in {"annual", "auto"}
    )


def candidates(key, row, code, ctx):
    if not applicable(ctx) or industrial.extended(row):
        return {}
    c = row.content
    if c.image:
        modes = ["photo"] if key in {"split", "cover", "closing"} else []
    elif key == "cover":
        modes = ["sweep", "fold"]
    elif key == "closing":
        modes = ["signoff", "coda"]
    elif key == "kpi" and len(c.items) == 3:
        modes = (
            ["summit", "proof"]
            if ctx.occasion in ("annual_review", "annual_plan") and "全年" in c.items[0].heading
            else ["triptych", "ledger"]
        )
    elif key == "dual" or key == "table" or key == "compare":
        safe = finance.options(key, row, code, ctx)
        modes = []
        for original, mode in {
            "delta": "turn",
            "pairs": "trend",
            "drivers": "shares",
            "bridge": "stream",
            "calendar": "calendar",
            "capital": "funding",
            "response": "response",
            "split": "reconcile",
        }.items():
            if "report-" + original in safe:
                modes.append(mode)
        if "shares" in modes:
            a, b = c.charts
            if all(q.value >= p.value for p, q in zip(a.points, b.points, strict=True)) and any(
                q.value > p.value for p, q in zip(a.points, b.points, strict=True)
            ):
                modes.insert(0, "growth")
        if not modes and key == "compare":
            modes = ["duo"]
        if not modes and key == "table" and not code and len(c.table.rows) <= 6:
            modes = ["records"]
    elif key in {"agenda", "cards", "steps", "focus"}:
        modes = {
            "agenda": ["directory"],
            "cards": ["figure", "list"],
            "steps": ["track", "list"],
            "focus": ["thesis", "list"],
        }[key]
    elif (
        key == "chart"
        and "构成" not in row.tags
        and len(c.charts[0].points) <= 6
        and min(i.value for i in c.charts[0].points) >= 0
    ):
        modes = ["bars"]
    else:
        modes = {"quote": ["quote"], "divider": ["chapter"], "matrix": ["matrix"]}.get(key, [])
    return {"press-" + m: LABELS["press-" + m] for m in modes}


def analytical(key, row, code, ctx):
    from .board import use_bullets
    from .compositions import pairs, quartiles

    if (
        ctx.engine != "auto"
        or ctx.style
        or ctx.direction not in {"annual", "auto", "briefing"}
        or industrial.extended(row)
        or row.content.image
    ):
        return {}
    c = row.content
    modes = []
    if key == "dual" and pairs(c):
        modes.append("paired")
        if use_bullets(c):
            modes.append("bullet")
    if (
        key == "table"
        and code == "R3"
        and len(c.table.headers) == 4
        and c.table.headers[2:] == ["预算", "实际"]
    ) and "report-bridge" in finance.options(
        key, row, code, ctx.model_copy(update={"direction": "annual"})
    ):
        modes.append("contribution")
    if (
        key == "table"
        and code == "P6"
        and len(c.table.headers) == 3
        and 2 <= len(c.table.rows) <= 5
    ):
        modes.append("route")
    if key == "kpi" and len(c.items) == 3 and all(i.value for i in c.items):
        modes.append("atlas")
    if (
        key in {"cards", "focus", "compare"}
        and 2 <= len(c.items or []) <= 3
        and code != "R5"
        and not c.kicker
        and all(not i.value for i in c.items)
    ):
        modes.append("spine")
    # Briefings also need the annual data encodings, but keep their own bookends.
    if ctx.direction == "briefing" and key in {"dual", "focus", "kpi", "compare", "table", "steps"}:
        modes.extend(
            n.removeprefix("press-")
            for n in candidates(key, row, code, ctx.model_copy(update={"direction": "annual"}))
        )
    if key == "table" and quartiles(c):
        modes.append("range")
    if key == "steps" and len(c.items) == 3:
        modes.append("phases")
    if key == "compare" and code == "R5" and finance.verified_parts(c, row.source_note):
        modes.append("flow")
    if (
        key == "table"
        and code == "P5"
        and c.unit
        and len(c.table.headers) == 4
        and "report-capital"
        in finance.options(key, row, code, ctx.model_copy(update={"direction": "annual"}))
    ):
        modes.extend(["tiles", "budget"])
    if "paired" in modes and 2 <= len(c.charts[0].points) <= 5 and c.unit:
        modes.append("pulse")
    if "phases" in modes and not c.subtitle and all(not x.value for x in c.items):
        modes.append("milestones")
    if "spine" in modes and c.subtitle:
        modes.append("decision")
    if ctx.direction == "briefing":
        if "atlas" in modes:
            modes.append("overture" if "summit" in modes else "fan")
        if "flow" in modes:
            modes.append("orbit")
        if "paired" in modes and 2 <= len(c.charts[0].points) <= 5:
            modes.append("variance")
        if "contribution" in modes and 2 <= len(c.table.rows) <= 4:
            modes.append("balance")
        if "atlas" in modes:
            modes.append("digest" if "summit" in modes else "register")
        if "spine" in modes:
            modes.append("mandate")
        if "flow" in modes:
            modes.append("splitbar")
        modes.extend([m + "-tint" for m in modes if m in READING_FIELDS])
    return {"press-" + m: LABELS["press-" + m] for m in modes}


@dataclass(frozen=True)
class Brief:
    intent: str
    reasoning: str
    density: int
    alternate: str
    goal: str

    @classmethod
    def read(cls, key, row, options, ctx, code=None):
        from ..planner import intent

        c = row.content
        content = c.model_dump(exclude_none=True)

        def weight(v):
            if isinstance(v, dict):
                return sum(weight(x) for x in v.values())
            if isinstance(v, list):
                return sum(weight(x) for x in v)
            return len(str(v))

        count = weight(content)
        role = intent(key, c, code)
        role_text = {
            "opener": "建立本次汇报的主题",
            "closing": "收束核心结论和行动",
            "sequence": "节点顺序与负责人相配",
            "interval": "比较中位数与四分位区间",
            "growth": "比较分项增量与基期",
            "trend": "并列比较两个序列的规模与增量",
            "bridge": "核对分项相加后的净变化",
            "rows": "沿行查找同一条记录的不同属性",
            "body": "区分概括和具体依据",
            "argument": "判断先于解释",
            "duration": "时间与验收条件对齐",
            "signal": "建立整套视觉识别",
            "movement": "核对每项增减如何累加",
            "parts": "核对总量与构成",
            "variance": "区分变化与规模",
            "headline": "主指标领先于参照",
            "lookup": "按行核对条件与行动",
            "peers": "等权信息共用基线",
            "steps": "顺序与时间一致",
            "photo": "给照片保留完整阅读区域",
            "comparison": "数值共用基线",
        }
        goal = role_text.get(role, "优先保证信息完整与对齐")
        alternate = "compact" if count > 105 else "open"
        question = (
            "突出对比"
            if role in {"movement", "variance", "parts"}
            else "按顺序阅读"
            if role in {"duration", "steps", "rows"}
            else "先读主信息"
        )
        return cls(role, question, count, alternate, goal)


def portfolio(lists, required=4):
    """Round-robin, one proposal per family before similar variants fill the budget."""
    pools = [list(x) for x in lists if x]
    seen = {}
    for i in range(max(map(len, pools), default=0)):
        for group in pools:
            if len(group) > i:
                seen[group[i]] = None
            if len(seen) >= required:
                return list(seen)
    return list(seen)
