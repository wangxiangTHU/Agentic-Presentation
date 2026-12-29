"""Offline inspection of the real exported slides and preflight alternatives."""

import base64
import json
import re
from pathlib import Path
from urllib.parse import quote


def swatches(canvas):
    # Colors come from that slide's native shapes, including the unblended gradient stops.
    colors = {}

    def add(value):
        if isinstance(value, str) and re.fullmatch("#[0-9a-fA-F]{6}", value):
            colors[value.upper()] = None

    add(canvas.get("background"))
    for layer in canvas.get("layers", []):
        for key in ("fill", "color", "stroke"):
            add(layer.get(key))
        for _, v in (layer.get("material") or {}).get("stops") or []:
            add(v)
    return list(colors)[:8]


def deck(folder, version, href):
    from ..open_design import LABELS

    def file(name):
        return json.loads((folder / name).read_text(encoding="utf8"))

    audit, selection = file("design-audit.json"), file("selection.json")
    pages = []
    for p, plan in zip(audit["pages"], selection["pages"], strict=True):
        i = p["page"]
        shot = folder / "qa" / f"office-{i}.png"
        renderer = {"powerpoint": "PowerPoint", "libreoffice": "LibreOffice"}.get(
            audit["renderer"], audit["renderer"]
        )
        if not renderer or not shot.is_file():
            shot = folder / "qa" / f"slide-{i}.png"
            renderer = "浏览器预览"
        accepted = [
            t
            for t in plan["trials"]
            if t["rendered"] and not t["rejected"] and t["score"] is not None
        ]
        previews = [
            {
                "name": LABELS.get(t["variant"], t["variant"]),
                "chosen": t["variant"] == p["variant"],
                "src": "data:image/jpeg;base64," + t["thumbnail"],
            }
            for t in accepted
            if t.get("thumbnail")
        ]
        review = audit.get("visual_review", {})
        decision = ""
        if review.get("model"):
            checked = {r["position"] for r in review.get("reviewed", [])}
            decision = "本地偏好模型已评估" if review.get("head") else "本地 CLIP 已评估"
            if i in checked:
                decision += " · " + ("整稿复评采纳" if i in review["adopted"] else "复评保留初选")
        elif review.get("reason"):
            decision = review["reason"]
        pages.append(
            {
                "src": "data:image/png;base64," + base64.b64encode(shot.read_bytes()).decode(),
                "renderer": renderer,
                "title": p["title"],
                "name": LABELS.get(p["variant"], p["variant"]),
                "colors": swatches(plan["plan"].get("canvas") or {}),
                "review": decision,
                "goal": (p.get("brief") or {}).get("goal") or p.get("origin"),
                "verified": p.get("office_text_issues"),
                "warnings": sum(c["status"] == "warn" for c in p["checks"].values()),
                "missing": len(p.get("unmatched_text", [])),
                "contrast": p.get("contrast_min"),
                "eligible": len(accepted),
                "manual": p["manual"],
                "text": p["text_shapes"],
                "options": previews,
            }
        )
    return {
        "version": version,
        "href": quote(Path(href).name),
        "pages": pages,
        "attempts": audit["render_attempts"],
    }


