"""Read-only design critique across compiled slides and current render evidence."""

from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from typing import Literal

from agentic_presentation.schemas import StrictModel

from .pages import file_hash
from .quality import status
from .rendering import Build, pages, preview, qa, renderer
from .visual import check_contrast, load_verified
from .workspace import Workspace, safe_child


class Audit(Workspace):
    measure_pixels: bool = True
    medium: Literal["screen", "stage", "handout"] = "screen"


class Finding(StrictModel):
    code: str
    position: int
    element_id: str | None = None
    related_position: int | None = None
    advice: str


class Metrics(StrictModel):
    position: int
    revision: str
    evidence_id: str | None
    smallest_pt: float
    characters: int
    contrast_checks: int
    office_delta: float | None


class Critique(StrictModel):
    measured: bool
    office_evidence: str | None
    pages: list[Metrics]
    findings: list[Finding]


def silhouette(slide):
    # Ignore strings, colors, variable bar lengths and exact text widths.
    # Repeated chart rows should not appear novel just because their data changed.
    return tuple(
        sorted(
            (
                e.type,
                e.role,
                round(e.x * 12 / slide.width),
                round(e.y * 9 / slide.height),
                0 if e.type == "text" else round(e.width * 12 / slide.width),
            )
            for e in slide.elements
            if e.role != "bar"
        )
    )


def title_drift(titles):
    if len(titles) < 3:
        return

    def style(t):
        return (t.font_family, t.color, t.bold, t.align)

    dominant, count = Counter(style(t) for _, t in titles).most_common(1)[0]
    if count * 2 <= len(titles):
        return
    # Use an actual peer near the median. Outliers must not become the reference.
    peers = [(pos, t) for pos, t in titles if style(t) == dominant]
    for pos, t in titles:
        if style(t) != dominant:
            yield Finding(
                code="title_style",
                position=pos,
                element_id=t.id,
                related_position=peers[0][0],
                advice="对照同类正文页，核对标题的字体、颜色、字重和对齐方式。",
            )
        for attr, tolerance in (("font_size", 3), ("x", 0.16), ("y", 0.16)):
            if attr == "x" and t.align != "left":
                continue
            ordered = sorted(peers, key=lambda pair: getattr(pair[1], attr))
            ref, typical = ordered[len(ordered) // 2]
            if sum(
                abs(getattr(other, attr) - getattr(typical, attr)) <= tolerance
                for _, other in peers
            ) * 2 <= len(peers):
                continue
            if abs(getattr(t, attr) - getattr(typical, attr)) > tolerance:
                yield Finding(
                    code="title_" + attr,
                    position=pos,
                    element_id=t.id,
                    related_position=ref,
                    advice=f"核对标题 {attr}，本页为 {getattr(t, attr):g}，参考页为 {getattr(typical, attr):g}。",
                )


def audit_deck_design(folder: Path, request: Audit) -> Critique:
    """Audit a saved deck across layouts. Default checks actual glyph contrast against fresh render_deck evidence. measure_pixels=false only inspects geometry and type. Office differences require a current export. Never approves or edits."""
    items = pages(folder)
    evidence = None
    deltas = [None] * len(items)
    if request.measure_pixels:
        evidence = status(folder).deck_evidence
        if evidence:
            deltas = Build.model_validate_json(qa(folder, "build.json").read_bytes()).pixel_deltas
    findings, metrics, titles, shapes = [], [], [], []
    assets = {}
    floor = {"screen": 16, "stage": 20, "handout": 12}[request.medium]
    with renderer(items[0]) if request.measure_pixels else nullcontext() as browser:
        for pos, item in enumerate(items, 1):
            slide = item.slide

            def flag(code, advice, element=None, related=None, *, pos=pos):
                findings.append(
                    Finding(
                        code=code,
                        position=pos,
                        element_id=element,
                        related_position=related,
                        advice=advice,
                    )
                )

            texts = [e for e in slide.elements if e.type == "text"]
            title = next((e for e in texts if e.role == "title"), None)
            if (
                title
                and slide.role not in ("cover", "closing", "agenda", "case")
                and title.y < 1.5
                and title.width >= slide.width * 0.55
            ):
                titles.append((pos, title))
            smallest = min(texts, key=lambda e: e.font_size)
            if smallest.font_size < floor:
                flag(
                    "small_text",
                    f"最小文字为 {smallest.font_size:g} pt。建议扩大到 {floor} pt 或调整构图。",
                    smallest.id,
                )
            size = sum(len((e.text or "").strip()) for e in texts)
            if size > {"screen": 200, "stage": 120, "handout": 350}[request.medium]:
                flag("dense_copy", "核对阅读负担，考虑分两页呈现或移入备注。")
            shapes.append(silhouette(slide))
            if pos >= 3 and shapes[-3] == shapes[-2] == shapes[-1]:
                flag(
                    "repeated_layout",
                    "连续三页构图相同。若无需逐页对照，可改变其中一页的构图。",
                    related=pos - 2,
                )
            for e in slide.elements:
                if e.type == "image" and e.asset:
                    digest = file_hash(safe_child(folder / "assets", e.asset))
                    original = assets.setdefault(digest, pos)
                    if original != pos:
                        flag(
                            "repeated_image",
                            "检查复用图片是否有意呼应，或改用补充证据。",
                            e.id,
                            original,
                        )
            token, checks = None, 0
            if browser is not None:
                rec = preview(folder, pos, item)
                if not rec or rec.overflow:
                    raise ValueError(
                        f"Slide {pos} needs a current render_deck preview without overflow"
                    )
                token = rec.token()
                load_verified(browser, folder, item, pos)
                readings, _ = check_contrast(browser, slide, slide.plan, False)
                checks = len(readings)
                for r in readings:
                    if r.weak:
                        flag(
                            "weak_contrast",
                            f"字形反差低或样本不足，P10 为 {r.p10}，阈值为 {r.threshold:g}。用 propose_slide_revision 试修。",
                            r.id,
                        )
            delta = deltas[pos - 1]
            if delta is not None and delta > 0.04:
                flag(
                    "office_difference",
                    f"Office 与浏览器的平均像素差为 {delta:.1%}。对照回读图检查换行、字体和裁切。",
                )
            metrics.append(
                Metrics(
                    position=pos,
                    revision=item.revision,
                    evidence_id=token,
                    smallest_pt=smallest.font_size,
                    characters=size,
                    contrast_checks=checks,
                    office_delta=delta,
                )
            )
    findings.extend(title_drift(titles))
    return Critique(
        measured=request.measure_pixels,
        office_evidence=evidence,
        pages=metrics,
        findings=sorted(findings, key=lambda f: f.position),
    )
