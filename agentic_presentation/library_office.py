"""Read-only, hidden Office export for trusted local PPTX / POTX. No prompts or repairs."""

import json
import os
import sys
import time
from pathlib import Path
from zipfile import ZipFile


def eligible(path):
    from .batch_research import safe_parts

    if path.suffix.lower() not in (".potx", ".pptx"):
        return "不在 Office 中打开含宏文件"
    with ZipFile(path) as package:
        if safe_parts(package):
            return "含外部数据、活动内容或超限"
    return ""


def export(path, folder):
    if os.name != "nt" or eligible(path):
        raise ValueError("仅支持通过预检的本机文档")
    import pywintypes
    import win32com.client

    def attempt(fn):
        for delay in (0.1, 0.4, 1.2, 2.4):
            try:
                return fn()
            except pywintypes.com_error:
                time.sleep(delay)
        return fn()

    app = win32com.client.DispatchEx("PowerPoint.Application")
    doc = None
    try:
        # Untitled prevents closing a user's existing editing session for the same file.
        doc = attempt(
            lambda: app.Presentations.Open(
                str(path.resolve()), ReadOnly=True, Untitled=True, WithWindow=False
            )
        )
        height = round(672 * doc.PageSetup.SlideHeight / doc.PageSetup.SlideWidth)
        if not 250 <= height <= 1400:
            raise ValueError("画幅异常")
        wanted = set(json.loads((folder / "eligible.json").read_text("utf8")))
        for i in range(1, doc.Slides.Count + 1):
            if i not in wanted:
                continue
            target = str((folder / f"{i}.png").resolve())
            attempt(lambda i=i, target=target: doc.Slides(i).Export(target, "PNG", 672, height))
    finally:
        if doc is not None:
            doc.Close()


if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]))
