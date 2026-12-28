"""Optional desktop front end. Uses the same API as the CLI, never edits an existing deck."""

import json
import queue
import shutil
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from PIL import Image, ImageTk

from .auto import generate
from .outline import parse_outline
from .references import catalog, ingest, lookup
from .tools.academy import palette
from .tools.automatic import Story

PAPER = "#F5F5F2"
INK = "#202527"
SUB = "#586368"
BLUE = "#1646B9"
FACE = "Microsoft YaHei"
THEMES = {
    "自动配色": "auto",
    "咨询蓝": "cobalt",
    "暖纸": "paper",
    "朱红": "vermilion",
    "科技": "tech",
    "深色": "stage",
    "杂志": "magazine",
    "商务": "consulting",
}
MODES = {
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
        window.title("Agentic Presentation    /    自动排版")
        window.configure(bg=PAPER)
        window.geometry("1160x770")
        window.minsize(940, 650)
        header = tk.Frame(window, bg=PAPER)
        header.pack(fill="x", padx=24, pady=(16, 13))
        self.label(header, "自动排版", 18, True).pack(side="left")
        self.label(header, "  /   Agentic Presentation", 11, fg=SUB).pack(side="left")
        self.export = self.button(header, "另存为 PPTX", self.save)
        self.export.pack(side="right")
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
            ("示例", self.sample),
            ("写法", self.help),
        ]:
            b = self.button(tools, name, fn)
            b.pack(side="left", padx=(0, 6))
            self.editable.append(b)
        self.bank = self.home / "runs" / "library.json"
        self.styles = ttk.Combobox(left, state="readonly", font=(FACE, 10))
        self.styles.pack(fill="x", pady=(0, 8), ipady=4)
        self.styles.bind("<<ComboboxSelected>>", self.browse_styles)
        self.load_library()
        self.inspect_style = False
        self.example_pos = 0
        for name, fn in [("导入参考图", self.import_refs), ("学术示例", self.example_academic)]:
            b = self.button(header, name, fn)
            b.pack(side="right", padx=(0, 8))
            self.editable.append(b)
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
        self.select = ttk.Combobox(
            bar, values=list(THEMES), state="readonly", width=12, font=(FACE, 10)
        )
        self.select.current(0)
        self.select.pack(side="left", ipady=4)
        self.submit = self.button(bar, "自动排版并生成", self.start, True)
        self.submit.pack(side="right")
        right = tk.Frame(frame, bg=PAPER)
        right.pack(side="left", fill="both", expand=True)
        nav = tk.Frame(right, bg=PAPER)
        nav.pack(fill="x", pady=(0, 8))
        self.caption = self.label(nav, "生成预览", 12, True)
        self.caption.pack(side="left")
        self.button(nav, "下一页 →", lambda: self.move(1)).pack(side="right")
        self.button(nav, "← 上一页", lambda: self.move(-1)).pack(side="right", padx=6)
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
        self.sample()
        window.after(120, self.poll)

    def load_library(self):
        self.choices = {"自动构图": (None, None)}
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
            self.select.current(0)
            self.browse_styles()
            self.status["text"] = (
                f"本次新增 {changed} 张，按内容去重。新构图为近似匹配，请核对预览。"
            )
        except (ValueError, OSError, KeyError, Image.DecompressionBombError) as exc:
            messagebox.showerror("导入失败", str(exc))

    def example_academic(self):
        path = self.home / "samples" / "academy.md"
        if not path.is_file():
            messagebox.showerror("读取失败", "未找到 samples/academy.md")
            return
        self.set_input(path.read_text(encoding="utf8"), path.parent)
        self.styles.current(2)
        self.select.current(0)
        self.browse_styles()

    def browse_styles(self, event=None):
        self.example_pos = 0
        self.inspect_style = self.styles.current() > 0
        if not self.inspect_style and not self.path:
            self.caption["text"] = "生成预览"
            self.details["text"] = ""
        self.show()

    def example_path(self):
        return self.home / "samples" / "night.md"

    def sample(self):
        src = self.example_path()
        self.set_input(
            src.read_text(encoding="utf-8-sig") if src.exists() else START,
            src.parent if src.exists() else self.home,
        )
        self.select.current(0)
        self.styles.current(0)
        self.browse_styles()

    def set_input(self, text, assets):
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
            "每页以 # 标题 开始，下一行填写正文。章节过渡页另起一行写「章节 01」。\n> 眉题    @ 来源    ![](图片名.jpg)   各占一行。\n\n并列要点用 - 标题 | 内容\n有序步骤用 1. 标题 | 内容\n指标用 - 名称 | 数值 | 说明\n图表先写 图表 名称 | 单位，再逐行写 - 标签 | 数值\n\n三栏标题最多 10 字，每栏正文最多 40 字。\n图片放在所选目录，使用本地 PNG 或 JPEG。\n也可打开结构化 JSON，输入区可直接编辑。",
        )

    def start(self):
        if self.running:
            return
        text = self.input.get("1.0", "end").strip()
        try:
            if text.startswith(("{", "[")):
                obj = json.loads(text)
                story = Story.model_validate(obj if isinstance(obj, dict) else {"pages": obj})
            else:
                story = parse_outline(text)
            style, stats = self.choices[self.styles.get()]
            if style:
                story.style = style
                if stats and story.theme == "auto":
                    story.theme = palette({**lookup(style), "stats": stats})
            theme = THEMES[self.select.get()]
            if theme != "auto":
                story.theme = theme
        except ValueError as exc:
            messagebox.showerror("请检查大纲", str(exc)[:800])
            return
        assets = self.assets
        self.path = None
        self.position = 0
        self.inspect_style = False
        self.running = True
        self.show()
        self.caption["text"] = f"正在处理 {len(story.pages)} 页"
        self.details["text"] = (
            "正在比较候选版式。渲染时会检查文字溢出、颜色对比度及相邻页面相似度。"
        )
        self.progress.start(16)
        for b in [self.input, *self.editable, self.submit, self.export, self.select, self.styles]:
            b["state"] = "disabled"

        def run():
            try:
                path = generate(
                    story,
                    assets,
                    self.home / "runs",
                    lambda msg: self.events.put(("progress", msg)),
                )
                self.events.put(("ok", path))
            except (ValueError, OSError, RuntimeError) as exc:
                self.events.put(("error", str(exc)))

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
            if state == "error":
                self.status["text"] = "本次未能完成，原文件保留。"
                self.caption["text"] = "请检查输入"
                self.details["text"] = value[:170]
                self.show()
                messagebox.showerror("自动排版", value[:1000])
            else:
                self.path = value
                self.results = json.loads(
                    (value.parent / "selection.json").read_text(encoding="utf8")
                )
                self.export["state"] = "normal"
                self.status["text"] = (
                    f"完成 {self.results['renders']} 次候选渲染。请逐页查看，再另存 PPTX。"
                )
                self.show()
        self.window.after(120, self.poll)

    def move(self, d):
        if self.inspect_style:
            self.example_pos = (self.example_pos + d) % 4
            self.show()
        elif self.path:
            self.position = (self.position + d) % len(self.results["pages"])
            self.show()

    def show(self):
        box = self.preview
        w, h = box.winfo_width(), box.winfo_height()
        box.delete("all")
        if self.inspect_style:
            style, stats = self.choices[self.styles.get()]
            entry = lookup(style)
            part = [1, 3, 4, 8][self.example_pos]
            name = ["封面", "章节", "图表", "流程"][self.example_pos]
            file = self.home / "previews" / f"{style}-{part}.jpg"
            self.caption["text"] = f"构图示例    {entry['label']}    /    {name}"
            self.details["text"] = (
                entry["note"]
                + "。"
                + (
                    "新参考图的颜色将在生成时应用，构图为近似匹配。"
                    if stats
                    else "可翻页查看四种页面。"
                )
                + "\n下方选择配色后，点击自动排版生成自己的内容。"
            )
            if file.is_file():
                with Image.open(file) as pic:
                    pic.thumbnail((max(1, w - 8), max(1, h - 8)), Image.Resampling.LANCZOS)
                    self.photo = ImageTk.PhotoImage(pic)
                box.create_image(w / 2, h / 2, image=self.photo)
            else:
                box.create_text(w / 2, h / 2, text=entry["note"], fill=SUB, font=(FACE, 12))
            return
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
        self.caption["text"] = f"{pos} / {len(self.results['pages'])}    " + (
            "Office 回读" if readback else "浏览器预览"
        )
        self.details["wraplength"] = max(200, w - 12)
        self.details["text"] = (
            MODES.get(page["selected"], page["selected"])
            + f"    ·    {len(page['trials'])} 个候选\n"
            + "    ".join(trial["reasons"])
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
