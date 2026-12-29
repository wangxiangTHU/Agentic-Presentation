"""Offline, content-free distillation of PowerPoint packages. Neither Office nor a model is required."""

import argparse
import hashlib
import json
import os
import posixpath
import re
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile

from lxml import etree as ET

DEFAULT = Path(__file__).resolve().parents[1] / "design-library"
EXT = {".pptx", ".pptm", ".potx", ".potm"}
VERSION = 3
TAGS = {
    "retail": "零售",
    "research": "研究",
    "manufacturing": "制造",
    "software": "科技",
    "finance": "金融",
    "logistics": "物流",
    "education": "教育",
    "energy": "能源",
    "public": "公共服务",
    "built": "建筑",
    "health": "医疗",
    "culture": "文化",
    "general": "通用",
}
ROLES = {
    "trend": "趋势对照",
    "parts": "分项构成",
    "peers": "并列指标",
    "headline": "核心指标",
    "argument": "结论与依据",
    "sequence": "步骤计划",
    "rows": "明细查数",
    "photo": "图文",
    "opener": "开场",
    "closing": "结尾",
    "comparison": "对比",
}
ALIAS = {
    "variance": "trend",
    "growth": "trend",
    "bridge": "rows",
    "duration": "rows",
    "interval": "rows",
    "steps": "sequence",
    "body": "argument",
    "lookup": "rows",
}


