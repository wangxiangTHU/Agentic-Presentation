"""Local five-channel library. An interrupted scan never publishes a partial index."""

import argparse
import hashlib
import json
import math
import os
import sqlite3
import subprocess
import sys
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from filelock import FileLock
from PIL import Image

from . import distill as d
from .library_features import grade, image_features, inspect

KINDS = {
    "art": "审美",
    "layout": "构图",
    "narrative": "商业叙事",
    "industry": "行业知识",
    "copy": "专业文案",
}
DB = "knowledge.sqlite3"
VERSION = 14
CACHE = "15.0"
REVISION = 15


def schema(db):
    db.executescript("""
        CREATE TABLE files(sha TEXT PRIMARY KEY,pages INTEGER,status TEXT);
        CREATE TABLE pages(id INTEGER PRIMARY KEY, sha TEXT, page INTEGER,role TEXT,sector TEXT,
          overall REAL, art REAL, grid REAL,flags TEXT,details TEXT, selected INTEGER DEFAULT 0);
        CREATE INDEX role_order ON pages(role, overall DESC);
        CREATE INDEX sha_order ON pages(sha,page);
        CREATE TABLE info(summary TEXT);
    """)
    for k in KINDS:
        db.execute(
            f"CREATE TABLE {k}(page_id INTEGER PRIMARY KEY,role TEXT,sector TEXT,score REAL,payload TEXT)"
        )
        db.execute(f"CREATE INDEX search_{k} ON {k}(sector,role,score DESC)")


def view(dest, name=DB):
    path = (Path(dest) / name).resolve()
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)


def load_json(path):
    return json.loads(path.read_text("utf8"))


def actual(path, parsed, model):
    """Transient frames for prechecked local Office files only. No stored screenshots."""
    from .library_office import eligible

    if not model:
        return {}, "缺少视觉模型"
    reason = eligible(path)
    if reason:
        return {}, reason
    selected = {i for i, c in parsed["cards"] if not c.get("quality_flags")}
    if not selected:
        return {}, "全部未通过结构预筛"
    if model is True:
        from .tools.local_clip import load

        model = load("required")
    with TemporaryDirectory(prefix="lab15-") as temp:
        d.save(Path(temp) / "eligible.json", sorted(selected))
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "agentic_presentation.library_office",
                str(path.resolve()),
                temp,
            ],
            cwd=Path(__file__).resolve().parents[1],
            timeout=min(1500, 50 + 3 * parsed["pages"]),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if proc.returncode:
            return {}, "PowerPoint未完成回读"
        result = {}
        for i, c in parsed["cards"]:
            if i not in selected:
                continue
            frame = Path(temp) / f"{i}.png"
            if not frame.exists():
                return {}, "实际画面不完整"
            with Image.open(frame) as im:
                from .page_learning import visible_type

                result[i] = image_features(im, model, c["role"])
                result[i].update(visible_type(im, c))
        return result, "PowerPoint"


def cached(path, sha, cache, model, provider):
    policy = "checked" if model or provider else "xml"
    file = cache / (CACHE + "-" + policy + "-" + sha + ".json")
    if file.is_file():
        try:
            rec = load_json(file)
            if (
                rec.get("sha") == sha
                and isinstance(rec.get("status"), str)
                and isinstance(rec.get("rows"), list)
                and rec["rows"]
                and all(
                    isinstance(r, list)
                    and len(r) == 4
                    and r[0] == n
                    and isinstance(r[1], dict)
                    and "role" in r[1]
                    and isinstance(r[3], dict)
                    and {"flags", "overall", "art", "grid"} <= r[3].keys()
                    for n, r in enumerate(rec["rows"], 1)
                )
            ):
                return rec, True
        except (OSError, ValueError, AttributeError):
            pass
    parsed = d.parse(path, inspect=inspect)
    if provider:
        scores = provider(sha, parsed)
        status = "已核验实图"
    elif model:
        try:
            scores, status = actual(path, parsed, model)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            scores, status = {}, type(exc).__name__
    else:
        scores, status = {}, "仅结构预检"
    by_page = dict(parsed["cards"])
    rows = []
    for i in range(1, parsed["pages"] + 1):
        c = by_page.get(i)
        visual = scores.get(i)
        if c:
            s = grade(c, visual)
        else:
            c = {"role": "unknown", "concepts": {}}
            s = {"overall": 0, "grid": 0, "art": 0, "flags": ["无可测槽位"]}
        rows.append([i, c, visual, s])
    rec = {"rows": rows, "sha": sha, "status": status}
    if policy == "xml" or scores or status == "全部未通过结构预筛":
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != sha:
                raise ValueError("扫描时源文件发生变化，请重新同步")
        d.save(file, rec)
    return rec, False


