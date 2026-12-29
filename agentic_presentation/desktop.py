"""Optional desktop front end. Uses the same API as the CLI, never edits an existing deck."""

import base64
import json
import queue
import shutil
import threading
import tkinter as tk
from io import BytesIO
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from PIL import Image, ImageTk

from . import annual
from .auto import compare, generate, switch
from .outline import parse_outline
from .references import catalog, ingest
from .tools import sectors
from .tools.artboard import PROFILES
from .tools.automatic import Story, inputs
from .tools.design_grammar import guide
from .tools.guidebook import INDUSTRIES, PURPOSES
from .tools.open_design import DIRECTIONS, LABELS, describe
from .tools.workspace import safe_child

PAPER = "#F3F5F4"
INK = "#112A2A"
SUB = "#465D63"
BLUE = "#006454"
FACE = "Microsoft YaHei"
THEMES = {
    "沿用大纲或中性": None,
    "中性黑白": "ink",
    "跟随正文图片": "auto",
    "咨询蓝": "cobalt",
    "暖纸": "paper",
    "朱红": "vermilion",
    "科技": "tech",
    "深色": "stage",
    "杂志": "magazine",
    "商务": "consulting",
}
MODES = {
    **{"evidence-" + key: value for key, value in sectors.LABELS.items()},
    **LABELS,
    "panorama": "全景横图",
    "facing": "左右对开",
    "inset-photo": "图文留边",
    "type-first": "标题左对齐",
    "quiet-center": "中轴标题",
    "chapter-type": "章节编号",
    "chapter-field": "反白章节",
    "chapter-photo": "章节配图",
    "index-rows": "纵向目录",
    "periods": "时间柱图",
    "bars-note": "分类条形图",
    "bars-above": "图上解读",
    "metric-pair": "同单位对比",
    "metric-row": "并列指标",
    "plain-columns": "等权分栏",
    "parallel": "双栏对照",
    "flow-rows": "逐行步骤",
    "flow-spine": "纵向步骤",
    "flow-rail": "时间轴",
    "flow-columns": "横向步骤",
    "table-ink": "单行高亮",
    "matrix-lines": "四象限",
    "dual-note": "同尺度双图",
    "focus-lines": "观点与论据",
    "bleed-left": "全幅图 · 文字靠左",
    "bleed-right": "全幅图 · 文字靠右",
    "bleed-bottom": "全幅图 · 文字靠下",
    "spread-left": "左图右文",
    "spread-right": "左文右图",
    "tally": "等量刻度图",
    "pair": "同单位指标对照",
    "poster": "海报构图",
    "report": "简报构图",
    "folio": "书页构图",
    "standard": "常规版式",
    "reverse": "反白版式",
}
START = """# 项目提案
本周要解决的一个问题

# 需要验证的假设
写下判断和支持它的依据。

# 下一步
列出负责人和时间。"""


