"""Measure both versions with identical rules. Does not generate or select a slide."""

import csv
import json
import sys
from html import escape
from pathlib import Path
from zipfile import ZipFile

from agentic_presentation.tools.automatic import AutoResult
from agentic_presentation.tools.page_preference import examples
from agentic_presentation.tools.planner import judge


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main(root):
    root = Path(root)
    audit = root / "核验"
    table = read(audit / "实测汇总.json")["decks"]
    books, _ = json.JSONDecoder().raw_decode(
        (root / "逐页对照.html").read_text(encoding="utf8").split("const books=", 1)[1]
    )
    with (audit / "成稿同模型复测.csv").open(encoding="utf-8-sig") as f:
        deltas = {(r["场景"], int(r["页码"])): float(r["综合差"]) for r in csv.DictReader(f)}
    detail = []
    blocks = []
    for book in books:
        name = book["label"]
        versions = book["versions"]
        keys = [name + "-v" + str(n) for n in (11, 12)]
        a, b = [
            AutoResult.model_validate_json((audit / (k + "-候选.json")).read_bytes()) for k in keys
        ]
        old, new = [read(audit / (k + "-输入.json")) for k in keys]
        assert old == new
        changed = table[keys[1]]["changed_pixels"]
        abl = table[keys[1]]["ablation"]
        grids = [[], []]
        for i, (p, q) in enumerate(zip(a.pages, b.pages, strict=True), 1):
            body = 1 < i < len(a.pages)
            facts = []
            for j, r in enumerate((p, q)):
                stat, _ = judge(
                    r.plan,
                    r.design_brief["intent"],
                    None,
                    "screen",
                    1,
                    6,
                    1,
                    0,
                    None,
                    new["pages"][i - 1].get("source_note"),
                )
                facts.append(stat)
                if body and stat["grid_reading"]:
                    grids[j].append(i)

            def case(stat):
                return ", ".join(
                    r["id"] + " " + format(stat["case_" + r["id"]], "+.2f")
                    for r in examples()
                    if "case_" + r["id"] in stat
                )

            def xml(k, i=i):
                with ZipFile(root / (k + ".pptx")) as z:
                    return z.read(f"ppt/slides/slide{i}.xml")

            sheet = xml(keys[0]) != xml(keys[1])
            state = (
                "画面相同"
                if i not in changed
                else (
                    "构图变化"
                    if p.selected != q.selected
                    else "同版式，排印有变化"
                    if sheet
                    else "页面 XML 相同，回读像素有差别"
                )
            )
            detail.append(
                [
                    name,
                    i,
                    p.plan.title,
                    state,
                    int(sheet),
                    *[s["grid_reading"] for s in facts],
                    *[s["case_vote"] for s in facts],
                    case(facts[1]),
                    int(i in abl["cases_changed"]),
                ]
            )
            if i not in changed:
                continue
            left, right = [v["pages"][i - 1] for v in versions]
            labels = ["旧版", "新版"]
            views = "".join(
                f'<figure><figcaption>{labels[j]}　{escape(r["name"])}</figcaption><img loading="lazy" alt="{escape(p.plan.title)}" src="{r["src"]}"></figure>'
                for j, r in enumerate([left, right])
            )
            why = (
                "候选初选受案例规则影响" if i in abl["cases_changed"] else "关闭案例规则后初选相同"
            )
            delta = deltas[name, i]
            blocks.append(
                (
                    name,
                    i,
                    f"<section><p>{name}　{i:02d}　·　{state}</p><h2>{escape(p.plan.title)}</h2><div>{views}</div><p>通用模型复测 {delta:+.3f}　　{why}</p></section>",
                )
            )
        print(name, grids)
    with (audit / "案例与结构对照.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "场景",
                "页码",
                "内容",
                "画面",
                "页面XML变化",
                "旧版重复行列",
                "新版重复行列",
                "旧版案例分",
                "新版案例分",
                "新版各例信号",
                "案例规则改变初选",
            ]
        )
        writer.writerows(detail)
    style = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>正文变化速览</title>
<style>body{margin:3vw auto;width:94%;max-width:1580px;background:#f1f4f7;color:#102740;font:16px/1.6 'Microsoft YaHei',sans-serif}section{border-top:1px solid #abc;margin-top:38px}h1,h2,p{margin:.6em 0}p,figcaption{font-size:15px;color:#395473}div{display:grid;grid-template-columns:1fr 1fr;gap:16px}img{width:100%;display:block;margin:6px 0;cursor:zoom-in}figure{margin:0}a{color:#084b98}dialog{padding:0;max-width:min(95vw,155vh);border:0}dialog img{margin:0;cursor:zoom-out}dialog::backdrop{background:#071c30ed}@media(max-width:760px){div{grid-template-columns:1fr}h2{font-size:19px}}</style>
<main><h1>正文变化速览</h1><p>每组使用相同底稿，左侧为 v11，右侧为 v12。手机上旧版在上。点击画面可以放大。</p>
<p>这里只列出 PowerPoint 回读像素发生变化的页。通用模型分差为新版减旧版，分数由同一模型复看成稿得出。它也参与了选版，不能据此推断设计师满意度。关闭案例规则的测试只复算初选。</p>
<nav><a href="逐页对照.html">查看全部页面</a>　<a href="年报与简报.html">对照年报和简报</a>　<a href="构图与复测.html">查看候选和分数</a></nav>"""
    end = """</main><dialog onclick="this.close()"><img alt="放大后的幻灯片"></dialog><script>const d=document.querySelector('dialog');document.querySelectorAll('main img').forEach(x=>x.onclick=()=>{d.firstChild.src=x.src;d.showModal()})</script></html>"""
    (root / "变化速览.html").write_text(
        style
        + "".join(x[2] for x in sorted(blocks, key=lambda x: (x[0] != "管理层简报", x[0], x[1])))
        + end,
        encoding="utf8",
    )


if __name__ == "__main__":
    main(sys.argv[1])