def sector_for(c, industry):
    if industry != "general":
        return industry
    tags = [k for k, v in c["concepts"].items() if k != "general" and len(v) >= 2]
    return tags[0] if len(tags) == 1 else "general"


def store(db, rec, industry):
    sha = rec["sha"]
    db.execute("INSERT INTO files VALUES(?,?,?)", (sha, len(rec["rows"]), rec["status"]))
    for num, c, v, s in rec["rows"]:
        sector = sector_for(c, industry)
        db.execute(
            "INSERT INTO pages(sha,page,role,sector,overall,art,grid,flags,details) VALUES(?,?,?,?,?,?,?,?,?)",
            (
                sha,
                num,
                c["role"],
                sector,
                s["overall"],
                s["art"],
                s["grid"],
                d.compact(s["flags"]),
                d.compact([c, v]),
            ),
        )


def decide(db):
    """No forced winners. Quality floors precede within-role ranking, caps and duplicate control."""

    def add(kind, pid, role, sector, score, payload):
        db.execute(
            f"INSERT INTO {kind} VALUES(?,?,?,?,?)",
            (pid, role, sector, round(score, 2), d.compact(payload)),
        )

    from .page_learning import arrangements, copy_score, story_score, topics_score

    seen = defaultdict(list)
    for role in d.ROLES:
        n = db.execute(
            "SELECT count(*) FROM pages WHERE role=? AND flags='[]'", (role,)
        ).fetchone()[0]
        cap = min(96, max(1, math.ceil(n * 0.25)))
        taken = 0
        used = Counter()
        base = "SELECT id,sha,overall,art,grid,sector,details FROM pages WHERE role=? AND flags='[]' ORDER BY overall DESC,sha,page"
        for pid, sha, s, art, grid, sector, info in db.execute(base, (role,)):
            c, v = json.loads(info)
            h = int(v["dhash"], 16)
            reason = ""
            if s < 65 or art < 57 or grid < 54:
                reason = "综合或分项未达线"
            elif taken >= cap:
                reason = "同页型择优保留"
            elif used[sha] >= max(1, math.ceil(cap * 0.25)):
                reason = "同源限额"
            elif any(c["id"] == sig or (h ^ pic).bit_count() <= 6 for sig, pic in seen[role]):
                reason = "构图或画面近重复"
            if reason:
                db.execute("UPDATE pages SET flags=? WHERE id=?", (d.compact([reason]), pid))
            else:
                taken += 1
                used[sha] += 1
                seen[role].append((c["id"], h))
                db.execute("UPDATE pages SET selected=1 WHERE id=?", (pid,))
                # A page can be strong in one dimension and insufficient in another.
                if art >= 60:
                    add(
                        "art",
                        pid,
                        role,
                        sector,
                        art,
                        {
                            k: v[k]
                            for k in (
                                "colors",
                                "brightness",
                                "color_area",
                                "activity",
                                "balance",
                                "style_quality",
                            )
                        },
                    )
                if grid >= 62:
                    c["arrangements"] = arrangements(c)
                    add(
                        "layout",
                        pid,
                        role,
                        sector,
                        grid,
                        {
                            k: c[k]
                            for k in (
                                "id",
                                "role",
                                "slots",
                                "arrangements",
                                "title",
                                "text_count",
                                "large_count",
                                "photo_count",
                                "ratio",
                                "align",
                                "ratio_type",
                                "body_pt",
                            )
                        },
                    )
    # Non-visual knowledge has different requirements. A beautiful placeholder teaches no claims.
    before = None
    semantic = set()
    group = None
    for pid, sha, num, role, sector, s, art, grid, flag, data in db.execute(
        "SELECT id,sha,page,role,sector,overall,art,grid,flags,details FROM pages ORDER BY sha,page"
    ):
        if group != sha:
            semantic.clear()
            group = sha
        c, v = json.loads(data)
        if (
            not v
            or c.get("placeholder")
            or c.get("quality_flags")
            or grade(c, v)["flags"]
            or not c.get("has_body")
            or s < 56
            or grid < 46
            or role == "unknown"
        ):
            before = None
            continue
        tags = c["support"]
        job = c["job"]
        if (
            before
            and before[0] == sha
            and before[1] + 1 == num
            and before[2] != job
            and "陈述" not in {before[2], job}
            and (tags or before[3])
            and before[5] == sector
            and story_score(before[4], c) >= 60
        ):
            sig = (sha, "arc", before[2], job)
            if sig not in semantic:
                add(
                    "narrative",
                    pid,
                    role,
                    sector,
                    story_score(before[4], c),
                    {
                        "from": before[2],
                        "to": job,
                        "evidence": tags,
                        "previous": num - 1,
                        "requires": before[3],
                        "shared": sorted(set(tags) & set(before[3])),
                    },
                )
                semantic.add(sig)
        before = (sha, num, job, tags, c, sector)
        relevant = c["concepts"].get(sector, [])
        if (
            relevant
            and tags
            and (len(tags) >= 2 or len(relevant) >= 2)
            and topics_score(c, relevant) >= 65
        ):
            sig = (sha, "topic", sector, tuple(relevant), tuple(tags))
            if sig not in semantic:
                add(
                    "industry",
                    pid,
                    role,
                    sector,
                    topics_score(c, relevant),
                    {"topics": relevant, "evidence": tags, "task": job, "order": c["body_order"]},
                )
                semantic.add(sig)
        limit = 35 if c["lang"] == "zh" else 85
        if (
            5 <= c["length"] <= limit
            and c["copy_ok"]
            and copy_score(c) >= 58
            and tags
            and (c["form"] != "主题" or len(tags) >= 2)
        ):
            sig = (sha, "copy", c["form"], c["length"], tuple(tags), job)
            if sig not in semantic:
                add(
                    "copy",
                    pid,
                    role,
                    sector,
                    copy_score(c),
                    {
                        "syntax": c["syntax"],
                        "body_order": c["body_order"],
                        "form": c["form"],
                        "length": c["length"],
                        "lang": c["lang"],
                        "evidence": tags,
                        "job": job,
                    },
                )
                semantic.add(sig)


