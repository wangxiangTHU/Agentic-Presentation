"""Run the complete annual Demo and installed-template benchmark without manual selection."""

import argparse
import os
from datetime import datetime
from pathlib import Path
from tempfile import mkdtemp

from .auto import generate, load_story
from .builtin_bench import benchmark
from .builtin_compare import CONTROLS, MODES, assemble, digest, write
from .office_catalog import compile_grids, scan


def locate(templates=None):
    def matches(path):
        return all((path / (name + ".potx")).is_file() for name in CONTROLS)

    if templates is not None:
        if matches(templates):
            return templates
        raise FileNotFoundError(
            f"指定目录内未同时找到 Pitchbook.potx 和 WidescreenPresentation.potx　{templates}"
        )
    for var in ("ProgramFiles", "ProgramFiles(x86)"):
        if not os.environ.get(var):
            continue
        root = Path(os.environ[var]) / "Microsoft Office"
        for tree in [root / "root" / "Templates", root / "Templates"]:
            if tree.is_dir():
                for locale in [tree / "2052", tree / "1033", tree, *sorted(tree.iterdir())]:
                    if matches(locale):
                        return locale
    raise FileNotFoundError(
        "未找到两份已安装的对照模板。可通过 --templates 指定所在目录。常规排版可单独使用 Start.cmd。"
    )


def run(source, root, templates=None):
    templates = locate(templates)
    original = digest(source)
    stories = {mode: load_story(source, annual_mode=mode) for mode in MODES}
    root.mkdir(exist_ok=True, parents=True)
    runpath = Path(
        mkdtemp(prefix=datetime.now().strftime("Office-%Y%m%d-%H%M%S-"), dir=root)
    ).resolve()
    out = runpath / "对照"
    out.mkdir()
    data = scan(templates)
    write(data, out / "本机母版测量.json")
    write(compile_grids(data), out / "本机分区.json")
    print("本次结果", runpath, flush=True)
    for mode, story in stories.items():
        generate(
            story,
            source.parent,
            runpath / "demo" / mode,
            lambda s: print(s, flush=True),
            source_hash=original,
        )
    benchmark(source, templates, runpath / "native", True)
    if digest(source) != original:
        raise ValueError("运行期间底稿已变动，无法生成同源对照。")
    assemble(source, runpath / "demo", runpath / "native", out)
    return out / "逐页对照.html"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("source", nargs="?", type=Path, default=Path("samples/annual.txt"))
    ap.add_argument("--templates", type=Path)
    ap.add_argument("--root", type=Path, default=Path("runs"))
    args = ap.parse_args()
    print(run(args.source, args.root, args.templates))
