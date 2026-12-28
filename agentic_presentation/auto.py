"""Single local entry point for content, assets, rendered selection and editable export."""

import argparse
import json
import shutil
from pathlib import Path

from .outline import parse_outline
from .tools.api import invoke
from .tools.automatic import AutoResult, Story
from .tools.workspace import safe_child


def switch(path, position, variant, progress=print):
    """Export one accepted alternative, retaining other pages and the original workspace."""
    folder = Path(path).parent
    story = load_story(folder / "input.json")
    choices = AutoResult.model_validate_json((folder / "selection.json").read_text(encoding="utf8"))
    if not 0 <= position < len(choices.pages):
        raise ValueError("页码无效")
    page = choices.pages[position]
    trial = next((t for t in page.trials if t.variant == variant), None)
    if (
        not trial
        or not trial.candidate
        or not trial.rendered
        or trial.rejected
        or trial.score is None
    ):
        raise ValueError("只能使用已通过检查的版式")
    page.selected = variant
    page.manual = True
    page.plan = trial.candidate
    return generate(story, folder / "assets", folder.parent, progress, prepared=choices)


def generate(story, assets, root, progress=print, *, gallery=False, prepared=None):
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
    if prepared is None:
        progress("正在渲染候选并比较整套页面")
        result = call("compose_deck", **key, **story.model_dump(), keep_candidates=gallery)
    else:
        progress("沿用其他页面，正在复核新版式")
        result = prepared
    (folder / "selection.json").write_text(result.model_dump_json(indent=2), encoding="utf8")
    for i, page in enumerate(result.pages, 1):
        progress(f"第 {i} 页   {page.layout}   /   {page.selected}")
        call("put_slide", **key, position=i, plan=page.plan.model_dump())
    progress("正在复核选中的页面")
    deck = call("render_deck", **key)
    if deck.overflow:
        raise ValueError(str(deck.overflow))
    progress("正在导出可编辑 PPTX")
    try:
        output = call("export_pptx", **key)
    except ValueError as error:
        if "engines.office" not in str(error) or not any(
            reason in str(error) for reason in ("TimeoutExpired", "CalledProcessError")
        ):
            raise
        progress("Office 回读中断，保留排版并重试一次")
        output = call("export_pptx", **key)
    if prepared is None:
        progress(f"{result.renders} 次候选渲染，{result.sequence_changes} 页根据相邻页面调整。")
    progress(
        "已回读 " + output.renderer if output.renderer else "未检测到 Office 回读工具，已导出草稿。"
    )
    return Path(output.path)


def compare(story, assets, root, progress=print, *, gallery=True, theme=None):
    """Generate three independent workspaces from the same typed payload and media."""
    from uuid import uuid4

    from .comparison import build_review
    from .tools.artboard import PROFILES

    if not isinstance(story, Story):
        story = Story.model_validate(story)
    home = Path(root).resolve() / ("compare-" + uuid4().hex[:12])
    paths = {}
    for i, (name, palette) in enumerate(
        [("briefing", "consulting"), ("journal", "magazine"), ("keynote", "stage")], 1
    ):
        # The preset sets the direction. Tint and optional palette stay user-controlled.
        current = story.model_copy(
            deep=True, update={"direction": name, "theme": theme or palette, "style": None}
        )

        def update(message, index=i, title=PROFILES[name]):
            progress(f"{index} / 3   {title}    {message}")

        paths[name] = generate(current, assets, home, update, gallery=gallery)
    build_review(paths, home / "compare.html")
    return paths


def load_story(path, *, annual_mode=None):
    text = Path(path).read_text(encoding="utf-8-sig")
    from . import annual

    if text.strip().splitlines()[:1] == [annual.HEADER]:
        return annual.parse(text, annual_mode)
    if annual_mode:
        raise ValueError("请提供首行为 # 年度底稿 的文件")
    if Path(path).suffix.lower() in (".md", ".txt"):
        return parse_outline(text)
    data = json.loads(text)
    return Story.model_validate({"pages": data} if isinstance(data, list) else data)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("--root", type=Path)
    p.add_argument(
        "--compare", action="store_true", help="同一大纲导出咨询、刊物和发布会三版，另存离线对照页"
    )
    p.add_argument("--assets", type=Path)
    p.add_argument(
        "--direction",
        choices=["auto", "editorial", "diagram", "minimal", "briefing", "journal", "keynote"],
        help="构图方向，与主题、强调色独立",
    )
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
    p.add_argument(
        "--annual-mode",
        choices=["annual_review", "annual_plan"],
        help="从同一底稿选择年终总结或年初规划",
    )
    args = p.parse_args()
    story = load_story(args.source, annual_mode=args.annual_mode)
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
    if args.direction:
        story.direction = args.direction
    if args.theme:
        story.theme = args.theme
    if args.accent:
        story.accent = args.accent
    if args.style:
        story.style = args.style
    if args.compare:
        paths = compare(
            story,
            args.assets or args.source.parent,
            args.root or args.source.parent / "runs",
            theme=args.theme,
        )
        print(next(iter(paths.values())).parent.parent / "compare.html")
        return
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
