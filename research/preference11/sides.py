"""Show the same content in two directions at once. Embed only original Office previews."""

import json
import sys
from html import escape
from pathlib import Path


def main(folder):
    folder = Path(folder)
    html = (folder / "逐页对照.html").read_text("utf8")
    books, _ = json.JSONDecoder().raw_decode(html.split("const books=", 1)[1])
    review, briefing = (
        next(b for b in books if b["label"] == name) for name in ("年终总结", "管理层简报")
    )
    sections = []
    nav = []
    for i in range(1, len(review["versions"][0]["pages"]) - 1):
        pages = [b["versions"][v]["pages"][i] for v in (0, 1) for b in (review, briefing)]
        assert len({x["title"] for x in pages}) == 1
        nav.append(f'<button type="button" onclick="show({i - 1})">{i + 1:02d}</button>')
        cells = []
        for j, x in enumerate(pages):
            assert x["renderer"] == "PowerPoint" and x["src"].startswith("data:image/")
            scene = ("年终总结", "管理层简报")[j % 2]
            label = escape(x["name"])
            cells.append(
                f'<figure><figcaption><b>v{10 + j // 2}</b>　{scene}　<span>{label}</span></figcaption><button type="button" aria-label="放大 {scene} {label}" onclick="zoom(this)"><img src="{x["src"]}" alt="{scene} {label}"></button></figure>'
            )
        sections.append(
            f"<section hidden><h2>{escape(pages[0]['title'])}</h2><div>{''.join(cells)}</div></section>"
        )
    start = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>同页对照 · 年终总结和管理层简报</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f0f3f5;color:#102b41;font:15px/1.5 "Microsoft Yahei",sans-serif}main{max-width:1600px;margin:auto;padding:1rem 2.6vw 2rem}
header,nav{display:flex;align-items:center;gap:1.2rem;flex-wrap:wrap}header{justify-content:space-between;border-bottom:1px solid #b6c5d0;padding-bottom:10px}h1{font-size:20px;margin:0}a,b{color:#006353}a{text-decoration:underline;text-underline-offset:4px}nav{margin:14px 0;gap:8px}button{font:inherit;border:0;color:inherit;cursor:pointer;padding:0}nav button{background:white;padding:6px 14px;font-weight:bold;border-radius:2px}button[aria-pressed=true]{background:#006353;color:white}h2{margin:6px 0 4px;font-size:clamp(18px,1.6vw,28px)}
div{display:grid;grid-template-columns:1fr 1fr;gap:15px 21px}figure{margin:0;min-width:0}figcaption{padding-bottom:5px;font-weight:bold}figcaption span,small{color:#526477;font-size:13px;font-weight:400}figure button,img{width:100%;display:block;cursor:zoom-in}dialog{margin:auto;padding:0;border:0;width:min(96vw,145vh)}dialog img{cursor:zoom-out}dialog::backdrop{background:#081524cf}p{max-width:80em;line-height:1.8}
@media(max-width:750px){div{grid-template-columns:1fr}header{gap:8px}nav button{padding:7px 11px}}
</style>
<main><header><h1>同一份底稿，两个阅读场景</h1><span><a href="逐页对照.html">查看全部 31 页</a>　　 <a href="构图与复测.html#results">查看模型复测</a></span></header>
<nav>正文页　"""
    end = (
        """　<small>用 ← → 切换页码，点画面放大，按 Esc 返回。</small></nav>
<article>"""
        + "".join(sections)
        + """</article>
<p>每组上排为 v10，下排为 v11。两列逐页使用同一组数据和文案，年报与简报各自保留原主色。画面取自 PowerPoint 回读，点击缩略图查看原始比例。</p>
<dialog onclick="this.close()"><img alt="PowerPoint 回读画面"></dialog>
<script>
const slots=[...document.querySelectorAll('section')],keys=[...document.querySelectorAll('nav button')],pop=document.querySelector('dialog');let cur=0;
function show(n){cur=(n+slots.length)%slots.length;slots.forEach((el,i)=>{el.hidden=cur!==i;keys[i].setAttribute('aria-pressed',String(i===cur))})}
function zoom(el){pop.querySelector('img').src=el.firstElementChild.src;pop.showModal()}
document.addEventListener('keydown',e=>{if(!pop.open && ['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();show(cur+(e.key==='ArrowRight'?1:-1))}})
show(0)
</script></main></html>"""
    )
    (folder / "年报与简报.html").write_text(start + "".join(nav) + end, encoding="utf8")


if __name__ == "__main__":
    main(sys.argv[1])
