"""Content-only atomic inputs, rendered candidates and joint sequence selection."""

import base64
import itertools
from collections import Counter
from colorsys import hls_to_rgb, rgb_to_hls
from io import BytesIO
from pathlib import Path
from typing import Literal

from PIL import Image
from pydantic import Field

from agentic_presentation.engines.html import browser_page, html, image_url, measure_overflow, png
from agentic_presentation.engines.validation import font_available
from agentic_presentation.references import lookup
from agentic_presentation.schemas import (
    Color,
    Copy,
    Evidence,
    Identifier,
    ImagePlacement,
    PagePlan,
    StrictModel,
    Subject,
)

from . import academy, artboard, body, open_design, sectors, studio_lab
from . import decisions as library
from . import design_grammar as grammar
from .atomic import Compose, compose_atomic_slide
from .atomic_catalog import LAYOUTS, AtomicContent, Lookup, find_atomic_layouts
from .atomic_themes import ThemeKey, ThemeTokens, palettes
from .editions import PAGES, get_art_directions
from .editorial import editorial, paired, unit_size
from .freeform import contrast
from .pages import evaluate
from .preflight import Preflight, check_page
from .visual import probe, reading, rgb
from .workspace import Empty, Workspace, browser_path, safe_child, task


class RawPage(StrictModel):
    content: AtomicContent
    tags: list[str] = Field(default_factory=list, max_length=12)
    source_note: str | None = Field(None, max_length=48, min_length=1, pattern=r"\S")
    slide_id: Identifier | None = None
    purpose: Copy | None = None
    placement: ImagePlacement | None = None
    subject: Subject | None = None
    evidence: list[Evidence] = Field(default_factory=list, max_length=30)
    source_claim_ids: list[Identifier] = Field(default_factory=list, max_length=30)


Choice = ThemeKey | Literal["auto", "ink", "paper", "vermilion", "cobalt"] | ThemeTokens


class Story(sectors.Context):
    pages: list[RawPage] = Field(min_length=1, max_length=50)
    theme: Choice = "auto"
    style: Identifier | None = None
    accent: Color | None = None
    direction: open_design.Direction = "auto"


class AutoRequest(Story, Workspace):
    keep_candidates: bool = False


class Trial(StrictModel):
    variant: str
    thumbnail: str | None = None
    candidate: PagePlan | None = None
    source: str | None = None
    native_shapes: int = 0
    preference: float = 0
    diagnostics: dict[str, float] = Field(default_factory=dict)
    score: float | None = None
    rejected: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    contrast_min: float | None = None
    photo_fraction: float = 0
    brightness: float = 0
    rendered: bool = False
    attempts: int = 0
    family: str = ""
    group: str = ""
    layout: str = ""
    metrics: dict[str, float] = Field(default_factory=dict)
    signature: tuple[int, ...] = Field(default=(), exclude=True)


class PageChoice(StrictModel):
    advice: grammar.Advice | None = None
    layout: str
    selected: str
    manual: bool = False
    trials: list[Trial]
    plan: PagePlan


class AutoResult(StrictModel):
    theme: ThemeTokens
    pages: list[PageChoice]
    renders: int
    sequence_changes: int


