"""Local contact-sheet measurements. Store numbers and attribution, never source pixels."""

import argparse
import json
from collections import Counter
from colorsys import rgb_to_hls
from hashlib import file_digest
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageOps

ARCHIVE = Path(__file__).with_name("academy.json")


def catalog():
    return json.loads(ARCHIVE.read_text(encoding="utf8"))["records"]


def lookup(key):
    for row in catalog():
        if row["id"] == key:
            return row
    raise ValueError(f"Unknown reference style {key}")


def sample(path):
    with Image.open(path, formats=("JPEG", "PNG")) as source:
        if source.width * source.height > 55_000_000:
            raise ValueError("Reference exceeds 55 megapixels")
        if source.height > source.width * 30:
            raise ValueError("Unexpected contact sheet aspect")
        im = ImageOps.exif_transpose(source).convert("RGB")
    w, h = im.size
    end = min(round(w * 9 / 16), h) if h > 1.1 * w else h
    cover = im.crop((0, 0, w, end)).resize((192, 108))
    body = im.crop((0, end, w, h)).resize((192, round((h - end) * 192 / w))) if end < h else None
    # Printed colors weighted toward dark, saturated ink. Give the body more votes.
    hues = Counter()
    samples = []
    for region, weight in ((cover, 1), (body, 2.4)):
        if region is None:
            continue
        for y in range(0, region.height, 2):
            for x in range(0, region.width, 2):
                px = region.getpixel((x, y))
                hue, light, sat = rgb_to_hls(*(v / 255 for v in px))
                if sat > 0.21 and 0.10 < light < 0.72 and max(px) - min(px) > 35:
                    code = round(hue * 24) % 24
                    hues[code] += weight * sat**2 * (1 - light) ** 2 / region.height
                    samples.append((code, px))
    dominant = hues.most_common(1)[0][0] if hues else None
    buckets = Counter(tuple(v // 16 for v in px) for k, px in samples if k == dominant)
    main = buckets.most_common(1)[0][0] if buckets else None
    cluster = [p for k, p in samples if k == dominant and tuple(v // 16 for v in p) == main]
    color = (
        "#" + "".join(f"{round(sum(v) / len(v)):02X}" for v in zip(*cluster))
        if cluster
        else "#34383E"
    )

    def fraction(tile, lo, hi):
        hist = tile.convert("L").histogram()
        return round(sum(hist[lo:hi]) / (tile.width * tile.height), 3)

    def fingerprint(tile):
        small = tile.convert("L").resize((10, 6))
        return [small.getpixel((x, y)) for y in range(6) for x in range(10)]

    return {
        "width": w,
        "height": h,
        "cover_height": end,
        "accent": color,
        "color_samples": len(cluster),
        "cover_light": fraction(cover, 235, 256),
        "body_dark": fraction(body, 0, 115) if body else None,
        "body_light": fraction(body, 235, 256) if body else None,
        "grid": fingerprint(cover),
    }


def distance(a, b):
    """Compare spatial contrast after normalizing brightness, polarity and range."""

    def normalized(block):
        mean = sum(block) / len(block)
        sigma = (sum((v - mean) ** 2 for v in block) / len(block)) ** 0.5
        return [(v - mean) / max(4, sigma) for v in block]

    x, y = normalized(a["grid"]), normalized(b["grid"])
    delta = min(sum(abs(u - sign * v) for u, v in zip(x, y, strict=True)) for sign in (-1, 1))
    return round(100 * delta / len(x), 2)


def measure(path, batch, known):
    with path.open("rb") as f:
        digest = file_digest(f, "sha256").hexdigest()
    stats = sample(path)
    row = {"file": path.name, "batch": batch, "sha256": digest, "stats": stats}
    if known:
        hit = next((r for r in known if digest == r["sha256"]), None)
        closest = hit or min(known, key=lambda r: distance(stats, r["stats"]))
        delta = distance(stats, closest["stats"])
        row.update(match=closest["id"], distance=delta, status="verified" if hit else "review")
    return row


def ingest(paths, out, batch, known=None):
    if out.resolve() == ARCHIVE.resolve() or out.suffix.lower() != ".json":
        raise ValueError("Use a separate JSON file for incoming references")
    data = (
        json.loads(out.read_text(encoding="utf8"))
        if out.exists()
        else {"format": "reference-bank/1", "records": []}
    )
    if data.get("format") != "reference-bank/1":
        raise ValueError("Expected a reference-bank/1 file")
    seen = {r["sha256"] for r in data["records"]}
    start = len(seen)
    if known is None:
        known = catalog()
    for p in paths:
        row = measure(p, batch, known)
        if row["sha256"] in seen:
            continue
        seen.add(row["sha256"])
        data["records"].append(row)
    if len(seen) != start:
        out.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile("w", dir=out.parent, delete=False, encoding="utf8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        Path(f.name).replace(out)
    return len(seen) - start


def main():
    p = argparse.ArgumentParser(description="增量分析单页或上封面、下缩略图的长图，按内容去重")
    p.add_argument("files", type=Path, nargs="+")
    p.add_argument("--batch", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    files = [
        f
        for x in args.files
        for f in (sorted(x.iterdir()) if x.is_dir() else [x])
        if f.is_file() and f.suffix.lower() in {".jpg", ".jpeg", ".png"}
    ]
    if not files:
        p.error("未找到图片")
    print("新增", ingest(files, args.out, args.batch), "张，未标注构图请复核。")


if __name__ == "__main__":
    main()
