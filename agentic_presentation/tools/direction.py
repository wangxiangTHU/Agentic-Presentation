"""Compose question, evidence, storyline and art direction before a canvas exists."""

from pathlib import Path
from typing import Literal

from pydantic import Field

from agentic_presentation.schemas import DesignIR, DesignTokens, StrictModel

from .guidebook import (
    AUDIENCES,
    INDUSTRIES,
    PURPOSES,
    RELATIONS,
    Audience,
    Industry,
    Look,
    Purpose,
    Relationship,
)
from .scenarios import SCENARIOS


def style(key, name, character, composition, typography, photo, avoid, colors, scale, share):
    background, foreground, accent, muted, inverse = colors.split()
    title, body, margin, gap = scale
    tokens = DesignTokens(
        theme_name=key,
        background=background,
        foreground=foreground,
        accent=accent,
        muted=muted,
        inverse_accent=inverse,
        title_size=title,
        body_size=body,
        margin=margin,
        gap=gap,
        photo_share=max(0.38, min(0.60, sum(share) / 2)),
    )
    return Look(
        name=name,
        character=character,
        composition=composition,
        typography=typography,
        photo=photo,
        avoid=avoid,
        tokens=tokens,
        image_range=share,
    )


LOOKS = {
    "briefing": style(
        "briefing",
        "咨询简报",
        "克制、快速扫读",
        "上方一句结论，中段共用标尺，底部给决策条件。",
        "无衬线标题与正文，两级数字粗细，单位贴近数值。",
        "保留能回答决策问题的一处局部现场。",
        "多种颜色同时强调多个结论。",
        "#F6F8FC #142C46 #1257B4 #738AA3 #FFBD60",
        (33, 19, 0.66, 0.26),
        (0.15, 0.38),
    ),
    "journal": style(
        "journal",
        "学术图版",
        "精确、可查证",
        "先给研究问题，主体用宽图，邻近位置写图注与方法边界。",
        "宋体或其他衬线标题，图注用清晰的常规字重。",
        "保留完整图例和坐标，原图采用 contain。",
        "为追求铺满而裁掉比例尺与误差线。",
        "#FBFAF6 #232624 #7B302F #817A72 #FFE5BA",
        (30, 18, 0.80, 0.22),
        (0.35, 0.65),
    ),
    "technical": style(
        "technical",
        "工程详图",
        "严谨、强调对应关系",
        "工序或读数沿一条基线展开，名称和测量位置一一对应。",
        "等宽数字或清晰的无衬线字，参数与单位成组。",
        "动作特写旁直接标注测量边界。",
        "装饰网格和无单位读数。",
        "#102634 #EBF6F9 #65E0CC #7396A7 #14517B",
        (31, 18, 0.62, 0.23),
        (0.25, 0.52),
    ),
    "editorial": style(
        "editorial",
        "杂志叙事",
        "有现场感、疏密相间",
        "非对称跨栏，一张主图承担叙事，用一个短句带出转折。",
        "大衬线标题与轻正文形成反差，图注跟随主图边缘。",
        "人、物与动作要同时可辨，留出视线方向。",
        "多张小图平均瓜分注意力。",
        "#FAF3E6 #352720 #AD3D19 #927968 #FFBD79",
        (40, 19, 0.72, 0.34),
        (0.46, 0.72),
    ),
    "cinema": style(
        "cinema",
        "电影宽幅",
        "沉浸、重环境",
        "横幅占主要面积，文字位于安静区域或独立深色边带。",
        "短标题、少量说明，关键数字直接落在标题附近。",
        "选择有纵深的横图，检查亮部与文字是否打架。",
        "在高频纹理上直接压长段落。",
        "#0D181F #F8F5EB #FFC882 #8EA2A8 #8B3413",
        (40, 21, 0.66, 0.33),
        (0.62, 1),
    ),
    "poster": style(
        "poster",
        "字体海报",
        "鲜明、远距离可读",
        "一个字或数字做视觉中心，其他信息沿外边界排布。",
        "重黑体，放大主数据，让单位保持可见。",
        "画面以文字为主，只取一处与结论相关的照片切片。",
        "多组大数字抢占第一阅读位置。",
        "#FFCC46 #191B18 #7C260F #886823 #FBC752",
        (44, 22, 0.63, 0.30),
        (0, 0.30),
    ),
    "minimal": style(
        "minimal",
        "极简留白",
        "安静、聚焦",
        "单一对象占据视线中心，边缘留白，说明收在一条轴线上。",
        "控制字重变化，靠字号和间距区分主次。",
        "单一主体，裁切之后仍保留轮廓与呼吸空间。",
        "把必要的限定条件当成杂讯删掉。",
        "#FFFFFF #152824 #006757 #7A928C #96D6BD",
        (37, 19, 0.95, 0.38),
        (0.16, 0.42),
    ),
    "teaching": style(
        "teaching",
        "教学示范",
        "亲和、易跟随",
        "动作、示例、完成标志依次出现。并列项使用相同宽度与对齐线。",
        "大号无衬线正文，关键动作加粗，段落短。",
        "用近景演示动作，用全景说明下一步位置。",
        "按主题归类却打乱实际操作顺序。",
        "#F0F6F1 #123D36 #A33B17 #658D7B #FFD48A",
        (34, 22, 0.74, 0.34),
        (0.35, 0.64),
    ),
}