def photo_theme(folder, pages):
    # One color decision for the whole deck. Equal samples per distinct photo.
    bins = Counter()
    names = dict.fromkeys(r.content.image for r in pages if r.content.image)
    for index, name in enumerate(names):
        local = Counter()
        path = safe_child(folder / "assets", name)
        if not path.is_file():
            raise ValueError(f"Missing image: {name}")
        try:
            with Image.open(path, formats=("PNG", "JPEG")) as im:
                sample = im.convert("RGB").resize((40, 30))
                for x in range(40):
                    for y in range(30):
                        r, g, b = sample.getpixel((x, y))
                        h, l, s = rgb_to_hls(r / 255, g / 255, b / 255)
                        if 0.12 < l < 0.86 and s > 0.35:
                            local[round(h * 30) % 30] += s**4 * (1 - abs(l - 0.48))
        except (OSError, Image.DecompressionBombError) as exc:
            raise ValueError(f"Unreadable image: {name}") from exc
        # A broad saturated sky in one shot must not drown out a motif in several.
        # Weight the lead once more than each subsequent photo.
        total = sum(local.values())
        if total >= 3:
            for code, mass in local.items():
                weight = mass / total * (1.35 if index == 0 else 1)
                bins[code] += weight
                bins[(code - 1) % 30] += weight * 0.28
                bins[(code + 1) % 30] += weight * 0.28
    if not bins:
        return palettes()["consulting"]
    hue = bins.most_common(1)[0][0] / 30

    def color(l, s):
        return "#" + "".join(f"{round(v * 255):02X}" for v in hls_to_rgb(hue, l, s))

    t = palettes()["magazine"]
    t.background = "#FAF8F3"
    t.foreground = color(0.078, 0.14)
    t.surface = color(0.93, 0.17)
    t.neutral_bar = color(0.55, 0.08)
    t.secondary = color(0.30, 0.06)
    t.on_accent = t.background
    for i in range(45, 16, -1):
        t.accent = color(i / 100, 0.82)
        if contrast(t.accent, t.background) >= 5:
            break
    t.title_font = next(
        (n for n in ("Noto Serif SC", "Noto Serif CJK SC", "Songti SC") if font_available(n)),
        t.title_font,
    )
    t.number_font = next(
        (n for n in ("Bodoni MT", "Times New Roman") if font_available(n)), t.number_font
    )
    t.margin = 0.72
    t.gap = 0.26
    t.display_pt = 55
    t.body_pt = 19
    t.label_pt = 15
    return t


def theme_for(folder, request):
    # References are intentionally absent. Only the user's inputs can set appearance.
    if isinstance(request.theme, ThemeTokens):
        t = request.theme.model_copy()
    elif request.theme == "ink":
        t = palettes()["consulting"].model_copy(
            update={
                "accent": "#29353C",
                "foreground": "#171F24",
                "background": "#FCFCFA",
                "on_accent": "#FFFFFF",
                "secondary": "#48535A",
                "surface": "#EEF0EF",
                "neutral_bar": "#9AA5A8",
                "display_pt": 51,
                "body_pt": 19,
                "heading_pt": 32,
                "margin": 0.77,
                "gap": 0.28,
            }
        )
    elif request.theme == "auto":
        t = photo_theme(folder, request.pages)
    elif request.theme in palettes():
        t = palettes()[request.theme]
    else:
        t = get_art_directions(folder, Empty()).palettes[request.theme].model_copy()
    if request.accent:
        color = request.accent.upper()
        t.accent = (
            color
            if contrast(color, t.background) >= 4.8
            else academy.ink_color(color, t.background)
        )
        t.on_accent = max(["#FFFFFF", "#080A0C"], key=lambda ink: contrast(t.accent, ink))
        t.neutral_bar = mix(t.accent, t.background, 0.56)
        t.surface = mix(t.accent, t.background, 0.925)
    return t


