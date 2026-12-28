"""Original editorial guidance for the host. Examples of useful evidence, not sector standards."""

from typing import Literal

from agentic_presentation.schemas import DesignTokens, StrictModel


class Industry(StrictModel):
    name: str
    question: str
    evidence: tuple[str, ...]
    visual: str
    mistake: str
    styles: tuple[str, ...]


class Purpose(StrictModel):
    name: str
    goal: str
    sequence: tuple[str, ...]
    finish: str
    styles: tuple[str, ...]


class Audience(StrictModel):
    name: str
    priority: str
    styles: tuple[str, ...]


class Relationship(StrictModel):
    name: str
    chart: str
    requires: str
    fallback: str
    executable: Literal["bar", "bridge", "text", "image"]


class Look(StrictModel):
    name: str
    character: str
    composition: str
    typography: str
    photo: str
    avoid: str
    tokens: DesignTokens
    # These ranges describe an illustrated opening, not a quota for evidence pages.
    image_range: tuple[float, float]


def sector(name, question, evidence, visual, mistake, styles):
    return Industry(
        name=name,
        question=question,
        evidence=evidence.split("|"),
        visual=visual,
        mistake=mistake,
        styles=styles.split(),
    )


INDUSTRIES = {
    "research": sector(
        "科研与高校",
        "结论在哪些实验条件下成立？",
        "样本与对照|测量方法和单位|不确定性与适用边界",
        "主图保留坐标、比例尺和误差说明，示意图与观测图分开标注。",
        "只给均值，省略样本量和对照条件。",
        "journal technical",
    ),
    "health": sector(
        "医疗与健康",
        "观察结果对应哪一类人群和哪个时间窗口？",
        "入组条件与样本量|观察终点与随访时间|原始来源和限制",
        "同一终点并列展示各组分母和观察时段。图注明确数据出处。",
        "用宣传照代替证据，或把相关性写成治疗效果。",
        "journal briefing",
    ),
    "manufacturing": sector(
        "制造与工程",
        "哪一道工序决定交付或质量？",
        "工序顺序与设备边界|良率分母和检验批次|节拍、停机与返工记录",
        "用同视角的工件或工序图定位问题，旁边列出变更前后读数。",
        "把局部工序提速直接当作全线产能提升。",
        "technical briefing",
    ),
    "logistics": sector(
        "仓储与物流",
        "等待集中在哪次交接，改变它能节约多久？",
        "同批次订单量|入仓、拣货和交接时间戳|错发率与取消单口径",
        "流程顺序与工位照片对应。并行耗时不可直接累加。",
        "混用单均耗时和整批总时长。",
        "briefing editorial",
    ),
    "software": sector(
        "软件与人工智能",
        "用户在哪个操作步骤得到可验证的收益？",
        "使用场景和输入样本|版本及测试基线|失败案例与使用成本",
        "保留操作前后的同一局部界面。标明测试任务和产品版本。",
        "把演示环境中的一次成功当作稳定表现。",
        "technical minimal",
    ),
    "finance": sector(
        "金融与经营分析",
        "从期初到期末，哪些变动解释了差额？",
        "币种与报告期|预算、实绩和预测口径|可核对的变动项",
        "先对齐币种和期间，再把变动项与总账核对。预测和实绩分开显示。",
        "将不同期间、汇率或口径的结果直接相加。",
        "briefing journal",
    ),
    "public": sector(
        "政务与公共服务",
        "资源覆盖了谁，哪些群体还没有覆盖？",
        "服务范围和受众基数|地区及时间边界|办理结果和责任单位",
        "优先展示可比的覆盖率和未覆盖人数。地理图需保留分母说明。",
        "用地区总量排名替代人均或覆盖率比较。",
        "briefing teaching",
    ),
    "education": sector(
        "教育与培训",
        "学习者结束后能独立完成什么任务？",
        "学习起点|任务示范和关键动作|可复核的练习结果",
        "先给完整例子，再逐步拆解，用同一题的变式检验理解。",
        "把出勤率当作掌握程度。",
        "teaching editorial",
    ),
    "retail": sector(
        "消费与零售",
        "顾客在哪个场景选择了这款产品？",
        "人群和渠道|流量、成交与复购基数|活动周期和对照门店",
        "产品使用场景与成交证据分开。漏斗各层来自同一人群。",
        "以曝光量替代净成交或复购。",
        "editorial poster",
    ),
    "energy": sector(
        "能源与环境",
        "变化来自业务规模、结构还是单位效率？",
        "核算边界和时间窗|总量与单位强度|测量或估算方法",
        "总量和强度并列但分轴绘制。用桥图时只加同一单位的贡献。",
        "用单点节能案例推算全域降幅。",
        "technical journal",
    ),
    "built": sector(
        "建筑与空间",
        "方案怎样改变使用者的动线和空间体验？",
        "场地边界与尺度|平面及剖面关系|人流和使用场景",
        "以同尺度平面图定位，再给对应视角的场景图。保留方向和比例。",
        "用效果图冒充建成实景。",
        "minimal editorial",
    ),
    "culture": sector(
        "文化与文旅",
        "观众怎样进入、体验并记住这个地方？",
        "地点和叙事线索|史料及图像出处|访问人次和统计时间",
        "全景建立方位，局部细节承接故事，图注区分史料与复原图。",
        "把不同年代或地点的图像拼成同一现场。",
        "cinema editorial",
    ),
    "general": sector(
        "通用",
        "听众要根据什么证据作出哪项决定？",
        "当前基线|可比较的证据|范围与限制",
        "把对象、周期和单位放在读数旁边。",
        "用单个数字代替完整比较。",
        "briefing minimal",
    ),
}