def compact(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def key(v):
    return hashlib.sha256(compact(v).encode()).hexdigest()[:20]


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf8", dir=path.parent, delete=False) as f:
        f.write(compact(obj))
    os.replace(f.name, path)


def xml(z, name):
    info = z.getinfo(name)
    if info.file_size > 12_000_000:
        raise ValueError("XML 部件过大")
    data = z.read(info)
    if b"<!DOCTYPE" in data.upper():
        raise ValueError("不支持 DTD")
    return ET.fromstring(
        data, ET.XMLParser(resolve_entities=False, load_dtd=False, no_network=True, huge_tree=False)
    )


def related(z, name, kind):
    root, file = posixpath.split(name)
    path = f"{root}/_rels/{file}.rels"
    if path not in z.namelist():
        return {}
    pairs = {}
    for r in xml(z, path):
        target = r.get("Target", "")
        if r.get("TargetMode") == "External" or not r.get("Type", "").endswith("/" + kind):
            continue
        k = posixpath.normpath(posixpath.join(root, target)).lstrip("/")
        if k.startswith("ppt/") and k.endswith(".xml") and k in z.namelist():
            pairs[r.get("Id")] = k
    return pairs


def geometry(sp, transform):
    xfrm = sp.find("./{*}spPr/{*}xfrm")
    if xfrm is None:
        xfrm = sp.find("./{*}xfrm")
    if xfrm is None:
        xfrm = sp.find("./{*}grpSpPr/{*}xfrm")
    if xfrm is None:
        return None, None
    a, b = xfrm.find("{*}off"), xfrm.find("{*}ext")
    if a is None or b is None:
        return None, None
    x, y, sx, sy = transform
    xywh = (
        x + int(a.get("x")) * sx,
        y + int(a.get("y")) * sy,
        int(b.get("cx")) * sx,
        int(b.get("cy")) * sy,
    )
    return xywh, xfrm


def shapes(root, tr, defaults, depth=0):
    if depth > 20:
        raise ValueError("组合层级过深")
    result = []
    for sp in root:
        if not isinstance(sp.tag, str):
            continue
        kind = ET.QName(sp).localname
        if kind not in {"sp", "pic", "grpSp", "graphicFrame", "cxnSp"}:
            continue
        pos, xf = geometry(sp, tr)
        ph = sp.find(".//{*}ph")
        if pos is None and ph is not None:
            pos = defaults.get(ph.get("idx", "0"))
        if not pos:
            continue
        x, y, w, h = pos
        if kind == "grpSp":
            a, b = xf.find("{*}chOff"), xf.find("{*}chExt")
            if a is None or b is None:
                continue
            sx, sy = w / max(1, int(b.get("cx"))), h / max(1, int(b.get("cy")))
            result += shapes(
                sp, (x - int(a.get("x")) * sx, y - int(a.get("y")) * sy, sx, sy), {}, depth + 1
            )
            continue
        if min(w, h) <= 0 or not (0 <= x < 1 and 0 <= y < 1):
            continue
        # Mirror MarkItDown's reading order and distinction between tables, charts and runs.
        text = "".join(t.text or "" for t in sp.iterfind(".//{*}t")).strip()
        if sp.find(".//{*}tbl") is not None:
            tag = "table"
        elif sp.find(".//{*}chart") is not None:
            tag = "chart"
        elif kind == "pic":
            tag = "photo"
        elif text or ph is not None:
            tag = "text"
        else:
            tag = "shape"
        size = max([int(n.get("sz", "0")) / 100 for n in sp.iterfind(".//{*}rPr")] + [0])
        is_title = ph is not None and ph.get("type") in {"title", "ctrTitle"}
        result.append((tag, text, size, (x, y, min(w, 1 - x), min(h, 1 - y)), is_title))
    return sorted(result, key=lambda s: (s[3][1], s[3][0]))


def classify(tokens, index, count, canvas):
    text = " ".join(v[1] for v in tokens)
    pts = [p for p in tokens if p[0] == "text"]
    if count >= 3 and index == 1 and len(pts) <= 7:
        return "opener"
    if count >= 3 and index == count and len(pts) <= 7:
        return "closing"
    if any(t[0] == "table" for t in tokens) or len(pts) > 17 and canvas > 2:
        return "rows"
    if canvas >= 3 and len(pts) < 16:
        return "peers"
    if re.search("趋势|同比|季度|同比变化|环比|Q[1-4]|trend", text, re.IGNORECASE):
        return "trend"
    if re.search("构成|占比|分配|份额|proportion", text, re.IGNORECASE):
        return "parts"
    if re.search("步骤|路线|流程|阶段|时间轴|首季|第一季度|milestone", text, re.IGNORECASE):
        return "sequence"
    if any(t[0] == "chart" for t in tokens):
        return "comparison"
    if any(t[0] == "photo" for t in tokens):
        return "photo"
    if canvas >= 3:
        return "peers"
    if canvas:
        return "headline"
    return "argument"


def writing(head, tokens):
    """Categorize rhetorical moves locally. Never serialize words or numeric values."""
    title = head[1] if head else ""
    body = " ".join(t[1] for t in tokens if t is not head)
    form = "主题"
    for pattern, label in [
        (r"[?？]|为何|如何|怎么|为什么|what|why|how", "提问"),
        ("审议|请示|建议|批准|申请|落实|验证|推进|需要|暂停|优先", "行动"),
        ("同比|环比|预算|高于|低于|持平|增至|下降|增长|降至|超过|增加|减少", "比较"),
        (r"\d[%％]|\d+万|占比|合计|达到", "量化"),
        ("尚未|待核|局限|限于|仍需", "边界"),
    ]:
        if re.search(pattern, title, re.IGNORECASE):
            form = label
            break
    evidence = [
        name
        for pattern, name in [
            (r"\d\s*[%％]|百分点", "比例"),
            (r"预算|同比|上年|基准|环比", "基准"),
            (r"季度|Q[1-4]|月份|年度|同期", "时间"),
            ("来源|口径|单位|样本|条件", "口径"),
            ("负责|执行|跟进|验收|交付", "行动"),
        ]
        if re.search(pattern, body)
    ]
    return [form, *evidence]


def describe(tokens, index, count):
    live = [t for t in tokens if t[0] != "shape"]
    if not live or len(live) > 240:
        return
    txt = [v for v in live if v[0] == "text"]
    head = next((p for p in txt if p[4]), None)
    if head is None and txt:
        head = max(txt, key=lambda t: (t[2] or t[3][3] * 130) * (1 if t[3][1] < 0.36 else 0.39))
    nums = [p for p in txt if re.search(r"\d", p[1]) and p[2] >= 26 and p != head]
    role = classify(live, index, count, len(nums))
    if len(txt) == 0 and role not in {"comparison", "rows"}:
        return
    bins = []
    for t in live:
        tag, v, size, box, _ = t
        if t is head:
            tag = "title"
        elif t in nums:
            tag = "number"
        elif tag == "text" and size and size < 15:
            tag = "caption"
        rect = [round(z * 100) for z in box]
        bins.append([tag, *rect, round(min(size, 200)), min(200, 5 * ((len(v) + 4) // 5))])
    # Coarse grouping never includes filename, body, identity, hyperlinks, speaker notes or media.
    fingerprint = key([role, [[k, *[round(c / 4) for c in xywh[:4]]] for k, *xywh in bins]])
    return {
        "id": fingerprint,
        "writing": writing(head, live),
        "role": role,
        "slots": bins,
        "title": [round(a * 100) for a in head[3]] if head else None,
        "text_count": len(txt),
        "large_count": len(nums),
        "photo_count": sum(x[0] == "photo" for x in live),
    }


def parse(package_path, *, inspect=None):
    with ZipFile(package_path) as z:
        entries = z.infolist()
        if (
            len(entries) > 10000
            or sum(e.file_size for e in entries if e.filename.endswith((".xml", ".rels")))
            > 180_000_000
        ):
            raise ValueError("文档过大")
        p = "ppt/presentation.xml"
        doc = xml(z, p)
        sz = doc.find("{*}sldSz")
        tr = (0, 0, 1 / int(sz.get("cx")), 1 / int(sz.get("cy")))
        ratio = round(tr[3] / tr[2], 3)
        targets = related(z, p, "slide")
        ids = doc.findall("./{*}sldIdLst/{*}sldId")
        paths = [targets[next(v for k, v in n.attrib.items() if k.endswith("}id"))] for n in ids]
        if not paths:
            paths = sorted(
                n for n in z.namelist() if re.fullmatch(r"ppt/slideLayouts/slideLayout\d+.xml", n)
            )
        if not 0 < len(paths) <= 1500:
            raise ValueError("页数超限或空白")
        colors = []
        for name in sorted(n for n in z.namelist() if re.fullmatch(r"ppt/theme/theme\d+.xml", n))[
            :8
        ]:
            scheme = xml(z, name).find(".//{*}clrScheme")
            if scheme is None:
                continue
            palette = {}
            for e in scheme:
                if not len(e):
                    continue
                color = e[0].get("lastClr", e[0].get("val", ""))
                tag = ET.QName(e).localname
                if re.fullmatch("accent[1-6]|[dl][kt][12]", tag) and re.fullmatch(
                    "[0-9a-fA-F]{6}", color
                ):
                    palette[tag] = color.upper()
            if palette:
                colors.append(palette)
        cache = {}
        cards = []
        raw_bytes = 0
        for n, path in enumerate(paths, 1):
            rel = next(iter(related(z, path, "slideLayout").values()), None)
            if rel and rel not in cache:
                cache[rel] = {}
                for sp in xml(z, rel).findall(".//{*}sp"):
                    ph = sp.find(".//{*}ph")
                    if ph is not None:
                        cache[rel][ph.get("idx", "0")] = geometry(sp, tr)[0]
            slide = xml(z, path)
            tree = slide.find(".//{*}spTree")
            if tree is None:
                continue
            paint = Counter(
                el.get("val").upper()
                for el in tree.iterfind(".//{*}srgbClr")
                if re.fullmatch("[0-9a-fA-F]{6}", el.get("val", ""))
            )
            if paint:
                actual = {f"swatch{i}": v for i, (v, _) in enumerate(paint.most_common(6), 1)}
                if actual not in colors:
                    colors.append(actual)
            tokens = shapes(tree, tr, cache.get(rel, {}))
            raw_bytes += sum(len(t[1].encode()) for t in tokens)
            card = describe(tokens, n, len(paths))
            if card:
                card["ratio"] = ratio
                card["id"] = key([card["id"], ratio])
                if inspect:
                    inspect(card, tokens, n, len(paths))
                    if slide.get("show", "1").lower() in ("0", "false", "off"):
                        card.setdefault("quality_flags", []).append("隐藏页")
                cards.append([n, card])
        return {"pages": len(paths), "bytes": raw_bytes, "themes": colors, "cards": cards}


def build(source, dest=DEFAULT, industry="general"):
    source = Path(source).resolve(strict=True)
    dest = Path(dest)
    if industry not in TAGS:
        raise ValueError("未知行业")
    paths = sorted(
        [
            p
            for p in (source.rglob("*") if source.is_dir() else [source])
            if p.suffix.lower() in EXT
            and not p.name.startswith("~$")
            and p.is_file()
            and not p.is_symlink()
        ]
    )
    report = {
        "scanned": len(paths),
        "cache_hits": 0,
        "duplicates": 0,
        "skipped": [],
        "pages": 0,
        "text_bytes": 0,
    }
    unique = set()
    cards = {}
    themes = {}
    sequences = []
    for path in paths:
        try:
            if path.stat().st_size > 600_000_000:
                raise ValueError("文档过大")
            with path.open("rb") as stream:
                sha = hashlib.file_digest(stream, "sha256").hexdigest()
            if sha in unique:
                report["duplicates"] += 1
                continue
            cache = dest / "cache" / f"v{VERSION}-{sha}.json"
            if cache.is_file():
                rec = json.loads(cache.read_text("utf8"))
                report["cache_hits"] += 1
            else:
                rec = parse(path)
                save(cache, rec)
            sequences.append([(n, c["id"]) for n, c in rec["cards"]])
            unique.add(sha)
            for page, c in rec["cards"]:
                features = c.pop("writing")
                hit = cards.setdefault(
                    c["id"], dict(c, sources=[], title_forms=Counter(), evidence=Counter())
                )
                hit["title_forms"][features[0]] += 1
                hit["evidence"].update(features[1:])
                hit["sources"].append([sha[:16], page])
            for theme in rec["themes"]:
                themes[key(theme)] = theme
            report["pages"] += rec["pages"]
            report["text_bytes"] += rec["bytes"]
        except (
            BadZipFile,
            OSError,
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            ZeroDivisionError,
            OverflowError,
            AttributeError,
            RuntimeError,
            ET.XMLSyntaxError,
            StopIteration,
        ) as exc:
            report["skipped"].append(
                {
                    "file_index": len(unique) + len(report["skipped"]) + report["duplicates"] + 1,
                    "reason": type(exc).__name__,
                }
            )
    from .pattern_digest import index

    report.update(index(cards, sequences))
    report.update(
        files=len(unique),
        patterns=len(cards),
        themes=len(themes),
        usable_pages=sum(len(c["sources"]) for c in cards.values()),
        roles=dict(Counter(c["role"] for c in cards.values())),
    )
    save(dest / "last-import.json", report)
    if not cards:
        raise ValueError("未找到可抽取的页面。原库未变。请选用含可编辑元素的 PPTX 或 POTX。")
    data = {
        "version": VERSION,
        "industry": industry,
        "patterns": list(cards.values()),
        "themes": list(themes.values()),
        "stats": {k: v for k, v in report.items() if k not in ("cache_hits", "skipped")},
    }
    save(dest / "library.json", data)
    return report


def load(dest=DEFAULT):
    data = json.loads((Path(dest) / "library.json").read_text("utf8"))
    if data.get("version") != VERSION:
        raise ValueError("版式库版本不匹配，请重新蒸馏")
    return data


def retrieve(data, role, count=None, limit=3, industry=None):
    if industry and data["industry"] not in {"general", industry}:
        return []
    role = ALIAS.get(role, role)
    possible = [
        p
        for p in data["patterns"]
        if p["role"] == role
        and not p.get("exclude")
        and abs(p["ratio"] - 16 / 9) < 0.04
        and p.get("title")
    ]

    def distance(p):
        return (
            abs(p["text_count"] - (count if count is not None else p["text_count"])),
            -min(len(p["sources"]), 4),
            -p.get("centrality", 0),
            p["id"],
        )

    return sorted(possible, key=distance)[: max(1, min(5, limit))]


def prompt(data, role, count=None, limit=3, cap=1500):
    """Only abstract slot locations, optional local copy budgets. UTF-8 byte cap."""
    result = []
    for p in retrieve(data, role, count, limit):
        item = {
            "role": ROLES[p["role"]],
            "标题句式": sorted(p["title_forms"], key=lambda k: -p["title_forms"][k])[:2],
            "证据类型": sorted(p["evidence"], key=lambda k: -p["evidence"][k])[:3],
            "title_pct": p["title"],
            "text_boxes": p["text_count"],
            "large_numbers": p["large_count"],
            "photos": p["photo_count"],
            "slots_示例_类型_xywh百分比_字号_观察字数": [
                s for s in p["slots"] if s[0] != "caption"
            ][:7],
        }
        if len(compact(result + [item]).encode()) <= cap:
            result.append(item)
    return compact(result)


def active(industry=None):
    if not (DEFAULT / "enabled").is_file():
        return
    try:
        if (DEFAULT / "enabled").read_text("utf8").strip() == "14":
            import sqlite3

            from .library import retrieve_index

            try:
                return retrieve_index(DEFAULT, industry)
            except (sqlite3.Error, TypeError, IndexError):
                return
        lib = load(DEFAULT)
        if lib["industry"] in {"general", industry}:
            return lib
    except (OSError, KeyError, ValueError):
        return


def affinity(data, goal, plan, stats):
    if not data:
        return 0, 0
    if data.get("version") == 14:
        from .library import vote

        return vote(data, goal, plan, stats)
    text = [el for el in plan.canvas.layers if el.kind == "text"]
    examples = retrieve(data, goal, len(text))
    if not examples:
        return 0, 0

    def distance(item):
        x, y, _w, _ = item["title"]
        score = abs(stats["title_x"] - x / 100) + abs(stats["title_y"] - y / 100)
        score += 0.3 * abs(len(text) - item["text_count"]) / max(len(text), item["text_count"])
        score += 0.12 * abs(
            item["large_count"]
            - sum(
                t.size >= 30 and bool(re.search(r"\d", str(plan.content.get(t.id, ""))))
                for t in text
            )
        )
        # The source library never overrides the user's colors, factual rules or fit checks.
        return score

    return len(examples), round(max(0, 2 - 5 * min(map(distance, examples))), 4)


def enable(dest=DEFAULT, on=True):
    flag = Path(dest) / "enabled"
    if on:
        load(dest)
        flag.write_text("1", encoding="utf8")
    else:
        flag.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description="仅本机分析 PPTX/POTX，不访问网络、不执行宏。")
    p.add_argument("source", nargs="?", type=Path)
    p.add_argument("--dest", type=Path, default=DEFAULT)
    p.add_argument("--industry", choices=TAGS, default="general")
    p.add_argument("--query", choices=sorted(set(ROLES) | set(ALIAS)))
    p.add_argument("--boxes", type=int)
    p.add_argument("--limit", type=int, default=3)
    p.add_argument("--enable", action="store_true")
    p.add_argument(
        "--budget",
        type=int,
        help="精简检索。优先按本机缓存的 o200k_base 计数，缺失时按 UTF-8 字节上界截取完整条目",
    )
    p.add_argument("--disable", action="store_true")
    args = p.parse_args()
    if args.source:
        print(compact(build(args.source, args.dest, args.industry)))
    if args.enable or args.disable:
        enable(args.dest, not args.disable)
    if args.query:
        if args.budget is not None:
            from .pattern_digest import digest

            print(
                compact(
                    digest(
                        load(args.dest), args.query, args.boxes, args.budget, args.limit, exact=True
                    )
                )
            )
        else:
            print(prompt(load(args.dest), args.query, args.boxes, args.limit))
    if not any((args.source, args.query, args.enable, args.disable)):
        p.print_help()


if __name__ == "__main__":
    main()
