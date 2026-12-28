"""Probe an isolated, trusted Dashi checkout in an offline Chromium context.

Observe synchronous React mounts and media source references, not visual correctness.
No rendered pages are retained. Run catalog_probe.mjs first.
"""

import argparse
import json
from pathlib import Path

from agentic_presentation.engines.html import browser_page
from agentic_presentation.tools.workspace import browser_path

PROBE = """async rows => {
  const out=[];
  const canvas=document.createElement("canvas");
  canvas.width=4;
  canvas.height=3;
  const tests=Array.from({length:6},(_,i)=>{canvas.width=4+i;return canvas.toDataURL();});
  const waitFrame=()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
  for(const row of rows) {
    const shell=document.createElement("section");
    shell.className="slide imported-theme-slide";
    shell.dataset.layout=row.key;
    shell.dataset.themePack=row.theme;
    const root=document.createElement("div");
    root.className="imported-theme-root";
    root.dataset.pageKey=row.key;
    root.dataset.themeKey=row.theme;
    shell.appendChild(root);
    document.getElementById("deck").appendChild(shell);
    const state={key:row.key, mounted:false, testCount:0, references:0};
    try {
      const render = values => window.__renderRuntimeSlide(shell,values,{suppressMotion:true});
      state.mounted=Boolean(render({}) && root.firstElementChild);
      state.slotNodes=root.querySelectorAll("image-slot").length;
      const host=row.hosts.find(h=>h.initial && h.field);
      if(host && row.fits.length) {
        const countRefs=()=>{
          const nodes=[...root.querySelectorAll("img,image-slot,image,[style]")];
          return tests.map(test=>nodes.filter(e=>[e.getAttribute("src"),e.getAttribute("href"),
            e.style.backgroundImage].some(v=>v?.includes(test))).length);
        };
        state.attempts=[];
        for(const n of row.fits) {
          const values={[host.field]:tests.slice(0,n)};
          if(host.countKey) values[host.countKey]=n;
          const updated=Boolean(render(values));
          const immediate=countRefs().filter(Boolean).length;
          await waitFrame();
          const baseline=countRefs();
          const settled=baseline.filter(Boolean).length;
          const fixes={
            theme06_page025:{layout:"media"},theme06_page052:{layout:"media"},
            theme07_page009:{cardCount:n},theme11_page010:{avatarCount:true},
            theme11_page014:{avatarCount:true},theme12_page030:{showReflection:false}
          };
          const adjustment=fixes[row.key] || {};
          let counts=baseline;
          if(Object.keys(adjustment).length) {
            render({...values,...adjustment});
            await waitFrame();
            counts=countRefs();
          }
          const observed=counts.filter(Boolean).length;
          state.attempts.push({n,updated,immediate,settled,adjustment,observed,
            elements:baseline.reduce((a,b)=>a+b),finalNodes:counts.reduce((a,b)=>a+b)});
        }
        state.testCount=state.attempts.length;
        state.references=Math.max(...state.attempts.map(a=>a.observed));
      }
    } catch(err) { state.error=err.name; }
    finally { window.__releaseRuntimeSlide(shell); shell.remove(); }
    out.push(state);
  }
  return out;
}"""


def run(checkout: Path, catalog: Path, output: Path):
    source = json.loads(catalog.read_text(encoding="utf8"))
    chrome = browser_path()
    if not chrome:
        raise RuntimeError("Chromium is required")
    runtime = checkout / "skills/dashi-ppt/project/dist/theme-runtime"
    rows = []
    with browser_page(chrome, 20, 11.25) as page:
        for theme in source["summaries"]:
            key = theme["key"]
            if key not in {f"theme{i:02d}" for i in range(1, 13)}:
                raise ValueError("Unexpected theme")
            page.goto("about:blank")
            page.set_content('<div id="deck"></div>')
            page.add_script_tag(path=runtime / f"imported-theme-runtime.{key}.js")
            batch = page.evaluate(PROBE, [r for r in source["rows"] if r["theme"] == key])
            print(
                key,
                len(batch),
                sum(b["mounted"] for b in batch),
                sum(b["testCount"] > 0 for b in batch),
                sum(b["references"] > 0 for b in batch),
                flush=True,
            )
            rows.extend(batch)
    assert len(rows) == len(source["rows"])
    output.write_text(json.dumps(rows, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("checkout", "catalog", "output"):
        parser.add_argument(name, type=Path)
    run(**vars(parser.parse_args()))
