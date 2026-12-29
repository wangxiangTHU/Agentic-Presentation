"""Offline study of permitted OOXML samples. No slide text or media is exported."""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path
from statistics import median
from urllib.parse import urlparse
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageStat
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE as Shape


def deck(path):
    # Open non-executing OOXML parts. Support both presentation and template types.
    with ZipFile(path) as src:
        if len(src.infolist()) > 5000 or sum(z.file_size for z in src.infolist()) > 220_000_000:
            raise ValueError("Document too large")
        types = src.read("[Content_Types].xml")
        if b"macroEnabled" in types:
            raise ValueError("Macro-enabled document")
        if b"presentationml.template.main" not in types:
            return Presentation(str(path))
        buf = BytesIO()
        with ZipFile(buf, "w", ZIP_DEFLATED) as z:
            for f in src.namelist():
                z.writestr(
                    f,
                    types.replace(
                        b"presentationml.template.main", b"presentationml.presentation.main"
                    )
                    if f == "[Content_Types].xml"
                    else src.read(f),
                )
        buf.seek(0)
        return Presentation(buf)


def objects(shapes, width, height, scale=(0, 0, 1, 1)):
    dx, dy, sx, sy = scale
    for shape in shapes:
        if None in (shape.left, shape.top, shape.width, shape.height):
            continue
        x, y = dx + sx * shape.left, dy + sy * shape.top
        w, h = sx * shape.width, sy * shape.height
        if shape.shape_type == Shape.GROUP:
            tr = shape._element.grpSpPr.xfrm
            if (
                tr is None
                or tr.chExt is None
                or tr.chOff is None
                or not tr.chExt.cx
                or not tr.chExt.cy
            ):
                continue
            a, b = w / tr.chExt.cx, h / tr.chExt.cy
            yield from objects(
                shape.shapes, width, height, (x - a * tr.chOff.x, y - b * tr.chOff.y, a, b)
            )
            continue
        if not w or not h or x + w <= 0 or y + h <= 0 or x >= width or y >= height:
            continue
        t = shape.text.strip() if shape.has_text_frame else ""
        sizes = []
        if t:
            for par in shape.text_frame.paragraphs:
                for run in par.runs:
                    sz = run.font.size or par.font.size
                    if sz and run.text.strip():
                        sizes.append(sz.pt * 6858000 / height)
        kind = (
            "data"
            if shape.has_table or shape.has_chart
            else "photo"
            if shape.shape_type == Shape.PICTURE
            else "text"
            if t
            else "mark"
        )
        yield (
            kind,
            max(0, x / width),
            max(0, y / height),
            min(w / width, 1),
            min(h / height, 1),
            max(sizes, default=0),
            t,
        )


def field_metrics(file):
    # Read the actual rendered page, never use the image as a generated slide.
    with Image.open(file) as im:
        return activity(im.convert("L"))