class Studio:
    def label(self, where, text, size=10, bold=False, **kw):
        return tk.Label(
            where,
            text=text,
            font=(FACE, size, "bold" if bold else "normal"),
            fg=kw.pop("fg", INK),
            bg=PAPER,
            **kw,
        )

    def button(self, where, text, fn, primary=False):
        return tk.Button(
            where,
            text=text,
            command=fn,
            font=(FACE, 10, "bold" if primary else "normal"),
            relief="flat",
            bd=0,
            padx=13,
            pady=6,
            cursor="hand2",
            bg=BLUE if primary else "#E1E5E7",
            fg="white" if primary else INK,
            activebackground="#CCD6ED",
        )

    def __init__(self, window, home):
        self.window = window
        self.home = Path(home).resolve()
        self.assets = self.home
        self.events = queue.Queue()
        self.running = False
        self.path = None
        self.position = 0
        self.photo = None
        self.editable = []
        window.title("AutoLayout 13    /    设计工作室")
        window.configure(bg=PAPER)
        window.geometry("1160x770")
        window.minsize(940, 650)
        header = tk.Frame(window, bg=PAPER)
        header.pack(fill="x", padx=24, pady=(16, 13))
        self.label(header, "AutoLayout", 18, True, fg=BLUE).pack(side="left")
        self.label(header, "   13    /    设计工作室", 11, fg=SUB).pack(side="left")
        self.export = self.button(header, "另存为 PPTX", self.save)
        self.export.pack(side="right")
        from .library_ui import open_library
        self.button(header,"蒸馏模板",lambda: open_library(self.window)).pack(side="right",padx=8)
        self.export["state"] = "disabled"
        frame = tk.Frame(window, bg=PAPER)
        frame.pack(fill="both", expand=True, padx=24)
        left = tk.Frame(frame, bg=PAPER, width=360)
        left.pack(side="left", fill="y", padx=(0, 22))
        left.pack_propagate(False)
        tools = tk.Frame(left, bg=PAPER)
        tools.pack(fill="x", pady=(0, 10))
        for name, fn in [
            ("打开大纲", self.open),
            ("图片目录", self.directory),
            ("示例 ▾", self.samples_menu),
            ("写法", self.help),
        ]:
            b = self.button(tools, name, fn)
            b.pack(side="left", padx=(0, 6))
            self.editable.append(b)
        self.bank = self.home / "runs" / "library.json"
        stylebar = tk.Frame(left, bg=PAPER)
        stylebar.pack(fill="x", pady=(0, 7))
        self.label(stylebar, "构图  ", 10, True).pack(side="left")
        self.styles = ttk.Combobox(stylebar, state="readonly", font=(FACE, 10))
        self.styles.pack(side="left", fill="x", expand=True, ipady=4)
        self.styles.bind("<<ComboboxSelected>>", self.browse_styles)
        self.load_library()
        directionbar = tk.Frame(left, bg=PAPER)
        directionbar.pack(fill="x", pady=(0, 7))
        self.label(directionbar, "表达  ", 10, True).pack(side="left")
        self.direction = ttk.Combobox(
            directionbar, values=list(DIRECTIONS), state="readonly", font=(FACE, 10)
        )
        self.direction.current(0)
        self.classic = tk.BooleanVar(value=False)
        version = tk.Checkbutton(
            directionbar,
            text="沿用 v6",
            bg=PAPER,
            fg=SUB,
            font=(FACE, 10),
            variable=self.classic,
            command=self.plan,
        )
        version.pack(side="right", padx=(6, 0))
        self.editable.append(version)
        self.versions = {}
        self.version = tk.StringVar(value="")
        quick = self.button(header, "三版同看", lambda: self.start(batch=True))
        quick.pack(side="right", padx=(0, 8))
        self.editable.append(quick)
        self.direction.pack(side="left", fill="x", expand=True, ipady=4)
        self.direction.bind("<<ComboboxSelected>>", lambda event: self.plan())
        self.accent = None
        self.advice = []
        self.example_pos = 0
        for name, fn in [("导入参考图", self.import_refs), ("学术示例", self.example_academic)]:
            b = self.button(header, name, fn)
            b.pack(side="right", padx=(0, 8))
            self.editable.append(b)
        fields = tk.Frame(left, bg=PAPER)
        fields.pack(fill="x", pady=(0, 7))
        self.label(fields, "场景  ", 10, True).pack(side="left")
        self.context_boxes = {}
        for field, options, label in [
            ("industry", INDUSTRIES, "行业"),
            ("occasion", PURPOSES, "用途"),
        ]:
            box = ttk.Combobox(
                fields,
                values=["沿用" + label, *[v.name for v in options.values()]],
                state="readonly",
                width=12,
                font=(FACE, 10),
            )
            box.current(0)
            box.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 3))
            box.bind("<<ComboboxSelected>>", lambda event: self.plan())
            self.context_boxes[field] = (box, list(options))
        self.folder = self.label(left, "", 9, fg=SUB, anchor="w")
        self.folder.pack(fill="x", pady=(0, 8))
        self.input = ScrolledText(
            left,
            font=(FACE, 11),
            wrap="word",
            bg="white",
            fg=INK,
            padx=12,
            pady=10,
            insertbackground=BLUE,
            bd=0,
            undo=True,
            spacing3=4,
            width=32,
            height=8,
        )
        self.input.pack(fill="both", expand=True)
        bar = tk.Frame(left, bg=PAPER)
        bar.pack(fill="x", pady=(12, 16))
        colorbar = tk.Frame(left, bg=PAPER)
        colorbar.pack(before=self.input, fill="x", pady=(0, 8))
        self.label(colorbar, "配色  ", 10, True).pack(side="left")
        self.select = ttk.Combobox(
            colorbar, values=list(THEMES), state="readonly", width=13, font=(FACE, 10)
        )
        self.select.current(0)
        self.select.pack(side="left", ipady=4)
        self.tint = self.button(colorbar, "选主色", self.pick)
        self.tint.pack(side="left", padx=(6, 3))
        self.reset = self.button(colorbar, "清除", lambda: self.set_color(None))
        self.reset.configure(padx=6)
        self.reset.pack(side="left")
        self.editable.extend([self.tint, self.reset])
        suggest = self.button(bar, "看排版思路", self.plan)
        suggest.pack(side="left")
        self.editable.append(suggest)
        self.submit = self.button(bar, "自动排版并生成", self.start, True)
        self.submit.pack(side="right")
        right = tk.Frame(frame, bg=PAPER)
        right.pack(side="left", fill="both", expand=True)
        nav = tk.Frame(right, bg=PAPER)
        nav.pack(fill="x", pady=(0, 8))
        self.caption = self.label(nav, "生成预览", 12, True)
        self.caption.pack(side="left")
        self.proof = self.button(nav, "整套预览", self.view_book)
        self.proof.pack(side="right", padx=(6, 0))
        self.proof["state"] = "disabled"
        self.swap = self.button(nav, "换版式", self.gallery)
        self.swap.pack(side="right", padx=(6, 0))
        self.swap["state"] = "disabled"
        self.button(nav, "下一页 →", lambda: self.move(1)).pack(side="right")
        self.button(nav, "← 上一页", lambda: self.move(-1)).pack(side="right", padx=6)
        self.theme_group = tk.Frame(right, bg=PAPER)
        for key, label in PROFILES.items():
            rb = tk.Radiobutton(
                self.theme_group,
                text=label,
                indicatoron=False,
                variable=self.version,
                value=key,
                command=self.load_version,
                font=(FACE, 10),
                bg=PAPER,
                selectcolor="#D8E6FC",
                relief="flat",
                padx=9,
                pady=5,
            )
            rb.pack(side="left", padx=(0, 5))
        self.button(self.theme_group, "对照页", self.review_page).pack(side="right")
        self.preview = tk.Canvas(right, bg="#E6E9E8", highlightthickness=0, width=360, height=180)
        self.preview.pack(fill="both", expand=True)
        self.preview.bind("<Configure>", lambda e: self.show())
        self.details = self.label(
            right, "", 10, anchor="nw", justify="left", height=4, fg=SUB, wraplength=535
        )
        self.details.pack(fill="x", pady=(12, 0))
        self.progress = ttk.Progressbar(right, mode="indeterminate")
        self.progress.pack(fill="x", pady=(4, 6))
        self.status = self.label(
            right, "编辑左侧内容，或打开自己的 Markdown、TXT、JSON 文件。", 10, anchor="w", height=2
        )
        self.status.pack(fill="x", pady=(0, 11))
        if (self.home / "samples" / "annual.txt").is_file():
            self.load_annual("annual_review")
        else:
            self.sample()
        window.after(120, self.poll)

    def load_library(self):
        self.choices = {"按页面内容选择": (None, None)}
        for r in catalog():
            self.choices[r["id"] + "   " + r["label"] + "  ·  " + r["tags"][0]] = (r["id"], None)
        if self.bank.is_file():
            records = json.loads(self.bank.read_text(encoding="utf8"))["records"]
            for r in records:
                if r.get("status") == "review":
                    name = "近似 " + r["match"] + "  ·  " + r["file"] + "  " + r["sha256"][:6]
                    self.choices[name] = (r["match"], r["stats"])
        self.styles.configure(values=list(self.choices))
        self.styles.current(0)

    def import_refs(self):
        names = filedialog.askopenfilenames(
            title="选择参考长图或单页", filetypes=[("图片", "*.jpg *.jpeg *.png")]
        )
        if not names:
            return
        try:
            from datetime import datetime
            from hashlib import file_digest

            changed = ingest(
                [Path(n) for n in names], self.bank, datetime.now().isoformat(timespec="seconds")
            )
            self.load_library()
            with open(names[0], "rb") as f:
                h = file_digest(f, "sha256").hexdigest()
            record = next(
                r
                for r in json.loads(self.bank.read_text(encoding="utf8"))["records"]
                if r["sha256"] == h
            )
            idx = next(
                i
                for i, (key, data) in enumerate(self.choices.values())
                if key == record["match"]
                and (data == record["stats"] if record["status"] == "review" else data is None)
            )
            self.styles.current(idx)
            self.browse_styles()
            self.status["text"] = f"本次新增 {changed} 张。仅参考构图，保留当前配色。"
        except (ValueError, OSError, KeyError, Image.DecompressionBombError) as exc:
            messagebox.showerror("导入失败", str(exc))

    def example_academic(self):
        path = self.home / "samples" / "academy.md"
        if not path.is_file():
            messagebox.showerror("读取失败", "未找到 samples/academy.md")
            return
        self.set_input(path.read_text(encoding="utf8"), path.parent)
        self.plan()

    def pick(self):
        color = colorchooser.askcolor(
            initialcolor=self.accent or "#166663", title="选择强调色", parent=self.window
        )[1]
        if color:
            self.set_color(color.upper())

    def set_color(self, color):
        self.accent = color
        rgb = bytes.fromhex(color[1:]) if color else (225, 229, 231)
        light = sum(a * b for a, b in zip(rgb, (0.21, 0.72, 0.07), strict=True))
        self.tint.configure(
            text=color or "选主色",
            bg=color or "#E1E5E7",
            fg=INK if light > 146 else "#FFFFFF",
            padx=7,
        )
        self.status["text"] = (
            "已选择 " + color + "。会检查文字对比度，必要时调整明度。"
            if color
            else "已清除自定义强调色。"
        )

    def browse_styles(self, event=None):
        self.status["text"] = "只参考构图，不改变你的配色。生成前会实测多种排法。"

    def story_from_form(self):
        text = self.input.get("1.0", "end").strip()
        if text.splitlines()[:1] == [annual.HEADER]:
            chooser, keys = self.context_boxes["occasion"]
            story = annual.parse(
                text, keys[chooser.current() - 1] if chooser.current() > 0 else None
            )
        elif text.startswith(("{", "[")):
            obj = json.loads(text)
            story = Story.model_validate(obj if isinstance(obj, dict) else {"pages": obj})
        else:
            story = parse_outline(text)
        style, _ = self.choices[self.styles.get()]
        if style:
            story.style = style
        theme = THEMES[self.select.get()]
        if theme:
            story.theme = theme
            if text.splitlines()[:1] == [annual.HEADER] and not self.accent:
                story.accent = None
        elif story.theme == "auto" and not text.startswith(("{", "[")):
            story.theme = "ink"
        if self.direction.current() != 0:
            story.direction = DIRECTIONS[self.direction.get()]
        for field, (box, keys) in self.context_boxes.items():
            if box.current() > 0:
                setattr(story, field, keys[box.current() - 1])
        if self.accent:
            story.accent = self.accent
        if self.classic.get():
            story.engine = "classic"
        return story

    def plan(self):
        try:
            story = self.story_from_form()
            from .insights import enrich
            story,_=enrich(story)
            slides = inputs(None, story.pages, asset_root=self.assets)
            ideas = []
            for key, row in slides:
                ratio = None
                if row.content.image:
                    with Image.open(
                        safe_child(self.assets, row.content.image), formats=("PNG", "JPEG")
                    ) as pic:
                        ratio = pic.width / pic.height
                advice = guide(key, row.content, row.tags, ratio)
                describe(advice, key, row.content, row.tags, ratio, story.direction)
                sectors.advise(advice, key, row.content, story, ratio, row.tags)
                from .tools import finance, industrial

                advice.alternatives.update(industrial.options(key, row, story.direction))
                advice.alternatives.update(
                    finance.options(key, row, next(iter(advice.rule_ids), None), story)
                )
                from .tools.press.brief import analytical, candidates

                directions = candidates(key, row, next(iter(advice.rule_ids), None), story)
                other = analytical(key, row, next(iter(advice.rule_ids),None), story)
                advice.alternatives = {**directions, **dict(reversed(list(other.items()))), **advice.alternatives}
                ideas.append((row.content.title, advice))
            self.advice = ideas
            self.example_pos = 0
            self.show()
            if story.occasion in annual.MODES and self.input.get("1.0", "end").strip().splitlines()[
                :1
            ] == [annual.HEADER]:
                self.details["text"] = (
                    annual.MODES[story.occasion]
                    + f"共 {len(slides)} 页。请在左侧用途栏切换年终总结与年初规划，两种用途共用当前底稿。"
                )
        except (ValueError, OSError) as exc:
            messagebox.showerror("请检查大纲", str(exc)[:800])

    def example_path(self):
        example = self.home / "samples" / "open-night.md"
        return example if example.exists() else self.home / "samples" / "night.md"

    def samples_menu(self):
        menu = tk.Menu(self.window, tearoff=False, font=(FACE, 10))
        src = self.home / "samples" / "annual.txt"
        if src.is_file():
            for key, label in annual.MODES.items():
                menu.add_command(label=label, command=lambda mode=key: self.load_annual(mode))
            menu.add_separator()
        menu.add_command(label="美术馆夜场", command=self.sample)
        menu.add_command(label="高校答辩", command=self.example_academic)
        for key, title in [
            ("industrial", "科技画册 · 订单履约"),
            ("business", "渠道经营复盘"),
            ("research", "实验答辩"),
            ("delivery", "工程交付验收"),
            ("brand", "新品摄影提案"),
        ]:
            path = self.home / "samples" / (key + ".json")
            if path.is_file():
                menu.add_command(label=title, command=lambda src=path: self.load_case(src))
        menu.tk_popup(self.window.winfo_pointerx(), self.window.winfo_pointery())

    def load_annual(self, mode):
        path = self.home / "samples" / "annual.txt"
        self.set_input(path.read_text(encoding="utf-8-sig"), path.parent)
        box, keys = self.context_boxes["occasion"]
        box.current(keys.index(mode) + 1)
        self.plan()

    def load_case(self, path):
        self.set_input(path.read_text(encoding="utf-8-sig"), path.parent)
        self.plan()

    def sample(self):
        src = self.example_path()
        self.set_input(
            src.read_text(encoding="utf-8-sig") if src.exists() else START,
            src.parent if src.exists() else self.home,
        )
        if src.exists():
            self.plan()

    def set_input(self, text, assets):
        for box, _ in self.context_boxes.values():
            box.current(0)
        self.advice = []
        self.input.delete("1.0", "end")
        self.input.insert("1.0", text)
        self.input.edit_reset()
        self.assets = assets
        self.folder["text"] = "图片目录   " + str(assets)[-39:]

    def directory(self):
        path = filedialog.askdirectory(initialdir=self.assets)
        if path:
            self.assets = Path(path)
            self.folder["text"] = "图片目录   " + str(path)[-39:]

    def open(self):
        name = filedialog.askopenfilename(filetypes=[("大纲", "*.md *.txt *.json")])
        if not name:
            return
        path = Path(name)
        try:
            self.set_input(path.read_text(encoding="utf-8-sig"), path.parent)
        except (OSError, UnicodeError) as e:
            messagebox.showerror("无法读取", str(e))

    def help(self):
        messagebox.showinfo(
            "输入格式",
            "每页以 # 标题 开始，下一行填写正文。章节过渡页另起一行写「章节 01」。\n> 眉题    @ 来源    ![](图片名.jpg)   各占一行。\n\n并列要点用 - 标题 | 内容\n有序步骤用 1. 标题 | 内容\n指标用 - 名称 | 数值 | 说明\n图表先写 图表 名称 | 单位，再逐行写 - 标签 | 数值\n构成 名称 | 单位 可使用圆环图\n双图 基期 | 目标 | 单位 后接 - 标签 | 基期值 | 目标值\n仅当项目互斥且可相加时把「双图」改为「拆解」。\n「三版同看」并排试排三种预设，保留指定主色。\n\n三栏标题最多 10 字，每栏正文最多 40 字。\n图片放在所选目录，使用本地 PNG 或 JPEG。\n也可打开结构化 JSON，输入区可直接编辑。",
        )

    def gallery(self):
        if self.running or not self.path or self.advice:
            return
        page = self.results["pages"][self.position]
        trials = sorted(
            (
                t
                for t in page["trials"]
                if t.get("candidate")
                and t.get("thumbnail")
                and not t["rejected"]
                and t["score"] is not None
            ),
            key=lambda t: (t["variant"] != page["selected"], -t["score"]),
        )
        if not trials:
            return
        popup = tk.Toplevel(self.window, bg=PAPER)
        popup.transient(self.window)
        popup.title(f"第 {self.position + 1} 页    /    更换版式")
        width = min(max(530, self.window.winfo_screenwidth() - 150), 1060)
        tile = (width - 86) // 3
        self.label(popup, "选择一张预览即可替换当前页，其他页保留。", 12, True).pack(
            anchor="w", padx=19, pady=(15, 2)
        )
        self.label(
            popup, "候选来自本次大纲的浏览器实测。点击后会在新目录生成 PPTX。", 10, fg=SUB
        ).pack(anchor="w", padx=19, pady=(0, 10))
        canvas = tk.Canvas(
            popup,
            width=width - 28,
            bg=PAPER,
            highlightthickness=0,
            height=min(
                self.window.winfo_screenheight() - 242,
                ((len(trials) + 2) // 3) * (tile * 9 // 16 + 66),
            ),
        )
        scrollbar = ttk.Scrollbar(popup, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        grid = tk.Frame(canvas, bg=PAPER)
        canvas.create_window((6, 0), window=grid, anchor="nw")
        grid.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        popup.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-int(e.delta / 120), "units"))
        popup.bind("<Escape>", lambda e: popup.destroy())

        def apply_variant(name):
            popup.destroy()
            if name != page["selected"]:
                self.start(name)

        for i, t in enumerate(trials):
            name = t["variant"]
            selected = name == page["selected"]
            label = MODES.get(name, name)
            source = (t.get("source") or "").split("/")[0]
            if source in {"@antv", "slidevjs", "apache"}:
                label += (
                    "  ·  " + {"@antv": "AntV", "slidevjs": "Slidev", "apache": "ECharts"}[source]
                )
            if selected:
                label = "当前  ·  " + label
            with Image.open(BytesIO(base64.b64decode(t["thumbnail"]))) as img:
                img.thumbnail((tile, tile * 9 // 16), Image.Resampling.LANCZOS)
                thumb = ImageTk.PhotoImage(img)
            button = tk.Button(
                grid,
                image=thumb,
                text=label,
                bg=BLUE if selected else "white",
                fg="white" if selected else INK,
                font=(FACE, 10),
                compound="top",
                relief="flat",
                cursor="hand2",
                pady=7,
                command=lambda arg=name: apply_variant(arg),
            )
            button.image = thumb
            button.grid(column=i % 3, row=i // 3, padx=5, pady=6)
        popup.grab_set()
        return popup

    def view_book(self):
        import webbrowser

        if self.path:
            index = self.path.parent / "studio.html"
            if index.is_file():
                webbrowser.open(index.as_uri())

    def review_page(self):
        import webbrowser

        if self.versions and not self.running:
            webbrowser.open(self.review.as_uri())

    def load_version(self):
        if self.running or not self.versions:
            return
        self.path = self.versions[self.version.get()]
        self.results = json.loads((self.path.parent / "selection.json").read_text(encoding="utf8"))
        self.advice = []
        self.export["state"] = "normal"
        self.status["text"] = "已切到" + PROFILES[self.version.get()] + "，页码保持不变。"
        self.show()

    def start(self, variant=None, *, batch=False):
        if self.running:
            return
        previous = self.path
        if variant is None:
            try:
                story = self.story_from_form()
            except ValueError as exc:
                messagebox.showerror("请检查大纲", str(exc)[:800])
                return
            self.position = 0
        assets = self.assets
        palette = THEMES[self.select.get()]
        active = self.version.get()
        versions = self.versions.copy()
        self.theme_group.pack_forget()
        if not variant:
            self.versions = {}
            self.version.set("")
        self.path = None
        self.advice = []
        self.running = True
        self.show()
        self.caption["text"] = (
            f"正在更换第 {self.position + 1} 页" if variant else f"正在处理 {len(story.pages)} 页"
        )
        self.details["text"] = (
            "正在复核新版本，保留上一份文件。"
            if variant
            else "正在比较候选版式。渲染时会检查文字溢出、颜色对比度及相邻页面相似度。"
        )
        self.progress.start(16)
        for b in [
            self.input,
            *self.editable,
            self.submit,
            self.export,
            self.select,
            self.styles,
            self.direction,
            *(box for box, _ in self.context_boxes.values()),
        ]:
            b["state"] = "disabled"

        def progress(msg):
            self.events.put(("progress", msg))

        def run():
            try:
                if batch:
                    path = compare(story, assets, self.home / "runs", progress, theme=palette)
                elif variant:
                    path = switch(previous, self.position, variant, progress)
                    if versions:
                        from .comparison import build_review

                        versions[active] = path
                        build_review(versions, path.parent / "compare.html")
                else:
                    path = generate(story, assets, self.home / "runs", progress, gallery=True)
                self.events.put(("ok", path))
            except (ValueError, OSError, RuntimeError) as exc:
                self.events.put(("error", (str(exc), previous if variant else None)))

        threading.Thread(target=run, daemon=True).start()

    def poll(self):
        while not self.events.empty():
            state, value = self.events.get()
            if state == "progress":
                self.status["text"] = value
                continue
            self.running = False
            self.progress.stop()
            for b in [self.input, *self.editable, self.submit]:
                b["state"] = "normal"
            self.select["state"] = "readonly"
            self.styles["state"] = "readonly"
            self.direction["state"] = "readonly"
            for box, _ in self.context_boxes.values():
                box["state"] = "readonly"
            if state == "error":
                value, self.path = value
                if self.versions:
                    self.theme_group.pack(before=self.preview, fill="x", pady=(0, 6))
                if self.path:
                    self.export["state"] = "normal"
                self.status["text"] = "本次未能完成，原文件保留。"
                self.caption["text"] = "请检查输入"
                self.details["text"] = value[:170]
                self.show()
                messagebox.showerror("自动排版", value[:1000])
            else:
                if isinstance(value, dict):
                    self.versions = value
                    self.version.set("briefing")
                    value = self.versions["briefing"]
                    self.review = value.parent.parent / "compare.html"
                elif self.versions:
                    self.versions[self.version.get()] = value
                    self.review = value.parent / "compare.html"
                if self.versions:
                    self.theme_group.pack(before=self.preview, fill="x", pady=(0, 6))
                self.path = value
                self.results = json.loads(
                    (value.parent / "selection.json").read_text(encoding="utf8")
                )
                self.export["state"] = "normal"
                self.status["text"] = (
                    "已更换版式。可以继续选页或另存 PPTX。"
                    if self.results["pages"][self.position].get("manual")
                    else self.review_summary(value.parent, self.results["renders"])
                )
                self.show()
        self.window.after(120, self.poll)

    @staticmethod
    def review_summary(folder, renders):
        path = folder / "visual-review.json"
        record = json.loads(path.read_text(encoding="utf8")) if path.is_file() else {}
        if record.get("model"):
            count = sum(len(turn.get("margins", [])) == 2 for turn in record["turns"])
            message = (
                f"本地视觉模型已评估，单页对照 {count} 页，复评换版 {len(record['adopted'])} 页"
            )
            if record.get("status") in {"rolled_back", "blocked"}:
                message += "，已保留初选"
        else:
            message = record.get("reason", "无图文评审记录")
        return f"已渲染 {renders} 次。{message}。"

    def move(self, d):
        if self.advice:
            self.example_pos = (self.example_pos + d * 4) % (((len(self.advice) + 3) // 4) * 4)
            self.show()
        elif self.path:
            self.position = (self.position + d) % len(self.results["pages"])
            self.show()

    def show(self):
        box = self.preview
        self.proof["state"] = (
            "normal"
            if self.path and not self.advice and (self.path.parent / "studio.html").is_file()
            else "disabled"
        )
        w, h = box.winfo_width(), box.winfo_height()
        box.delete("all")
        self.swap["state"] = "disabled"
        if self.advice:
            start = self.example_pos
            self.caption["text"] = (
                f"排版思路   {start + 1}–{min(start + 4, len(self.advice))} / {len(self.advice)}"
            )
            box.configure(bg="#FFFFFF")
            pitch = max(56, min(108, (h - 22) / 4))
            for i, (title, idea) in enumerate(self.advice[start : start + 4]):
                y = 14 + i * pitch
                box.create_text(
                    19,
                    y,
                    anchor="nw",
                    text=f"{start + i + 1:02}",
                    font=("Arial", 14, "bold"),
                    fill=SUB,
                )
                box.create_text(
                    62,
                    y,
                    anchor="nw",
                    text=title[:24] + ("…" if len(title) > 24 else ""),
                    font=(FACE, 12, "bold"),
                    fill=INK,
                )
                box.create_text(
                    62,
                    y + 30,
                    anchor="nw",
                    text=(
                        "  /  ".join(
                            list(
                                dict.fromkeys(MODES.get(k, v) for k, v in idea.alternatives.items())
                            )[:3]
                        )
                        if idea.alternatives
                        else idea.goal
                    ),
                    fill=SUB,
                    font=(FACE, 10),
                    width=max(80, w - 80),
                )
            self.details["text"] = (
                "根据内容和图片比例给出建议。点「自动排版并生成」查看实测后选出的页面。"
            )
            return
        box.configure(bg="#E6E9E8")
        if not self.path:
            box.create_text(
                w / 2,
                h / 2,
                text="正在生成…" if self.running else "点击左下角的「自动排版并生成」查看结果",
                font=(FACE, 11),
                fill=SUB,
            )
            return
        folder = self.path.parent / "qa"
        pos = self.position + 1
        preview = folder / f"office-{pos}.png"
        readback = preview.exists()
        if not readback:
            preview = folder / f"slide-{pos}.png"
        with Image.open(preview) as image:
            image.thumbnail((max(1, w - 6), max(1, h - 6)), Image.Resampling.LANCZOS)
            self.photo = ImageTk.PhotoImage(image)
        box.create_image(w / 2, h / 2, image=self.photo)
        page = self.results["pages"][self.position]
        trial = next(t for t in page["trials"] if t["variant"] == page["selected"])
        accepted = sum(bool(t.get("candidate")) for t in page["trials"])
        if accepted > 1:
            self.swap["state"] = "normal"
        self.caption["text"] = f"{pos} / {len(self.results['pages'])}    " + (
            "Office 回读" if readback else "浏览器预览"
        )
        self.details["wraplength"] = max(200, w - 12)
        self.details["text"] = (
            MODES.get(page["selected"], page["selected"])
            + ("   ·   手动选择" if page.get("manual") else "")
            + f"    ·    {accepted} / {len(page['trials'])} 个方案通过检查\n"
            + (trial.get("source") or (page.get("advice") or {}).get("goal", ""))
            + "\n"
            + "    ".join(trial["reasons"][:2])
            + (
                "  ·  复查 "
                + " ".join(
                    v for v, state in trial.get("checks", {}).items() if state["status"] == "warn"
                )
                if any(state["status"] == "warn" for state in trial.get("checks", {}).values())
                else ""
            )
        )

    def save(self):
        if not self.path:
            return
        name = filedialog.asksaveasfilename(
            defaultextension=".pptx", filetypes=[("PowerPoint", "*.pptx")]
        )
        if not name:
            return
        try:
            if Path(name).resolve() != self.path.resolve():
                shutil.copyfile(self.path, name)
            self.status["text"] = "已保存   " + Path(name).name
        except OSError as exc:
            messagebox.showerror("保存失败", str(exc))


def main():
    root = tk.Tk()
    Studio(root, Path.cwd())
    root.mainloop()


if __name__ == "__main__":
    main()
