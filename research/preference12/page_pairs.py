"""AeSlides subset for external validation of page preferences. No web/HTML execution."""

import collections
import hashlib
import html
import json
import re
from pathlib import Path

import duckdb
import numpy as np

from research.preference9.learn9 import feats, loss, rev, train

rows = duckdb.sql(
    "select group_id,preference_label,current_html,labels,current_page,page_number,page_total,prefix_pages from '../v9-data/train.parquet' order by group_id,preference_label"
).fetchall()


def clean(h):
    h = re.sub(r"(?is)<(style|script|title|svg|noscript)\b[^>]*>.*?</\1>", " ", h or "")
    return re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", h))).strip()


categories = {
    "业绩与财务": r"营收|利润|年报|销售额|净利|毛利|财务|收入增长|现金流|\bRO[IE]\b|回款|预算|降本|增长率|全年目标|业绩|季度|revenue|operating (cost|margin)|profit|earnings|sales growth|forecast|annual (report|review)|cost savings|cash flow|operating margin|budget",
    "经营与计划": r"业务|运营|复盘|年终|工作总结|市场份额|绩效|获客|留存率|签约|客单价|供应链|企业战略|交付|产能|成本控制|降本增效|项目进度|商业模式|竞争优势|产品规划|关键指标|转化率|财年|项目管理|战略规划|管理层|business model|performance review|supply chain|market share|customer retention|\bKPI\b|key results|strategic plan|go.to.market|management report|competitive advantage|product roadmap|customer acquisition|operations|conversion rate|sales team|efficiency programs",
    "商业与市场": r"客户|商业计划|商业化|企业管理|营销|竞争格局|商业价值|市场规模|盈利|融资|投资回报|管理效率|市场定位|客户满意|产品价值|产品优势|market size|business plan|market growth|marketing strategy|customer experience|customer satisfaction|business strategy|financial (results|performance)|business value|business growth|business objectives|market analysis",
}


def match(h):
    return {k for k, p in categories.items() if re.search(p, clean(h), re.IGNORECASE)}


def tokens(h):
    text = re.sub(r"\b[a-z]+(?:_[a-z]+)+\b", "", clean(h).lower())
    return collections.Counter(re.findall(r"[\u4e00-\u9fff]|[a-z]+|\d+(?:\.\d+)?", text))


def cohesion(a, b):
    aa, bb = tokens(a), tokens(b)
    return 2 * sum((aa & bb).values()) / max(1, sum(aa.values()) + sum(bb.values()))


def signals(a, b):
    found = match(a) & match(b)
    if not found or cohesion(a, b) < 0.55:
        return []
    blacklist = r"高中|教学|课程|考试|职业规划|历史|数学|例题|研究生|人生|聚会|小说|影片|教学目标|角色分析|课堂|文学|案例教学|章节练习|人物|毕业|社会实践"
    if re.search(blacklist, clean(a) + " " + clean(b)):
        return []
    return sorted(found)


def main():
    groups = collections.defaultdict(dict)
    for g, v, h, y, f, i, n, prefix in rows:
        if v in ("chosen", "rejected") and prefix:
            groups[g][v] = (h, y, f, i, n, prefix)
    items = []
    for key, pair in groups.items():
        if len(pair) != 2:
            continue
        l, r = pair["chosen"], pair["rejected"]
        assert l[5] == r[5]
        a, b = [np.load(feats / (Path(x[2]).stem + ".npy"), allow_pickle=False)[1:] for x in (l, r)]
        outcome = [1] + [
            np.sign(loss(l[1], names) - loss(r[1], names))
            for names in [("layout",), ("vision", "element")]
        ]
        tag = signals(l[0], r[0]) if all(1 < x[3] < x[4] for x in (l, r)) else []
        items.append(
            (
                key,
                hashlib.sha256(l[5][0].encode()).hexdigest()[:16],
                a,
                b,
                outcome,
                tag,
                cohesion(l[0], r[0]) if tag else 0,
            )
        )
    a, b, y = [np.stack([x[j] for x in items]) for j in (2, 3, 4)]
    folds = np.array([int(x[1][:8], 16) % 5 for x in items])
    business = np.array([bool(x[5]) for x in items])
    # Eliminate visual duplicates from training across prefix groups.
    ids = [{a[i].tobytes(), b[i].tobytes()} for i in range(len(items))]
    result = {}
    for f in range(5):
        held = business & (folds == f)
        exclude = set().union(*(ids[j] for j in np.where(held)[0]))
        base = (folds != f) & np.array([not (s & exclude) for s in ids])
        for kind, scope in [
            ("general", base),
            ("subset", base & business),
            ("other", base & ~business),
        ]:
            if not scope.any() or not held.any():
                continue
            mu, sd, coef = train(a[scope], b[scope], y[scope])
            diff = (
                (np.clip((a[held] - mu) / sd, -4, 4) - np.clip((b[held] - mu) / sd, -4, 4))
                @ coef
                @ np.array([0.70, 0.18, 0.12])
            )
            for i, score in zip(np.where(held)[0], diff, strict=True):
                key, deck, _, _, _, tags, overlap = items[i]
                result.setdefault(
                    key, {"deck": deck, "tags": tags, "fold": f, "overlap": round(overlap, 3)}
                )[kind] = round(float(score), 6)
    totals = {}
    for kind in ("general", "subset", "other"):
        by = collections.defaultdict(list)
        for v in result.values():
            by[v["deck"]].append(int(v[kind] > 0))
        right = sum(sum(z) for z in by.values())
        rng = np.random.default_rng(12)
        clusters = np.array([[sum(z), len(z)] for z in by.values()])
        boot = clusters[rng.integers(len(by), size=(4000, len(by)))].sum(1)
        totals[kind] = {
            "right": right,
            "pairs": len(result),
            "groups": len(by),
            "bootstrap95": np.round(
                np.quantile(boot[:, 0] / boot[:, 1], [0.025, 0.975]), 3
            ).tolist(),
        }
    print(totals)
    Path(__file__).with_name("business-pages.json").write_text(
        json.dumps(
            {"revision": rev, "results": totals, "samples": result}, ensure_ascii=False, indent=2
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
