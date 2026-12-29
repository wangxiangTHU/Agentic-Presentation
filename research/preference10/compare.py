"""Read the offline comparison. Measure both sets of Office pixels with the same local model."""

import base64
import csv
import io
import json
import sys
from html import escape
from pathlib import Path

from PIL import Image

from agentic_presentation.tools.local_clip import load
from agentic_presentation.tools.open_design import LABELS


def main(folder):
    folder = Path(folder)
    source = (folder / "逐页对照.html").read_text(encoding="utf8")
    books, _ = json.JSONDecoder().raw_decode(source.split("const books=", 1)[1])
    model = load("required")
    metrics = []
    details = []
    gallery = []
    excluded = []
    grouped = []
    for book in books:
        name = book["label"]
        scores = []
        old, new = book["versions"]
        candidates = json.loads(
            (folder / "核验" / (name + "-v10-候选.json")).read_text(encoding="utf8")
        )
        for i, (a, b, row) in enumerate(
            zip(old["pages"], new["pages"], candidates["pages"], strict=True), 1
        ):
            assert a["title"] == b["title"]
            caption = f"{escape(name)}　{i:02d}　{escape(b['title'])}"
            values = []
            for page in [a, b]:
                assert page["renderer"] == "PowerPoint"
                with Image.open(io.BytesIO(base64.b64decode(page["src"].split(",", 1)[1]))) as shot:
                    values.append(model.measure(shot, "body"))
            diffs = {
                k: round(values[1][k] - values[0][k], 6)
                for k in ("design_value", "preference", "layout_quality", "style_quality")
            }
            delta = diffs["design_value"]
            if 1 < i < len(old["pages"]) and name != "研究答辩":
                scores.append([v["business_value"] for v in values])
            same = page_equal(a, b)
            if same:
                assert delta == 0
            else:
                details.append(
                    f"<section><h2>{caption}</h2><div>"
                    + figure(a["src"], "v9 · " + a["name"])
                    + figure(b["src"], "v10 · " + b["name"])
                    + "</div>"
                    + f"<p>v9 通用模型复看两张成稿，综合差值 {delta:+.3f}　排版 {diffs['layout_quality']:+.3f}　视觉及元素 {diffs['style_quality']:+.3f}</p></section>"
                )
            metrics.append(
                [
                    name,
                    i,
                    a["title"],
                    "相同" if same else "有变化",
                    values[0]["design_value"],
                    values[1]["design_value"],
                    *diffs.values(),
                ]
            )
            selected = next(t for t in row["trials"] if t["variant"] == row["selected"])
            for t in row["trials"]:
                if t["variant"] not in (
                    "press-bullet",
                    "press-route",
                    "press-contribution",
                    "press-spine",
                    "press-atlas",
                    "press-phases",
                    "press-paired",
                    "press-flow",
                    "press-tiles",
                    "press-range",
                ):
                    continue
                label = LABELS[t["variant"]]
                if t["rejected"] or t.get("score") is None or not t.get("thumbnail"):
                    excluded.append(
                        caption
                        + " · "
                        + escape(label)
                        + " · "
                        + escape("，".join(t["rejected"]) or "无有效预览")
                    )
                    continue
                adopted = t["variant"] == row["selected"]
                status = "已入选" if adopted else "通过检查，整稿未选用"
                gallery.append(
                    f"<section><h2>{caption}</h2><div>"
                    + figure(
                        "data:image/jpeg;base64," + t["thumbnail"],
                        label + f"　{status}　{t['score']:.2f}",
                    )
                    + figure(
                        b["src"], "PowerPoint 成稿 · " + b["name"] + f"　{selected['score']:.2f}"
                    )
                    + "</div></section>"
                )
        if scores:
            import statistics

            left, right = [statistics.mean(values) for values in zip(*scores, strict=True)]
            grouped.append([name, len(scores), left, right, right - left])
    with (folder / "核验" / "商务偏好复测.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["场景", "正文页数", "v9 正文均值", "v10 正文均值", "同模型分差"])
        w.writerows(grouped)
    with (folder / "核验" / "成稿同模型复测.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "场景",
                "页码",
                "标题",
                "回读画面",
                "v9 加权值",
                "v10 加权值",
                "综合差",
                "偏好差",
                "排版差",
                "视觉与元素差",
            ]
        )
        w.writerows(metrics)
    assert model.calls == 2 * len(metrics)
    pos = sum(r[6] > 0 for r in metrics)
    neg = sum(r[6] < 0 for r in metrics)
    header = """<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>构图候选与成稿复测</title>
<style>body{margin:4vw auto;max-width:1450px;padding:0 3%;background:#f0f3f5;color:#152b40;font:16px/1.7 "Microsoft YaHei",sans-serif}
a{color:#006858}h1{letter-spacing:-.04em;margin-bottom:0}h2{font-size:19px}p{color:#485f70;max-width:72em}
section{margin:34px 0 48px;border-top:1px solid #c4cdd4}
div{display:grid;grid-template-columns:1fr 1fr;gap:24px}figure{margin:0}figcaption{color:#006858;margin-bottom:9px;font-size:15px}
img{display:block;width:100%;box-shadow:0 4px 18px #162f4810}
@media(max-width:800px){div{grid-template-columns:1fr}h1{font-size:24px}}</style>
<nav><a href="逐页对照.html">全部逐页对照</a>　 /　 <a href="#results">跳至成稿复测</a></nav>
<h1>新构图如何参与选版</h1><p>左栏是浏览器候选缩略图，右栏是最终文件的 PowerPoint 回读。分数为选版前的单页分数，整稿还会考虑相邻页面重复等问题。候选图清晰度低于成稿，原始图见逐页对照。</p>"""
    report = (
        header
        + "".join(gallery)
        + "<h2>被拦截的方案</h2>"
        + "".join("<p>" + item + "</p>" for item in excluded)
    )
    report += "<h1>商务偏好模型复看经营类正文</h1><p>对每份成稿的所有正文求均值，排除首尾页和研究答辩。下列数值为 v10 减 v9，正值表示商务模型更偏好新版。该模型用整套排序训练，也参与了选版。分差只用于观察变化，不能当作客户满意度。</p>"
    for scenario, n, left, right, delta in grouped:
        report += f"<p>{escape(scenario)}　{n} 页正文　{delta:+.3f}</p>"
    report += f'<h1 id="results">两版成稿的同模型复测</h1><p>共 {len(metrics)} 页，以下仅列 {len(details)} 页画面有变动的结果。每对成稿使用相同的 v9 通用偏好模型，按总体偏好 70%、排版 18%、视觉与元素 12% 加权。正值偏 v10，负值偏 v9。{pos} 页上升，{neg} 页下降。模型参与过选版，复测只反映它自身的倾向。差值没有校准为胜率，微小差异不代表人能感受到改进。训练时排除了缺少前页的样本，对首尾页的判断尤其要谨慎。</p>'
    (folder / "构图与复测.html").write_text(report + "".join(details) + "</html>", encoding="utf8")
    print(
        "new variants",
        len(gallery),
        "rejected",
        len(excluded),
        "changed",
        len(details),
        "positive",
        pos,
        "negative",
        neg,
    )
    for r in metrics:
        if r[3] != "相同":
            print(r[0], r[1], r[6])


def page_equal(a, b):
    from PIL import ImageChops

    with (
        Image.open(io.BytesIO(base64.b64decode(a["src"].split(",", 1)[1]))) as l,
        Image.open(io.BytesIO(base64.b64decode(b["src"].split(",", 1)[1]))) as r,
    ):
        assert l.size == r.size
        return ImageChops.difference(l.convert("RGB"), r.convert("RGB")).getbbox() is None


def figure(data, caption):
    assert data.startswith(("data:image/jpeg;base64,", "data:image/png;base64,"))
    return (
        "<figure><figcaption>"
        + escape(caption)
        + '</figcaption><img alt="'
        + escape(caption)
        + '" src="'
        + escape(data)
        + '"></figure>'
    )


if __name__ == "__main__":
    main(sys.argv[1])
