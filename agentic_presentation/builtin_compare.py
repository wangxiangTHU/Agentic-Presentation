"""Offline, same-story comparison. Consume PowerPoint readbacks, never synthetic slide images."""

import argparse
import base64
import json
import posixpath
import re
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image, ImageStat

ASSETS = Path(__file__).parent / "vendor"
MODES = {"annual_review": "年终总结", "annual_plan": "年初规划"}
CONTROLS = {"WidescreenPresentation": "宽屏模板", "Pitchbook": "商务手册"}


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write(obj, path):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")


def require(value, msg):
    if not value:
        raise ValueError(msg)


def get_run(parent):
    folders = [p.parent for p in parent.glob("*/design-audit.json")]
    require(len(folders) == 1, f"Expected one run under {parent}, found {len(folders)}")
    return folders[0]


def screen(path):
    with Image.open(path) as im:
        require(im.format == "PNG" and im.width > 700 and im.height > 400, path)
        require(ImageStat.Stat(im.convert("L")).stddev[0] > 3, f"Blank slide: {path}")
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def native_check(deck, i, row):
    """Check all supplied text, table rows and the native chart cache in the exported PPTX."""

    def norm(s):
        return re.sub(r"\s+", "", s)

    def need(test):
        require(test, f"{deck.filename} slide {i} does not retain source data")

    slide = ET.fromstring(deck.read(f"ppt/slides/slide{i}.xml"))
    c = row["content"]
    texts = norm("".join(e.text or "" for e in slide.findall(".//{*}t")))
    fields = [c.get(k) for k in ("title", "kicker", "subtitle")]
    fields.append(row.get("source_note"))
    for it in c.get("items", []):
        fields.extend(it.get(k) for k in ("heading", "value", "body"))
    for v in fields:
        if v:
            need(norm(v) in texts)
    if "table" in c:
        rows = [
            [norm("".join(tc.itertext())) for tc in tr.findall("{*}tc")]
            for tr in slide.findall(".//{*}tbl/{*}tr")
        ]
        expected = [[norm(v) for v in r] for r in [c["table"]["headers"], *c["table"]["rows"]]]
        need(rows == expected)
    if "charts" in c:
        rel = ET.fromstring(deck.read(f"ppt/slides/_rels/slide{i}.xml.rels"))
        target = next(r.get("Target") for r in rel if r.get("Type").endswith("/chart"))
        chart = ET.fromstring(
            deck.read(posixpath.normpath(posixpath.join("ppt/slides", target)).lstrip("/"))
        )
        series = chart.findall(".//{*}ser")
        texts += norm("".join(chart.itertext()))
        for actual, expected in zip(series, c["charts"], strict=True):
            need(norm(expected["heading"]) in norm("".join(actual.find("{*}tx").itertext())))
            need(
                [v.text for v in actual.findall("{*}cat//{*}pt/{*}v")]
                == [x["label"] for x in expected["points"]]
            )
            need(
                [Decimal(v.text) for v in actual.findall("{*}val//{*}pt/{*}v")]
                == [Decimal(str(x["value"])) for x in expected["points"]]
            )
    if c.get("unit"):
        need(norm(c["unit"]) in texts)