def purpose(name, goal, steps, finish, styles):
    return Purpose(
        name=name, goal=goal, sequence=steps.split("|"), finish=finish, styles=styles.split()
    )


PURPOSES = {
    "annual_review": purpose(
        "年终总结",
        "用年度结果解释成果、差距与下一步改进",
        "全年完成率与同比|季度转折与分项偏差|可核实的成果和未解决的问题|改进动作及负责人",
        "说清哪几件事保留、改变，以及复核时间。",
        "briefing journal",
    ),
    "annual_plan": purpose(
        "年初规划",
        "明确年度目标如何落到各季度、项目和资源上",
        "上年基数与年度目标|季度节奏和增量来源|项目排期与预算|风险预案、首季动作和待决事项",
        "明确请谁批准何种资源，首个检查节点放在何时。",
        "briefing technical",
    ),
    "decision": purpose(
        "立项与决策",
        "取得一项有边界的授权",
        "请求批准的事项|为什么现在行动|可选方案与代价|资源、期限和停止条件",
        "明确请谁在何时决定什么。",
        "briefing minimal",
    ),
    "review": purpose(
        "经营与项目复盘",
        "解释实际结果和偏差",
        "目标与实绩|差额分解|原因证据与未解问题|下轮负责人和验证日期",
        "把可控的原因落实到下一轮动作。",
        "briefing technical",
    ),
    "defense": purpose(
        "科研答辩",
        "让同行判断研究贡献和局限",
        "研究缺口|方法及对照|主要结果与不确定性|局限和可复现实验",
        "用一句与证据强度相称的结论收束。",
        "journal technical",
    ),
    "fundraising": purpose(
        "融资路演",
        "说明增长假设值得如何验证",
        "客户痛点|可验证的市场和产品证据|经营模型及风险|资金用途和下一里程碑",
        "分开陈述已取得的结果与未来假设。",
        "minimal briefing",
    ),
    "pitch": purpose(
        "客户提案与投标",
        "帮助客户对照需求作出选择",
        "使用情境|要求与响应逐项对应|交付证据及边界|验收与下一步",
        "列清待确认项和验收责任人。",
        "briefing editorial",
    ),
    "launch": purpose(
        "产品发布",
        "让听众记住一次具体体验变化",
        "熟悉的困扰|一个关键变化|使用演示|适用对象和获取方式",
        "用实际演示支持核心承诺。",
        "poster cinema",
    ),
    "training": purpose(
        "操作培训",
        "让听众可以独立执行",
        "任务目标|完整示范|分步动作与易错点|练习及通过标准",
        "用一道可操作的练习结束。",
        "teaching technical",
    ),
    "incident": purpose(
        "异常分析",
        "在可复核的事实基础上确定改进动作",
        "影响范围|事件时间线|已证实与待验证的原因|纠正措施和复核时间",
        "明确责任与复查依据，保留尚未解释的现象。",
        "technical briefing",
    ),
    "policy": purpose(
        "政策说明",
        "让对象知道变化怎样影响自己",
        "适用对象|原规则与变化|执行流程和例外|办理渠道与生效时间",
        "给出原始文件、版本和查询渠道。",
        "briefing teaching",
    ),
    "story": purpose(
        "品牌与案例故事",
        "让听众记住人物、场景和转折",
        "人物与情境|具体阻碍|行动和转折|可核实的结果",
        "用一个能说明改变的细节结束。",
        "editorial cinema",
    ),
}


