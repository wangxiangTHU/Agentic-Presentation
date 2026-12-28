"""Examples of the key page by industry and kind of work. Editorial starting points."""

from agentic_presentation.schemas import StrictModel


class Example(StrictModel):
    style: str
    key_page: str


FAMILIES = {
    "choose": ("decision", "fundraising", "pitch"),
    "explain": ("review", "defense", "incident"),
    "show": ("launch", "story"),
    "teach": ("training", "policy"),
}


def row(choose, explain, show, teach):
    return {
        purpose: Example(style=style, key_page=page)
        for family, (style, page) in zip(FAMILIES, (choose, explain, show, teach), strict=True)
        for purpose in FAMILIES[family]
    }


SCENARIOS = {
    "research": row(
        ("journal", "把待验证假设、已有对照和下一次实验能排除的解释放在同页。"),
        ("journal", "用相同标尺并列实验组和对照组，在图旁标出样本量与缺失的误差信息。"),
        ("editorial", "从实验中看得见的现象切入，原图和机制猜想分别注明。"),
        ("technical", "用标注清楚的装置全貌定位操作点，紧接一张合格读数示例。"),
    ),
    "health": row(
        ("briefing", "先列纳入条件与服务对象，再对照资源需求和未覆盖人数。"),
        ("journal", "把相同观察终点的发生数、分母和随访时间放在一起。"),
        ("minimal", "从一段匿名服务经历切入，只呈现经授权且可验证的观察结果。"),
        ("teaching", "用虚构的匿名登记单演示各字段对应的来源和复核位置。"),
    ),
    "manufacturing": row(
        ("technical", "对照两种工序的设备边界、检验批次和单位时间合格产量。"),
        ("technical", "按班次核对计划与实际交付，拆出停机、返工和补产，标注重叠时段。"),
        ("cinema", "从产线全景切入，再给同一工件的关键工序特写与检验结果。"),
        ("technical", "以同角度工件图示范判别位置，用相邻的合格与异常样件练习。"),
    ),
    "logistics": row(
        ("briefing", "把最耗时的交接、试点成本和停止条件放在同页，区分目标和实际记录。"),
        ("briefing", "用同一批订单的时间戳定位等待，比较各环节的单均耗时，指出最长环节。"),
        ("cinema", "跟随一件包裹，从首次拣货到月台交接。每张图都能找到对应事件。"),
        ("teaching", "用同一单的接单、首次拣货和完成交接三条记录演示怎么算等待占比。"),
    ),
    "software": row(
        ("technical", "给出同一输入在两个版本中的操作画面，圈定一处变化并写明验收条件。"),
        ("technical", "按任务逐项列出基线、改版实测、失败输入和版本号，标出重复运行次数。"),
        ("minimal", "只展示一次关键操作和可核对的输出，保留触发它的输入。"),
        ("teaching", "把操作前的界面、触发动作和成功回执排成阅读顺序，附一个失败分支。"),
    ),
    "finance": row(
        ("briefing", "把现金用途、预算上限和回收假设放在同一期间内对照。"),
        ("briefing", "对齐两期币种和确认口径，逐项解释差额。保留一行未解释余额。"),
        ("minimal", "只放一个经营变化，紧邻标注统计期间、基数及其为预测还是实绩。"),
        ("teaching", "从一张样例凭证追到报表行，演示单位换算和汇总核对。"),
    ),
    "public": row(
        ("briefing", "按同一服务范围比较已覆盖和未覆盖人数，列出新增资源可触达的人群。"),
        ("briefing", "将申请、受理、完成各阶段人数同批次对照，说明重复登记如何去重。"),
        ("poster", "用一个具体办事场景说明变化，把生效时间和查询入口留在显眼处。"),
        ("teaching", "按资格、材料、办理、回执四步展示一件样例，另列例外与文件版本。"),
    ),
    "education": row(
        ("teaching", "从一份匿名作业展示学习难点，用同一把评分尺比较课程干预方案。"),
        ("journal", "对照同一能力的前测与后测，注明参与人数、缺考和评分方法。"),
        ("editorial", "从同一份作业的初稿和修订稿讲清学习者的一个具体变化。"),
        ("teaching", "给一组容易误判的例子，演算后更换其中一个条件，请学习者独立作答。"),
    ),
    "retail": row(
        ("editorial", "把顾客使用场景与同渠道成交基数并列，再列出试销门店与退出条件。"),
        ("briefing", "在同一门店、同一周期内追踪到店、成交与退货，保留各阶段分母。"),
        ("poster", "用一张产品使用特写和一句明确的使用收益，保留适用版本。"),
        ("teaching", "把门店陈列基准、实拍差异和调整后检查点按顺序对应。"),
    ),
    "energy": row(
        ("technical", "同页给出设备边界和单位产出用能，旁注产量变化对总量的影响。"),
        ("technical", "分别展示总量与单位强度，注明计量边界变化，估算与实测分开。"),
        ("cinema", "以场地全景定位设备，再回到局部仪表，交代读数的时间与单位。"),
        ("technical", "在系统图上标出计量点，并列示范一次抄表的时间、单位和复核记录。"),
    ),
    "built": row(
        ("minimal", "同尺度并排两张平面图，只突出一条实际动线及其长度，保留指北针。"),
        ("technical", "将平面位置与对应剖面、使用人数和高峰时段逐一关联。"),
        ("cinema", "沿真实进入路径从街景切到内部视角，明确区分建成照片和效果图。"),
        ("teaching", "用平面图定位起点，再按转向顺序对应现场视角，最后给出终点特征。"),
    ),
    "culture": row(
        ("editorial", "选一个代表性展项，放在参观线路中，交代客流假设与内容授权范围。"),
        ("journal", "按展期对齐入场人次与独立访客，单列统计方法变化和缺失时段。"),
        ("cinema", "用全景交代地点，用局部史料讲清转折。明确标注年代、出处和复原性质。"),
        ("editorial", "沿参观路线串起展项，把一件原物和一段有出处的讲解放在一起。"),
    ),
}