def write(dest, groups):
    data = json.dumps(groups, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    dest.write_text(VIEW.replace("/*PAYLOAD*/", data), encoding="utf8")


VIEW = r"""<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AutoLayout 09 · 整套预览</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f0f2f1;color:#172827;font:14px/1.55 "Segoe UI","Microsoft YaHei",sans-serif}
header,nav,.tools,.row,.foot,.sw,#actions{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header{padding:14px 3vw;background:white;border-bottom:1px solid #dde2df}b.brand{font-size:19px;letter-spacing:-.7px}b i{font:700 13px Arial;color:#00735e}
nav{margin-left:2vw;gap:6px}button,a{cursor:pointer;border:0;font:inherit;color:inherit;border-radius:6px;background:transparent;padding:7px 13px;text-decoration:none}button:hover,a:hover{background:#deeae6}
button:focus-visible,a:focus-visible{outline:3px solid #009379}button:disabled{opacity:.3;cursor:default}button.active,.primary{background:#103f39;color:white}a.primary:hover{background:#01624e}
main{width:94%;margin:auto;max-width:2160px}.tools{margin:18px 0 12px}.sp{flex:1}#count{font:600 16px Consolas,monospace}#title{font-size:17px;font-weight:600}
#stage{display:grid;gap:1.4vw;align-items:start;justify-content:center;grid-template-columns:min(100%,max(720px,108vh))}
#stage.double{grid-template-columns:1fr 1fr}article{min-width:0}.slide{display:block;width:100%;aspect-ratio:16/9;object-fit:contain;background:white;cursor:zoom-in;box-shadow:0 3px 14px #0a211915}
.row,.foot{font-size:13px;color:#536562;gap:9px;margin:7px 0}.row strong{font-size:14px;color:#113c33}.foot{justify-content:center;font-size:12px;margin:18px}
.sw{margin-left:auto;gap:3px}.sw span{width:15px;height:15px;border:1px solid #182a2415;border-radius:50%}.note{font-size:13px;color:#48635e;margin:8px 0}
#rail,#choices{display:flex;gap:10px;overflow:auto;padding:8px 0 11px;justify-content:safe center}
#rail{border-top:1px solid #d6dedb;margin-top:12px;padding-top:16px}
#rail button,#choices button{padding:3px;background:white;border:2px solid transparent;flex:0 0 clamp(106px,9vw,163px);color:#394947;font-size:12px}
#rail button.active,#choices button.active{border-color:#00725a;color:#006450}#rail img,#choices img{width:100%;display:block}
#choices button{flex-basis:220px}#choices img{margin-bottom:6px}
dialog{border:0;padding:10px;max-width:99vw;max-height:99vh;background:#fff;border-radius:6px;cursor:zoom-out}dialog img{display:block;max-width:95vw;max-height:88vh;margin:auto}
dialog::backdrop{background:#081e1de0}#caption{text-align:center;margin:7px}#prev,#next,#compare,#other{background:white;font-weight:600}#compare.active,#other.active{background:#006353}
[hidden]{display:none!important}@media(max-width:800px){#stage.double{grid-template-columns:100%}.tools{gap:7px}#title{width:100%;order:5}nav{margin:0}header{gap:5px}.tools button,header a{padding:6px 9px}#stage{grid-template-columns:100%}}
</style>
<header><b class="brand">AutoLayout <i>09</i></b><nav id="tabs"></nav><div class="sp"></div><div id="actions"></div></header>
<main><div class="tools"><button id="prev" title="上一页">←</button><span id="count"></span><button id="next" title="下一页">→</button>
<span id="title"></span><div class="sp"></div><button id="compare">逐页对照</button><button id="other">候选方案</button></div>
<div id="stage"></div><section id="alts" hidden><div class="note" id="tip"></div><div id="choices"></div></section>
<div id="rail"></div><div class="foot" id="memo"></div></main>
<dialog id="zoom" aria-label="放大预览"><img id="big" alt="放大预览"><div id="caption"></div></dialog>
<script>
'use strict';
const books=/*PAYLOAD*/, $=id=>document.getElementById(id);
const el=(tag,parent,text,cls)=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;parent.append(n);return n};
let b=0,i=0,both=books[0].versions.length>1,options=false;
const pad=n=>String(n).padStart(2,'0');
function zoom(src,t){$('big').src=src;$('caption').textContent=t+'　·　点击关闭';$('zoom').showModal()}
$('zoom').onclick=()=>$('zoom').close();
function show(){
const group=books[b],all=group.versions,last=all.at(-1),pages=last.pages,p=pages[i];
$('count').textContent=pad(i+1)+' / '+pad(pages.length);$('title').textContent=p.title;
$('prev').disabled=!i;$('next').disabled=i===pages.length-1;
$('compare').hidden=all.length===1;$('compare').classList.toggle('active',both);
$('compare').textContent=both?'只看新版':'逐页对照';$('other').hidden=!p.options.length;$('other').classList.toggle('active',options);
$('stage').classList.toggle('double',both);$('stage').replaceChildren();$('actions').replaceChildren();
for(const v of both?all:[last]){
 const q=v.pages[i],box=el('article',$('stage')),top=el('div',box,null,'row');
 el('strong',top,v.version+'　'+q.name);el('span',top,q.renderer);
 const sw=el('div',top,null,'sw');for(const hex of q.colors){let chip=el('span',sw);chip.style.backgroundColor=hex;chip.title=hex}
 const img=el('img',box,null,'slide');img.src=q.src;img.alt=q.title;img.onclick=()=>zoom(q.src,v.version+'　'+q.title);
 const facts=[(q.manual?'手选':'自动选版')+' · '+q.eligible+' 个可用方案',q.text+' 个文本框'];
 if(q.verified!=null)facts.push(q.verified.length?q.verified.length+' 处文字待复核':'字框核对通过');
 if(q.missing)facts.push(q.missing+' 处文字未匹配');if(q.warnings)facts.push(q.warnings+' 项提示');
 if(q.contrast!=null)facts.push('最低对比度 '+Number(q.contrast).toFixed(1)+'∶1');
 el('div',box,facts.join('　'),'row');el('div',box,[q.goal,q.review].filter(Boolean).join('　·　'),'note');
 const link=el('a',$('actions'),v.version+' PPTX ↓',v===last?'primary':'');link.href=v.href;link.download='';
}
$('alts').hidden=!options||!p.options.length;$('choices').replaceChildren();
if(options){$('tip').textContent=last.version+' 通过筛选的浏览器缩略图　·　点击放大，成稿请以上方回读为准';
 for(const t of p.options){const btn=el('button',$('choices'),null,t.chosen?'active':'');const pic=el('img',btn);pic.src=t.src;pic.alt=t.name;el('span',btn,(t.chosen?'已选　':'')+t.name);btn.onclick=()=>zoom(t.src,t.name+' · 候选预览')}}
Array.from($('tabs').children).forEach((t,k)=>t.classList.toggle('active',k===b));
Array.from($('rail').children).forEach((t,k)=>t.classList.toggle('active',k===i));
const active=$('rail').children[i];$('rail').scrollLeft+=active.getBoundingClientRect().left-$('rail').getBoundingClientRect().left+active.offsetWidth/2-$('rail').clientWidth/2;
$('memo').textContent=all.map(v=>v.version+' 全稿渲染 '+v.attempts+' 次').join('　/　')+'　　 ← → 翻页　·　点击画面放大　·　悬停色块查看色值';
}
function change(k){
 b=k;i=0;$('rail').replaceChildren();
 books[b].versions.at(-1).pages.forEach((p,n)=>{const t=el('button',$('rail'));t.onclick=()=>{i=n;show()};t.title=p.title;
 const pic=el('img',t);pic.src=p.src;pic.alt=p.title;el('span',t,pad(n+1))});show()
}
books.forEach((g,k)=>{el('button',$('tabs'),g.label).onclick=()=>change(k)});
$('compare').onclick=()=>{both=!both;show()};$('other').onclick=()=>{options=!options;show()};
$('prev').onclick=()=>{i--;show()};$('next').onclick=()=>{i++;show()};
document.addEventListener('keydown',e=>{if($('zoom').open||e.altKey||e.ctrlKey)return;if(e.key==='ArrowRight')$('next').click();if(e.key==='ArrowLeft')$('prev').click()});change(0)
</script></html>"""
