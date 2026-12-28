"""Read actual Office exports into a portable, side-by-side proof."""

import base64
import json
from pathlib import Path

from .tools import decisions, sectors
from .tools.artboard import MODES, PROFILES, note
from .tools.pages import file_hash
from .tools.workspace import safe_child

EVIDENCE = {"evidence-" + k: v for k, v in sectors.LABELS.items()}


def _snapshot(folder, book):
    photos = sorted({p["content"]["image"] for p in book["pages"] if p["content"].get("image")})
    return book["pages"], {n: file_hash(safe_child(folder / "assets", n)) for n in photos}


def _collect(paths, *, cases=None):
    payload = []
    original = None
    snapshots = []
    for mode, label in (PROFILES if cases is None else cases).items():
        folder = Path(paths[mode]).parent
        book = json.loads((folder / "input.json").read_text(encoding="utf8"))
        snapshot = _snapshot(folder, book)
        if cases is not None:
            snapshots.append(
                (
                    snapshot,
                    book.get("direction"),
                    book.get("style"),
                    book.get("theme"),
                    book.get("accent"),
                )
            )
        elif original is not None and snapshot != original:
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
            if p["selected"] in decisions.LABELS or p["selected"] in EVIDENCE:
                info.append(t["source"])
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
                    "layout": p.get("layout"),
                    "variant": p["selected"],
                    "scores": {
                        v["variant"]: round(v["score"] - v.get("preference", 0), 2)
                        for v in p["trials"]
                        if v["score"] is not None and not v.get("rejected")
                    },
                    "img": "data:image/png;base64,"
                    + base64.b64encode(image.read_bytes()).decode("ascii"),
                    "label": EVIDENCE.get(p["selected"])
                    or {
                        "table-ink": "单行高亮",
                        "standard": "常规版式",
                        "matrix-lines": "四象限",
                    }.get(p["selected"])
                    or decisions.LABELS.get(
                        p["selected"], MODES.get(p["selected"], p["selected"]).split(" · ")[-1]
                    ),
                    "evidence": " · ".join(info),
                    "reason": sectors.RULES[p["selected"].split("-")[1]][2]
                    if p["selected"] in EVIDENCE
                    else decisions.rule_for(p["selected"])["reason"]
                    if p["selected"] in decisions.LABELS
                    else note(p["selected"])
                    if p["selected"] in MODES
                    else "",
                    "office": renderer,
                    "n": sum(t["score"] is not None for t in p["trials"]),
                }
            )
        payload.append(
            {
                "name": label,
                "tokens": result["theme"],
                "color": result["theme"]["accent"],
                "paper": result["theme"]["background"],
                "ink": result["theme"]["foreground"],
                "pages": slides,
            }
        )
    return payload, snapshots if cases is not None else original


def build_review(paths, target):
    payload, _ = _collect(paths)
    return _write_review(payload, "compare.html", target)


def _write_review(payload, template, target):
    target = Path(target)
    source = (Path(__file__).parent / "vendor" / template).read_text(encoding="utf8")
    target.write_text(
        source.replace(
            "__PAYLOAD__", json.dumps(payload, ensure_ascii=True).replace("<", "\\u003C")
        ),
        encoding="utf8",
    )
    return target


def build_difference(before, after, target, *, cases=None):
    """Compare verified batches. In case mode check input equality within each pair."""
    if cases is not None and (not cases or set(before) != set(cases) or set(after) != set(cases)):
        raise ValueError("场景清单和导出文件必须一一对应")
    import hashlib

    prev, old_input = _collect(before, cases=cases)
    current, new_input = _collect(after, cases=cases)
    if old_input != new_input:
        raise ValueError("前后两次的大纲或原图不一致")
    images = {}
    styles = []
    for a, b in zip(prev, current, strict=True):
        if a["tokens"] != b["tokens"]:
            raise ValueError(f"{a['name']}前后主题不同")
        rows = []
        for p, q in zip(a["pages"], b["pages"], strict=True):
            if p["office"] != "PowerPoint" or q["office"] != "PowerPoint":
                raise ValueError("前后对照需要两次 PowerPoint 实际回读")
            keys = []
            for page in (p, q):
                key = hashlib.sha256(page["img"].encode("ascii")).hexdigest()
                images[key] = page["img"]
                keys.append(key)
            changed = keys[0] != keys[1]
            reason = q["reason"] or "查看文字层级和图片取景。"
            evidence = q["evidence"]
            earlier = q["scores"].get(p["variant"])
            later = q["scores"].get(q["variant"])
            if (
                changed
                and p["variant"] != q["variant"]
                and earlier is not None
                and later is not None
            ):
                evidence = f"同轮排版检查 {earlier:.2f} → {later:.2f}（扣除选版偏好）　" + evidence
            if not changed:
                reason = "前后回读图完全一致。"
            rows.append(
                {
                    "title": q["title"],
                    "keys": keys,
                    "labels": [p["label"], q["label"]],
                    "structural": q["layout"] in {"cover", "closing", "divider", "agenda"},
                    "reason": reason,
                    "evidence": evidence,
                    "changed": changed,
                }
            )
        styles.append({"name": b["name"], "pages": rows})
    payload = {
        "images": images,
        "styles": styles,
        "title": "跨场景正文排版" if cases is not None else styles[0]["pages"][0]["title"],
        "cases": cases is not None,
        "count": 2 * sum(len(s["pages"]) for s in styles),
    }
    return _write_review(payload, "difference.html", target)


def load_run(folder):
    """Read a complete generated batch only. Disallow guessing between multiple edits."""
    paths = {}
    for f in Path(folder).glob("*/input.json"):
        mode = json.loads(f.read_text(encoding="utf8")).get("direction")
        if mode not in PROFILES:
            continue
        if mode in paths:
            raise ValueError("同一方向有多次改版，请用 build_difference 明确传入三个文件")
        paths[mode] = f.parent / "answer.pptx"
    if set(paths) != set(PROFILES):
        raise ValueError("请指定完整的三版同看批次目录")
    return paths


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="在相同内容和主题下对比两次三版导出")
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    if args.target.suffix.lower() != ".html" or args.target.exists():
        parser.error("请指定尚未存在的 HTML 输出文件")
    build_difference(load_run(args.before), load_run(args.after), args.target)