def summary(db, report):
    count = lambda sql: db.execute(sql).fetchone()[0]
    report["pages"] = count("SELECT count(*) FROM pages")
    report["files"] = count("SELECT count(*) FROM files")
    report["selected"] = count("SELECT sum(selected) FROM pages") or 0
    report["counts"] = {k: count("SELECT count(*) FROM " + k) for k in KINDS}
    report["reasons"] = dict(
        Counter(tag for (raw,) in db.execute("SELECT flags FROM pages") for tag in json.loads(raw))
    )
    report["by_role"] = dict(
        db.execute("SELECT role,count(*) FROM pages WHERE selected=1 GROUP BY role")
    )
    report["status"] = dict(db.execute("SELECT status,count(*) FROM files GROUP BY status"))
    report["verified"] = count("SELECT count(*) FROM pages WHERE art>0")
    report["version"] = VERSION
    report["revision"] = REVISION
    report["compilable"] = sum(
        bool(json.loads(row[0]).get("arrangements"))
        for row in db.execute("SELECT payload FROM layout")
    )
    report["published"] = any(report["counts"].values())
    db.execute("INSERT INTO info VALUES(?)", (d.compact(report),))
    return report


def build(
    source,
    dest=None,
    industry="general",
    *,
    office=False,
    progress=None,
    stop=None,
    provider=None,
    located=None,
):
    """One master directory, incremental file cache, atomic replacement, private by default."""
    dest = Path(dest or d.DEFAULT).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    source = Path(source).resolve(strict=True)
    if industry not in d.TAGS:
        raise ValueError("未知行业")
    model = bool(office and not provider)
    paths = sorted(
        p
        for p in (source.rglob("*") if source.is_dir() else [source])
        if p.suffix.lower() in d.EXT
        and not p.name.startswith("~$")
        and p.is_file()
        and not p.is_symlink()
        and p.resolve().is_relative_to(source)
    )
    if not paths:
        raise ValueError("未找到可读的 PPTX / POTX / PPTM / POTM 文件，原库保留。")
    report = {
        "scanned": len(paths),
        "duplicates": 0,
        "cache_hits": 0,
        "skipped": [],
        "industry": industry,
    }
    seen = set()
    with FileLock(str(dest / "lab.lock"), timeout=0.5), TemporaryDirectory(dir=dest) as tmp:
        dbfile = Path(tmp) / DB
        with closing(sqlite3.connect(dbfile)) as db:
            schema(db)
            for i, p in enumerate(paths, 1):
                if stop and stop.is_set():
                    raise InterruptedError("已暂停，已完成文件的缓存保留，原索引未更改。")
                if progress:
                    progress(i, len(paths), report["cache_hits"])
                try:
                    if p.stat().st_size > 600_000_000:
                        raise ValueError("体积超限")
                    with p.open("rb") as f:
                        sha = hashlib.file_digest(f, "sha256").hexdigest()
                    if sha in seen:
                        report["duplicates"] += 1
                        continue
                    record, hit = cached(p, sha, dest / "page-cache", model, provider)
                    report["cache_hits"] += int(hit)
                    with db:
                        store(db, record, industry)
                    seen.add(sha)
                    if located:
                        located(sha, p)
                except (
                    d.BadZipFile,
                    ValueError,
                    TypeError,
                    IndexError,
                    KeyError,
                    OSError,
                    ArithmeticError,
                    RuntimeError,
                    AttributeError,
                    d.ET.XMLSyntaxError,
                    StopIteration,
                ) as exc:
                    report["skipped"].append({"index": i, "reason": type(exc).__name__})
            if not seen:
                raise ValueError("全部文件均未解析成功。保留现有索引。")
            decide(db)
            summary(db, report)
            db.commit()
        if stop and stop.is_set():
            raise InterruptedError("已暂停，当前索引未替换。")
        usable = any(report["counts"].values())
        report["published"] = usable
        if not usable:
            os.replace(dbfile, dest / "preflight.sqlite3")
        else:
            os.replace(dbfile, dest / DB)
        d.save(dest / "last-scan.json", report)
        return report


