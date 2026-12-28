"""Single local entry point for content, assets, rendered selection and editable export."""

import argparse
import json
import shutil
from pathlib import Path

from .outline import parse_outline
from .tools.api import invoke
from .tools.automatic import Story
from .tools.workspace import safe_child


def generate(story, assets, root, progress=print):
    def call(tool, **kw):
        result = invoke(root, tool, kw)
        if not result.ok:
            raise ValueError(result.error.message)
        return result.data

    assets = Path(assets).resolve()
    root = Path(root).resolve()
    if not isinstance(story, Story):
        story = Story.model_validate(story)
    names = {p.content.image for p in story.pages if p.content.image}
    for name in sorted(names):
        if not safe_child(assets, name).is_file():
            raise ValueError(f"找不到图片 {name}")
    progress("正在读取内容和图片")
    book = call("create_presentation_workspace", language="zh-CN", slide_count=len(story.pages))
    folder = Path(book.path)
    key = {"workspace_id": book.workspace_id}
    for name in names:
        shutil.copyfile(safe_child(assets, name), folder / "assets" / name)
    (folder / "input.json").write_text(
        story.model_dump_json(exclude_none=True, indent=2), encoding="utf8"
    )
    progress("正在渲染候选并比较整套页面")
    result = call("compose_deck", **key, **story.model_dump())
    (folder / "selection.json").write_text(result.model_dump_json(indent=2), encoding="utf8")
    for i, page in enumerate(result.pages, 1):
        progress(f"第 {i} 页   {page.layout}   /   {page.selected}")
        call("put_slide", **key, position=i, plan=page.plan.model_dump())
    progress("正在复核选中的页面")
    deck = call("render_deck", **key)
    if deck.overflow:
        raise ValueError(str(deck.overflow))
    progress("正在导出可编辑 PPTX")
    output = call("export_pptx", **key)
    progress(f"{result.renders} 次候选渲染，{result.sequence_changes} 页根据相邻页面调整。")
    progress(
        "已回读 " + output.renderer if output.renderer else "未检测到 Office 回读工具，已导出草稿。"
    )
    return Path(output.path)


def load_story(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    if Path(path).suffix.lower() in (".md", ".txt"):
        return parse_outline(text)
    data = json.loads(text)
    return Story.model_validate({"pages": data} if isinstance(data, list) else data)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("--root", type=Path)
    p.add_argument("--assets", type=Path)
    p.add_argument("--style", help="构图编号，例如 edu02。与配色独立。")
    p.add_argument("--reference", type=Path, help="仅借鉴参考图的构图")
    p.add_argument(
        "--theme",
        choices=[
            "ink",
            "auto",
            "consulting",
            "tech",
            "stage",
            "magazine",
            "paper",
            "cobalt",
            "vermilion",
        ],
        help="独立选择配色与字体，auto 只分析正文配图",
    )
    p.add_argument("--accent", help="自定义强调色，例如 #006555")
    args = p.parse_args()
    story = load_story(args.source)
    if args.reference:
        from .references import catalog, measure

        match = measure(args.reference, "local", catalog())
        story.style = args.style or match["match"]
        print(
            "已核对" if match["status"] == "verified" else "近似匹配，需复核",
            match["match"],
            "距离",
            match["distance"],
        )
    if args.theme:
        story.theme = args.theme
    if args.accent:
        story.accent = args.accent
    if args.style:
        story.style = args.style
    print(
        generate(
            story,
            args.assets or args.source.parent,
            args.root or args.source.parent / "runs",
            lambda s: print(s, flush=True),
        )
    )


if __name__ == "__main__":
    main()
