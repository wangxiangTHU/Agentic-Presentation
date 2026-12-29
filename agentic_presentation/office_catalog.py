"""Extract numeric layout relationships from installed Microsoft PowerPoint templates.
No original text, drawings, artwork or document parts are included in the runtime atlas.
"""

import argparse
import json
import posixpath
import re
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def inspect(path):
    with ZipFile(path) as z:

        def root(part):
            return ET.fromstring(z.read(part))

        def parent(part, suffix):
            folder, name = posixpath.split(part)
            rels = root(folder + "/_rels/" + name + ".rels")
            return next(
                posixpath.normpath(posixpath.join(folder, e.get("Target"))).lstrip("/")
                for e in rels
                if e.get("Type").endswith("/" + suffix)
            )

        dims = root("ppt/presentation.xml").find("{*}sldSz")
        w, h = [int(dims.get(k)) for k in ["cx", "cy"]]

        def read(part, base=()):
            r = root(part)
            records = []
            for e in r.find(".//{*}spTree"):
                kind = e.tag.split("}")[-1]
                if kind not in {"sp", "pic", "graphicFrame", "grpSp", "cxnSp"}:
                    continue
                ph = e.find(".//{*}ph")
                typ = ph.get("type", "obj") if ph is not None else kind
                idx = int(ph.get("idx", "0")) if ph is not None else None
                if typ in {"dt", "ftr", "sldNum", "hdr"}:
                    continue
                xfrm = e.find(".//{*}xfrm")
                rec = {"idx": idx, "role": typ, "kind": kind}
                if (
                    xfrm is not None
                    and xfrm.find("{*}off") is not None
                    and xfrm.find("{*}ext") is not None
                ):
                    off, ext = xfrm.find("{*}off"), xfrm.find("{*}ext")
                    rec["box"] = [
                        round(int(e.get(k)) / dim, 5)
                        for e, k, dim in (
                            (off, "x", w),
                            (off, "y", h),
                            (ext, "cx", w),
                            (ext, "cy", h),
                        )
                    ]
                    rec["rotation"] = int(xfrm.get("rot", 0)) / 60000
                elif idx is not None:
                    inherited = next((a for a in base if a["idx"] == idx), None)
                    if not inherited or "slideLayouts/" in part:
                        parent_role = {"ctrTitle": "title", "obj": "body", "subTitle": "body"}.get(
                            typ, typ
                        )
                        inherited = next((a for a in base if a["role"] == parent_role), inherited)
                    if inherited and "box" in inherited:
                        rec.update(
                            box=inherited["box"],
                            rotation=inherited.get("rotation", 0),
                            inherited=True,
                        )
                rec["pt"] = sorted(
                    {
                        int(t.get("sz")) / 100
                        for t in e.iter()
                        if t.get("sz", "").isdigit()
                        and t.tag.split("}")[-1] in {"rPr", "defRPr", "endParaRPr"}
                    }
                )
                if kind == "graphicFrame":
                    rec["kind"] = next(
                        (k for k in ["tbl", "chart", "relIds"] if e.find(".//{*}" + k) is not None),
                        "graphicFrame",
                    )
                records.append(rec)
            return {"part": part, "layout": r.get("type"), "shapes": records}

        atlas = {}
        for section, link in (
            ("slideMasters", None),
            ("slideLayouts", "slideMaster"),
            ("slides", "slideLayout"),
        ):
            for part in sorted(
                z.namelist(),
                key=lambda s: (
                    int(re.search(r"(\d+)\.xml$", s)[1]) if re.search(r"(\d+)\.xml$", s) else 0
                ),
            ):
                if not re.fullmatch(r"ppt/" + section + r"/[a-zA-Z]+\d+\.xml", part):
                    continue
                base = parent(part, link) if link else None
                rec = read(part, atlas[base]["shapes"] if base else ())
                rec["base"] = base
                if section == "slideMasters":
                    rec["type_scale"] = {
                        k: [
                            int(e.get("sz")) / 100
                            for e in root(part).findall(f".//{{*}}{k}//{{*}}defRPr")
                            if e.get("sz")
                        ]
                        for k in ["titleStyle", "bodyStyle", "otherStyle"]
                    }
                atlas[part] = rec
        return {
            "template": path.stem,
            "digest": sha256(path.read_bytes()).hexdigest(),
            "ratio": round(w / h, 5),
            "parts": atlas,
        }


