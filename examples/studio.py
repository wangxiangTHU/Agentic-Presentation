"""A host supplies authored layouts and accepts safe corrections before rendering."""

import argparse
import json
import shutil
from pathlib import Path
from time import perf_counter

from agentic_presentation.engines.validation import font_available
from agentic_presentation.tools.api import invoke

from .art_direction import drafts
from .warehouse import MEDIA


def demo(root: Path, *, assets: Path = MEDIA):
    start = perf_counter()

    def call(tool, **args):
        result = invoke(root, tool, args)
        if not result.ok:
            raise RuntimeError(f"{tool}: {result.error.message}")
        return result.data

    fonts = ("Microsoft YaHei", "Noto Sans CJK SC", "PingFang SC", "WenQuanYi Zen Hei")
    font = next((f for f in fonts if font_available(f)), None)
    if not font:
        raise RuntimeError("Install a Chinese font such as Noto Sans CJK SC")
    pages = drafts()
    created = call(
        "create_presentation_workspace",
        slide_count=len(pages),
        language="zh-CN",
        design={"tokens": {"font_family": font}},
    )
    work = Path(created.path)
    deck = {"workspace_id": created.workspace_id}
    for p in pages:
        for frame in p["canvas"]["layers"]:
            if frame["kind"] == "image":
                name = p["content"][frame["id"]]
                shutil.copyfile(assets / name, work / "assets" / name)
    proof = call("preflight_canvas", **deck, plans=pages, repair=True)
    (work / "preflight.json").write_text(proof.model_dump_json(indent=2), encoding="utf8")
    if not proof.ready:
        raise ValueError([(r.plan.slide_id, r.blockers) for r in proof.pages if r.blockers])
    for i, (p, r) in enumerate(zip(pages, proof.pages, strict=True), 1):
        assert r.plan.title == p["title"] and r.plan.model_dump()["content"] == p["content"]
        result = call("put_slide", **deck, position=i, plan=r.plan.model_dump())
        if not result.validation.passed:
            raise ValueError(result.validation.summary)
    preview = call("render_deck", **deck)
    if preview.overflow:
        raise ValueError(preview.overflow)
    exported = call("export_pptx", **deck)
    status = call("validate_deck", **deck)
    return {
        **deck,
        "seconds": round(perf_counter() - start, 2),
        "pptx": exported.path,
        "proof": str(work / "preflight.json"),
        "changes": sum(len(r.changes) for r in proof.pages),
        "warnings": [w for r in proof.pages for w in r.warnings],
        "renderer": exported.renderer,
        "compare": exported.images,
        "complete": status.complete,
        "blockers": status.blockers,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(".presentation-workspaces"))
    parser.add_argument("--assets", type=Path, default=MEDIA)
    print(json.dumps(demo(**vars(parser.parse_args())), ensure_ascii=False, indent=2))