def inputs(folder, pages, *, asset_root=None):
    selected = []
    for i, row in enumerate(pages, 1):
        hit = find_atomic_layouts(folder, Lookup(content=row.content, tags=row.tags, limit=15))
        keys = [l.key for l in hit.candidates]
        if not keys:
            issues = [
                s
                for ss in sorted(
                    hit.rejected.values(),
                    key=lambda group: (
                        sum(s.reason in ("unsupported", "required") for s in group),
                        len(group),
                    ),
                )
                for s in ss
                if s.reason in ("max_chars", "single_paragraph")
            ]
            why = next(
                (f"{s.path} {s.reason} {s.limit or ''}" for s in issues),
                "check required fields and tags",
            )
            raise ValueError(f"Page {i}: no matching component, {why}")
        if row.tags:
            best = max(len(hit.matched_tags[k]) for k in keys)
            keys = [k for k in keys if len(hit.matched_tags[k]) == best]
        if len(keys) > 1:
            preferred = (
                "cover"
                if i == 1
                else "closing"
                if i == len(pages)
                else "split"
                if row.content.image
                else "quote"
            )
            if preferred not in keys:
                raise ValueError(f"Page {i}: use a content tag to distinguish {', '.join(keys)}")
            keys = [preferred]
        if row.source_note and row.source_note.splitlines() != [row.source_note]:
            raise ValueError(f"Page {i}: single line required for source_note")
        if (row.placement or row.subject) and not row.content.image:
            raise ValueError(f"Page {i}: missing image slot")
        if row.content.image:
            path = safe_child(
                asset_root if asset_root is not None else folder / "assets", row.content.image
            )
            if not path.is_file():
                raise ValueError(f"Page {i}: missing {path.name}")
        selected.append(
            (
                keys[0],
                row.model_copy(
                    update={
                        "slide_id": row.slide_id or f"page{i}",
                        "purpose": row.purpose or LAYOUTS[keys[0]].guidance,
                    }
                ),
            )
        )
    if len({r.slide_id for _, r in selected}) != len(pages):
        raise ValueError("Duplicate page IDs")
    return selected


def options(key, row):
    c = row.content
    if not row.source_note or key not in PAGES or (key in ("cover", "closing") and not c.image):
        yield "standard"
    if key not in PAGES:
        yield "reverse"
        return
    if c.image:
        if not row.placement or row.placement.fit == "cover":
            for side in ("left", "right", "bottom"):
                yield "bleed-" + side
        for side in ("left", "right"):
            yield "spread-" + side
    elif key == "chart" and unit_size(c):
        yield "tally"
    elif key == "kpi" and paired(c):
        yield "pair"
    if key in ("kpi", "chart") or c.image:
        yield from ("report", "poster", "folio")


def mix(a, b, bias):
    rgb = zip(bytes.fromhex(a[1:]), bytes.fromhex(b[1:]), strict=True)
    return "#" + "".join(f"{round(x * (1 - bias) + y * bias):02X}" for x, y in rgb)


def project(folder, key, row, t, name, strength):
    if name.startswith(("bleed-", "spread-")) or name in ("tally", "pair"):
        return editorial(row, key, name, t, strength)
    kw = row.model_dump()
    if name == "reverse":
        # Swap paper and ink as a pair. Keep sufficient text contrast.
        t = t.model_copy(
            update={
                "background": t.foreground,
                "foreground": t.background,
                "secondary": t.background,
                "surface": mix(t.foreground, t.background, 0.115),
                "accent": mix(t.accent, t.background, 0.68),
                "on_accent": t.foreground,
            }
        )
    if name in ("standard", "reverse"):
        kw["source_note"] = None
    else:
        kw["treatment"] = name
    plan = compose_atomic_slide(folder, Compose(**kw, theme=t, layout=key)).plan
    if row.source_note and not kw["source_note"]:
        raw = plan.model_dump()
        raw["content"]["source"] = row.source_note
        raw["canvas"]["layers"].append(
            {
                "id": "source",
                "kind": "text",
                "x": t.margin,
                "y": 6.96,
                "width": 40 / 3 - 2 * t.margin,
                "height": 0.34,
                "size": 13,
                "font_family": t.body_font,
                "color": t.secondary,
            }
        )
        plan = PagePlan.model_validate(raw)
    return plan


