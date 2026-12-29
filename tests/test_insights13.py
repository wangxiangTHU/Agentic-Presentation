import shutil
from decimal import Decimal
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

from agentic_presentation import distill
from agentic_presentation.auto import load_story
from agentic_presentation.insights import compare, enrich, series
from agentic_presentation.tools.planner import Engine

samples = Path(__file__).parents[1] / "samples"


def annual(mode="annual_review"):
    return load_story(samples / "annual.txt", annual_mode=mode)


def test_math():
    out = compare([100, 0, 100], [50, 70, 80])
    assert out["growth"] == ["-50%", None, "-20%"]
    assert out["cumulative"] == [-50, 20, 0]
    assert out["contribution"] == [None] * 3
    assert compare([1, 1], [2, 3])["contribution"] == ["33.3%", "66.7%"]
    assert compare([1, 1], [1, 1])["contribution"] == [None, None]
    assert compare([0.1, 0.2], [0.3, 0.5])["cumulative"][-1] == Decimal("0.5")


def test_abstain():
    a = annual()
    row = a.pages[2].content
    row.charts[1].points[0].label = "Q9"
    assert series(row) is None
    assert enrich(a)[1]["pages"][2]["analysis"] is None
    a.engine = "classic"
    assert enrich(a)[0] == a


def test_rollup():
    a = annual()
    a.direction = "briefing"
    x, r = enrich(a)
    assert "全部来自四季度" in x.pages[2].content.title
    assert r["pages"][2]["analysis"]["calculation"]["cumulative"] == ["-50", "-70", "0", "200"]
    assert "55.6%" in x.pages[3].content.title
    assert "待核" in x.pages[5].content.title and "70万元" in x.pages[5].content.title
    assert "2个百分点" in x.pages[4].content.title
    assert a.pages[2].content.title != x.pages[2].content.title
    a.pages[2].content.charts[1].points[0].value += 50
    assert "全部来自" not in enrich(a)[0].pages[2].content.title
    a.pages[5].content.items[0].body = "金额待核"
    assert enrich(a)[1]["pages"][5]["analysis"] is None


def test_plan():
    a = annual("annual_plan")
    n, r = enrich(a)
    assert "47.1%" in n.pages[2].content.title
    assert "39.4%" in n.pages[3].content.title
    assert r["pages"][4]["analysis"]["calculation"]["active"] == [3, 3, 2, 1]
    assert "59.6%" in n.pages[5].content.title
    a.pages[2].content.charts[1].points[0].value = 1
    assert "承担" not in enrich(a)[0].pages[2].content.title


def test_research():
    a = load_story(samples / "research.json")
    b, r = enrich(a)
    assert "2.6米" in b.pages[2].content.title
    assert "配对" in r["pages"][2]["analysis"]["guidance"]
    a.pages[2].content.table.rows[0][3] = "900"
    assert enrich(a)[1]["pages"][2]["analysis"] is None


def test_local_library(tmp_path, monkeypatch):
    src = tmp_path / "files"
    src.mkdir()
    dest = tmp_path / "lib"
    p = Presentation()
    p.slide_width = Inches(13.333)
    p.slide_height = Inches(7.5)
    slide = p.slides.add_slide(p.slide_layouts[6])
    shape = slide.shapes.add_textbox(Inches(1), Inches(0.5), Inches(8), Inches(1))
    shape.text = "PRIVATE-39186 同比增长"
    slide.notes_slide.notes_text_frame.text = "SECRETNOTES"
    p.save(src / "private.pptx")
    shutil.copyfile(src / "private.pptx", src / "copy.pptx")
    (src / "broken.pptx").write_bytes(b"not a file")
    info = distill.build(src, dest, "retail")
    assert len(info["skipped"]) == 1 and info["duplicates"] == 1 and info["patterns"] == 1
    assert distill.build(src, dest)["cache_hits"] == 1
    for f in dest.rglob("*.json"):
        raw = f.read_text("utf8")
        assert "PRIVATE" not in raw and "SECRETNOTES" not in raw and "39186" not in raw
    lib = distill.load(dest)
    assert "趋势" in distill.prompt(lib, "trend")
    assert distill.prompt(lib, "growth", cap=10) == "[]"
    monkeypatch.setattr(distill, "DEFAULT", dest)
    distill.enable(dest)
    assert Engine("off").library
    distill.enable(dest, False)
    assert not Engine("off").library


def test_independent_units_and_another_sector():
    source = annual()
    source.industry = "manufacturing"
    source.occasion = "review"
    row = source.pages[2].content
    row.charts[0].heading, row.charts[1].heading = "产线甲", "产线乙"
    row.unit = "%"
    for chart, values in zip(row.charts, ([99, 95, 96, 94], [98, 94, 88, 96]), strict=True):
        for p, v in zip(chart.points, values, strict=True):
            p.value = v
    n, report = enrich(source)
    assert "8个百分点" in n.pages[2].content.title
    assert report["pages"][2]["analysis"]["guidance"]
    row.charts[0].points[0].value = 120
    assert enrich(source)[1]["pages"][2]["analysis"] is None


def test_invalid_schedule():
    source = annual("annual_plan")
    source.pages[4].content.table.rows[0][2:4] = ["Q3", "Q2"]
    assert enrich(source)[1]["pages"][4]["analysis"] is None


def test_library_writing_categories():
    tokens = [
        ("text", "库存同比增长", 34, (0.1, 0.1, 0.5, 0.1), True),
        ("text", "上年同期", 18, (0.1, 0.35, 0.6, 0.2), False),
    ]
    card = distill.describe(tokens, 1, 1)
    assert card["writing"] == ["比较", "基准", "时间"]
    assert "库存" not in str(card) and "上年" not in str(card)