def audience(name, priority, styles):
    return Audience(name=name, priority=priority, styles=styles.split())


AUDIENCES = {
    "leaders": audience("决策者", "开头给决策项与代价，技术细节留给备查页。", "briefing minimal"),
    "experts": audience(
        "同行专家", "先定义指标，对照同页可见，标明证据与推断的边界。", "journal technical"
    ),
    "frontline": audience(
        "一线执行者",
        "按动作顺序展示输入、操作与完成标志，异常情况有单独说明。",
        "teaching technical",
    ),
    "clients": audience(
        "客户与合作方", "从对方的使用场景切入，落到可验收的结果。", "editorial minimal"
    ),
    "public": audience(
        "大众观众", "先展示一个熟悉的场景，再解释一个数字的实际含义。", "poster cinema"
    ),
    "learners": audience(
        "学习者", "用一个例子解释一个新概念，安排即时检验。", "teaching editorial"
    ),
}


def relation(name, chart, requires, fallback, executable="text"):
    return Relationship(
        name=name, chart=chart, requires=requires, fallback=fallback, executable=executable
    )


RELATIONS = {
    "ranking": relation(
        "类别比较",
        "同标尺条形图",
        "同单位、同时间窗的非负值，至少一项为正。",
        "先列明口径差异，暂缓排序。",
        "bar",
    ),
    "change": relation(
        "变动归因",
        "瀑布图",
        "用同一单位给出整数起点与一至六项有符号整数变动。各项可加，每步余额非负，至少一处大于零。",
        "只有两端数据时并列起点和终点，不推测贡献。",
        "bridge",
    ),
    "trend": relation(
        "时间趋势",
        "带直接标注的折线图",
        "时间点和间隔可核对，缺测区段明确断开。",
        "只有两个时间点时使用两列对比。",
        "image",
    ),
    "share": relation(
        "构成占比",
        "同一分母的占比对比条形图（逐项标百分比）",
        "各部分互斥，能核对总体与余项。先计算百分比，标明单位。",
        "不确定分母时仅展示观测数量。",
        "bar",
    ),
    "sequence": relation(
        "流程与交接",
        "按顺序排列的动作和时间戳",
        "每个环节有进入条件、退出标志和责任人。",
        "未知时长的环节按序列出，不暗示比例。",
    ),
    "uncertainty": relation(
        "区间与不确定性",
        "点估计和区间图",
        "各组有相同含义的区间、样本量和单位。",
        "保留已知的估计并注明缺失项，不补造误差线。",
        "image",
    ),
    "mechanism": relation(
        "机制与依赖",
        "可追溯的节点关系图",
        "明确节点、方向和支持每条联系的依据。",
        "仅有相关性时并列观察结果，不画因果箭头。",
        "image",
    ),
    "scenario": relation(
        "场景与证据",
        "场景图配局部证据",
        "取得可用图片并说明图像来源、时间或模拟性质。",
        "缺少现场图时以具体案例文字和可核实的数据替代。",
        "image",
    ),
}