def assess(slide, browser, trial, photo):
    """Evaluate the actual preview. Reject missing ink, clipping and poor contrast."""
    errors = measure_overflow(
        browser, html(slide, None, defer_media=photo is not None), single_image=photo
    )
    trial.rendered = True
    trial.attempts += 1
    if errors:
        return ["overflow: " + ", ".join(errors)]
    picture = rgb(png(browser))
    screen = picture.convert("L")
    values = screen.resize((8, 5))
    trial.signature = tuple(values.getpixel((x, y)) for y in range(5) for x in range(8))
    trial.brightness = round(sum(trial.signature) / len(trial.signature) / 255, 3)
    texts = [e for e in slide.elements if e.type == "text"]
    if photo is not None and not trial.variant.startswith(
        ("bleed-", "edu", "apple-photo", "keynote-")
    ):
        # No text overlays in these candidates. Skip re-encoding the picture in glyph masks.
        browser.evaluate("()=>{document.images[0].style.visibility='hidden'}")
    samples = probe(browser, slide)
    checks = [reading(e, samples[e.id], e.color) for e in texts]
    trial.contrast_min = min((v.p10 or 0 for v in checks), default=0)
    weak = [v.id for v in checks if v.weak]
    if weak:
        return ["low contrast: " + ", ".join(weak)]
    sizes = sorted(e.font_size for e in texts if e.id != "source")
    hierarchy = sizes[-1] / max(14, sizes[0])
    photos = [e for e in slide.elements if e.type == "image"]
    fraction = sum(e.width * e.height for e in photos) / (slide.width * slide.height)
    trial.photo_fraction = round(fraction, 3)
    trial.family = (
        "immersive"
        if fraction > 0.95
        else "photo-left"
        if photos and photos[0].x < 1
        else "photo-right"
        if photos
        else "marks"
        if any(e.role == "bar" or e.id.startswith("tick") for e in slide.elements)
        else "type"
    )
    score = 55 + min(hierarchy, 3) * 3 + min(5, trial.contrast_min) * 1.3
    score -= grammar.reading_order(browser, slide, trial)
    score -= studio_lab.evaluate_pixels(screen, trial)
    trial.reasons.append(
        f"字号层级 {hierarchy:.1f} 倍，文字最低局部对比度 {trial.contrast_min:.1f}"
    )
    # Measure short final lines in the browser, retaining all original text.
    orphans = browser.evaluate("""() => [...document.querySelectorAll('div')].filter(el=>{
        if(!el.textContent.trim()||getComputedStyle(el).writingMode!='horizontal-tb')return false;
        const r=document.createRange();r.selectNodeContents(el);
        const rects=[...r.getClientRects()].filter(x=>x.width>0);
        if(rects.length<2||rects[0].top===rects.at(-1).top)return false;
        return rects.at(-1).width<parseFloat(getComputedStyle(el).fontSize)*1.6;
        }).map(n=>n.id)""")
    if orphans:
        score -= 6 * len(orphans)
        trial.reasons.append("短尾行 " + ", ".join(orphans))
    if photos:
        # Reserve enough space for the picture without rewarding full-bleed by default.
        score += 11 - max(0, 0.43 - fraction) * 20
        trial.reasons.append(f"图片占版面 {fraction:.0%}")
        if fraction > 0.95:
            # Penalize text on visually busy regions, even when it passes contrast.
            e = next(x for x in texts if x.id == "title")
            browser.evaluate("""()=>{document.getElementById("exposure")?.remove();
              document.querySelectorAll("div").forEach(d=>{if(d.textContent.trim())d.style.visibility="hidden"});}""")
            base = rgb(png(browser)).convert("L")
            tile = base.crop(
                (
                    int(96 * e.x),
                    int(96 * e.y),
                    int(96 * (e.x + e.width)),
                    int(96 * (e.y + e.height)),
                )
            )
            score -= studio_lab.photo_cost(tile, trial)
            tile = tile.resize((18, 10))
            rough = (
                sum(
                    abs(tile.getpixel((x, y)) - tile.getpixel((x - 1, y)))
                    for y in range(10)
                    for x in range(1, 18)
                )
                / 170
            )
            score -= min(8, rough / 5)
            trial.reasons.append(f"标题下方明暗变化 {rough:.1f}")
    if trial.variant == "pair":
        score += 4
        trial.reasons.append("同单位双指标并列，其他单位降低字号")
    if trial.variant == "tally":
        score += 3
        trial.reasons.append("等量刻度可精确表示全部数值")
    if trial.variant == "tally" and trial.layout == "chart" and len(texts) > 9:
        score -= 2
    if trial.variant == "reverse":
        # Default to a stable reading surface for information-heavy pages.
        if trial.layout in ("quote", "focus"):
            score += 2
        else:
            score -= 8
    if trial.thumbnail is not None:
        picture.thumbnail((480, 270), Image.Resampling.LANCZOS)
        with BytesIO() as data:
            picture.save(data, format="JPEG", quality=88)
            trial.thumbnail = base64.b64encode(data.getvalue()).decode("ascii")
    trial.score = round(score, 2)
    return []