# Use distinct evidence prompts for each kind of annual conversation.
ANNUAL = {
    "research": (
        "按课题对照完成的实验与年初假设，列出未复现的结果。",
        "按实验里程碑列出设备窗口、样本来源和终止条件。",
    ),
    "health": (
        "按相同统计口径对照服务人次、等候时间与年初目标。",
        "把服务覆盖目标分到各季度，核对人力与可用时段。",
    ),
    "manufacturing": (
        "拆分产量、合格率与停机时长，列出未交付订单。",
        "按交付期倒排试产、验收与产能爬坡，标明责任人。",
    ),
    "logistics": (
        "分开呈现旺季与常态履约，标出影响年度时效的环节。",
        "按高峰月份核对运力、库容和备用线路的启动条件。",
    ),
    "software": (
        "对齐版本上线时间和用户留存，区分交付数量与使用结果。",
        "按季度列出版本、依赖团队和上线后的验收读数。",
    ),
    "finance": (
        "同一口径呈现预算、实际和差额，单列一次性影响。",
        "按收入和费用分别分配目标，列出现金约束和预算审批节点。",
    ),
    "public": (
        "对照承诺事项、完成量和实际覆盖范围，列出未办结事项。",
        "逐项写明服务覆盖、承办部门、资金安排和公开进度节点。",
    ),
    "education": (
        "分开报告覆盖学生数与学习结果，核对学期和自然年差异。",
        "按学期拆分课程目标，明确师资、课时与学习评价方式。",
    ),
    "retail": (
        "按渠道分解预算差额，明确退货、交付和跨期确认口径。",
        "核对各渠道增量与季度目标，标明项目用款和验收节点。",
    ),
    "energy": (
        "将供需变化和单位能耗分开，注明读数周期与停运记录。",
        "按季节列出负荷目标、检修窗口和调度预案。",
    ),
    "built": (
        "按项目核对设计、施工与验收节点，列出跨年工程。",
        "按工程节点列出报批期限、现场资源和交接责任。",
    ),
    "culture": (
        "区分展期、入场次数和独立访客，回顾重点项目的实际覆盖。",
        "围绕展期倒排授权、借展、布展与公众开放时间。",
    ),
}
for _sector, (_review, _plan) in ANNUAL.items():
    SCENARIOS[_sector].update(
        annual_review=Example(style="briefing", key_page=_review),
        annual_plan=Example(style="technical", key_page=_plan),
    )
