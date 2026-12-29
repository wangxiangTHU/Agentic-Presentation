"""Content decisions shared by planning and rendering. No sample text or color preferences."""

import re
from pathlib import Path

from pydantic import Field

from agentic_presentation.schemas import PagePlan, StrictModel

from . import open_design, sectors
from .academy import AcademicPage, underlays
from .atomic import H, W
from .atomic_catalog import LAYOUTS, AtomicContent, check
from .composition import em
from .editorial import paired


class AdviceRequest(sectors.Context):
    source_note: str | None = Field(None, max_length=48, min_length=1)
    layout: str
    content: AtomicContent
    tags: list[str] = Field(default_factory=list, max_length=12)
    direction: open_design.Direction = "auto"
    image_ratio: float | None = Field(None, gt=0)


class Advice(StrictModel):
    rule_ids: list[str] = Field(default_factory=list)
    goal: str
    candidates: list[str]
    references: list[str]
    avoid: str
    alternatives: dict[str, str] = Field(default_factory=dict)


def guide(key, c, tags=(), ratio=None):
    """Explain why the same payload can be shown in different ways."""

    def choice(goal, options, refs, avoid):
        return Advice(
            goal=goal,
            candidates=options.split(),
            references=["edu" + s for s in refs.split()],
            avoid=avoid,
        )

    if key in ("cover", "closing", "split"):
        if not c.image:
            return choice(
                "题目先行，副标题靠近主标题",
                "type-first quiet-center",
                "03 05 07",
                "没有照片时保留留白，省去占位图",
            )
        wide = ratio is not None and ratio >= 1.45
        if key != "split" and wide and len(c.title) <= 15:
            return choice(
                "横图保留场景，标题放在独立文字区",
                "panorama facing",
                "06 12 13 17",
                "文字避开照片主体",
            )
        return choice(
            "图片与文字分区，给长文留下完整行宽",
            "facing inset-photo",
            "02 04 08 11 14 15 16 18",
            "避免为塞入图片而压缩正文",
        )
    if key == "divider":
        if c.image:
            return choice(
                "章节照片与编号分区",
                "chapter-photo standard",
                "02 04 06 08 09 12",
                "编号不压在复杂图像上",
            )
        return choice(
            "重复章节的编号与标题沿用同一基线",
            "chapter-field chapter-type",
            "03 05 15 19",
            "分隔页不堆叠正文导航",
        )
    if key == "agenda":
        return choice(
            "章节编号与分隔页保持相同阅读顺序",
            "index-rows standard",
            "03 05 07",
            "目录项不使用正文层级",
        )
    if key == "steps":
        timed = (
            any(re.search(r"\d+[:：年月日时]|^Q[1-4]", r.heading) for r in c.items)
            or "时间轴" in tags
        )
        dense = max(sum(map(em, r.body)) for r in c.items) > 19 or len(c.items) > 3
        if dense:
            return choice(
                "长步骤纵向排列，每一行对齐编号、动作和说明",
                "flow-rows flow-spine",
                "07 12",
                "避免用窄栏承载长段落",
            )
        if timed:
            return choice(
                "有时间节点，沿同一条轴呈现顺序",
                "flow-rail flow-columns",
                "03 05 06",
                "节点仅表示先后，不暗示时距",
            )
        return choice(
            "连续动作按顺序编号，说明紧随动词",
            "flow-columns flow-rows",
            "02 11 15 18",
            "不将并列观点误画成流程",
        )
    if key == "chart":
        pts = c.charts[0].points
        times = all(
            re.search(
                r"\d+\s*(?:[月年时日季点:：–-]|Q)|^Q[1-4]|^(?:19|20)\d{2}$", p.label, re.IGNORECASE
            )
            for p in pts
        )
        if times or "时间序列" in tags:
            return choice(
                "时间从左到右，共用零基线，突出峰值",
                "periods bars-note",
                "04 10 11 14",
                "只标原始数值，不把非占比数据换算成百分比",
            )
        return choice(
            "类别标签左对齐，条长按相同尺度编码",
            "bars-note bars-above",
            "05 08 12",
            "不在每个数据点上重复装饰",
        )
    if key == "kpi":
        if paired(c):
            return choice(
                "同单位数据并列，其他单位另作背景说明",
                "metric-pair metric-row",
                "06 10 11",
                "避免不同单位共享数轴或同等强调",
            )
        return choice(
            "指标值共用基线，名称和口径各占一行", "metric-row standard", "04 06", "不把独立指标相加"
        )
    if key == "cards":
        return choice(
            "等权观点共用同一标题基线",
            "plain-columns standard",
            "02 06 16",
            "并列关系不添加流程箭头",
        )
    if key == "compare":
        return choice("两侧沿同一基线比较事实", "parallel standard", "05 07 09", "不预设方案优劣")
    return choice(
        *{
            "matrix": (
                "按两个维度定位四组内容",
                "standard matrix-lines",
                "04 06 11",
                "保留行列维度和顺序",
            ),
            "table": (
                "仅强调指定的关键行",
                "table-ink standard",
                "03 04 12",
                "不要压缩列标题或隐去单位",
            ),
            "dual": (
                "两图共用单位、类别和最大值",
                "standard dual-note",
                "08 10 14",
                "禁止独立缩放两张图误导比较",
            ),
            "focus": (
                "先突出判断，再按顺序列出依据",
                "standard focus-lines",
                "01 13 19",
                "不让辅助论据抢过判断",
            ),
            "quote": (
                "一句话作为视觉中心",
                "type-first quiet-center",
                "03 06 09",
                "引文和出处保持层级差",
            ),
        }[key]
    )