def evaluate_trial(
    folder, spec, browser, key, row, t, name, trial, workspace_id, photo, prepared=None, lab=None
):
    bleed = name.startswith("bleed-")
    for strength in (0.27, 0.68, 0.95) if bleed else (0,):
        plan = prepared or project(folder, key, row, t, name, strength)
        original = plan
        if lab and plan.canvas:
            plan = plan.model_copy(deep=True)
            lab.refine(folder, plan, row, trial)
        flight = Preflight(workspace_id=workspace_id, plans=[plan], repair=True, snap=0)
        review = check_page(folder, spec, plan, browser, flight)
        if review.blockers and trial.diagnostics.get("pretext_adjusted"):
            review = check_page(folder, spec, original, browser, flight)
            trial.diagnostics.update(pretext_adjusted=0, break_gain=0)
            trial.diagnostics.pop("crop_x", None)
            trial.diagnostics.pop("crop_y", None)
            trial.reasons.append("收窄后出现溢出，退回原行宽")
        if review.blockers:
            trial.rejected = review.blockers[:3]
            return None
        plan = review.plan
        compiled = evaluate(folder, spec, plan).slide
        errors = assess(compiled, browser, trial, photo)
        if not errors:
            if bleed and strength:
                trial.reasons.append(f"文字区自动加深 {strength:.0%}")
            if any(ch.field.startswith("focus") for ch in review.changes):
                trial.reasons.append("按主体边界修正照片焦点")
            if review.image_fit:
                kept = min(review.image_fit.values())
                trial.reasons.append(f"原图保留 {kept:.0%}")
                trial.score = round(trial.score - (1 - kept) * 9, 2)
            return plan
        if not errors[0].startswith("low contrast"):
            break
    trial.rejected = errors
    return None


def repeat_cost(a, b):
    same_tone = abs(a.brightness - b.brightness) < 0.17
    if a.layout == "divider" or b.layout == "divider":
        return 0 if not same_tone else 1
    if a.metrics and b.metrics and a.group != "structure" and b.group != "structure":
        # Reward consistent heading rails for bodies even when the information changes.
        shifted = abs(a.metrics["title_left"] - b.metrics["title_left"]) > 0.22
        vertical = abs(a.metrics["title_top"] - b.metrics["title_top"]) > 0.26
        drift = abs(a.metrics["title_pt"] - b.metrics["title_pt"]) > 4
        if a.family.startswith("photo") or b.family.startswith("photo"):
            return 1
        return (
            2 * shifted
            + 2 * vertical
            + drift
            + (1 if a.variant.endswith("-target") or b.variant.endswith("-target") else 4)
            * (not same_tone)
            + 4 * (a.variant == b.variant and a.layout == b.layout)
        )
    if a.group == b.group and a.group in ("data", "logic") and a.layout != b.layout:
        return 0 if same_tone else 6
    if (
        a.layout
        and a.layout != b.layout
        and a.variant in ("standard", "reverse")
        and b.variant in ("standard", "reverse")
    ):
        # Two different components already provide variety, even on the same paper.
        return 2 if same_tone else 0
    similar = (
        sum(abs(u - v) for u, v in zip(a.signature, b.signature, strict=True))
        / max(1, len(a.signature))
        < 30
    )
    return (
        (6 if a.family == b.family else 0)
        + (5 if same_tone and similar else 0)
        + (3 if a.variant == b.variant else 0)
    )


