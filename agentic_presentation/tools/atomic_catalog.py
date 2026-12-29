"""Shape-first retrieval. The same contracts authorize every field during compilation."""

from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from agentic_presentation.schemas import BarValue, Copy, Role, StrictModel

from .workspace import FileName

Group = Literal["structure", "story", "logic", "data"]


class Item(StrictModel):
    heading: Copy
    body: Copy | None = None
    value: Copy | None = None


class Axes(StrictModel):
    columns: tuple[Copy, Copy]
    rows: tuple[Copy, Copy]


class Series(StrictModel):
    heading: Copy
    points: list[BarValue] = Field(min_length=1, max_length=12)


class Table(StrictModel):
    headers: list[Copy] = Field(min_length=1, max_length=10)
    rows: list[list[Copy]] = Field(min_length=1, max_length=12)
    highlight_row: int = Field(ge=1, strict=True)

    @model_validator(mode="after")
    def dimensions(self):
        if self.highlight_row > len(self.rows) or any(
            len(r) != len(self.headers) for r in self.rows
        ):
            raise ValueError("Use rectangular rows and a one-based highlight_row inside the table")
        return self


class AtomicContent(StrictModel):
    title: Copy
    kicker: Copy | None = None
    subtitle: Copy | None = None
    number: Copy | None = None
    image: FileName | None = None
    items: list[Item] | None = Field(None, min_length=1, max_length=10)
    axes: Axes | None = None
    unit: Copy | None = None
    charts: list[Series] | None = Field(None, min_length=1, max_length=4)
    table: Table | None = None


class Slot(StrictModel):
    kind: Literal["text", "image", "list", "number", "index"]
    required: bool = True
    max_chars: int | None = None
    min_count: int | None = None
    max_count: int | None = None


class AtomicLayout(StrictModel):
    key: str
    name: str
    group: Group
    role: Role
    tags: list[str]
    guidance: str
    slots: dict[str, Slot]


def copy(n, optional=False):
    return Slot(kind="text", required=not optional, max_chars=n)


def many(a, b):
    return Slot(kind="list", min_count=a, max_count=b)


def items(lo, hi, title, body=None):
    out = {"items": many(lo, hi), "items[].heading": copy(title)}
    if body:
        out["items[].body"] = copy(body)
    return out


def charts(n):
    return {
        "unit": copy(6),
        "charts": many(n, n),
        "charts[].heading": copy(14),
        "charts[].points": many(2, 5),
        "charts[].points[].label": copy(6),
        "charts[].points[].value": Slot(kind="number", max_chars=6),
    }


def spec(key, name, group, role, tags, guide, title, **other):
    return AtomicLayout(
        key=key,
        name=name,
        group=group,
        role=role,
        tags=tags.split(),
        guidance=guide,
        slots={"title": copy(title), **other},
    )


