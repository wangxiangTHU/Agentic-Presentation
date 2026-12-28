"""Regression proofs only. Each sample is retrieved and compiled independently."""

import argparse
import json
import shutil
from pathlib import Path

from agentic_presentation.tools.api import invoke

from .atomic_examples import PLACEMENTS, SAMPLES
from .warehouse import MEDIA


def demo(root: Path, theme=None):
    def call(tool, **args):
        result = invoke(root, tool, args)
        if not result.ok:
            raise RuntimeError(f"{tool}: {result.error.message}")
        return result.data

    palettes = call("get_theme_tokens", theme=theme).themes
    requests = []
    for key, (tag, content) in SAMPLES.items():
        result = call("find_atomic_layouts", tags=[tag], content=content)
        if [r.key for r in result.candidates] != [key]:
            raise ValueError((key, result.rejected))
        requests.append(
            {
                "slide_id": key,
                "tags": [tag],
                "content": content,
                "purpose": result.candidates[0].guidance,
            }
        )
    for name, tokens in palettes.items():
        book = call(
            "create_presentation_workspace",
            slide_count=len(requests),
            design={"tokens": {"font_family": tokens.body_font}},
            language="zh-CN",
        )
        path = Path(book.path)
        deck = {"workspace_id": book.workspace_id}
        plans = []
        for request in requests:
            page = call(
                "compose_atomic_slide",
                **request,
                theme=name,
                placement=PLACEMENTS.get(request["content"].get("image")),
            )
            if page.layout != request["slide_id"]:
                raise ValueError(page.layout)
            plans.append(page.plan.model_dump())
            asset = request["content"].get("image")
            if asset:
                shutil.copyfile(MEDIA / asset, path / "assets" / asset)
        (path / "palette.json").write_text(tokens.model_dump_json(indent=2), encoding="utf8")
        checked = call("preflight_canvas", **deck, plans=plans, repair=False)
        if not checked.ready:
            raise ValueError(
                (name, [(r.plan.slide_id, r.blockers) for r in checked.pages if r.blockers])
            )
        for i, plan in enumerate(plans, 1):
            call("put_slide", **deck, position=i, plan=plan)
        first = call("render_deck", **deck)
        if first.overflow:
            raise ValueError(first.overflow)
        result = call("export_pptx", **deck)
        print(
            json.dumps(
                {
                    "theme": name,
                    "path": result.path,
                    "renderer": result.renderer,
                    "warnings": [
                        (r.plan.slide_id, r.warnings) for r in checked.pages if r.warnings
                    ],
                    "review": result.images,
                },
                ensure_ascii=False,
            ),
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(".presentation-workspaces"))
    parser.add_argument("--theme")
    demo(**vars(parser.parse_args()))
