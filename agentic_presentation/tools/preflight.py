"""Non-writing measurements and reversible, opt-in adjustments on an authored canvas."""

from contextlib import nullcontext
from math import ceil
from pathlib import Path

from PIL import Image
from pydantic import Field

from agentic_presentation.engines.html import browser_page, html, measure_overflow
from agentic_presentation.schemas import PagePlan, PhotoFrame, StrictModel, TextFrame

from .composition import line_count, text_height
from .freeform import compile_canvas, contrast, ground, intersects
from .pages import evaluate
from .workspace import Workspace, browser_path, safe_child, task


class Preflight(Workspace):
    plans: list[PagePlan] = Field(min_length=1, max_length=50)
    repair: bool = False
    measure_text: bool = True
    snap: float = Field(default=0.06, ge=0, le=0.2)


class Change(StrictModel):
    id: str
    field: str
    before: float
    after: float


class CanvasReport(StrictModel):
    plan: PagePlan
    changes: list[Change] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    image_fit: dict[str, float] = Field(default_factory=dict)
    lines: dict[str, int] = Field(default_factory=dict)


class Proof(StrictModel):
    ready: bool
    measured: bool
    pages: list[CanvasReport]


def can_place(box, layers, width):
    if box.x + box.width > width + 1e-6 or box.y + box.height > 7.500001:
        return False
    return all(
        other.id == box.id
        or other.id in box.over
        or box.id in other.over
        or not intersects(box, other)
        for other in layers
    )


def align(scene, width, limit):
    for layer in scene.layers:
        if layer.locked:
            continue
        for attr, points, edge in [("x", scene.x_guides, width), ("y", scene.y_guides, 7.5)]:
            current = getattr(layer, attr)
            guides = [v for v in points if 0 <= v <= edge and abs(v - current) <= limit + 1e-8]
            if guides:
                proposed = min(guides, key=lambda x: abs(x - current))
                if can_place(layer.model_copy(update={attr: proposed}), scene.layers, width):
                    setattr(layer, attr, proposed)


def protect(folder, report, frame, repair):
    path = safe_child(folder / "assets", report.plan.content[frame.id])
    if not path.is_file():
        return
    try:
        with Image.open(path, formats=("JPEG", "PNG")) as picture:
            ratio = picture.width * frame.height / (picture.height * frame.width)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return  # evaluate() reports a blocking asset diagnostic.
    kept = min(ratio, 1 / ratio)
    report.image_fit[frame.id] = round(kept, 4)
    if frame.fit == "contain" or kept >= 1 - 1e-7:
        return
    roi = frame.subject
    if roi is None:
        if kept < 0.65:
            report.warnings.append(
                f"{frame.id}: crop retains {kept:.0%}. Check subject or set subject bounds"
            )
        return
    attr, start, end = (
        ("focus_x", roi.left, roi.right) if ratio > 1 else ("focus_y", roi.top, roi.bottom)
    )
    # The viewport starts at focus * discarded fraction in source coordinates.
    lo = max(0, (end - kept) / (1 - kept))
    hi = min(1, start / (1 - kept))
    if lo > hi + 1e-7:
        report.blockers.append(
            f"{frame.id}: subject cannot fit. Use contain or change frame aspect"
        )
        return
    focus = getattr(frame, attr)
    if not lo - 1e-7 <= focus <= hi + 1e-7:
        if repair and not frame.locked:
            setattr(frame, attr, min(1, max(0, (lo + hi) / 2)))
        else:
            report.blockers.append(f"{frame.id}: adjust {attr} within {lo:.3f}..{hi:.3f}")


def lines(browser, frame, value, size):
    if browser is None:
        return line_count(value, frame.width, size)
    return browser.evaluate(
        """([id,size])=>{
        const el=document.getElementById(id);
        el.style.fontSize=size+'pt';
        el.style.height='auto';
        return Math.max(1, Math.round(el.getBoundingClientRect().height /
            parseFloat(getComputedStyle(el).lineHeight)));
    }""",
        [frame.id, size],
    )