def get_composition_advice(root: Path, request: AdviceRequest) -> Advice:
    """Get color-independent layout guidance before rendering. Use an atomic layout key and valid content slots. Optional image_ratio is width / height."""
    if request.layout not in LAYOUTS:
        raise ValueError("Unknown layout")
    issues = check(LAYOUTS[request.layout], request.content)
    if issues:
        raise ValueError(f"{issues[0].path} {issues[0].reason}")
    args = (request.layout, request.content, request.tags, request.image_ratio)
    advice = open_design.describe(guide(*args), *args, request.direction)
    sectors.advise(
        advice, request.layout, request.content, request, request.image_ratio, request.tags
    )
    if request.direction in {"annual", "auto"}:
        from .automatic import RawPage
        from .finance import options
        from .press.brief import candidates

        row = RawPage(content=request.content, tags=request.tags, source_note=request.source_note)
        advice.alternatives.update(
            candidates(request.layout, row, next(iter(advice.rule_ids), None), request)
        )
        advice.alternatives.update(
            options(request.layout, row, next(iter(advice.rule_ids), None), request)
        )
    return advice


class Sheet(AcademicPage):
    def hero(self, mode):
        t, c, m = self.t, self.c, self.m
        if mode == "panorama":
            self.image(0, 0, W, 4.12)
            self.text("kicker", c.kicker, m, 4.5, self.w, 0.43, 15, ink=t.accent, bold=True)
            self.title(m, 5 if c.kicker else 4.63, self.w, 1.11, 49, ink=t.foreground)
            self.text(
                "subtitle",
                c.subtitle,
                m,
                6.16 if c.kicker else 5.98,
                self.w,
                0.71,
                20,
                ink=t.secondary,
            )
        elif mode in {"facing", "inset-photo"}:
            inset = mode == "inset-photo"
            gap = 0.55 if inset else 0
            seam = W * (0.515 if len(c.title) > 12 else 0.47)
            self.image(seam, gap, W - seam - gap, H - 2 * gap)
            w = seam - m - 0.48
            self.text("kicker", c.kicker, m, 0.83, w, 0.56, t.label_pt, ink=t.accent, bold=True)
            self.title(
                m, 1.78, w, 2.21, t.display_pt if len(c.title) <= 9 else t.heading_pt + 7, lines=2
            )
            self.text("subtitle", c.subtitle, m, 4.29, w, 2.32, t.body_pt, ink=t.secondary, lines=6)
        else:
            align = "left" if mode == "type-first" else "center"
            self.text(
                "kicker",
                c.kicker,
                m,
                1.35,
                self.w,
                0.51,
                t.label_pt,
                ink=t.accent,
                bold=True,
                align=align,
            )
            self.title(m, 2.07, self.w, 2.25, t.display_pt + 7, lines=2, align=align)
            self.text(
                "subtitle",
                c.subtitle,
                m,
                4.71,
                self.w,
                1.53,
                t.body_pt + 2,
                ink=t.secondary,
                lines=3,
                align=align,
            )

    def chapter_type(self, mode):
        t, c, m = self.t, self.c, self.m
        surface = mode == "chapter-field"
        if surface:
            self.bg = t.accent
        if mode == "chapter-photo":
            self.image(7.45, 0, W - 7.45, H)
            self.text("number", c.number, m, 1.15, 5.82, 1.59, 73, ink=t.accent, face=t.number_font)
            self.title(m, 2.85, 5.95, 1.72, 41, lines=2)
            self.text("subtitle", c.subtitle, m, 4.86, 5.82, 1.69, 19, ink=t.secondary, lines=3)
            return
        primary = t.on_accent if surface else t.foreground
        secondary = t.on_accent if surface else t.secondary
        self.text(
            "number",
            c.number,
            m,
            2.19,
            3.62,
            2.9,
            129,
            ink=t.on_accent if surface else t.accent,
            face=t.number_font if c.number.isascii() else t.title_font,
        )
        self.title(4.93, 2.27, W - m - 4.93, 1.66, 48, lines=2, ink=primary)
        self.text(
            "subtitle", c.subtitle, 4.93, 4.19, W - m - 4.93, 1.54, 20, lines=3, ink=secondary
        )

    def index_rows(self):
        t, c, m = self.t, self.c, self.m
        n = len(c.items)
        pitch = min(1.92, 5.79 / n)
        start = (H - pitch * n) / 2 + 0.23
        self.title(m, start - 0.29, 3.73, 1.66, 42, lines=2)
        for j, item in enumerate(c.items):
            y = start + j * pitch
            self.paint(4.93, y - 0.07, W - m - 4.93, 0.012, t.neutral_bar)
            self.text(
                f"order{j}",
                f"{j + 1:02}",
                4.93,
                y + 0.19,
                1,
                0.7,
                27,
                face=t.number_font,
                ink=t.accent,
            )
            self.text(f"item{j}", item.heading, 6.18, y + 0.17, W - m - 6.18, 0.82, 32, bold=True)

    def periods(self):
        t, c, m = self.t, self.c, self.m
        self.top()
        series = c.charts[0]
        self.text(
            "caption",
            series.heading + "（" + c.unit + "）",
            m,
            1.91,
            7.12,
            0.5,
            t.label_pt + 1,
            ink=t.secondary,
        )
        pts = series.points
        top = max(p.value for p in pts)
        span = self.w * 0.56
        column = span / len(pts)
        baseline = 5.97
        self.paint(m, baseline, span, 0.013, t.neutral_bar)
        for i, item in enumerate(pts):
            x = m + i * column
            height = 2.7 * item.value / top
            if height:
                self.paint(
                    x + 0.225 * column,
                    baseline - height,
                    column * 0.55,
                    height,
                    t.accent if item.value == top else t.neutral_bar,
                )
            self.text(
                f"v{i}",
                str(item.value).removesuffix(".0"),
                x,
                baseline - height - 0.65,
                column,
                0.61,
                25,
                face=t.number_font,
                bold=True,
                align="center",
                ink=t.accent if item.value == top else t.foreground,
            )
            self.text(
                f"l{i}",
                item.label,
                x,
                baseline + 0.17,
                column,
                0.54,
                16,
                align="center",
                ink=t.secondary,
            )
        left = m + span + 0.76
        self.text(
            "subtitle",
            c.subtitle,
            left,
            2.86,
            W - m - left,
            3.36,
            22,
            ink=t.foreground,
            lines=7,
            face=t.title_font,
        )

    def measures(self, mode):
        c, t, m = self.c, self.t, self.m
        self.top()
        n = len(c.items)
        pair = mode == "metric-pair"
        weights = [0.385, 0.385, 0.23] if pair else [1 / n] * n
        x = m
        for i, (item, weight) in enumerate(zip(c.items, weights, strict=True)):
            gap = 0.28 if i < n - 1 else 0
            w = self.w * weight - gap
            support = pair and i == 2
            self.paint(x, 2.3, w, 0.014, t.neutral_bar)
            self.text(f"h{i}", item.heading, x, 2.65, w, 0.62, 18, ink=t.secondary)
            self.text(
                f"v{i}",
                item.value,
                x,
                3.76 if support else 3.37,
                w,
                1.24 if support else 1.63,
                34 if support else 64,
                ink=t.secondary if support else t.accent if i == 1 and pair else t.foreground,
                face=t.number_font if item.value.isascii() else t.title_font,
                bold=True,
            )
            self.text(f"b{i}", item.body, x, 5.26, w, 1.41, 17, ink=t.secondary, lines=3)
            x += self.w * weight
        values = [l for l in self.layers if l["id"].startswith("v")]
        shared = min(l["size"] for l in values[: 2 if pair else n])
        for layer in values[: 2 if pair else n]:
            layer["size"] = shared

    def columns_text(self):
        t, m = self.t, self.m
        self.top()
        n = len(self.c.items)
        gap = 0.5
        w = (self.w - gap * (n - 1)) / n
        for i, item in enumerate(self.c.items):
            x = m + i * (w + gap)
            self.paint(x, 2.32, w, 0.02, t.neutral_bar)
            self.text(f"h{i}", item.heading, x, 2.78, w, 0.86, 24, bold=True, ink=t.accent, lines=2)
            self.text(f"b{i}", item.body, x, 3.91, w, 2.49, 19, ink=t.foreground, lines=6)

    def project(self, key, mode):
        if mode in {"panorama", "facing", "inset-photo", "type-first", "quiet-center"}:
            self.hero(mode)
        elif mode.startswith("chapter-"):
            self.chapter_type(mode)
        elif mode == "index-rows":
            self.index_rows()
        elif mode == "periods":
            self.periods()
        elif mode == "bars-note":
            self.analysis("rule")
        elif mode == "bars-above":
            self.graph()
            subtitle = self.layers.pop()
            subtitle.update(
                x=self.m,
                y=1.73,
                width=self.w,
                height=0.96,
                size=18,
                bold=False,
                color=self.t.secondary,
            )
            self.layers.append(subtitle)
            for layer in self.layers:
                if layer["kind"] == "bar":
                    layer.update(
                        width=self.w,
                        y=3.52 + (layer["y"] - 2.72) * 0.75,
                        height=layer["height"] * 0.75,
                    )
                elif layer["id"] == "caption0":
                    layer.update(y=2.93, width=self.w)
        elif mode == "flow-rail":
            self.series("steps", {"nav": "tabs"})
        elif mode.startswith("flow-"):
            self.process(mode[5:])
        elif mode.startswith("metric-"):
            self.measures(mode)
        elif mode in {"parallel", "plain-columns"}:
            self.columns_text()
        elif mode == "table-ink":
            self.table()
            selected = self.c.table.highlight_row
            for layer in self.layers:
                if layer["id"] == f"row{selected}":
                    layer["fill"] = self.t.surface
                if layer["id"].startswith(f"r{selected}c"):
                    layer["color"] = self.t.accent
        elif mode in {"focus-lines", "matrix-lines", "dual-note"}:
            getattr(self, key)()
            if key == "matrix":
                for layer in self.layers:
                    if layer["id"].startswith("cell"):
                        layer.update(height=0.02, fill=self.t.neutral_bar, radius=0)
            if key == "focus":
                self.paint(self.m, 2.39, 1.14, 0.034, self.t.accent)
            if key == "dual":
                self.paint(W / 2, 1.99, 0.012, 4.37, self.t.neutral_bar)
        else:
            raise ValueError(f"Unknown composition {mode}")