LAYOUTS = {
    s.key: s
    for s in [
        spec(
            "cover",
            "封面",
            "structure",
            "cover",
            "开场 主题 汇报 提案 opening",
            "名称与一句范围说明。可加单张主图。",
            18,
            subtitle=copy(34),
            kicker=copy(20, True),
            image=Slot(kind="image", required=False),
        ),
        spec(
            "agenda",
            "目录",
            "structure",
            "agenda",
            "提纲 议程 导航 index",
            "并列 2 至 5 个章节名，按讲述顺序排列。",
            10,
            **items(2, 5, 16),
        ),
        spec(
            "divider",
            "章节过渡",
            "structure",
            "statement",
            "章节 分隔 转场 section",
            "用一个章节编号和一个标题切换话题。",
            16,
            number=copy(3),
            image=Slot(kind="image", required=False),
            subtitle=copy(32, True),
        ),
        spec(
            "closing",
            "结尾",
            "structure",
            "closing",
            "行动 决策 结束 总结 next",
            "标题给出行动，副标题说明责任或期限。可附横幅照片。",
            20,
            subtitle=copy(36),
            image=Slot(kind="image", required=False),
        ),
        spec(
            "quote",
            "大字金句",
            "story",
            "statement",
            "观点 引言 结论 claim",
            "一句可以独立理解的话。副标题可放出处。",
            32,
            subtitle=copy(36, True),
        ),
        spec(
            "split",
            "左文右图",
            "story",
            "case",
            "现场 特写 案例 图文 照片 photo",
            "左侧写判断及证据，右侧放可裁切照片。",
            18,
            subtitle=copy(65),
            image=Slot(kind="image"),
            kicker=copy(18, True),
        ),
        spec(
            "cards",
            "三栏卡片",
            "story",
            "statement",
            "三点 并列 要点 优势 pillars",
            "三个同等重要的主张，分别用一个短标题和一段解释。",
            24,
            **items(3, 3, 10, 40),
        ),
        spec(
            "focus",
            "一个重点与三个支撑",
            "story",
            "conclusion",
            "论据 归纳 重点 支撑 evidence",
            "副标题放核心判断，右侧列出三项证据。",
            22,
            subtitle=copy(22),
            **items(3, 3, 12, 30),
        ),
        spec(
            "compare",
            "左右对比",
            "logic",
            "comparison",
            "对比 方案 取舍 前后 comparison",
            "用同一口径比较两种方案或两个阶段。",
            24,
            **items(2, 2, 12, 54),
        ),
        spec(
            "steps",
            "横向步骤与时间轴",
            "logic",
            "process",
            "步骤 交接 流程 时间轴 顺序 sequence timeline",
            "三至四个有先后顺序的节点，时间可写在节点标题中。",
            24,
            **items(3, 4, 9, 28),
        ),
        spec(
            "matrix",
            "四象限矩阵",
            "logic",
            "comparison",
            "象限 优先级 分类 矩阵 quadrant",
            "两列两行各有标签，四项按从左到右、先上后下填入。",
            23,
            **{
                "axes.columns": many(2, 2),
                "axes.rows": many(2, 2),
                "axes.columns[]": copy(8),
                "axes.rows[]": copy(6),
            },
            **items(4, 4, 12, 18),
        ),
        spec(
            "kpi",
            "KPI 大数字卡",
            "data",
            "metrics",
            "指标 看板 业绩 目标 数字 metrics",
            "一至三个读数，value 带单位，body 写周期或口径。",
            24,
            **items(1, 3, 10, 22),
            **{"items[].value": copy(9)},
        ),
        spec(
            "chart",
            "左图右解读",
            "data",
            "chart",
            "构成 分布 原因 解读 条形图 时间序列 分类排名 ranking",
            "左侧绘制一组数值，右侧用副标题解释差异。",
            23,
            subtitle=copy(48),
            **charts(1),
        ),
        spec(
            "dual",
            "双图对比",
            "data",
            "chart",
            "双图 可加总 分组 同比 跨期 同尺度 paired",
            "左右两组条形同单位、同顺序、共用零点与最大值。",
            23,
            **charts(2),
        ),
        spec(
            "table",
            "高亮表格",
            "data",
            "comparison",
            "表格 清单 核对 明细 报价 table",
            "首行为列名，highlight_row 指定需强调的数据行，从 1 开始。",
            23,
            **{
                "unit": copy(6, True),
                "table.headers": many(3, 5),
                "table.headers[]": copy(8),
                "table.rows": many(2, 6),
                "table.rows[][]": copy(9),
                "table.highlight_row": Slot(kind="index"),
            },
        ),
    ]
}


class SlotIssue(StrictModel):
    path: str
    reason: str
    actual: int | None = None
    limit: int | None = None


