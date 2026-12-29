"""Compare real slides and editing load independently of planner utility."""

import base64
import csv
import io
import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from PIL import Image


def grid(page):
    # Reduce each real PowerPoint render to a coarse, hue-independent ink distribution.
    with Image.open(io.BytesIO(base64.b64decode(page["src"].split(",", 1)[1]))) as im:
        a = 1 - np.asarray(im.convert("L"), float) / 255
    return a.reshape(18, 40, 32, 40).mean(axis=(1, 3)).ravel()


def similarity(a, b):
    return round(float((a @ b) / max(1e-8, np.linalg.norm(a) * np.linalg.norm(b))), 4)


def inspect(file, i):
    with ZipFile(file) as z:
        x = ET.fromstring(z.read(f"ppt/slides/slide{i}.xml"))
    shapes = x.findall(".//{*}sp")
    fields = []
    for shape in shapes:
        value = "".join(t.text or "" for t in shape.findall(".//{*}t")).strip()
        if value:
            fields.append(value)
    return len(fields), len(shapes) - len(fields), len(fields) - len(set(fields))


def main(folder):
    folder = Path(folder)
    audit = folder / "核验"
    records = json.loads((audit / "实测汇总.json").read_text("utf8"))["decks"]
    books, _ = json.JSONDecoder().raw_decode(
        (folder / "逐页对照.html").read_text("utf8").split("const books=", 1)[1]
    )
    distribution = {}
    counts = {}
    details = []
    coverage = {}
    report = {"scenes": {}}
    for book in books:
        name = book["label"]
        trace = json.loads((audit / f"{name}-v11-候选.json").read_text("utf8"))
        coverage[name] = {"eligible": 0, "voted": 0, "abstained": 0, "unscored": 0}
        for version, item in enumerate(book["versions"], 10):
            key = f"{name}-v{version}"
            distribution[key] = []
            counts[key] = []
            for i, page in enumerate(item["pages"], 1):
                g = grid(page)
                v = inspect(folder / (key + ".pptx"), i)
                details.append(
                    [
                        name,
                        i,
                        version,
                        page["title"],
                        records[key]["variants"][i - 1],
                        *v,
                        round(g.mean() * 100, 2),
                        round(page["contrast"], 2),
                    ]
                )
                if i == 1 or i == len(item["pages"]):
                    continue
                distribution[key].append(g)
                counts[key].append(v)
                if version == 11:
                    for t in trace["pages"][i - 1]["trials"]:
                        if t["rejected"] or t.get("score") is None:
                            continue
                        ds = t["diagnostics"]
                        coverage[name]["eligible"] += 1
                        coverage[name][
                            "unscored"
                            if "business_abstain" not in ds
                            else "abstained"
                            if ds["business_abstain"]
                            else "voted"
                        ] += 1
            total = np.sum(counts[key], axis=0).tolist()
            report["scenes"][key] = {
                "text_boxes": total[0],
                "other_shapes": total[1],
                "repeated": total[2],
                "ink_pct": round(float(np.mean(distribution[key])) * 100, 2),
            }
    report["coverage"] = coverage
    for version in (10, 11):
        l, r = [f"{n}-v{version}" for n in ("年终总结", "管理层简报")]
        left, right = [json.loads((audit / f"{k}-输入.json").read_text("utf8")) for k in (l, r)]
        assert [p["content"] for p in left["pages"]] == [p["content"] for p in right["pages"]]
        matching = [
            i
            for i, (x, y) in enumerate(
                zip(records[l]["variants"][1:-1], records[r]["variants"][1:-1], strict=True), 2
            )
            if x == y
        ]
        sims = [similarity(a, b) for a, b in zip(distribution[l], distribution[r], strict=True)]
        report[f"v{version}"] = {
            "same_body_layout": matching,
            "ink_similarity": sims,
            "mean": round(float(np.mean(sims)), 4),
        }
    with (audit / "逐页结构.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "场景",
                "页码",
                "版本",
                "标题",
                "版式",
                "非空文字形状",
                "其他形状",
                "重复文字框",
                "灰度覆盖率 %",
                "最低对比度",
            ]
        )
        writer.writerows(details)
    print(json.dumps(report, ensure_ascii=False))
    Path(__file__).with_name("diagnostics.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    main(sys.argv[1])