def enable(dest=None, on=True):
    dest = Path(dest or d.DEFAULT)
    if not on:
        d.enable(dest, False)
        return
    with closing(view(dest)) as db:
        info = json.loads(db.execute("SELECT summary FROM info").fetchone()[0])
        if info["version"] != VERSION or not any(info["counts"].values()):
            raise ValueError("请先完成实图复评")
    (dest / "enabled").write_text("14", encoding="utf8")


def retrieve_index(dest, industry="general"):
    """Bound work by number of roles, not number of decks. One coherent snapshot per read."""
    industry = industry or "general"
    data = {"version": VERSION, "industry": industry}
    with closing(view(dest)) as db:
        meta = json.loads(db.execute("SELECT summary FROM info").fetchone()[0])
        if meta["version"] != VERSION or meta["industry"] not in ("general", industry):
            return None
        data["revision"] = meta.get("revision", 14)
        for kind in KINDS:
            rows = []
            data[kind] = rows
            for sector in dict.fromkeys((industry, "general")):
                for role in d.ROLES:
                    sql = f"""SELECT k.payload,k.score,p.sha,p.page FROM {kind} k JOIN pages p ON p.id=k.page_id
                            WHERE k.sector=? AND k.role=? ORDER BY k.score DESC,k.page_id LIMIT 24"""
                    for payload, score, sha, page in db.execute(sql, (sector, role)):
                        row = json.loads(payload)
                        row.update(
                            score=score, role=role, sector=sector, ref=sha[:16] + "/" + str(page)
                        )
                        if kind == "layout":
                            row.update(
                                sources=[[sha[:16], page]],
                                centrality=score,
                                title_forms={},
                                evidence={},
                            )
                        rows.append(row)
    data["patterns"] = data["layout"]
    return data


