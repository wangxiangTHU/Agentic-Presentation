"""A small, lossless outline syntax for direct use without a host model."""

import re

from .tools.automatic import Story


def parse_outline(text):
    """Each H1 or H2 starts a page. Fail on malformed fields instead of dropping data."""
    pages = []
    row = None
    for line_num, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s == "---":
            continue

        def fail(why, line_num=line_num):
            raise ValueError(f"第 {line_num} 行，{why}")

        title = re.fullmatch(r"#{1,2}\s+(.+)", s)
        if title:
            row = {"content": {"title": title[1]}}
            c = row["content"]
            pages.append(row)
            continue
        if row is None:
            fail("请用 # 标题 开始第一页")
        image = re.fullmatch(r"!\[[^\]]*\]\(([^)]+)\)", s)
        if image:
            if "image" in c:
                fail("每页只能配一张图片")
            c["image"] = image[1]
        elif s.startswith("!["):
            fail("请使用 ![](图片名.jpg)")
        elif s.startswith("> "):
            if "kicker" in c:
                fail("每页只能有一个眉题")
            c["kicker"] = s[2:].strip()
        elif s.startswith("@"):
            if "source_note" in row:
                fail("每页只能有一个来源说明")
            row["source_note"] = s[1:].strip()
        elif s.startswith("章节 "):
            if "number" in c:
                fail("每页只能指定一个章节编号")
            c["number"] = s[3:].strip()
            row["tags"] = ["章节"]
        elif s.startswith(("拆解 ", "双图 ")):
            parts = [p.strip() for p in s[3:].split("|")]
            if len(parts) != 3 or "charts" in c:
                fail("请使用 双图 系列一 | 系列二 | 单位，或 拆解 基期 | 目标 | 单位")
            row["tags"] = ["可加总"] if s.startswith("拆解 ") else ["双图"]
            c["unit"] = parts[2]
            c["charts"] = [{"heading": part, "points": []} for part in parts[:2]]
        elif s.startswith(("图表 ", "构成 ")):
            if s.startswith("构成 "):
                row["tags"] = ["构成"]
            parts = [p.strip() for p in s[3:].split("|")]
            if len(parts) != 2 or "charts" in c:
                fail("请使用 图表 名称 | 单位")
            c["unit"] = parts[1]
            c["charts"] = [{"heading": parts[0], "points": []}]
        elif s.startswith("- ") or re.match(r"^\d+\.\s", s):
            ordered = s[0].isdigit()
            body = re.sub(r"^(?:-|\d+\.)\s+", "", s)
            fields = [p.strip() for p in body.split("|")]
            if "charts" in c:
                if len(fields) != len(c["charts"]) + 1:
                    fail("每行需要类别和各系列的数值")
                for chart, v in zip(c["charts"], fields[1:], strict=True):
                    try:
                        value = float(v)
                    except ValueError:
                        fail("图表数值需要使用数字")
                    chart["points"].append({"label": fields[0], "value": value})
            else:
                if len(fields) > 3:
                    fail("一项最多三列")
                keys = {1: ("heading",), 2: ("heading", "body"), 3: ("heading", "value", "body")}[
                    len(fields)
                ]
                if ordered:
                    row["tags"] = ["顺序"]
                c.setdefault("items", []).append(dict(zip(keys, fields, strict=True)))
        else:
            c["subtitle"] = (c.get("subtitle", "") + " " + s).strip()
    if not pages:
        raise ValueError("请用 # 标题 开始第一页")
    for page in pages:
        c = page["content"]
        if (
            "items" in c
            and len(c["items"]) == 3
            and "value" not in c["items"][0]
            and "body" in c["items"][0]
            and "subtitle" not in c
        ):
            page.setdefault("tags", ["并列"])
    return Story.model_validate({"pages": pages})