def balance(browser, frame):
    """Search natural breaks without changing wording or exceeding the allowed font range."""
    return browser.evaluate(
        r"""([id,w,h,size,floor,phrases]) => {
      const el=document.getElementById(id);
      if(el.childElementCount)el.textContent=el.textContent;
      const node=el.firstChild;
      const text=node.textContent;
      const range=document.createRange();
      const cuts=new Set();
      if(Intl.Segmenter){
        const words=new Intl.Segmenter("zh",{granularity:"word"}).segment(text);
        for(const part of words)cuts.add(part.index);
      }
      const protectedCuts=new Set();
      for(const phrase of phrases){
        for(let pos=text.indexOf(phrase);pos>=0;pos=text.indexOf(phrase,pos+1)){
          for(let k=pos+1;k<pos+phrase.length;k++)protectedCuts.add(k);
        }
      }
      function scan(width){
        el.style.width=width+"in";
        const lines=[];
        let y=-1, off=0;
        for(const c of text){
          range.setStart(node,off); off+=c.length; range.setEnd(node,off);
          const rect=range.getBoundingClientRect();
          if(!lines.length || Math.abs(rect.top-y)>2){ lines.push(["",0]); y=rect.top; }
          lines.at(-1)[0]+=c; lines.at(-1)[1]+=rect.width;
        }
        return lines;
      }
      function cost(lines) {
        const lengths=lines.map(t=>t[1]);
        let cost=1-Math.min(...lengths)/Math.max(...lengths,1);
        let at=0;
        for(let i=1;i<lines.length;i++){
          at+=lines[i-1][0].length;
          if(cuts.size && !cuts.has(at))cost+=.7;
          if(protectedCuts.has(at))cost+=2;
          const a=lines[i-1][0].trimEnd(), b=lines[i][0].trimStart();
          if(/[，、。？！,.!?]$/.test(a)) cost-=.46;
          if(/\d$/.test(a) && /^(小时|分钟|天|秒|%|元|年|万|亿|\d)/.test(b)) cost+=2;
          if(/小$/.test(a) && /^时/.test(b)) cost+=1;
          if(/^[，。、；！？,.!?]/.test(b)) cost+=2;
          if(/^[\p{L}\p{N}]{0,2}[，。,.!！]?$/.test(b)) cost+=1;
        }
        return cost;
      }
      const first=scan(w);
      let best=[w,size], score=cost(first);
      // At most three points for typography. The fit pass separately handles overflow.
      for(let sizePt=size;sizePt>=Math.max(size-3,floor);sizePt--){
        el.style.fontSize=sizePt+"pt";
        const capacity=Math.floor((h*72/sizePt-.25+.000001)/1.2);
        for(let i=0;i<=40;i++){
          const width=i===0?w:Math.floor(w*(1-i/100)*1000)/1000;
          const candidate=scan(width);
          if(candidate.length>Math.min(first.length+1,capacity))break;
          const value=cost(candidate)+1.25*Math.max(0,candidate.length-first.length)+.35*(size-sizePt);
          if(value>score-.09)continue;
          const signature=candidate.map(t=>t[0]).join("\n");
          if([-.035,.035].some(d=>scan(width+d).map(t=>t[0]).join("\n")!==signature))continue;
          score=value; best=[width,sizePt];
        }
      }
      return best;
    }""",
        [
            frame.id,
            frame.width,
            frame.height,
            frame.size,
            frame.min_size or frame.size,
            frame.keep_together,
        ],
    )


