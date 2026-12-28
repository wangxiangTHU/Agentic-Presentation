"""The fixture bank must work on unrelated content and without the source JPEGs."""

import json
from zipfile import ZipFile

import pytest
from PIL import Image
from test_tools import call

from agentic_presentation.engines.html import html
from agentic_presentation.engines.pptx import render_presentation
from agentic_presentation.engines.validation import validate_slide
from agentic_presentation.outline import parse_outline
from agentic_presentation.references import catalog, ingest, lookup
from agentic_presentation.tools.academy import build, palette
from agentic_presentation.tools.atomic_themes import palettes
from agentic_presentation.tools.automatic import RawPage, inputs, theme_for
from agentic_presentation.tools.layouts import compile_page
from agentic_presentation.tools.workspace import Task
from examples.atomic_examples import SAMPLES


def test_bank(tmp_path):
    cards = call(tmp_path, "get_reference_styles").styles
    assert len({r.sha256 for r in cards}) == 19
    assert len({r.front for r in cards}) == 19
    assert call(tmp_path, "get_reference_styles", tag="暗色").styles[0].id == "edu16"
    src = [(k, RawPage(content=c, slide_id=k, purpose=tag)) for k, (tag, c) in SAMPLES.items()]
    for style in catalog():
        for i, (k, row) in enumerate(src, 1):
            plan = build(style, src, i, palette(style))
            assert plan.title == row.content.title
            if row.content.image:
                assert row.content.image == plan.content["image"]
            slide = compile_page(plan, Task(slide_count=len(src)))
            issues = [
                a for a in validate_slide(slide, check_font=False).issues if a.blocks_delivery
            ]
            assert not issues, (k, style["id"], issues)


def test_editable_contours_and_theme_override(tmp_path):
    story = parse_outline("# 雨夜的统计方法\n馆外取样")
    story.style = "edu02"
    story.theme = "tech"
    assert theme_for(tmp_path, story) == palettes()["tech"]
    src = inputs(tmp_path, story.pages)
    plan = build(lookup(story.style), src, 1, theme_for(tmp_path, story))
    slide = compile_page(plan, Task(slide_count=1))
    assert "clip-path:polygon" in html(slide, None)
    with ZipFile(render_presentation([slide], tmp_path / "curve.pptx")) as z:
        xml = z.read("ppt/slides/slide1.xml").decode()
        assert "a:custGeom" in xml and "雨夜的统计方法" in xml
        assert "a:alpha" in xml


def test_ingest_is_incremental(tmp_path):
    a = tmp_path / "sample.png"
    b = tmp_path / "duplicate.jpg"
    Image.new("RGB", (160, 350), "#008D64").save(a)
    b.write_bytes(a.read_bytes())
    out = tmp_path / "library.json"
    assert ingest([a, b], out, "one") == 1
    assert ingest([a], out, "two") == 0
    Image.new("RGB", (160, 90), "#9B0020").save(a)
    assert ingest([a], out, "two") == 1
    x, y = json.loads(out.read_text(encoding="utf8"))["records"]
    assert x["stats"]["accent"] == "#008D64" and x["status"] == "review"
    assert x["batch"] == "one" and y["batch"] == "two"
    assert y["stats"]["body_light"] is None and y["sha256"] != x["sha256"]
    assert str(tmp_path) not in out.read_text(encoding="utf8")


def test_navigation(tmp_path):
    s = parse_outline("# 基础概念\n章节 01\n# 校内分布\n章节 02\n# 用时最低\n首场数据\n# 小结\n下次见")
    src = inputs(tmp_path, s.pages)
    row = lookup("edu07")
    page = build(row, src, 3, palette(row))
    assert (page.content["nav0"], page.content["nav1"]) == ("基础概念", "校内分布")
    assert next(l for l in page.canvas.layers if l.id == "nav1").bold
    assert not next(l for l in page.canvas.layers if l.id == "nav0").bold
    with pytest.raises(ValueError, match="points"):
        inputs(
            tmp_path,
            parse_outline(
                "# 统计\n每场人数\n图表 夜间入馆 | 人\n- 标签字数超过六个 | 400\n- 晚间 | 500"
            ).pages,
        )
