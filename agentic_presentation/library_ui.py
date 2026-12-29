"""Local, opt-in TemplateLab. No template text, thumbnails or paths in the index."""

import json
import sqlite3
import tkinter as tk
from queue import Empty, Queue
from threading import Event, Thread
from tkinter import filedialog, ttk

from . import distill as d
from . import library as lab


def open_library(parent=None):
    w = tk.Toplevel(parent) if parent else tk.Tk()
    w.title("AutoLayout 15   /   单页蒸馏")
    w.geometry("950x720")
    w.minsize(790, 615)
    pane = ttk.Frame(w, padding=(22, 14))
    pane.pack(fill="both", expand=True)

    def line():
        row = ttk.Frame(pane)
        row.pack(fill="x", pady=4)
        return row

    def label(parent, t, size=10, color="#354960", **kw):
        a = ttk.Label(parent, text=t, foreground=color, font=("Microsoft YaHei UI", size), **kw)
        a.pack(side="left")
        return a

    def combo(bar, mapping, initial, width=12):
        c = ttk.Combobox(bar, state="readonly", width=width, values=list(mapping.values()))
        c.current(list(mapping).index(initial))
        c.pack(side="left", padx=(0, 10))
        return c

    def button(bar, t, fn):
        b = ttk.Button(bar, text=t, command=fn)
        b.pack(side="left", padx=(0, 8))
        return b

    base = d.DEFAULT
    flag = base / "enabled"
    active = tk.BooleanVar(w, flag.exists() and flag.read_text("utf8").strip() == "14")
    trust = tk.BooleanVar(w, False)
    statuses = tk.StringVar(w, "请选一个模板总目录。每次扫描会同步这个目录及所有子目录。")
    mode_text = tk.StringVar(w, "")
    more = tk.StringVar(w, "")
    summary = tk.StringVar(w, "")
    meter = tk.StringVar(w, "")
    report = {}
    paths = {}
    names = {}
    channel = {"selected": "视觉入选", "excluded": "视觉未入选", **lab.KINDS}
    q = Queue()
    stop = Event()
    state = {"busy": False, "offset": 0, "preflight": False, "index": None}
    header = line()
    label(header, "单页蒸馏", 18, "#163451")
    label(header, "     模板只在本机分析，按内容指纹复用缓存。", 10)

    def toggle():
        try:
            lab.enable(base, active.get())
            statuses.set(
                "下次自动生成时使用本地知识库。" if active.get() else "已停用知识库，缓存保留。"
            )
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, IndexError):
            active.set(False)
            statuses.set("没有可用的实图库。请先用可信模板完成复评。")

    use = ttk.Checkbutton(header, text="生成时使用知识库", variable=active, command=toggle)
    use.pack(side="right")
    bar = line()
    industry = combo(bar, {**d.TAGS, "general": "自动识别行业"}, "general", 16)

    def mode():
        mode_text.set(
            "对可信 PPTX、POTX 进行只读回读。跳过活动内容和外部数据。扫描成功后替换当前索引。"
            if trust.get()
            else "仅预检 XML 结构，不打开 PowerPoint，不替换当前索引。若要入库，请勾选实图复评。"
        )
        go.configure(text="选择目录并蒸馏" if trust.get() else "选择目录并预检")

    safe = ttk.Checkbutton(
        bar, text="仅对可信目录使用 PowerPoint 实图复评", variable=trust, command=mode
    )
    safe.pack(side="left", padx=6)

    def pause():
        stop.set()
        statuses.set("将在当前文件处理完成后暂停。再次选择相同目录即可继续。")

    def begin():
        folder = filedialog.askdirectory(parent=w, title="选择模板总目录")
        if not folder:
            return
        stop.clear()
        sector = list(d.TAGS)[industry.current()]
        office = trust.get()
        state["busy"] = True
        for control in (go, industry, safe, use):
            control.configure(state="disabled")
        cancel.configure(state="normal")
        statuses.set("正在本机检查文件…")
        progress.configure(value=0, maximum=1)

        pending = {}

        def worker():
            try:
                result = lab.build(
                    folder,
                    base,
                    sector,
                    office=office,
                    located=lambda sha, path: pending.update({sha: path}),
                    stop=stop,
                    progress=lambda i, n, h: q.put(("progress", (i, n, h))),
                )
                q.put(("report", (result, pending)))
            except Exception as exc:  # noqa: BLE001 - report worker failures on the UI thread
                q.put(
                    (
                        "error",
                        str(exc)
                        if isinstance(exc, (ValueError, InterruptedError))
                        else type(exc).__name__ + "。检查目录权限、PowerPoint 和同步状态。",
                    )
                )

        Thread(target=worker, daemon=True).start()
        w.after(150, poll)

    go = button(bar, "选择目录并预检", begin)
    cancel = button(bar, "暂停", pause)
    cancel.configure(state="disabled")
    label(line(), "", 10, textvariable=mode_text)
    mode()
    progress = ttk.Progressbar(pane)
    progress.pack(fill="x", pady=(5, 3))
    label(line(), "", 10, "#17577F", textvariable=statuses, wraplength=740)
    label(line(), "", 11, "#142E48", textvariable=summary)
    nav = line()
    kind = combo(nav, channel, "selected", 14)
    narrow = combo(nav, {"": "所有页型", **d.ROLES}, "", 13)
    label(nav, "", 10, textvariable=more)
    prev = button(nav, "上一页", lambda: show(-1))
    nex = button(nav, "下一页", lambda: show(1))
    box = ttk.Frame(pane)
    box.pack(fill="both", expand=True, pady=(1, 6))
    cols = ("文件指纹", "页", "页型", "行业", "综合", "审美", "构图", "提取内容或筛选原因")
    listing = ttk.Treeview(box, columns=cols, show="headings", height=8)
    for col, width in zip(cols, (94, 38, 92, 75, 48, 48, 48, 305), strict=True):
        listing.heading(col, text=col)
        listing.column(
            col,
            width=width,
            minwidth=32,
            stretch=col == cols[-1],
            anchor="w" if col == cols[-1] else "center",
        )
    scrollbar = ttk.Scrollbar(box, command=listing.yview)
    listing.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    listing.pack(fill="both", expand=True)
    detail = tk.StringVar(w, "选择一行查看匿名摘要。评分仅用于同类页面排序。")
    label(line(), "", 9, textvariable=detail, wraplength=735)
    foot = line()
    label(foot, "检索摘要   ", 11)
    role = combo(foot, d.ROLES, "argument")
    payload = tk.StringVar(w, "")

    def copy():
        if payload.get():
            w.clipboard_clear()
            w.clipboard_append(payload.get())
            statuses.set("已复制匿名摘要。程序自动选版时直接查本地索引。")

    button(foot, "复制", copy)
    label(foot, "", 10, textvariable=meter)
    area = tk.Text(
        pane,
        height=5,
        borderwidth=0,
        bg="#EDF3F8",
        fg="#183955",
        font=("Microsoft YaHei UI", 10),
        padx=10,
        pady=4,
    )
    area.pack(fill="x")

    def preview(*_):
        data = state["index"]
        s = lab.digest(data, list(d.ROLES)[role.current()]) if data else None
        payload.set(s["text"] if s else "")
        meter.set(f"{s['used']} / {s['budget']}   {s['unit']}" if s else "当前未载入可用索引")
        area.configure(state="normal")
        area.delete("1.0", "end")
        area.insert("1.0", payload.get() or "此页型暂无合格记录，不跨页型补位。")
        area.configure(state="disabled")

    def show(direction=0):
        key = list(channel)[kind.current()]
        offset = max(0, state["offset"] + 100 * direction) if direction else 0
        state["offset"] = offset
        listing.delete(*listing.get_children())
        names.clear()
        chosen_role = ["", *d.ROLES][narrow.current()]
        entries = []
        if report:
            try:
                entries = lab.page_list(base, key, 101, offset, state["preflight"], chosen_role)
            except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, IndexError):
                statuses.set("索引无法读取，请重新同步。")
        prev.configure(state="normal" if offset else "disabled")
        nex.configure(state="normal" if len(entries) > 100 else "disabled")
        more.set(
            f"第 {offset + 1} 至 {offset + min(100, len(entries))} 条    "
            if entries
            else "暂无记录    "
        )
        for sha, p, r, sector, score, art, layout, raw in entries[:100]:
            x = json.loads(raw)
            if key in ("selected", "excluded"):
                s = "、".join(x) or "通过视觉筛选"
            elif key == "copy":
                s = (
                    f"{x['form']} · {x['job']} · "
                    + "→".join(x.get("syntax", []))
                    + " · "
                    + "、".join(x["evidence"])
                )
            elif key == "art":
                s = f"亮度 {x['brightness']:.2f} · 彩色面积 {x['color_area']:.0%} · " + " ".join(
                    x["colors"]
                )
            elif key == "layout":
                from .tools.learned import NAMES

                labels = list(dict.fromkeys(NAMES[v["kind"]] for v in x.get("arrangements", [])))
                s = (
                    "、".join(labels) or "仅作匹配参考"
                ) + f" · 标题框 {x['title']} · 文本框 {x['text_count']}"
            elif key == "narrative":
                s = f"第 {x['previous']} 页至本页 · {x['from']} → {x['to']}"
            else:
                s = "、".join(x["topics"]) + " · " + "、".join(x["evidence"])
            item = listing.insert(
                "",
                "end",
                values=(
                    sha[:8],
                    p,
                    d.ROLES.get(r, r),
                    d.TAGS[sector],
                    f"{score:.1f}",
                    f"{art:.1f}",
                    f"{layout:.1f}",
                    s,
                ),
            )

            names[item] = paths.get(sha)

    def select(*_):
        if listing.selection():
            values = listing.item(listing.selection()[0], "values")
            path = names.get(listing.selection()[0])
            detail.set(f"{path or values[0]}  第 {values[1]} 页    {values[-1]}")

    def refresh(result):
        report.clear()
        report.update(result)
        state["preflight"] = not result["published"]
        totals = "    ".join(f"{v} {result['counts'][k]}" for k, v in lab.KINDS.items())
        summary.set(
            f"{result['files']} 份  /  {result['pages']} 页  /  视觉入选 {result['selected']} 页      {totals}"
        )
        note = (
            (
                "已更新索引，识别到结构关系 " + str(result["compilable"]) + " 页"
                if "compilable" in result
                else "已更新索引"
            )
            if result["published"]
            else "未更新索引，原库保留"
        )
        reason = "、".join(f"{k} {v} 份" for k, v in result["status"].items())
        statuses.set(
            f"{note}。实图评分 {result['verified']} 页，缓存命中 {result['cache_hits']} 份，重复 {result['duplicates']} 份，异常 {len(result['skipped'])} 份。{reason}"
        )
        industry.current(list(d.TAGS).index(result["industry"]))
        kind.current(1 if state["preflight"] else 0)
        state["index"] = (
            lab.retrieve_index(base, result["industry"]) if result["published"] else None
        )
        show()
        preview()

    def poll():
        try:
            while True:
                event, arg = q.get_nowait()
                if event == "progress":
                    i, n, h = arg
                    progress.configure(value=i - 1, maximum=n)
                    if not stop.is_set():
                        statuses.set(f"正在处理第 {i} / {n} 份，复用缓存 {h} 份")
                else:
                    for control in (go, safe, use):
                        control.configure(state="normal")
                    industry.configure(state="readonly")
                    cancel.configure(state="disabled")
                    state["busy"] = False
                    if event == "report":
                        arg, session = arg
                        paths.clear()
                        paths.update(session)
                        progress.configure(value=arg["scanned"])
                        refresh(arg)
                    else:
                        statuses.set(arg)
                    return
        except Empty:
            w.after(150, poll)

    w.protocol("WM_DELETE_WINDOW", lambda: pause() if state["busy"] else w.destroy())
    listing.bind("<<TreeviewSelect>>", select)
    role.bind("<<ComboboxSelected>>", preview)
    kind.bind("<<ComboboxSelected>>", lambda e: show())
    narrow.bind("<<ComboboxSelected>>", lambda e: show())
    try:
        if (base / "last-scan.json").exists():
            refresh(lab.load_json(base / "last-scan.json"))
        else:
            show()
            preview()
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, IndexError):
        statuses.set("历史索引不可读，请重新同步。")
    if parent is None:
        w.mainloop()
    return w


if __name__ == "__main__":
    open_library()
