"""Download only public, digest-verified preference pairs, never execute example HTML."""

import hashlib
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import httpx

folder = Path("../v9-data")
sha = folder.joinpath("hfrev.txt").read_text().strip()
base = "https://huggingface.co/datasets/ympan/aeslides-reward-bench/resolve/" + sha + "/"
rows = duckdb.sql(
    "select group_id,current_page from '../v9-data/train.parquet' where preference_label in ('chosen','rejected') order by group_id,candidate_position"
).fetchall()
target = folder / "photos"
target.mkdir(exist_ok=True)
client = httpx.Client(follow_redirects=True, timeout=24)


def valid(data, meta):
    if not data.startswith(b"\xff\xd8") or len(data) != meta["size"]:
        return False
    if meta.get("lfs"):
        return hashlib.sha256(data).hexdigest() == meta["lfs"]["oid"]
    return (
        hashlib.sha1(b"blob " + str(len(data)).encode() + b"\x00" + data).hexdigest() == meta["oid"]
    )


def get(entry):
    gid, path = entry
    assert re.fullmatch(r"images/[a-f0-9]{2}/[a-f0-9]{64}\.jpg", path)
    out = target / Path(path).name
    if out.is_file() and valid(out.read_bytes(), manifest[path]):
        return True
    for retry in range(3):
        try:
            r = client.get(base + path)
            if r.status_code == 429:
                time.sleep(max(15, int(r.headers.get("retry-after", 60))))
                continue
            r.raise_for_status()
            if not valid(r.content, manifest[path]):
                print("checksum mismatch", gid, len(r.content), flush=True)
                return False
            out.write_bytes(r.content)
            return True
        except (httpx.HTTPError, OSError, ValueError) as err:
            if retry == 2:
                print(gid, str(err)[:110], flush=True)
                return False
            time.sleep(retry + 1)
    return False


if __name__ == "__main__":
    import json

    api = (
        "https://huggingface.co/api/datasets/ympan/aeslides-reward-bench/tree/"
        + sha
        + "?recursive=true"
    )
    manifest = {}
    while api:
        assert api.startswith("https://huggingface.co/api/datasets/ympan/aeslides-reward-bench/")
        res = client.get(api)
        res.raise_for_status()
        manifest.update({r["path"]: r for r in res.json() if r["type"] == "file"})
        api = res.links.get("next", {}).get("url")
    (folder / "manifest.json").write_text(json.dumps(manifest))
    print(len(manifest), manifest[rows[0][1]], flush=True)
    print(len(rows), sha, flush=True)
    if not get(rows[0]):
        raise RuntimeError("sample did not verify")
    schema = client.get(base + "label_schema.json")
    if schema.is_success:
        (folder / "schema.json").write_bytes(schema.content)
    with ThreadPoolExecutor(max_workers=8) as pool:
        n = 0
        for i, ok in enumerate(pool.map(get, rows), 1):
            n += ok
            if i % 100 == 0 or i == len(rows):
                print(i, n, flush=True)
    if n != len(rows):
        raise RuntimeError("Missing images. Rerun to resume the verified download.")
