"""Render one set of content slots across reviewed styles. No template decks required."""

import argparse
import json
from pathlib import Path
from shutil import copyfile

from .auto import load_story
from .engines.html import browser_page, html, image_url, measure_overflow, png
from .engines.office import roundtrip
from .engines.pptx import render_presentation
from .references import catalog
from .tools import academy
from .tools.api import invoke
from .tools.automatic import Trial, evaluate_trial, inputs, theme_for
from .tools.pages import evaluate
from .tools.workspace import browser_path, office_backend, safe_child, task


def proof(source, root, positions, ids=None, theme=None, accent=None):
    story = load_story(source)
    if theme:
        story.theme = theme
    if accent:
        story.accent = accent
    if (
        not positions
        or min(positions) < 1
        or max(positions) > len(story.pages)
        or len(set(positions)) != len(positions)
    ):
        raise ValueError("Choose distinct one-based page positions in the source")
    styles = [r for r in catalog() if not ids or r["id"] in ids]
    if not styles:
        raise ValueError("No styles selected")
    job = invoke(
        root,
        "create_presentation_workspace",
        {"slide_count": len(story.pages), "language": "zh-CN"},
    )
    if not job.ok:
        raise ValueError(job.error.message)
    folder = Path(job.data.path)
    print(folder, flush=True)
    for pic in {r.content.image for r in story.pages if r.content.image}:
        copyfile(safe_child(source.parent, pic), folder / "assets" / pic)
    spec = task(folder)
    sources = inputs(folder, story.pages)
    slides = []
    reports = []
    files = []
    backend = office_backend()
    with browser_page(browser_path(), 40 / 3, 7.5) as browser:
        for style in styles:
            t = theme_for(folder, story)
            for i in positions:
                key, row = sources[i - 1]
                tag = style["id"]
                tr = Trial(variant=tag, layout=key)
                photo = None
                if row.content.image:
                    photo = browser.evaluate_handle(
                        "src=>src", image_url(folder / "assets" / row.content.image)
                    )
                chosen = evaluate_trial(
                    folder,
                    spec,
                    browser,
                    key,
                    row,
                    t,
                    tag,
                    tr,
                    job.data.workspace_id,
                    photo,
                    academy.build(style, sources, i, t),
                )
                if photo is not None:
                    photo.dispose()
                reports.append(dict(page=i, **tr.model_dump()))
                if not chosen:
                    print(tag, i, tr.rejected, flush=True)
                    continue
                slide = evaluate(folder, spec, chosen).slide
                slides.append(slide)
                target = folder / f"{tag}-{i}.png"
                files.append(target)
                if not backend:
                    if measure_overflow(browser, html(slide, folder / "assets")):
                        raise ValueError(tag)
                    target.write_bytes(png(browser))
            print(tag, style["label"], len(slides), flush=True)
    (folder / "metrics.json").write_text(
        json.dumps(
            {"renderer": backend or "chromium", "records": reports}, ensure_ascii=False, indent=2
        ),
        encoding="utf8",
    )
    if slides:
        deck = render_presentation(slides, folder / "comparison.pptx", folder / "assets")
        if backend:
            roundtrip(deck, files, (1280, 720), backend)
    if len(reports) != len(slides):
        raise ValueError("Rejected layouts were omitted. See metrics.json")
    return folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--pages", type=int, nargs="+", required=True)
    parser.add_argument("--theme")
    parser.add_argument("--accent")
    args = parser.parse_args()
    print(
        proof(
            args.source.resolve(),
            args.root.resolve(),
            args.pages,
            theme=args.theme,
            accent=args.accent,
        )
    )