def assemble(source, newroot, controls, out, oldroot=None):
    out.mkdir(parents=True, exist_ok=True)
    proof = out / "核对记录"
    proof.mkdir(exist_ok=True)
    src = digest(source)
    copyfile(source, out / "年度底稿.txt")
    report = {"sha256": src, "modes": {}}
    scenes = []
    for mode, label in MODES.items():
        demo = get_run(newroot / mode)
        story = read(demo / "input.json")
        summaries = {}
        info = {
            "label": label,
            "pages": [{"title": row["content"]["title"], "versions": {}} for row in story["pages"]],
        }
        versions = [("Demo", demo)]
        if oldroot:
            versions.append(("旧版", get_run(oldroot / mode)))
        versions.extend((k, controls / k / mode) for k in CONTROLS)
        for name, folder in versions:
            native = name in CONTROLS
            data = read(folder / ("manifest.json" if native else "design-audit.json"))
            path = folder / "answer.pptx"
            require(src == data["source_sha256"], f"Different source file {folder}")
            require(
                story == (data["input"] if native else read(folder / "input.json")),
                f"Different stories: {folder}",
            )
            if native:
                require(digest(path) == data["pptx_sha256"], "PPTX changed after readback")
            else:
                require(
                    data["renderer"] == "powerpoint" and data["manual_pages"] == 0,
                    "Only automatic PowerPoint runs accepted",
                )
                require(data["input_sha256"] == digest(folder / "input.json"), "Input mismatch")
            pages = data["layouts" if native else "pages"]
            require(len(pages) == len(story["pages"]), f"Page count: {folder}")
            basename = label + "-" + CONTROLS.get(name, name)
            copyfile(path, out / (basename + ".pptx"))
            write(data, proof / (basename + ".json"))
            with ZipFile(path) as z:
                require(
                    len([k for k in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", k)])
                    == len(pages),
                    "Presentation length mismatch",
                )
                for i, (entry, row, page) in enumerate(
                    zip(info["pages"], story["pages"], pages, strict=True), 1
                ):
                    require(entry["title"] == page["title"], "Different page order")
                    if native:
                        native_check(z, i, row)
                        desc = page["native_name"]
                    else:
                        require(
                            not page["unmatched_text"] and not page["manual"],
                            "Manual or missing text",
                        )
                        desc = page["variant"]
                    img = screen((folder if native else folder / "qa") / f"office-{i}.png")
                    entry["versions"][name] = {"src": img, "name": desc, "file": basename + ".pptx"}
                    if name == "Demo":
                        m = page["metrics"]
                        valid = [
                            t
                            for t in page["trials"]
                            if t["score"] is not None and not t["rejected"]
                        ]
                        best = max(v["score"] for v in valid)
                        entry.update(
                            family=page["family"],
                            origin=page.get("origin") or "",
                            tried=len(page["trials"]),
                            valid=len(valid),
                            adjusted=best > page["score"],
                            ratio=m["font_ratio"],
                            align=round(100 * m["align"]),
                            checks=sum(v["status"] == "pass" for v in page["checks"].values()),
                            warning=sum(v["status"] == "warn" for v in page["checks"].values()),
                            text=page["text_shapes"],
                            applied=page["preference"],
                            decision=page["decisions"],
                        )
            summary = {
                "pages": len(pages),
                "pptx": basename + ".pptx",
                "hash": digest(path),
                "same_story": True,
            }
            if not native:
                status = Counter(v["status"] for p in pages for v in p["checks"].values())
                summary.update(
                    renders=data["render_attempts"],
                    manual=data["manual_pages"],
                    checks=dict(status),
                    grids=sum(p["variant"].startswith("grid-") for p in pages),
                    text=sum(p["text_shapes"] for p in pages),
                    pictures=sum(p["pictures"] for p in pages),
                    variants=[p["variant"] for p in pages],
                    contrast_min=min(p["contrast_min"] for p in pages),
                    blocked=sum(bool(t["rejected"]) for p in pages for t in p["trials"]),
                )
                if name == "Demo":
                    require(
                        all(abs(t["preference"]) <= 3 for p in pages for t in p["trials"]),
                        "Excessive prior",
                    )
                    summary.update(
                        families=dict(Counter(p["family"] for p in pages)),
                        accepted=sum(
                            t["score"] is not None and not t["rejected"]
                            for p in pages
                            for t in p["trials"]
                        ),
                        adjusted=sum(e["adjusted"] for e in info["pages"]),
                    )
            else:
                summary.update(
                    master_hash=data["template_hash"], frame=data["size"], objects_verified=True
                )
            summaries[name] = summary
        if oldroot:
            summaries["changed"] = sum(
                a != b
                for a, b in zip(
                    summaries["Demo"]["variants"], summaries["旧版"]["variants"], strict=True
                )
            )
        report["modes"][mode] = summaries
        scenes.append(info)
        print(label, summaries["Demo"], flush=True)
    write(report, out / "实测汇总.json")
    template = (ASSETS / "office-compare.html").read_text(encoding="utf8")
    blob = json.dumps(scenes, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    (out / "逐页对照.html").write_text(
        template.replace("/*DATA*/", blob).replace("/*HASH*/", src), encoding="utf8"
    )
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ["source", "newroot", "controls", "output"]:
        ap.add_argument(k, type=Path)
    ap.add_argument("--oldroot", type=Path)
    args = ap.parse_args()
    assemble(args.source, args.newroot, args.controls, args.output, args.oldroot)