def fit_text(browser, report, frame, width, repair):
    plan = report.plan
    value = plan.title if frame.id == "title" else plan.content[frame.id]
    if frame.vertical:
        # Horizontal line wrapping and width balancing are not valid for vertical-rl.
        # Chromium's final scroll-width and scroll-height checks include these frames.
        if browser is None:
            report.warnings.append(f"{frame.id}: measure vertical text with Chromium")
        else:
            report.lines[frame.id] = browser.evaluate(
                """id=>{
                const node=document.getElementById(id),range=document.createRange();
                range.selectNodeContents(node);
                return new Set(Array.from(range.getClientRects(),r=>Math.round(r.left))).size;
            }""",
                frame.id,
            )
        return
    allowed = repair and not frame.locked
    limit = frame.min_size if allowed and frame.min_size else frame.size
    size = frame.size
    while True:
        count = lines(browser, frame, value, size)
        h = ceil(text_height(size, count) * 1000) / 1000
        if h <= frame.height + 1e-6:
            break
        if (
            allowed
            and frame.grow
            and can_place(frame.model_copy(update={"height": h}), plan.canvas.layers, width)
        ):
            frame.height = h
            break
        if size <= limit:
            report.blockers.append(
                f"{frame.id}: reserve {h:.3f} inches for {count} lines at {size:g} pt or recompose"
            )
            report.lines[frame.id] = lines(browser, frame, value, frame.size)
            return
        size = max(limit, size - 1)
    frame.size = size
    if (
        allowed
        and browser is not None
        and frame.balance
        and frame.align == "left"
        and count > 1
        and "\n" not in value
    ):
        frame.width, frame.size = balance(browser, frame)
        browser.evaluate(
            "([k,w])=>{document.getElementById(k).style.width=w+'in'}", [frame.id, frame.width]
        )
        count = lines(browser, frame, value, frame.size)
    report.lines[frame.id] = count


def check_page(folder, spec, source, browser, request):
    plan = source.model_copy(deep=True)
    report = CanvasReport(plan=plan)
    scene = plan.canvas
    width = 40 / 3 if spec.aspect == "16:9" else 10
    if request.repair:
        align(scene, width, request.snap)
    if browser is not None:
        measure_overflow(browser, html(compile_canvas(plan, spec), None))
    for f in scene.layers:
        if isinstance(f, PhotoFrame):
            protect(folder, report, f, request.repair)
        elif isinstance(f, TextFrame):
            fit_text(browser, report, f, width, request.repair)
    for a, b in zip(source.canvas.layers, scene.layers, strict=True):
        for key in ("x", "y", "width", "height", "size", "focus_x", "focus_y"):
            if getattr(a, key, None) != getattr(b, key, None):
                report.changes.append(
                    Change(id=a.id, field=key, before=getattr(a, key), after=getattr(b, key))
                )
    result = evaluate(folder, spec, plan)
    report.blockers.extend(
        f"{i.element_id or 'slide'}: {i.message}"
        for i in result.validation.issues
        if i.blocks_delivery
    )
    slide = result.slide
    for i, el in enumerate(slide.elements):
        if el.type != "text":
            continue
        bg = ground(el, slide.elements[:i], slide.tokens.background)
        if bg is None:
            report.warnings.append(f"{el.id}: inspect text over photo or mixed background")
        elif contrast(el.color, bg) < (3 if el.font_size >= 18 else 4.5):
            report.warnings.append(f"{el.id}: low contrast {contrast(el.color, bg):.2f} on {bg}")
    if browser is not None:
        for key in measure_overflow(browser, html(slide, None)):
            report.blockers.append(f"{key}: Chromium overflow")
    return report


def preflight_canvas(folder: Path, request: Preflight) -> Proof:
    """Check one or more canvas plans without saving. repair=true may snap to guides, grow or shrink opted-in text and protect marked photo subjects. Inspect changes, then put_slide the returned plans."""
    spec = task(folder)
    if any(p.canvas is None for p in request.plans):
        raise ValueError("Provide canvas plans only. Use query_layouts for templates")
    if len({p.slide_id for p in request.plans}) != len(request.plans):
        raise ValueError("Duplicate slide ID")
    engine = nullcontext()
    if request.measure_text:
        chrome = browser_path()
        if not chrome:
            raise ValueError(
                "Chromium is required for measurements. Use measure_text=false for estimates"
            )
        engine = browser_page(chrome, 40 / 3 if spec.aspect == "16:9" else 10, 7.5)
    with engine as browser:
        reports = [check_page(folder, spec, p, browser, request) for p in request.plans]
    return Proof(
        ready=not any(r.blockers for r in reports), measured=request.measure_text, pages=reports
    )