def vote(data, goal, plan, stats):
    """Small bounded preference between already valid candidates. Never imports a palette."""
    role = d.ALIAS.get(goal, goal)
    count = sum(t.kind == "text" for t in plan.canvas.layers)
    layouts = d.retrieve(data, role, count, 5)

    def grid(p):
        x, y, _w, _h = p["title"]
        location = abs(stats["title_x"] - x / 100) + abs(stats["title_y"] - y / 100)
        tier = stats["title_size"] / max(1, stats["body_size"])
        delta = abs(tier - (p["ratio_type"] or tier))
        volume = abs(count - p["text_count"]) / max(1, count, p["text_count"])
        return (
            p["score"]
            / 85
            * math.exp(
                -4 * location - 1.25 * volume - 0.45 * delta - abs(stats["aligned"] - p["align"])
            )
        )

    def art(p):
        cost = sum(
            w * abs(p[k] - stats[k])
            for k, w in (
                ("brightness", 1.2),
                ("activity", 3.5),
                ("balance", 1.6),
                ("color_area", 2),
            )
        )
        return p["score"] / 85 * math.exp(-cost)

    arts = [
        p
        for p in data["art"]
        if p["role"] == role
        and "color_area" in stats
        and (p["brightness"] > 0.5) == (stats["brightness"] > 0.5)
    ]
    bonus = 0
    for key, group, fn, cap in (("layout", layouts, grid, 1.6), ("art", arts, art, 1.4)):
        if not group:
            continue
        best = max(group, key=fn)
        v = round(cap * min(1, fn(best)), 4) if stats["type_floor"] else 0.0
        # Diagnostics in AutoResult have a numeric-only wire format.
        stats["library_" + key] = v
        sha, page = best["ref"].split("/")
        stats["library_" + key + "_source"] = int(sha[:8], 16)
        stats["library_" + key + "_page"] = int(page)
        bonus += v
    return len(layouts) + len(arts), round(bonus, 4)


TASKS = {
    "转折": "结果",
    "经营": "结果",
    "质量": "结果",
    "归因": "解释",
    "增长": "解释",
    "节奏": "解释",
    "测量": "解释",
    "边界": "解释",
    "缺口": "风险",
    "资源": "资源",
    "执行": "行动",
    "行动": "行动",
    "收束": "决策",
    "开场": "背景",
}
BRIDGES = {
    "行动": "接下来要采取哪些行动？",
    "决策": "哪些事项需要现场确认？",
    "风险": "还有哪些问题需要核实？",
    "结果": "实际表现如何？",
    "目标": "下一阶段要达到什么目标？",
    "解释": "哪些因素能解释这项变化？",
    "资源": "执行需要哪些资源？",
    "背景": "这些判断基于什么背景？",
}
CHECKS = {
    "比例": "分母和比较范围是否一致？",
    "基准": "对比用的是哪个基准？",
    "时间": "统计时间覆盖了哪一段？",
    "口径": "数据按什么口径统计？",
    "责任": "谁来验收，何时确认？",
    "金额": "金额的单位和范围是否一致？",
}