def scan(root):
    return [
        inspect(path) for path in sorted(Path(root).glob("*.potx")) if not path.name.startswith("~")
    ]


def compile_grids(docs):
    """Identify tracks by measured topology, independent of localized layout names."""
    grids = {}
    for doc in docs:
        for path, part in doc["parts"].items():
            if "/slideLayouts/" not in path:
                continue

            def by(role, part=part):
                return [s["box"] for s in part["shapes"] if s["role"] == role and "box" in s]

            boxes = by("obj")
            titles = by("title") + by("ctrTitle")
            if not titles:
                continue
            boxes.sort(key=lambda b: (round(b[1], 2), b[0]))
            kind = None
            if not boxes and by("subTitle") and (doc["ratio"] > 1.5 or titles[0][1] > 0.55):
                kind = "cover" if doc["ratio"] > 1.5 else "lower"
                boxes = [titles[0], by("subTitle")[0]]
            elif len(boxes) == 1 and by("body") and part["layout"] == "objTx":
                boxes = [by("body")[0], boxes[0]]
                kind = "side" if boxes[0][2] > 0.27 else "narrow"
            elif len(boxes) == 2 and abs(boxes[0][1] - boxes[1][1]) < 0.02:
                kind = "pair" if doc["ratio"] > 1.5 else "double"
            elif len(boxes) == 3:
                largest = max(boxes, key=lambda b: b[2] * b[3])
                kind = "roof" if largest[2] > 0.65 else "lead" if largest[0] < 0.2 else "trailing"
                boxes.remove(largest)
                boxes.insert(0, largest)
            elif len(boxes) == 4 and max(b[3] for b in boxes) > 0.7:
                big = max(boxes, key=lambda b: b[3])
                kind = "spine" if big[0] < 0.2 else "end"
                boxes.remove(big)
                boxes.insert(0, big)
            elif len(boxes) == 4:
                kind = "matrix"
            elif len(boxes) == 5:
                kind = "three_two" if boxes[0][3] < 0.30 else "two_three"
            if not kind or kind in grids:
                continue
            left = min(b[0] for b in boxes)
            top = min(b[1] for b in boxes)
            w = max(b[0] + b[2] for b in boxes) - left
            h = max(b[1] + b[3] for b in boxes) - top
            if w <= 0 or h <= 0:
                continue
            style = doc["parts"].get(part.get("base"), {}).get("type_scale", {})
            title = style.get("titleStyle") or [32]
            body = style.get("bodyStyle") or [18]
            regions = [
                [
                    round((x - left) / w, 5),
                    round((y - top) / h, 5),
                    round(u / w, 5),
                    round(v / h, 5),
                ]
                for x, y, u, v in boxes
            ]
            grids[kind] = {
                "origin": doc["template"],
                "part": path.split("/")[-1],
                "ratio": doc["ratio"],
                "heading_ratio": round(title[0] / max(1, body[0]), 4),
                "title": titles[0],
                "regions": regions,
                "area": [left, top, w, h],
                "examples": [
                    k.split("/")[-1] for k, v in doc["parts"].items() if v["base"] == path
                ],
            }
    return grids


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--grids", type=Path)
    args = p.parse_args()
    data = scan(args.root)
    if args.grids:
        args.grids.write_text(json.dumps(compile_grids(data), indent=2), encoding="utf8")
    args.dest.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf8")
    for doc in data:
        print(
            doc["template"],
            doc["ratio"],
            *[
                sum(k.startswith("ppt/" + v + "/") for k in doc["parts"])
                for v in ["slideMasters", "slideLayouts", "slides"]
            ],
        )
        if doc["template"] not in {"Pitchbook", "WidescreenPresentation"}:
            continue
        for part, row in doc["parts"].items():
            if "slideLayouts" not in part:
                continue
            print(
                part.split("Layout")[-1],
                row["layout"],
                " ".join(
                    str(e["idx"]) + e["role"] + str([round(a * 100) for a in e.get("box", [])])
                    for e in row["shapes"]
                    if e["idx"] is not None
                )[:160],
            )
