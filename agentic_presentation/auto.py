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


def generate(
    story,
    assets,
    root,
    progress=print,
    *,
    gallery=False,
    prepared=None,
    source_hash=None,
    develop=True,
):
    def call(tool, **kw):
        result = invoke(root, tool, kw)
        if not result.ok:
            raise ValueError(result.error.message)
        return result.data

    assets = Path(assets).resolve()
    root = Path(root).resolve()
    if not isinstance(story, Story):
        story = Story.model_validate(story)
    if story.engine == "classic" and story.vision == "required":
        raise ValueError("必须启用自动设计引擎才能使用图文评审")
    from .tools.industrial import assets as media_files

    names = {name for page in story.pages for name in media_files(page)}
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
        if develop and story.engine == "auto" and not story.style:
            progress("正在按底稿核对差额、增量、口径与待查项")
            from .insights import enrich

            story, trace = enrich(story)
            if any(p["analysis"] for p in trace["pages"]):
                (folder / "content-trace.json").write_text(
                    json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf8"
                )
                (folder / "edited-story.json").write_text(
                    story.model_dump_json(exclude_none=True, indent=2), encoding="utf8"
                )
        progress("正在渲染候选并比较整套页面")
        result = call(
            "compose_deck",
            **key,
            **story.model_dump(),
            keep_candidates=gallery or story.engine == "auto",
        )
    else:
        for filename in ("edited-story.json", "content-trace.json"):
            old = assets.parent / filename
            if old.is_file() and not old.is_symlink():
                shutil.copyfile(old, folder / filename)
        progress("沿用其他页面，正在复核新版式")
        result = prepared
    from .tools.press.fit import assess, repair

    revisions = {}

    def stage():
        (folder / "selection.json").write_text(result.model_dump_json(indent=2), encoding="utf8")
        for i, page in enumerate(result.pages, 1):
            progress(f"第 {i} 页   {page.layout}   /   {page.selected}")
            saved = call(
                "put_slide",
                **key,
                position=i,
                plan=page.plan.model_dump(),
                expected_revision=revisions.get(i),
            )
            revisions[i] = saved.revision
        progress("正在复核选中的页面")
        deck = call("render_deck", **key)
        if deck.overflow:
            raise ValueError(str(deck.overflow))
        return deck

    def publish():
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
        return output

    from .tools import local_clip, review_local

    deck = stage()
    review = {"status": "skipped", "adopted": [], "reason": "手动选版或经典模式"}
    model = None
    baseline = None
    if prepared is None and story.engine == "auto":
        model = local_clip.load(story.vision)
        if model:
            progress("本地 CLIP 正在检查整稿、单页和备选画面")
            baseline = result.model_copy(deep=True)
            review = review_local.run(folder, result, deck.evidence_ids, model)
        else:
            review.update(reason="关闭视觉评审" if story.vision == "off" else "未安装本地模型")
            progress(review["reason"] + "，仅使用版面实测")
    try:
        if review["adopted"]:
            deck = stage()
        output = publish()
        issues = assess(folder, result, output.renderer)
        if review["adopted"] and any(issues):
            raise ValueError("复评方案未通过 PowerPoint 文字检查")
    except ValueError as error:
        if not review["adopted"]:
            raise
        progress("复评结果未通过导出检查，恢复原选版")
        result = baseline
        review.update(
            status="rolled_back", rollback=review["adopted"], adopted=[], reason=str(error)
        )
        stage()
        output = publish()
        issues = assess(folder, result, output.renderer)
    if prepared is None and repair(result, issues):
        progress(f"PowerPoint 回读发现文字排布问题，自动重排 {len(result.repairs)} 页")
        stage()
        output = publish()
        issues = assess(folder, result, output.renderer)
    if prepared is None:
        progress(f"{result.renders} 次候选渲染，{result.sequence_changes} 页根据相邻页面调整。")
    progress(
        "已回读 " + output.renderer if output.renderer else "未检测到 Office 回读工具，已导出草稿。"
    )
    from .tools.design_audit import export_trace

    audit = export_trace(folder, result, Path(output.path), output.renderer, source_hash)
    review["final_selection"] = [page.selected for page in result.pages]
    if model:
        from PIL import Image

        review["office"] = []
        for pos, page in enumerate(result.pages, 1):
            path = folder / "qa" / f"office-{pos}.png"
            if not output.renderer or not path.is_file():
                continue
            with Image.open(path) as pic:
                review["office"].append(model.measure(pic, page.design_brief["intent"]))
        progress(f"图文复评检查 {len(review['reviewed'])} 页备选，采纳 {len(review['adopted'])} 页")
    audit["visual_review"] = review
    (folder / "visual-review.json").write_text(
        json.dumps(review, ensure_ascii=False, indent=2), encoding="utf8"
    )
    for entry, errors in zip(audit["pages"], issues, strict=True):
        entry["office_text_issues"] = errors
    (folder / "design-audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf8"
    )
    progress(
        f"PowerPoint 字框核对 {sum(x is not None for x in issues)} 页，待复核 {sum(bool(x) for x in issues)} 页"
    )
    warnings = sum(v["status"] == "warn" for p in audit["pages"] for v in p["checks"].values())
    progress(f"已保存 design-audit.json，选中页面有 {warnings} 项版式提示。")
    from .tools.press.preview import deck as preview_deck
    from .tools.press.preview import write as write_preview

    label = {"annual_review": "年终总结", "annual_plan": "年初规划"}.get(story.occasion, "整套预览")
    view = preview_deck(folder, "经典版" if story.engine == "classic" else "本次成稿", output.path)
    write_preview(folder / "studio.html", [{"label": label, "versions": [view]}])
    return Path(output.path)


def compare(story, assets, root, progress=print, *, gallery=True, theme=None, develop=True):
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

        kwargs = {} if develop else {"develop": False}
        paths[name] = generate(current, assets, home, update, gallery=gallery, **kwargs)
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
        "--engine", choices=["auto", "classic"], help="默认使用设计工作室。classic 沿用 v6 选版。"
    )
    p.add_argument(
        "--direction",
        choices=[
            "auto",
            "editorial",
            "diagram",
            "minimal",
            "briefing",
            "journal",
            "keynote",
            "industrial",
            "annual",
        ],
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
    p.add_argument(
        "--vision",
        choices=["required", "auto", "off"],
        help="本地视觉评审，required 缺少模型时中止",
    )
    p.add_argument("--keep-copy", action="store_true", help="保持原始文案，不生成洞察和演讲者备注")
    args = p.parse_args()
    from hashlib import sha256

    source_hash = sha256(args.source.read_bytes()).hexdigest()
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
    if args.engine:
        story.engine = args.engine
    if args.vision:
        story.vision = args.vision
    if args.theme:
        story.theme = args.theme
        if story.direction == "annual" and not args.accent:
            story.accent = None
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
            develop=not args.keep_copy,
        )
        print(next(iter(paths.values())).parent.parent / "compare.html")
        return
    print(
        generate(
            story,
            args.assets or args.source.parent,
            args.root or args.source.parent / "runs",
            lambda s: print(s, flush=True),
            source_hash=source_hash,
            develop=not args.keep_copy,
        )
    )


if __name__ == "__main__":
    main()