def advise(source, report, index):
    """Use learned forms only when supported by the user's own page. Never import sample facts."""
    import re

    from .library_features import SUPPORT, role, topics
    from .tools.automatic import inputs

    pages = report["pages"]
    history = set()
    report["library"] = {
        "version": VERSION,
        "revision": index.get("revision", 14),
        "applied": {k: 0 for k in ("narrative", "copy", "industry")},
    }

    def job(entry):
        fact = entry["analysis"] or {}
        if "target_minus_actual" in fact.get("calculation", {}):
            return "目标"
        return TASKS.get(fact.get("role"), role(entry["title"]))

    for i, (row, entry) in enumerate(zip(source.pages, pages, strict=True)):
        fact = entry["analysis"]
        if not fact or fact["role"] == "开场":
            continue
        current = job(entry)
        title = entry["title"]
        local = title + " " + fact.get("explanation", "") + " " + (row.source_note or "")
        support = {tag for tag, p in SUPPORT.items() if re.search(p, local, re.IGNORECASE)}
        uses = {}

        def record(k, p, action, uses=uses):
            uses[k] = {"page": p["ref"], "use": action}
            report["library"]["applied"][k] += 1

        # Cross-language transfers use rhetorical forms, never foreign length targets.
        forms = [
            p for p in index["copy"] if p["job"] == current and support.intersection(p["evidence"])
        ]
        if forms:
            forms.sort(
                key=lambda p: (
                    p["lang"] == "zh",
                    len(support.intersection(p["evidence"])),
                    p["score"],
                ),
                reverse=True,
            )
            numeric = next((p for p in forms if p["form"] in ("量化", "比较")), None)
            question = next((p for p in forms if p["form"] == "提问"), None)
            if numeric and re.search(r"\d", title):
                # Shorten only lexical redundancies and retain all quantities, scope and units.
                new = re.sub(r"完成预算的(?=\d)", "预算完成率", title)
                if (
                    new != title
                    and len(new) <= len(title)
                    and not any(x["title"] == new for x in pages)
                ):
                    row.content.title = new
                    try:
                        inputs(None, [row])
                    except (KeyError, ValueError):
                        row.content.title = title
                    else:
                        entry["title"] = new
                        if fact.get("claim") == title:
                            fact["claim"] = new
                        record("copy", numeric, "量化标题")
            if (
                "copy" not in uses
                and question
                and current in BRIDGES
                and ("ask", current) not in history
            ):
                from .page_learning import question_for

                ask = (
                    question_for(fact, BRIDGES[current])
                    if index.get("revision") == 15
                    else BRIDGES[current]
                )
                if not entry["notes"].startswith(ask):
                    entry["notes"] = ask + "\n" + entry["notes"]
                    record("copy", question, "提问开场")
                    history.add(("ask", current))
        terms = topics(local)
        for p in index["industry"]:
            match = [t for t in p["topics"] if t in terms.get(p["sector"], [])]
            if not match or p["task"] != current:
                continue
            if p["sector"] == "general" and len(support.intersection(p["evidence"])) < 2:
                continue
            key = next((x for x in p["evidence"] if x in support and x not in history), None)
            if key:
                history.add(key)
                detail = "核对" + match[0] + "时，" + CHECKS[key]
                if index.get("revision") == 15:
                    from .page_learning import check_for

                    detail = check_for(fact, match[0], detail)
                entry["notes"] += "\n" + detail
                record("industry", p, "核对" + match[0] + "的" + key)
                break
        if i + 1 < len(pages) and pages[i + 1]["analysis"]:
            nxt = job(pages[i + 1])
            arcs = [p for p in index["narrative"] if p["from"] == current and p["to"] == nxt]
            next_fact = pages[i + 1]["analysis"]
            if index.get("revision") == 15:
                following = (
                    pages[i + 1]["title"]
                    + " "
                    + next_fact.get("explanation", "")
                    + " "
                    + (source.pages[i + 1].source_note or "")
                )
                keys = {tag for tag, p in SUPPORT.items() if re.search(p, following, re.IGNORECASE)}
                arcs = [
                    p
                    for p in arcs
                    if (not p.get("requires") or support.intersection(p["requires"]))
                    and (not p["evidence"] or keys.intersection(p["evidence"]))
                ]
            if arcs and nxt in BRIDGES and ("ask", nxt) not in history:
                from .page_learning import question_for

                bridge = (
                    question_for(next_fact, BRIDGES[nxt])
                    if index.get("revision") == 15
                    else BRIDGES[nxt]
                )
                entry["notes"] += "\n" + bridge
                history.add(("ask", nxt))
                record("narrative", arcs[0], current + "→" + nxt)
        if uses:
            entry["library"] = uses


