"""Render records bind a specific screenshot to the input and generated files."""

from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from PIL import Image
from pydantic import Field

from agentic_presentation.engines.html import browser_page, html, measure_overflow, png
from agentic_presentation.engines.office import comparison, roundtrip
from agentic_presentation.engines.pptx import render_presentation
from agentic_presentation.schemas import StrictModel

from .pages import Inspection, Page, digest, file_hash, inspect, page_file
from .workspace import Workspace, atomic, browser_path, office_backend, safe_child, save, task


def qa(folder: Path, name: str) -> Path:
    return safe_child(folder / "qa", name)


class Artifact(StrictModel):
    generation: str = Field(default_factory=lambda: uuid4().hex)
    files: dict[str, str]

    def current(self, folder: Path) -> bool:
        return bool(self.files) and all(
            qa(folder, name).is_file() and file_hash(qa(folder, name)) == expected
            for name, expected in self.files.items()
        )

    def token(self) -> str:
        return digest(self.model_dump_json().encode())


class Preview(Artifact):
    revision: str
    overflow: list[str]


class Build(Artifact):
    previews: list[str]
    pptx_hash: str
    backend: str | None
    pixel_deltas: list[float]


class Rendered(StrictModel):
    images: list[str]
    evidence_ids: list[str]
    overflow: dict[str, list[str]]


class Exported(StrictModel):
    path: str
    sha256: str
    renderer: str | None
    evidence_id: str | None
    images: list[str]
    pixel_deltas: list[float]


def preview(folder: Path, pos: int, page: Inspection) -> Preview | None:
    path = qa(folder, f"preview-{pos}.json")
    if path.is_file():
        rec = Preview.model_validate_json(path.read_bytes())
        if rec.revision == page.revision and rec.current(folder):
            return rec
    return None


def render(folder: Path, pos: int, page: Inspection, browser) -> Preview:
    if not page.validation.passed:
        raise ValueError(f"Fix slide {pos} with validate_slide before rendering")
    source = html(page.slide, folder / "assets")
    overflow = measure_overflow(browser, source)
    image = png(browser)
    files = {f"slide-{pos}.html": source.encode(), f"slide-{pos}.png": image}
    for name, data in files.items():
        atomic(qa(folder, name), data)
    rec = Preview(
        revision=page.revision,
        files={name: digest(data) for name, data in files.items()},
        overflow=overflow,
    )
    save(qa(folder, f"preview-{pos}.json"), rec)
    return rec


def renderer(page: Inspection):
    chrome = browser_path()
    if chrome is None:
        raise ValueError("Install [render] and Chromium or set PRESENTATION_CHROME")
    return browser_page(chrome, page.slide.width, page.slide.height)


def render_slide(folder: Path, request: Page) -> Rendered:
    """Render a fresh PNG. Review this exact evidence ID after checking the image."""
    pos = request.position
    page = inspect(folder, pos)
    with renderer(page) as browser:
        rec = render(folder, pos, page, browser)
    return Rendered(
        images=[str(qa(folder, f"slide-{pos}.png"))],
        evidence_ids=[rec.token()],
        overflow={str(pos): rec.overflow} if rec.overflow else {},
    )


def pages(folder: Path) -> list[Inspection]:
    count = task(folder).slide_count
    if set((folder / "slides").glob("*.json")) != {page_file(folder, i + 1) for i in range(count)}:
        raise ValueError("Slide count or positions do not match task")
    result = [inspect(folder, i + 1) for i in range(count)]
    if len({p.slide.slide_id for p in result}) != count:
        raise ValueError("Duplicate slide ID")
    if any(not page.validation.passed for page in result):
        raise ValueError("Fix structural issues with validate_slide")
    return result


def sheets(folder: Path, paths: list[Path], prefix: str) -> list[Path]:
    result = []
    width = 1200 if prefix == "review" else 600
    for start in range(0, len(paths), 4):
        batch = paths[start : start + 4]
        sheet = Image.new("RGB", (width, 350 * len(batch)), "#222222")
        for i, path in enumerate(batch):
            with Image.open(path) as image:
                image.thumbnail((width - 8, 342))
                sheet.paste(
                    image, ((width - image.width) // 2, i * 350 + (350 - image.height) // 2)
                )
        dest = qa(folder, f"{prefix}-{start // 4 + 1}.png")
        sheet.save(dest)
        result.append(dest)
    return result


def render_deck(folder: Path, request: Workspace) -> Rendered:
    """Refresh stale slides and return contact sheets and per-position evidence IDs."""
    records = []
    # One offline browser per deck. A complete cache hit starts no renderer.
    with ExitStack() as stack:
        browser = None
        for i, page in enumerate(pages(folder), 1):
            rec = preview(folder, i, page)
            if rec is None:
                if browser is None:
                    browser = stack.enter_context(renderer(page))
                rec = render(folder, i, page, browser)
            records.append(rec)
    paths = [qa(folder, f"slide-{i + 1}.png") for i in range(len(records))]
    return Rendered(
        images=list(map(str, sheets(folder, paths, "contact"))),
        evidence_ids=[r.token() for r in records],
        overflow={str(i): r.overflow for i, r in enumerate(records, 1) if r.overflow},
    )


def export_pptx(folder: Path, request: Workspace) -> Exported:
    """Build a draft from fresh previews. Compare HTML (left) with Office (right) before deck review."""
    items = pages(folder)
    tokens = []
    for i, page in enumerate(items, 1):
        rec = preview(folder, i, page)
        if not rec or rec.overflow:
            raise ValueError(f"Slide {i} needs a current preview without text overflow")
        tokens.append(rec.token())
    backend = office_backend()
    target = safe_child(folder, "answer.pptx")
    deltas = []
    contacts = []
    files = {}
    with TemporaryDirectory(dir=folder) as temp:
        path = render_presentation(
            [p.slide for p in items], Path(temp) / "answer.pptx", folder / "assets"
        )
        trace = safe_child(folder, "content-trace.json")
        if trace.is_file():
            import json

            from pptx import Presentation

            rows = json.loads(trace.read_text(encoding="utf8"))["pages"]
            prs = Presentation(path)
            for row, page in zip(rows, prs.slides, strict=True):
                if row.get("notes") and any(
                    s.has_text_frame and "".join(s.text.split()) == "".join(row["title"].split())
                    for s in page.shapes
                ):
                    page.notes_slide.notes_text_frame.text = row["notes"]
            prs.save(path)
        if backend:
            first = items[0].slide
            outputs = [Path(temp) / f"office-{i + 1}.png" for i in range(len(items))]
            roundtrip(path, outputs, (round(first.width * 96), round(first.height * 96)), backend)
            evidence = path.with_suffix(".bounds.json")
            if evidence.exists():
                evidence.replace(qa(folder, "office-bounds.json"))
            pairs = []
            for i, output in enumerate(outputs, 1):
                pair = qa(folder, f"pair-{i}.png")
                deltas.append(comparison(qa(folder, f"slide-{i}.png"), output, pair))
                pairs.append(pair)
                output.replace(qa(folder, output.name))
            contacts = sheets(folder, pairs, "review")
            files = {p.name: file_hash(qa(folder, p.name)) for p in outputs + pairs + contacts}
        path.replace(target)
    build = Build(
        previews=tokens,
        files=files,
        pptx_hash=file_hash(target),
        backend=backend,
        pixel_deltas=deltas,
    )
    save(qa(folder, "build.json"), build)
    return Exported(
        path=str(target),
        sha256=build.pptx_hash,
        renderer=backend,
        evidence_id=build.token() if backend else None,
        images=list(map(str, contacts)),
        pixel_deltas=deltas,
    )
