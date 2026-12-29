"""Reproducible Office controls. Fill real, installed POTX layouts, never redistribute source templates."""

import argparse
import json
import math
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.util import Pt

from .auto import load_story
from .engines.office import roundtrip
from .office_catalog import inspect


def open_design(file):
    # Only remap the main document MIME in memory. Keep masters, themes and layouts.
    stream = BytesIO()
    with ZipFile(file) as z, ZipFile(stream, "w", ZIP_DEFLATED) as out:
        for n in z.namelist():
            data = z.read(n)
            if n == "[Content_Types].xml":
                data = data.replace(
                    b"presentationml.template.main", b"presentationml.presentation.main"
                )
            out.writestr(n, data)
    stream.seek(0)
    deck = Presentation(stream)
    for s in list(deck.slides._sldIdLst):
        deck.part.drop_rel(s.rId)
        deck.slides._sldIdLst.remove(s)
    for q in list(deck._element):
        if q.tag.endswith("custShowLst") or q.tag.endswith("extLst"):
            deck._element.remove(q)
    return deck


def fitted(ph, text, pt, bold=None, middle=False):
    frame = ph.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    if middle:
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    for i, line in enumerate(text.splitlines()):
        para = frame.add_paragraph() if i else frame.paragraphs[0]
        para.text = line
        para.font.size = Pt(pt)
        if bold is not None:
            para.font.bold = bold


def table(slide, ph, rows):
    t = slide.shapes.add_table(len(rows), len(rows[0]), ph.left, ph.top, ph.width, ph.height).table
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            cell = t.cell(i, j)
            cell.text = v
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.text_frame.paragraphs[0].font.size = Pt(
                min(
                    21,
                    math.floor(
                        (ph.width / 12700 / len(row) - 19) / max(5, max(len(r[j]) for r in rows))
                        + 0.25
                    )
                    if len(rows[0]) > 3
                    else 17,
                )
            )
    ph._element.getparent().remove(ph._element)


def chart(slide, ph, c):
    data = CategoryChartData()
    data.categories = [v.label for v in c.charts[0].points]
    for s in c.charts:
        data.add_series(s.heading, [p.value for p in s.points])
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, ph.left, ph.top, ph.width, ph.height, data
    ).chart
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.legend.include_in_layout = False
    chart.plots[0].has_data_labels = True
    chart.plots[0].data_labels.font.size = Pt(14)
    chart.has_title = True
    chart.chart_title.text_frame.text = c.unit
    chart.chart_title.text_frame.paragraphs[0].font.size = Pt(14)
    ph._element.getparent().remove(ph._element)