class LibraryQuery(StrictModel):
    keyword: str = Field(default="", max_length=64)


class Library(StrictModel):
    industries: dict[str, Industry]
    purposes: dict[str, Purpose]
    audiences: dict[str, Audience]
    styles: dict[str, Look]
    relationships: dict[str, Relationship]


def design_library(root: Path, request: LibraryQuery) -> Library:
    """Browse industry, purpose, audience, aesthetic and evidence guides. Filter by keyword. Use returned keys in recommend_design."""

    def select(items):
        term = request.keyword.strip().casefold()
        return {
            k: v.model_copy(deep=True)
            for k, v in items.items()
            if term in (k + " " + " ".join(str(x) for x in v.model_dump().values())).casefold()
        }

    return Library(
        industries=select(INDUSTRIES),
        purposes=select(PURPOSES),
        audiences=select(AUDIENCES),
        styles=select(LOOKS),
        relationships=select(RELATIONS),
    )


class Brief(StrictModel):
    industry: str = Field(default="general", min_length=1, max_length=64)
    purpose: str = Field(min_length=1, max_length=64)
    audience: str = Field(min_length=1, max_length=64)
    relationship: str = Field(min_length=1, max_length=64)
    style: str | None = Field(default=None, min_length=1, max_length=64)
    medium: Literal["screen", "stage", "handout"] = "screen"
    image_count: int | None = Field(default=None, ge=0, le=1000)
    evidence_complete: bool | None = None


class Option(StrictModel):
    key: str
    name: str
    reasons: list[str]


class Direction(StrictModel):
    question: str
    key_page: str
    goal: str
    storyline: tuple[str, ...]
    visual: Look
    options: list[Option]
    design: DesignIR
    evidence: tuple[str, ...]
    figure: Relationship
    figure_action: str
    review: tuple[str, ...]
    cautions: list[str]


def resolve(table, key, field):
    for code, item in table.items():
        if key.strip().casefold() in (code, item.name.casefold()):
            return code
    raise ValueError(f"Unknown {field} {key}. Use design_library. Choices: {', '.join(table)}")


