"""Read actual Office exports into a portable, side-by-side proof."""

import base64
import json
from pathlib import Path

from .tools.artboard import MODES, PROFILES, note
from .tools.pages import file_hash
from .tools.workspace import safe_child


def _snapshot(folder, book):
    photos = sorted({p["content"]["image"] for p in book["pages"] if p["content"].get("image")})
    return book["pages"], {n: file_hash(safe_child(folder / "assets", n)) for n in photos}


def build_review(paths, target):
    target = Path(target)
    payload = []
    original = None
    for mode, label in PROFILES.items():
        folder = Path(paths[mode]).parent
        book = json.loads((folder / "input.json").read_text(encoding="utf8"))
        snapshot = _snapshot(folder, book)
        if original is not None and snapshot != original:
            raise ValueError("大纲或配图不同，无法逐页对比")
        original = snapshot
        build = json.loads((folder / "qa/build.json").read_text(encoding="utf8"))
        if file_hash(Path(paths[mode])) != build["pptx_hash"]:
            raise ValueError("导出文件已更改，请重新生成后再比较")
        renderer = {"powerpoint": "PowerPoint", "libreoffice": "LibreOffice"}.get(build["backend"])
        result = json.loads((folder / "selection.json").read_text(encoding="utf8"))
        if len(result["pages"]) != len(book["pages"]):
            raise ValueError("预览页数和大纲不一致")
        slides = []
        for i, p in enumerate(result["pages"], 1):
            t = next(t for t in p["trials"] if t["variant"] == p["selected"])
            image = folder / f"qa/office-{i}.png"
            if renderer:
                if not image.is_file() or build["files"].get(image.name) != file_hash(image):
                    raise ValueError(f"{label}第 {i} 页回读图与导出记录不一致")
            else:
                image = folder / f"qa/slide-{i}.png"
            diag = t["diagnostics"]
            source = "ECharts" if (t.get("source") or "").startswith("apache/") else ""
            info = []
            if source:
                info.append(source)
            if "crop_x" in diag:
                info.append("Smartcrop")
            if diag.get("pretext_checked"):
                checked = int(diag["pretext_checked"])
                adjusted = int(diag["pretext_adjusted"])
                info.append(f"Pretext 测量 {checked} 框，调整 {adjusted} 框")
            if "density_cost" in diag:
                info.append(f"OpenCV 局部最高边缘密度 {diag['peak_edge_fraction']:.1%}")
            slides.append(
                {
                    "title": p["plan"]["title"],
                    "img": "data:image/png;base64,"
                    + base64.b64encode(image.read_bytes()).decode("ascii"),
                    "label": MODES.get(p["selected"], p["selected"]).split(" · ")[-1],
                    "evidence": " · ".join(info),
                    "reason": note(p["selected"]) if p["selected"] in MODES else "",
                    "office": renderer,
                    "n": sum(t["score"] is not None for t in p["trials"]),
                }
            )
        payload.append(
            {
                "name": label,
                "color": result["theme"]["accent"],
                "paper": result["theme"]["background"],
                "ink": result["theme"]["foreground"],
                "pages": slides,
            }
        )
    source = (Path(__file__).parent / "vendor" / "compare.html").read_text(encoding="utf8")
    target.write_text(
        source.replace(
            "__PAYLOAD__", json.dumps(payload, ensure_ascii=True).replace("<", "\\u003C")
        ),
        encoding="utf8",
    )
    return target
