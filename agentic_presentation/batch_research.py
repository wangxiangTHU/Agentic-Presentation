"""Optional local PowerPoint readback of trusted samples, with incremental deduplication."""

import argparse
import json
import re
import time
from collections import Counter
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZipFile

from .template_research import run, summarize


def safe_parts(archive, workbook=False):
    """Skip unsupported packages before Office. This is not a sandbox."""
    if len(archive.infolist()) > 5000 or sum(p.file_size for p in archive.infolist()) > 220_000_000:
        return "oversize"
    if b"macroenabled" in archive.read("[Content_Types].xml").lower():
        return "macros"
    for path in archive.namelist():
        key = path.lower()
        if key.endswith("/") or key.startswith("ppt/printersettings/"):
            continue
        if key.endswith(".rels"):
            for rel in ElementTree.fromstring(archive.read(path)):
                kind = rel.get("Type", "").rsplit("/", 1)[-1].lower()
                if kind in {"oleobject", "vbaproject", "control", "externallink"}:
                    return "embedded_object"
                if rel.get("TargetMode", "").lower() == "external" and (
                    workbook or kind != "hyperlink"
                ):
                    return "external_data"
        if "embeddings/" in key:
            if workbook or not key.endswith(".xlsx"):
                return "embedded_object"
            with ZipFile(BytesIO(archive.read(path))) as nested:
                reason = safe_parts(nested, True)
                if reason:
                    return reason
        if re.search(r"activex|vba|externallinks/|\.(bin|exe|dll|vbs|js|ps1|xlsm|pptm|ocx)$", key):
            return "active_content"
    return None


def readback(index, specimens, frames):
    import pywintypes
    import win32com.client

    app = None
    status = {}
    for slug in sorted(index):
        if not re.fullmatch(r"[\w-]+", slug):
            raise ValueError("Invalid sample ID")
        src = next(
            (
                specimens / (slug + e)
                for e in (".potx", ".pptx")
                if (specimens / (slug + e)).is_file()
            ),
            None,
        )
        if src is None or not src.resolve().is_relative_to(specimens.resolve()):
            raise ValueError("Missing local source: " + slug)
        with ZipFile(src) as archive:
            reason = safe_parts(archive)
        if reason:
            status[slug] = reason
            continue
        if app is None:
            app = win32com.client.DispatchEx("PowerPoint.Application")

        def attempt(action):
            # Media-heavy decks may still be loading when Open first returns.
            for delay in (0.15, 0.45, 1, 2):
                try:
                    return action()
                except pywintypes.com_error:
                    time.sleep(delay)
            return action()

        doc = None
        folder = frames / slug
        folder.mkdir()
        try:
            doc = attempt(
                lambda src=src, app=app: app.Presentations.Open(
                    str(src.resolve()), ReadOnly=True, WithWindow=False
                )
            )
            h = attempt(
                lambda doc=doc: int(672 * doc.PageSetup.SlideHeight / doc.PageSetup.SlideWidth)
            )
            for i in range(1, attempt(lambda doc=doc: doc.Slides.Count) + 1):
                path = str((folder / f"{i}.png").resolve())
                attempt(
                    lambda doc=doc, i=i, path=path, h=h: doc.Slides(i).Export(path, "PNG", 672, h)
                )
            status[slug] = "powerpoint"
        except (pywintypes.com_error, OSError, AttributeError) as err:
            # Never include a partial render when one of the pages failed.
            folder.rename(frames / ("." + slug + ".incomplete"))
            status[slug] = "office_error_" + type(err).__name__
            print(slug, "readback failed", err, flush=True)
        finally:
            if doc is not None:
                doc.Close()
    return status


def extend(base, extra):
    """Preserve approved records. A repeated file is still visible in the audit."""
    merged = dict(base)
    seen = {p["signature"] for item in base.values() for p in item["pages"] if not p["flags"]}
    for slug, item in sorted(extra.items()):
        if slug in merged:
            if merged[slug]["sha256"] != item["sha256"]:
                raise ValueError("Sample ID already used by another file: " + slug)
            # Permit the first successful readback after a structure-only run.
            old = merged[slug]
            if (
                not all("no_render" in p["flags"] for p in old["pages"])
                or any("no_render" in p["flags"] for p in item["pages"])
                or old.get("referenceOnly") != item.get("referenceOnly")
                or old.get("domain") != item.get("domain")
            ):
                continue
        pages = []
        for p in item["pages"]:
            reasons = [flag for flag in p["flags"] if flag != "repeat"]
            if not reasons:
                if p["signature"] in seen:
                    reasons.append("repeat")
                else:
                    seen.add(p["signature"])
            pages.append({**p, "flags": reasons})
        merged[slug] = {**item, "pages": pages}
    return merged


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--base", type=Path, help="Prior sample-audit.json to extend")
    ap.add_argument(
        "--readback",
        action="store_true",
        help="For trusted local documents only, use desktop PowerPoint",
    )
    args = ap.parse_args()

    def read(path):
        return json.loads(path.read_text(encoding="utf-8-sig"))

    base = read(args.base) if args.base else {}
    index = read(args.root / "sources.json")
    specimens = args.root / "specimens"
    args.output.mkdir(parents=True, exist_ok=True)
    if args.readback:
        with TemporaryDirectory(dir=args.output, prefix="review-") as temp:
            frames = Path(temp)
            status = readback(index, specimens, frames)
            records, _ = run(index, specimens, frames)
    else:
        status = {k: "local_cache" for k in index}
        records, _ = run(index, specimens, args.root / "renders")
    merged = extend(base, records)
    profile = summarize(merged)
    quality = Counter(flag for v in merged.values() for p in v["pages"] for flag in p["flags"])
    total = profile.get("all", {}).get("pages", 0)
    before = sum(not p["flags"] for v in base.values() for p in v["pages"])
    stats = {
        "readback": status,
        "files": len(merged),
        "included": total,
        "added": total - before,
        "exclusions": dict(quality),
    }
    for key, data in [("batch-review", stats), ("sample-audit", merged), ("web-profile", profile)]:
        dst = args.output / (key + ".json")
        dst.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8")
    print(
        "Kept",
        total,
        "Added",
        total - before,
        "Duplicates",
        quality["repeat"],
        "Skipped readbacks",
        sum(v not in {"powerpoint", "local_cache"} for v in status.values()),
    )


if __name__ == "__main__":
    main()