def compatible(old, new):
    """Do not trade measured quality or numerical evidence for proximity to a template."""
    for key in ("type_floor", "quantitative_encoding"):
        if new.get(key, 0) < old.get(key, 0):
            return False
    if new.get("support", 0) < old.get("support", 0) - 0.1:
        return False
    if not all(k in old and k in new for k in ("design_value", "business_value")):
        return True
    a = new["design_value"] - old["design_value"]
    b = new["business_value"] - old["business_value"]
    return a >= -0.2 and b >= -0.3 and (a >= -0.06 or b >= -0.06)


def calibrate(row):
    """Keep a full reference vote only if no nearby viable alternative dominates both heads."""
    pending = []
    for x in row:
        f = x.factors
        bonus = f.get("template_vote", 0)
        if not bonus or "design_value" not in f or "business_value" not in f:
            continue
        challengers = [
            y.factors
            for y in row
            if y.score >= x.score - 4
            and y is not x
            and y.factors.get("template_vote")
            and compatible(f, y.factors)
        ]
        margin = max(
            (
                min(
                    y["design_value"] - f["design_value"], y["business_value"] - f["business_value"]
                )
                for y in challengers
            ),
            default=0,
        )
        withheld = round(bonus * min(1, max(0, margin - 0.05) / 0.25), 4)
        pending.append((x, bonus, withheld))
    for x, bonus, withheld in pending:
        f = x.factors
        f["library_withheld"] = withheld
        f["template_vote"] = round(bonus - withheld, 4)
        f["geometry"] = round(f["geometry"] - withheld, 4)
        x.score = round(x.score - withheld, 3)