def one(file, story, dest, render):
    deck = open_design(file)
    doc = inspect(file)
    pb = file.stem == "Pitchbook"
    layouts = {l.part.partname.rsplit("/", 1)[1]: l for l in deck.slide_layouts}
    events = []
    for i, page in enumerate(story.pages, 1):
        c = page.content
        key = page.tags[0]
        count = len(c.items or [])
        if key == "cover":
            n = 1
        elif key == "closing":
            n = 1 if pb else 3
        elif pb:
            n = (
                12
                if key == "focus"
                else 7
                if count == 2
                else 9
                if count == 3 and key == "kpi" and "全年" in c.items[0].heading
                else 10
                if count == 3
                else 11
                if count == 4
                else 6
            )
        else:
            n = (
                5
                if count == 2
                else 8
                if key == "focus" or (key == "kpi" and "全年" in c.items[0].heading)
                else 2
            )
        name = "slideLayout" + str(n) + ".xml"
        layout = layouts[name]
        slide = deck.slides.add_slide(layout)
        rec = doc["parts"]["ppt/slideLayouts/" + name]
        boxes = {v["idx"]: v for v in rec["shapes"] if v["idx"] is not None}
        ph = {p.placeholder_format.idx: p for p in slide.placeholders}

        def slots(role, ph=ph, boxes=boxes):
            return sorted(
                [idx for idx in ph if boxes[idx]["role"] == role],
                key=lambda idx: (round(boxes[idx]["box"][1], 2), boxes[idx]["box"][0]),
            )

        body = slots("body")
        obj = slots("obj")
        heads = slots("title") + slots("ctrTitle")
        # Widescreen and Pitchbook use different slide and font scales.
        main = c.title if not c.kicker else c.kicker + "  " + c.title
        fitted(
            ph[heads[0]],
            main,
            (27 if pb else 42)
            if key in ("cover", "closing")
            else min(23 if pb else 39, int((440 if pb else 810) / len(main))),
            True,
        )
        joined_note = False
        if key in ("cover", "closing"):
            sub = slots("subTitle") or body
            native = ph[sub[0]]
            fitted(native, c.subtitle, 12 if pb else 21)
            if page.source_note and native.top + native.height > deck.slide_height * 0.92:
                para = native.text_frame.add_paragraph()
                para.text = page.source_note
                para.font.size = Pt(11)
                para.space_before = Pt(0)
                joined_note = True
        elif c.charts or c.table:
            if body:
                fitted(ph[body[0]], c.unit or c.table.headers[0], 11)
            if c.table:
                table(slide, ph[obj[0]], [c.table.headers, *c.table.rows])
            else:
                chart(slide, ph[obj[0]], c)
        elif pb or count == 2:
            if c.subtitle:
                # Use the tallest available object for the single governing conclusion.
                lead = max(obj, key=lambda a: boxes[a]["box"][3])
                obj.remove(lead)
                fitted(ph[lead], c.subtitle, 27, True, True)
                body.remove(
                    min(body, key=lambda k: abs(boxes[k]["box"][0] - boxes[lead]["box"][0]))
                )
            for item, head, slot in zip(c.items, body, obj, strict=True):
                fitted(ph[head], item.heading, 11 if pb else 23, True)
                fitted(
                    ph[slot],
                    ((item.value + "\n") if item.value else "") + item.body,
                    16 if pb else 22,
                    middle=True,
                )
                if item.value:
                    ph[slot].text_frame.paragraphs[0].font.size = Pt(26)
                    ph[slot].text_frame.paragraphs[0].font.bold = True
        else:
            group = list(c.items)
            if body:
                side = c.subtitle
                if not side:
                    first = group.pop(0)
                    side = f"{first.heading}\n{first.value}\n{first.body}"
                fitted(ph[body[0]], side, 22, True, True)
            lines = [
                "   ".join(x for x in (item.heading, item.value, item.body) if x) for item in group
            ]
            fitted(
                ph[obj[0]], "\n".join(lines), 20 if max(map(len, lines)) > 24 else 23, middle=True
            )
        if page.source_note and not joined_note:
            # A note is outside the native data slot and is identical in both controls.
            footer = slide.shapes.add_textbox(
                int(deck.slide_width * 0.035),
                int(deck.slide_height * 0.928),
                int(deck.slide_width * 0.88),
                int(deck.slide_height * 0.055),
            )
            fitted(footer, page.source_note, 10 if pb else 12)
        used = next((k for k in doc["parts"] if k.endswith("/" + name)), None)
        events.append(
            {
                "page": i,
                "title": c.title,
                "layout": used,
                "native_name": layout.name,
                "slots": len(obj),
            }
        )
    dest.mkdir(exist_ok=True, parents=True)
    path = dest / "answer.pptx"
    deck.save(path)
    size = (round(720 * deck.slide_width / deck.slide_height), 720)
    if render:
        roundtrip(
            path,
            [(dest / f"office-{i}.png").resolve() for i in range(1, len(events) + 1)],
            size,
            "powerpoint",
        )
    return {
        "template": file.name,
        "template_hash": doc["digest"],
        "size": size,
        "layouts": events,
        "pptx_sha256": sha256(path.read_bytes()).hexdigest(),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("templates", type=Path)
    ap.add_argument("dest", type=Path)
    ap.add_argument("--render", action="store_true")
    args = ap.parse_args()
    benchmark(args.source, args.templates, args.dest, args.render)


def benchmark(source, templates, dest, render):
    for base in ["Pitchbook", "WidescreenPresentation"]:
        for mode in ["annual_review", "annual_plan"]:
            folder = (dest / base / mode).resolve()
            story = load_story(source, annual_mode=mode)
            result = one(templates / (base + ".potx"), story, folder, render)
            result.update(
                source_sha256=sha256(source.read_bytes()).hexdigest(),
                input=story.model_dump(mode="json", exclude_none=True),
            )
            (folder / "manifest.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8"
            )
            print(base, mode, result["size"], len(result["layouts"]), flush=True)


if __name__ == "__main__":
    main()
