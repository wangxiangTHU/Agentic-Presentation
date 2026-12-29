"""Join original Office renders, source claims and evidence. No generation or network."""

import csv
import json
import sys
from pathlib import Path
from statistics import mean

from pptx import Presentation


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def visible(s):
    return "".join(s.split())


def flatten(obj, key=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from flatten(v, f"{key}.{k}".strip("."))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from flatten(v, f"{key}.{i}")
    else:
        yield key, obj


def summarize(rows):
    return {
        "pages": len(rows),
        "titles": sum(x["old"] != x["new"] for x in rows),
        "body": sum(bool(x["body"]) for x in rows),
        "footnotes": sum(bool(x["foot"]) for x in rows),
        "body_or_foot": sum(bool(x["foot"] or x["body"]) for x in rows),
        "calculated": sum(x["calc"] for x in rows),
        "guidance": sum(x["guide"] for x in rows),
        "layout": sum(x["layout"] for x in rows),
        "pixels": sum(x["pixels"] for x in rows),
        "up": sum(x["change"] > 0 for x in rows),
        "down": sum(x["change"] < 0 for x in rows),
        "same": sum(x["change"] == 0 for x in rows),
        "old_mean": round(mean(x["v12"] for x in rows), 5),
        "new_mean": round(mean(x["v13"] for x in rows), 5),
    }


def run(folder):
    audit = folder / "核验"
    books, _ = json.JSONDecoder().raw_decode(
        (folder / "逐页对照.html").read_text("utf8").split("const books=", 1)[1]
    )
    summary = read(audit / "实测汇总.json")["decks"]
    result = {}
    totals = {}
    flat = []
    for book in books:
        name = book["label"]
        l, r = book["versions"]
        data = summary[name + "-v13.1"]
        a, b = [read(audit / f"{name}-v{v}.json")["visual_review"] for v in (12, 13.1)]
        assert all(a.get(k) == b.get(k) for k in ("model", "head", "revision", "backend"))
        pages = read(audit / (name + "-v13.1-content-trace.json"))
        raw = read(audit / (name + "-v13.1-输入.json"))
        assert raw == read(audit / (name + "-v12-输入.json"))
        edited = read(audit / (name + "-v13.1-edited-story.json"))
        first, second = [Presentation(folder / f"{name}-v{v}.pptx") for v in (12, 13.1)]
        rows = []
        for i, (before, after, sa, sb, t, x, y, p, q) in enumerate(
            zip(
                l["pages"],
                r["pages"],
                a["office"],
                b["office"],
                pages["pages"],
                raw["pages"],
                edited["pages"],
                first.slides,
                second.slides,
                strict=True,
            ),
            1,
        ):
            assert before["title"] == t["original"] and after["title"] == t["title"]
            for s, h in [(p, t["original"]), (q, t["title"])]:
                text = visible("".join(sh.text for sh in s.shapes if sh.has_text_frame))
                assert visible(h) in text, (name, i, h)
            assert t["notes"] == q.notes_slide.notes_text_frame.text
            ana = t["analysis"] or {}
            if not ana:
                raise ValueError("Missing evidence")
            foot = y.get("source_note", "") if x.get("source_note") != y.get("source_note") else ""
            if foot:
                assert visible(foot) in text, (name, i, foot)
            base = dict(flatten(x["content"]))
            body = []
            for k, val in flatten(y["content"]):
                if k != "title" and val != base.get(k):
                    assert (k.endswith(".body") or k == "subtitle") and visible(val) in text, (
                        name,
                        i,
                        k,
                        val,
                    )
                    body.append([base[k], val])
            old = sa["design_value"]
            new = sb["design_value"]
            row = {
                "scene": name,
                "number": i,
                "role": ana["role"],
                "old": t["original"],
                "new": t["title"],
                "foot": foot,
                "body": body,
                "calc": bool(ana["calculation"]),
                "guide": bool(ana.get("guidance")),
                "notes": t["notes"],
                "evidence": ana["evidence"],
                "math": ana["calculation"],
                "status": ana["status"],
                "first": before["name"],
                "second": after["name"],
                "layout": i in data["changed_layout"],
                "pixels": i in data["changed_pixels"],
                "v12": old,
                "v13": new,
                "change": round(new - old, 6),
                "checks": [
                    x
                    for x in pages.get("narrative", {}).get("checks", [])
                    if i in x.get("positions", [])
                ],
                "cross": sorted(
                    {j for c in t.get("connections", []) for j in c["pages"] if j != i}
                ),
                "visual": [
                    {k: page[k] for k in ("contrast", "colors", "eligible", "text")}
                    for page in [before, after]
                ],
                "imgs": [before["src"], after["src"]],
            }
            rows.append(row)
        result[name] = {"rows": rows, "direction": pages["direction"], "accent": data["accent"]}
        totals[name] = summarize(rows)
        flat.extend(rows)
    totals["全部"] = summarize(flat)
    print(totals)
    (audit / "内容与视觉统计.json").write_text(
        json.dumps(totals, ensure_ascii=False, indent=2), encoding="utf8"
    )
    with (folder / "逐页内容与视觉.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "场景",
                "页",
                "任务",
                "v12标题",
                "v13.1标题",
                "正文变动前后",
                "更新后脚注",
                "讲者备注",
                "依据",
                "计算",
                "v12构图",
                "v13.1构图",
                "换版",
                "画面变化",
                "v12视觉分",
                "v13.1视觉分",
                "分差",
            ]
        )
        for r in flat:
            w.writerow(
                [r[k] for k in ["scene", "number", "role", "old", "new"]]
                + [
                    json.dumps(r["body"], ensure_ascii=False),
                    r["foot"],
                    r["notes"],
                    ",".join(r["evidence"]),
                    json.dumps(r["math"], ensure_ascii=False),
                ]
                + [r[k] for k in ["first", "second", "layout", "pixels", "v12", "v13", "change"]]
            )
    script = json.dumps(
        {"data": result, "stats": totals}, ensure_ascii=False, separators=(",", ":")
    ).replace("<", "\\u003c")
    html = (
        Path(__file__)
        .with_name("review.html")
        .read_text(encoding="utf8")
        .replace("/*CONTENT*/", script)
    )
    (folder / "逐页内容与视觉.html").write_text(html, encoding="utf8")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