def digest(data, role, budget=96):
    """Only same-role abstract evidence. Budget applies to the copied text including newlines."""
    from .pattern_digest import meter

    if not 1 <= budget <= 4096:
        raise ValueError("预算范围为 1 至 4096")
    count = meter()
    unit = "o200k_base" if count else "UTF-8 字节上界"
    if count is None:
        count = lambda x: len(x.encode("utf8"))
    role = d.ALIAS.get(role, role)
    lines = []
    choose = {
        "layout": lambda x: (
            f"标题框百分比 {','.join(map(str, x['title']))}，文本框 {x['text_count']}，图 {x['photo_count']}"
        ),
        "art": lambda x: (
            f"亮度 {x['brightness']:.2f}，彩色面积 {x['color_area']:.0%}，重心平衡 {x['balance']:.2f}"
        ),
        "narrative": lambda x: x["from"] + "→" + x["to"],
        "industry": lambda x: "、".join(x["topics"]) + "，核对" + "、".join(x["evidence"]),
        "copy": lambda x: (
            ("中文" if x["lang"] == "zh" else "非中文")
            + x["form"]
            + "，约"
            + str(x["length"])
            + "字符"
        ),
    }
    if data.get("revision") == 15:

        def geometry(x):
            shapes = x.get("arrangements", [])
            desc = {
                "columns": "列",
                "rows": "行",
                "chart-split": "图表分区",
                "photo-split": "图文分区",
                "title": "标题",
            }
            r = next(
                (s for s in shapes if s["kind"].endswith("split")), shapes[0] if shapes else None
            )
            if not r:
                return "标题框%" + ",".join(map(str, x["title"]))
            axis = 1 if r["kind"] == "rows" else 0
            return desc[r["kind"]] + "起点% " + ",".join(str(b[axis]) for b in r["boxes"][:5])

        choose.update(
            layout=geometry,
            art=lambda x: f"亮度{x['brightness']:.0%} 彩色{x['color_area']:.0%}",
            industry=lambda x: x["topics"][0] + "/" + "/".join(x["evidence"][:2]),
            copy=lambda x: (
                "→".join([x["form"], *x.get("body_order", [])[:2]])
                if x.get("body_order")
                else x["form"] + "式标题"
            ),
        )
    for k, fmt in choose.items():
        examples = [x for x in data[k] if x["role"] == role and (k != "layout" or x["title"])]
        for x in examples[:3]:
            s = KINDS[k] + "  " + fmt(x)
            if count("\n".join(lines + [s])) <= budget:
                lines.append(s)
                break
    payload = "\n".join(lines)
    return {"text": payload, "used": count(payload), "budget": budget, "unit": unit}


def page_list(dest, kind="selected", limit=100, offset=0, preflight=False, role=None):
    if kind not in (*KINDS, "selected", "excluded"):
        raise ValueError("无此分库")
    join = f" JOIN {kind} k ON k.page_id=p.id " if kind in KINDS else ""
    where = "" if join else " WHERE p.selected=" + str(int(kind == "selected"))
    if role:
        where += (" WHERE " if not where else " AND ") + "p.role=?"
    order = "k.score" if join else "p.overall"
    extra = "k.payload" if join else "p.flags"
    with closing(view(dest, "preflight.sqlite3" if preflight else DB)) as db:
        sql = f"""SELECT p.sha,p.page,p.role,p.sector,p.overall,p.art,p.grid,{extra} FROM pages p
                {join}{where} ORDER BY {order} DESC,p.id LIMIT ? OFFSET ?"""
        return list(db.execute(sql, (role, limit, offset) if role else (limit, offset)))


def main():
    p = argparse.ArgumentParser(description="按单页蒸馏，默认仅预检。只对可信文件使用 --office。")
    p.add_argument("source", nargs="?", type=Path)
    p.add_argument("--dest", type=Path, default=d.DEFAULT)
    p.add_argument("--industry", choices=d.TAGS, default="general")
    p.add_argument("--office", action="store_true")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--enable", action="store_true")
    g.add_argument("--disable", action="store_true")
    p.add_argument("--query", choices=sorted(set(d.ROLES) | set(d.ALIAS)))
    p.add_argument("--budget", type=int, default=96)
    args = p.parse_args()
    if args.source:
        result = build(args.source, args.dest, args.industry, office=args.office)
        print(d.compact(result))
        if not result["published"] and (args.enable or args.query):
            p.error("本次未发布，未切换到新库")
    if args.enable or args.disable:
        enable(args.dest, args.enable)
    if args.query:
        index = retrieve_index(args.dest, args.industry)
        if not index:
            p.error("行业与所选库不符")
        print(d.compact(digest(index, args.query, args.budget)))
    if not (args.source or args.enable or args.disable or args.query):
        p.print_help()


if __name__ == "__main__":
    main()