def activity(lum):
    if lum.width != 672:
        lum = lum.resize((672, round(lum.height * 672 / lum.width)))
    w, h = lum.size
    active = [
        ImageStat.Stat(
            lum.crop((w * j // 12, h * i // 7, w * (j + 1) // 12, h * (i + 1) // 7))
        ).stddev[0]
        > 12
        for i in range(7)
        for j in range(12)
    ]
    return round(sum(active) / len(active), 3), round(ImageStat.Stat(lum).mean[0] / 255, 3)


def resource(text):
    return bool(
        re.search(
            r"credits|attribution|instructions for use|fonts (?:and|&) colors|resource[s]? page|"
            r"how to edit|thanks to (?:all|the)|how to use (?:this|the)|please keep|licen[cs]e|"
            r"alternative resources|presentation design tips|more (?:icons|resources)|icons for|"
            r"you can resize|infographic elements|what.s included|(?:download|use) this presentation as|"
            r"free templates for all|this presentations?(?: template)? uses (?:the|these)|"
            r"fonts in this presentation|made with slidesdone|edit this deck free|"
            r"模板使用说明|版权声明|字体下载|素材来源|扫码下载|模板资源页|使用本模板前",
            " ".join(text.split()),
            re.IGNORECASE,
        )
    )


def quality(align, ratio, body, active, has_anchor):
    """Interpretable filters, not a prediction of subjective preference."""
    return {
        "hierarchy": ratio >= 1.35 or has_anchor,
        "readable": body >= 15,
        "aligned": align >= 0.70,
        "breathing": active is not None and 0.13 <= active <= (0.90 if has_anchor else 0.78),
    }


def analyze(doc, slide, index, total, source, frame):
    objs = list(objects(slide.shapes, doc.slide_width, doc.slide_height))
    texts = [
        o for o in objs if o[0] == "text" and o[2] < 0.91 and not re.fullmatch(r"\d{1,2}", o[-1])
    ]
    text = " ".join(o[-1] for o in texts)
    pts = [o[5] for o in texts if o[5] >= 6]
    main = max(pts, default=0)
    body = median(pts) if pts else 0
    align = sum(
        any(
            i != j
            and (
                abs(x[1] - y[1]) < 0.012
                or abs(x[2] - y[2]) < 0.016
                or abs(x[1] + x[3] - y[1] - y[3]) < 0.012
            )
            for j, y in enumerate(texts)
        )
        for i, x in enumerate(texts)
    ) / max(1, len(texts))
    photos = [o for o in objs if o[0] == "photo" and o[3] * o[4] >= 0.1]
    hero = max(photos, key=lambda o: o[3] * o[4], default=None)
    grid = any(o[0] == "data" for o in objs)
    # Find equal-width aligned text tracks and a plausible gutter.
    tracks = []
    for a in texts:
        for b in texts:
            gap = b[1] - a[1] - a[3]
            if a[3] > 0.11 and b[3] > 0.11 and abs(a[2] - b[2]) < 0.03 and 0.009 < gap < 0.10:
                tracks.append(gap)
    margin = min([o[1] for o in texts if o[3] > 0.10 and o[1] > 0.012] + [0.5])
    if margin > 0.18:
        margin = None
    graph = Counter((round(o[2], 2), round(o[3], 2)) for o in texts if 0.11 < o[3] < 0.46)
    cols = max(graph.values(), default=0)
    numeric = len(re.findall(r"\d[\d,.]*\s*[%$€£万亿x]|\$\d", text))
    cover = total > 1 and index == 1
    active, tone = field_metrics(frame) if frame and frame.is_file() else (None, None)
    if cover:
        kind = "opening"
    elif grid:
        kind = "evidence"
    elif hero and hero[3] < 0.81:
        kind = "photo"
    elif numeric >= 2:
        kind = "metrics"
    elif cols >= 3:
        kind = "columns"
    elif cols == 2 or len(tracks) >= 2:
        kind = "parallel"
    elif len(texts) <= 4:
        kind = "statement"
    else:
        kind = "narrative"
    flags = []
    if source.get("referenceOnly"):
        flags.append("reference")
    if active is None:
        flags.append("no_render")
    if len(texts) < 2:
        flags.append("too_few_fields")
    if resource(text):
        flags.append("resource_page")
    if len(pts) < 2:
        flags.append("no_explicit_type")
    elif body < 12 or main < 19:
        flags.append("small_type")
    if len(texts) > 24 or len(text) > 1300:
        flags.append("crowded")
    if len(texts) >= 5 and align < 0.55:
        flags.append("weak_alignment")
    if active is not None and (active < 0.05 or (active > 0.9 and not photos)):
        flags.append("density")
    if len(objs) > 110:
        flags.append("complex")
    signals = quality(align, main / body if body else 0, body, active, bool(hero or grid))
    if sum(signals.values()) < 3:
        flags.append("visual_gate")
    fingerprint = sorted((o[0], *(round(a, 2) for a in o[1:5])) for o in objs if o[0] != "mark")
    return {
        "page": index,
        "kind": kind,
        "active": active,
        "tone": tone,
        "fields": len(texts),
        "align": round(align, 3),
        "headline": round(main, 2),
        "body": round(body, 2),
        "ratio": round(main / body, 2) if body else None,
        "margin": round(margin, 4) if margin else None,
        "photo": round(hero[3], 3) if hero and 0.2 < hero[3] < 0.81 else None,
        "gap": round(median(tracks), 4) if tracks else None,
        "tracks": cols,
        "signals": signals,
        "flags": flags,
        "signature": hashlib.sha256(repr(fingerprint).encode()).hexdigest()[:16],
    }


def summarize(results):
    # One voice per publisher, so a large family of recolours cannot dominate.
    groups = defaultdict(list)
    for rec in results.values():
        for page in rec["pages"]:
            if not page["flags"]:
                for category in ["all", page["kind"]]:
                    groups[category].append((rec["domain"], page))
    summary = {}
    for key, records in groups.items():
        info = {"pages": len(records), "sites": len({s for s, _ in records})}
        for feature in ["margin", "ratio", "gap", "align", "photo", "active", "headline", "body"]:
            per = defaultdict(list)
            for site, page in records:
                if page[feature] is not None:
                    per[site].append(page[feature])
            if per:
                info[feature] = round(median(median(a) for a in per.values()), 4)
                info[feature + "_sites"] = len(per)
        summary[key] = info
    return summary


def run(index, specimens, renders):
    results = {}
    seen = set()
    for slug, source in sorted(index.items()):
        if not re.fullmatch(r"[\w-]+", slug):
            raise ValueError("Invalid sample ID")
        path = next(
            (
                specimens / (slug + ext)
                for ext in (".potx", ".pptx")
                if (specimens / (slug + ext)).is_file()
            ),
            None,
        )
        if path is None:
            raise ValueError("Missing " + slug)
        doc = deck(path)
        pages = []
        for i, slide in enumerate(doc.slides, 1):
            frame = renders / slug / f"{i}.png" if renders else None
            rec = analyze(doc, slide, i, len(doc.slides), source, frame)
            if not rec["flags"]:
                if rec["signature"] in seen:
                    rec["flags"].append("repeat")
                else:
                    seen.add(rec["signature"])
            pages.append(rec)
        results[slug] = {
            **source,
            "domain": urlparse(source["url"]).hostname,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "pages": pages,
        }
        print(slug, len(pages), sum(not p["flags"] for p in pages), flush=True)
    return results, summarize(results)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    root = args.root
    records, profile = run(
        json.loads((root / "sources.json").read_text(encoding="utf8")),
        root / "specimens",
        root / "renders",
    )
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in [("sample-audit", records), ("web-profile", profile)]:
        (args.output / (name + ".json")).write_text(
            json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8"
        )
    print(profile.get("all"))