def compile_choice(key, row, mode, t):
    sheet = Sheet(row.content, t, row.placement, row.subject)
    sheet.project(key, mode)
    if row.source_note:
        image = next((l for l in sheet.layers if l["kind"] == "image"), None)
        w = sheet.w
        if image and image["y"] + image["height"] > 6.92:
            w = image["x"] - sheet.m - 0.3
        sheet.text(
            "source",
            row.source_note,
            sheet.m,
            6.94,
            w,
            0.39,
            13,
            ink=t.secondary if sheet.bg == t.background else t.on_accent,
        )
    underlays(sheet.layers)
    return PagePlan(
        slide_id=row.slide_id,
        title=row.content.title,
        purpose=row.purpose,
        role=LAYOUTS[key].role,
        content=sheet.values,
        canvas={"background": sheet.bg, "layers": sheet.layers},
        evidence=row.evidence,
        source_claim_ids=row.source_claim_ids,
    )


def reading_order(browser, slide, trial):
    # Coordinates are measured in Chromium after font substitution and wrapping.
    bounds = browser.evaluate("""() => [...document.querySelectorAll('div')].flatMap(el=>{
        if(!el.textContent.trim())return [];
        const r=document.createRange(),walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);
        const boxes=[],lines=[];
        let node;
        while((node=walker.nextNode())){
            r.selectNodeContents(node);
            for(const b of r.getClientRects()){
                if(!b.width||!b.height)continue;
                boxes.push(b);
                const line=lines.find(v=>Math.min(v.bottom,b.bottom)-Math.max(v.top,b.top)>0.5*Math.min(b.height,v.bottom-v.top));
                if(line){line.top=Math.min(line.top,b.top);line.bottom=Math.max(line.bottom,b.bottom)}
                else lines.push({top:b.top,bottom:b.bottom});
            }
        }
        if(!boxes.length)return [];
        return [{id:el.id,left:Math.min(...boxes.map(b=>b.x)),right:Math.max(...boxes.map(b=>b.right)),
            top:Math.min(...boxes.map(b=>b.top)),bottom:Math.max(...boxes.map(b=>b.bottom)),lines:lines.length,
            area:boxes.reduce((a,b)=>a+b.width*b.height,0)}];
    })""")
    title = next((b for b in bounds if b["id"] == "title"), None)
    if not title:
        return 0
    visible = [
        e
        for e in slide.elements
        if e.type == "text" and e.id not in {"source", "folio"} and not e.id.startswith("nav")
    ]
    body = [e.font_size for e in visible if e.id != "title" and len(e.text) > 8]
    title_size = next(e.font_size for e in visible if e.id == "title")
    text_load = sum(b["area"] for b in bounds) / (slide.width * slide.height * 96**2)
    crowding = 0
    for i, a in enumerate(bounds):
        for b in bounds[i + 1 :]:
            cross = min(a["right"], b["right"]) - max(a["left"], b["left"])
            gap = max(b["top"] - a["bottom"], a["top"] - b["bottom"])
            if cross > 12 and gap < 7:
                crowding += 1
    size_count = len({round(e.font_size) for e in visible})
    hierarchy = title_size / max(body) if body else None
    penalty = min(12, crowding * 3) + max(0, size_count - 4) * 2
    if title["lines"] > 2:
        penalty += 7
    if hierarchy is not None and hierarchy < 1.22 and trial.layout not in {"kpi", "quote"}:
        penalty += 5
    if text_load > 0.32:
        penalty += min(12, (text_load - 0.32) * 80)
    if body and min(body) < 15:
        penalty += 3
    trial.metrics = {
        "lines_in_title": title["lines"],
        "text_area": round(text_load, 3),
        "tight_pairs": crowding,
        "type_sizes": size_count,
        "title_left": round(title["left"] / 96, 3),
        "title_top": round(title["top"] / 96, 3),
        "title_pt": title_size,
        "penalty": round(penalty, 2),
    }
    if penalty:
        trial.reasons.append(
            f"实测排版扣分 {penalty:.1f}，{crowding} 处文字间距偏小，{size_count} 种字号"
        )
    return penalty