def sequence(rows):
    """Where feasible, use one treatment for all chapter transitions in the deck."""
    sections = [i for i, options in enumerate(rows) if options[0].layout == "divider"]
    common = (
        set.intersection(*({t.variant for t in rows[i]} for i in sections))
        if len(sections) > 1
        else set()
    )
    if not common:
        return best_sequence(rows)[1]
    results = []
    for variant in sorted(common):
        allowed = [
            [k for k, t in enumerate(opts) if i not in sections or t.variant == variant]
            for i, opts in enumerate(rows)
        ]
        score, path = best_sequence(
            [[row[k] for k in keys] for row, keys in zip(rows, allowed, strict=True)]
        )
        results.append((score, [indices[j] for indices, j in zip(allowed, path, strict=True)]))
    return max(results, key=lambda x: x[0])[1]


def best_sequence(rows):
    """Exact dynamic programming on adjacent page pairs. Stable tie order."""
    choices = [(t.score, [i]) for i, t in enumerate(rows[0])]
    for earlier, now in itertools.pairwise(rows):
        choices = [
            max(
                (
                    (value + t.score - repeat_cost(earlier[path[-1]], t), [*path, j])
                    for value, path in choices
                ),
                key=lambda pair: pair[0],
            )
            for j, t in enumerate(now)
        ]
    return max(choices, key=lambda pair: pair[0])