def recommend_design(root: Path, request: Brief) -> Direction:
    """Plan the story and visuals from a brief before authoring. Pass keys or exact Chinese names from design_library. Explicit style takes priority. Returns editable DesignIR and decision criteria."""
    sector = resolve(INDUSTRIES, request.industry, "industry")
    job = resolve(PURPOSES, request.purpose, "purpose")
    industry, purpose = INDUSTRIES[sector], PURPOSES[job]
    example = SCENARIOS.get(sector, {}).get(job)
    audience = AUDIENCES[resolve(AUDIENCES, request.audience, "audience")]
    relation = resolve(RELATIONS, request.relationship, "relationship")
    figure = RELATIONS[relation]
    selected = resolve(LOOKS, request.style, "style") if request.style else None
    weights = {k: 0 for k in LOOKS}
    reasons = {k: [] for k in LOOKS}

    def prefer(keys, priority, reason):
        for rank, key in enumerate(keys):
            weights[key] += priority - rank
            reasons[key].append(reason)

    if example:
        prefer([example.style], 11, industry.name + " · " + purpose.name + "的关键页")
    prefer(industry.styles, 3, industry.name + "的证据形式")
    prefer(purpose.styles, 6, purpose.name + "的沟通目标")
    prefer(audience.styles, 4, audience.name + "的阅读习惯")
    media = {
        "stage": ("poster", "cinema", "minimal"),
        "handout": ("journal", "briefing", "technical"),
        "screen": ("briefing", "editorial", "teaching"),
    }
    prefer(
        media[request.medium],
        3,
        {"stage": "现场投影", "handout": "会后阅读", "screen": "屏幕展示"}[request.medium],
    )
    if relation in ("change", "ranking", "share", "trend"):
        prefer(("briefing", "technical"), 4, figure.name + "需要清晰的标尺")
    elif relation in ("uncertainty", "mechanism"):
        prefer(("journal", "technical"), 5, "保留方法和限定条件")
    elif relation == "sequence":
        prefer(("teaching", "technical"), 4, "按操作顺序阅读")
    elif request.image_count != 0:
        prefer(("editorial", "cinema"), 3, "现场图承担叙事")
    if request.image_count == 0:
        for key in ("cinema", "editorial"):
            weights[key] -= 32
        prefer(("minimal", "poster"), 3, "可以用文字建立视觉重点")
    if selected:
        reasons[selected].insert(0, "用户指定")
    ranked = sorted(
        LOOKS,
        key=lambda k: (k != selected, -weights[k], k != (example.style if example else None), k),
    )
    options = [
        Option(key=k, name=LOOKS[k].name, reasons=reasons[k] or [LOOKS[k].character])
        for k in ranked[:3]
    ]
    look = LOOKS[ranked[0]].model_copy(deep=True)
    cautions = [industry.mistake, look.avoid]
    if request.image_count == 0 and ranked[0] in ("cinema", "editorial"):
        cautions.append("没有可用照片。保留所选色调和标题比例，以短引文或主数据替代主图。")
    if request.medium == "stage":
        look.tokens.body_size = max(22, look.tokens.body_size)
        look.tokens.title_size = max(36, look.tokens.title_size)
    if request.medium == "handout":
        cautions.append("离开讲解也要能读懂。为关键数据补上来源、周期和口径。")
    key_page = example.key_page if example else industry.visual
    if request.evidence_complete is False or (relation == "scenario" and request.image_count == 0):
        key_page = figure.fallback
        action = figure.fallback
    elif request.evidence_complete is None:
        action = f"先核验资料。{figure.requires} 满足后可使用{figure.chart}。"
    else:
        action = figure.chart
    if figure.executable == "image" and action != figure.fallback:
        cautions.append("图像类建议需提供原图或由宿主另行作图，保留来源。")
    review = (audience.priority, industry.visual, look.composition, purpose.finish)
    design = DesignIR(
        tokens=look.tokens.model_copy(),
        rationale="、".join(options[0].reasons),
        principles=review,
        layout_preferences=[],
    )
    return Direction(
        question=industry.question,
        key_page=key_page,
        goal=purpose.goal,
        storyline=purpose.sequence,
        visual=look,
        options=options,
        design=design,
        evidence=industry.evidence,
        figure=figure,
        figure_action=action,
        review=review,
        cautions=cautions,
    )