def check(spec: AtomicLayout, content: AtomicContent):
    problems = []
    fields = spec.slots

    def visit(value, key, path):
        slot = fields.get(key)
        if isinstance(value, dict):
            for name, part in value.items():
                sub = key + "." + name if key else name
                visit(part, sub, path + "." + name if path else name)
            return
        if value is None:
            # Missing required leaves under absent objects, e.g. axes and table.
            if (slot and slot.required) or any(
                k.startswith(key + ".") and s.required for k, s in fields.items()
            ):
                problems.append(SlotIssue(path=path, reason="required"))
            return
        if isinstance(value, list) and (slot or key + "[]" in fields):
            if slot and not slot.min_count <= len(value) <= slot.max_count:
                problems.append(
                    SlotIssue(
                        path=path,
                        reason="count",
                        actual=len(value),
                        limit=slot.min_count if len(value) < slot.min_count else slot.max_count,
                    )
                )
            for i, v in enumerate(value):
                visit(v, key + "[]", f"{path}[{i}]")
            return
        if slot is None:
            problems.append(SlotIssue(path=path, reason="unsupported"))
            return
        if slot.kind == "image" and not value.lower().endswith((".png", ".jpg", ".jpeg")):
            problems.append(SlotIssue(path=path, reason="expected_png_or_jpeg"))
        if slot.max_chars:
            text = str(value).removesuffix(".0") if slot.kind == "number" else value
            if len(text) > slot.max_chars:
                problems.append(
                    SlotIssue(path=path, reason="max_chars", actual=len(text), limit=slot.max_chars)
                )
            if any(c in text for c in "\r\n\t"):
                problems.append(SlotIssue(path=path, reason="single_paragraph"))

    visit(content.model_dump(mode="json"), "", "")
    if "charts" in fields and content.charts:
        labels = [[p.label for p in s.points] for s in content.charts]
        if any(len(set(ls)) != len(ls) for ls in labels):
            problems.append(SlotIssue(path="charts", reason="duplicate_labels"))
        if labels[1:] and labels[0] != labels[1]:
            problems.append(SlotIssue(path="charts", reason="align_categories_in_same_order"))
        if not any(p.value for s in content.charts for p in s.points):
            problems.append(SlotIssue(path="charts", reason="positive_peak_required"))
    return problems


class Lookup(StrictModel):
    content: AtomicContent | None = None
    group: Group | None = None
    tags: list[str] = Field(default_factory=list, max_length=12)
    layout: str | None = Field(default=None, max_length=48)
    limit: int = Field(default=5, ge=1, le=15)


class Matches(StrictModel):
    candidates: list[AtomicLayout]
    matched_tags: dict[str, list[str]]
    rejected: dict[str, list[SlotIssue]]


def find_atomic_layouts(root: Path, request: Lookup) -> Matches:
    """Find compatible single-page components by content, group and scenario tags. No theme required. Use a layout key to diagnose individual slots. limit=15 lists the MVP set."""
    if request.layout is not None and request.layout not in LAYOUTS:
        raise ValueError(f"Unknown atomic layout. Choose from {', '.join(LAYOUTS)}")
    terms = {t.strip().casefold() for t in request.tags if t.strip()}
    matches, rejected = {}, {}
    for key, layout in LAYOUTS.items():
        if (
            request.layout
            and key != request.layout
            or request.group
            and layout.group != request.group
        ):
            continue
        hit = sorted(terms.intersection(x.casefold() for x in [layout.name, key, *layout.tags]))
        if terms and not hit:
            continue
        failures = check(layout, request.content) if request.content else []
        if failures:
            rejected[key] = failures
        else:
            matches[key] = hit
    keys = sorted(matches, key=lambda k: -len(matches[k]))[: request.limit]
    # Keep normal prompt responses small. Detailed diagnostics are available by key.
    nearest = sorted(rejected, key=lambda k: len(rejected[k]))[: request.limit]
    return Matches(
        candidates=[LAYOUTS[k].model_copy(deep=True) for k in keys],
        matched_tags={k: matches[k] for k in keys},
        rejected={} if keys else {k: rejected[k] for k in nearest},
    )