def compose_deck(folder: Path, request: AutoRequest) -> AutoResult:
    """Generate, render, reject and jointly select 16:9 slide alternatives from ordered content slots. Use get_reference_styles for an optional style ID. No layout IDs, geometry, model or authored canvases needed. Returns plans and audit, never overwrites slides. Put selected plans, then render_deck and export_pptx."""
    spec = task(folder)
    if spec.aspect != "16:9" or spec.slide_count != len(request.pages):
        raise ValueError("Provide one page per position in a 16:9 workspace")
    sources = inputs(folder, request.pages)
    style = lookup(request.style) if request.style else None
    theme = theme_for(folder, request)
    chrome = browser_path()
    if not chrome:
        raise ValueError("A local Chrome or Chromium is needed for candidate evaluation")
    rows = []
    decisions = []
    all_trials = []
    plans = []
    with browser_page(chrome, 40 / 3, 7.5) as browser, studio_lab.Studio(browser) as lab:
        for i, (key, row) in enumerate(sources, 1):
            # Transfer a large local file once per slide, keeping the URL in this offline context.
            photo = None
            ratio = None
            if row.content.image:
                path = safe_child(folder / "assets", row.content.image)
                with Image.open(path, formats=("JPEG", "PNG")) as src:
                    ratio = src.width / src.height
                photo = browser.evaluate_handle("src=>src", image_url(path))
            variants = []
            viable = []
            # Reuse the existing preflight repair rules for all variants.
            decision = grammar.guide(key, row.content, row.tags, ratio)
            open_design.describe(decision, key, row.content, row.tags, ratio, request.direction)
            decisions.append(decision)
            ranked = dict(library.retrieve(key, row.content, row.tags, ratio, request.direction))
            extra = [n for n in decision.alternatives if n not in ranked]
            evidence_options = sectors.advise(decision, key, row.content, request, ratio)
            names = (
                ([style["id"]] if style else [])
                + list(evidence_options)
                + list(ranked)
                + extra
                + decision.candidates
                + list(options(key, row))
            )
            for name in dict.fromkeys(names):
                # Never prune an entire family simply because the first two fit.
                if (
                    name.startswith(("bleed-right", "bleed-bottom", "spread-"))
                    and len(viable) >= 2
                    and request.direction != "editorial"
                ):
                    continue
                if request.direction == "minimal" and name in ("poster", "folio"):
                    continue
                record = Trial(variant=name, layout=key, group=LAYOUTS[key].group)
                if request.keep_candidates:
                    record.thumbnail = ""
                variants.append(record)
                try:
                    prepared = None
                    if style and name == style["id"]:
                        prepared = academy.build(style, sources, i, theme)
                        record.reasons.append(style["label"] + " · " + style["id"])
                    elif name in evidence_options:
                        prepared = sectors.build(
                            key, row, name, theme, lab, record, i, len(sources), ratio
                        )
                    elif name in ranked:
                        record.diagnostics["bm25"] = ranked[name]
                        prepared = body.build(key, row, name, theme, lab, record, i, len(sources))
                    elif name in artboard.MODES:
                        prepared = artboard.build(
                            key, row, name, theme, lab, record, i, len(sources)
                        )
                    elif name in extra:
                        prepared = open_design.build(key, row, name, theme, browser, record)
                    elif name in decision.candidates and name != "standard":
                        prepared = grammar.compile_choice(key, row, name, theme)
                        record.reasons.append(decision.goal)
                    plan = evaluate_trial(
                        folder,
                        spec,
                        browser,
                        key,
                        row,
                        theme,
                        name,
                        record,
                        request.workspace_id,
                        photo,
                        prepared,
                        lab,
                    )
                except ValueError as error:
                    record.rejected = [str(error)[:200]]
                    plan = None
                if plan is not None:
                    if name in decision.candidates:
                        record.preference = 5 if name == decision.candidates[0] else 2
                    if name in extra:
                        record.preference = (
                            (12 if request.direction == "auto" else 17) if name == extra[0] else 6
                        )
                        if key == "steps" and max(len(r.body) for r in row.content.items) > 23:
                            record.preference -= 10
                    if request.direction in artboard.PROFILES and name in artboard.MODES:
                        record.preference = 19 if name == extra[0] else 8
                    if name in evidence_options:
                        record.preference = sectors.preference(name, request, record)
                    if name in ranked:
                        record.preference = body.preference(name, ranked, record, request.direction)
                    if request.direction == "editorial" and name in (
                        "poster",
                        "folio",
                        "spread-left",
                        "spread-right",
                    ):
                        record.preference = 11
                    if request.direction == "minimal" and name == "report":
                        record.preference = 7
                    if style and name == style["id"]:
                        record.preference = 26 if key in {"cover", "divider", "closing"} else 16
                    record.score += record.preference
                    if request.accent and request.accent.upper() != theme.accent:
                        record.reasons.append("为确保可读性，强调色已调整为 " + theme.accent)
                    record.score = round(record.score, 2)
                    if request.keep_candidates:
                        record.candidate = plan
                    viable.append((record, plan))
            if photo is not None:
                photo.dispose()
            if not viable:
                why = " | ".join(f"{o.variant}: {', '.join(o.rejected)}" for o in variants)
                raise ValueError(f"Page {i} ({key}): no usable layout. {why[:650]}")
            rows.append([r for r, _ in viable])
            plans.append([p for _, p in viable])
            all_trials.append(variants)
    path = sequence(rows)
    results = []
    changed = 0
    for i, j in enumerate(path):
        best = rows[i][j]
        if j != max(range(len(rows[i])), key=lambda idx: rows[i][idx].score):
            changed += 1
            best.reasons.append(
                "统一章节版式" if best.layout == "divider" else "按相邻页面的构图和明暗调整"
            )
        results.append(
            PageChoice(
                layout=sources[i][0],
                selected=best.variant,
                plan=plans[i][j],
                trials=all_trials[i],
                advice=decisions[i],
            )
        )
    return AutoResult(
        theme=theme,
        pages=results,
        renders=sum(o.attempts for v in all_trials for o in v),
        sequence_changes=changed,
    )
