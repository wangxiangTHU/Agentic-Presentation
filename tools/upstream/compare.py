"""Check PowerPoint readback, stable shape names and native chart data."""

import sys
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from PIL import Image, ImageChops, ImageStat
from pptx import Presentation

from agentic_presentation.engines.office import roundtrip
from agentic_presentation.tools.workspace import office_backend

folder, original = (Path(s).resolve() for s in sys.argv[1:])


def delta(a, b):
    with Image.open(a) as first, Image.open(b) as second:
        diff = ImageChops.difference(first.convert("RGB"), second.convert("RGB"))
        return round(sum(ImageStat.Stat(diff).mean) / (3 * 255), 6)


def reread(pptx, png):
    roundtrip(pptx, [png], (1280, 720), office_backend())


raw = Presentation(original / "answer.pptx")
for index in (1, 2, 3):
    pptx = folder / f"sized{index}.pptx"
    converted = Presentation(pptx)
    new = converted.slides[0]
    ours = raw.slides[index - 1]
    names = {shape.name for shape in ours.shapes}
    new_names = {shape.name for shape in new.shapes}

    def text(page):
        return [s.text for s in page.shapes if s.has_text_frame and s.text]

    assert text(ours) == text(new)
    assert len(ours.shapes) == len(new.shapes)
    assert not names.intersection(new_names)
    native = original / "qa" / f"office-{index}.png"
    preview = original / "qa" / f"slide-{index}.png"
    image = folder / f"office-{index}.png"
    reread(pptx, image)
    print(
        index,
        "text",
        text(ours) == text(new),
        "names retained",
        len(names & new_names),
        "/",
        len(names),
        "mean normalized pixel error vs HTML native, converted",
        delta(preview, native),
        delta(preview, image),
        "shape names",
        sorted(names),
        flush=True,
    )
path = folder / "api-chart.pptx"
chart = next(s for s in Presentation(path).slides[0].shapes if s.has_chart)
print("api chart", chart.name, chart.chart.series[0].values)
with ZipFile(path) as z:
    print("embedded workbooks", [f for f in z.namelist() if f.endswith(".xlsx")])
    (book,) = [f for f in z.namelist() if f.endswith(".xlsx")]
    with ZipFile(BytesIO(z.read(book))) as xlsx:
        sheet = ElementTree.fromstring(xlsx.read("xl/worksheets/sheet1.xml"))
        cells = [int(sheet.findtext(f".//{{*}}c[@r='B{i}']/{{*}}v")) for i in range(2, 6)]
        print("worksheet B2:B5", cells)
        assert cells == [28, 4, 12, 4]
assert tuple(chart.chart.series[0].values) == (28, 4, 12, 4)
reread(path, folder / "chart-readback.png")
