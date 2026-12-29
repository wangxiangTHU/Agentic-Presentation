"""Download only the middle pages of ranked commercial presentations. Never run source decks."""

import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import httpx

base = Path("../v10-data")
revision = "2f50ac6674a506acb245275e58c8a452c00e6a14"
url = "https://huggingface.co/datasets/Yqy6/Slides-Align/resolve/" + revision + "/"
tree = "https://huggingface.co/api/datasets/Yqy6/Slides-Align/tree/" + revision + "/"
client = httpx.Client(follow_redirects=True, timeout=45)


def get(path):
    for i in range(4):
        try:
            response = client.get(path)
            if response.status_code != 429 and response.status_code < 500:
                return response.raise_for_status()
            time.sleep(max(5, int(response.headers.get("Retry-After", 12))))
        except httpx.TransportError:
            if i == 3:
                raise
            time.sleep(2 + i)
    raise RuntimeError("Download failed " + path)


def listfiles(group):
    name = base / (group.replace("/", "__") + ".json")
    if name.is_file():
        return json.loads(name.read_text("utf8"))
    page = tree + group + "?recursive=true"
    files = {}
    while page:
        if not page.startswith(tree):
            raise ValueError("Unexpected next page")
        response = get(page)
        for f in response.json():
            if re.search(r"/slide_images/slide_\d+\.png$", f["path"]):
                files[f["path"]] = f.get("lfs", {}).get("oid") or f["oid"]
        page = response.links.get("next", {}).get("url")
    name.write_text(json.dumps(files), encoding="utf8")
    return files


def download(item):
    path, digest = item
    out = base / "slides" / digest

    def check(b):
        return (
            hashlib.sha256(b).hexdigest()
            if len(digest) == 64
            else hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()
        ) == digest

    if out.is_file() and check(out.read_bytes()):
        return True
    try:
        raw = get(url + quote(path)).content
        if not check(raw):
            raise ValueError("bad digest")
        out.write_bytes(raw)
        return True
    except (httpx.HTTPError, ValueError, RuntimeError) as err:
        print(path, str(err)[:90], flush=True)
        return False


if __name__ == "__main__":
    (base / "slides").mkdir(parents=True, exist_ok=True)
    index = base / "align.json"
    index.write_bytes(get(url + "Slides-Align.json").content)
    biz = [
        x
        for x in json.loads(index.read_text("utf8"))["results"]
        if x["difficulty"] in ("business_plan", "work_report")
    ]
    for x in biz:
        x["group"] = x["product"].replace("Skywork", "Skyworks") + "/" + x["difficulty"]
    groups = sorted({x["group"] for x in biz})
    with ThreadPoolExecutor(max_workers=5) as pool:
        sources = dict(zip(groups, pool.map(listfiles, groups), strict=True))
        files = {}
        for row in biz:
            images = sources[row["group"]]
            options = sorted(p for p in images if p.split("/")[2] == row["topic"])[1:-1]
            if not options:
                print("not matched", row["topic"], row["product"], flush=True)
                continue
            sample = (
                [options[round(i * (len(options) - 1) / 3)] for i in range(4)]
                if len(options) > 4
                else options
            )
            files.update({p: images[p] for p in sample})
            row["body"] = [images[p] for p in sample]
        print(len(files), len(biz), sum("body" in r for r in biz), flush=True)
        (base / "manifest.json").write_text(json.dumps(biz), encoding="utf8")
        n = 0
        for i, ok in enumerate(pool.map(download, files.items()), 1):
            n += ok
            if i % 50 == 0 or i == len(files):
                print(i, n, flush=True)
        if n != len(files):
            raise RuntimeError("Missing files. Rerun to resume.")
