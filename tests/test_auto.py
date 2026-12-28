from pathlib import Path
from zipfile import ZipFile

import pytest
from PIL import Image
from test_tools import call

from agentic_presentation.auto import load_story
from agentic_presentation.engines.html import html
from agentic_presentation.engines.pptx import render_presentation
from agentic_presentation.engines.validation import validate_slide
from agentic_presentation.outline import parse_outline
from agentic_presentation.tools.api import invoke
from agentic_presentation.tools.atomic_themes import palettes
from agentic_presentation.tools.automatic import (
    RawPage,
    Story,
    Trial,
    inputs,
    options,
    project,
    sequence,
    theme_for,
)
from agentic_presentation.tools.editorial import metric_unit, unit_size
from agentic_presentation.tools.layouts import compile_page
from agentic_presentation.tools.workspace import Task, browser_path
from examples.atomic_examples import SAMPLES


def test_content_only_and_units(tmp_path):
    src = tmp_path / "story.md"
    src.write_text(
        """# Top
Scope

# Sales
Summary
图表 Sales | units
- A | 160
- B | 100
- C | 50

# Trial
- A (min) | 5 | before
- B (min) | 2 | after
- C (days) | 4 | duration

# Decision
Close""",
        encoding="utf8",
    )
    pages = inputs(tmp_path, load_story(src).pages)
    assert [k for k, _ in pages] == ["cover", "chart", "kpi", "closing"]
    key, c = pages[1]
    assert unit_size(c.content) == 10
    plan = project(tmp_path, key, c, palettes()["tech"], "tally", 0)
    assert len([l for l in plan.canvas.layers if l.id.startswith("tick")]) == 31
    assert plan.content["value1"] == "100"
    for value in [0, 0.1, 101]:
        c.content.charts[0].points[1].value = value
        assert "tally" not in list(options(key, c))
    key, kpi = pages[2]
    assert metric_unit(kpi.content.items[0]) == "min"
    assert "pair" in list(options(key, kpi))
    slide = compile_page(
        project(tmp_path, key, kpi, palettes()["tech"], "pair", 0), Task(slide_count=1)
    )
    assert validate_slide(slide, check_font=False).passed
    for element in slide.elements:
        if element.id in ("v0", "v1", "v2"):
            assert element.height >= 1.45 * element.font_size / 72
    kpi.content.items[2].heading = "C (min)"
    assert "pair" not in list(options(key, kpi))


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Head\nText",
        "# X\n![](a.png)\n![](b.jpg)",
        "# X\n图表 Bad",
        "# T\n图表 Data | m\n- a | xyz",
    ],
)
def test_bad_outline(text):
    with pytest.raises(ValueError):
        parse_outline(text)


def test_source_and_layout_errors(tmp_path):
    book = call(tmp_path, "create_presentation_workspace", slide_count=1)
    for page, msg in [
        ({"content": {"title": "Trial", "image": "missing.png", "subtitle": "ok"}}, "missing"),
        ({"content": {"title": "OK"}, "source_note": "bad\nline"}, "single line"),
        ({"content": {"title": "长" * 35}}, "max_chars"),
        ({"content": {"title": "T"}, "placement": {"fit": "cover"}}, "missing image slot"),
        ({"content": {"title": "OK"}, "layout": "cover"}, "Extra inputs"),
    ]:
        res = invoke(tmp_path, "compose_deck", {"workspace_id": book.workspace_id, "pages": [page]})
        assert not res.ok and msg in res.error.message
    assert not list((Path(book.path) / "slides").iterdir())


def test_all_fixture_projections_keep_source(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    theme = palettes()["magazine"].model_copy(update={"display_pt": 55})
    rows = []
    for tag, c in SAMPLES.values():
        if image := c.get("image"):
            Image.new("RGB", (60, 40), "#DE6509").save(assets / image)
        rows.append(RawPage(content=c, tags=[tag]))
    found = inputs(tmp_path, rows)
    assert [k for k, _ in found] == list(SAMPLES)
    for key, row in found:
        for variant in options(key, row):
            plan = project(tmp_path, key, row, theme, variant, 0.68)
            assert plan.title == row.content.title


def test_native_gradient(tmp_path):
    photo = tmp_path / "p.png"
    Image.new("RGB", (64, 36), "white").save(photo)
    row = RawPage(
        content={"title": "Sample", "image": "p.png", "subtitle": "Caption"},
        slide_id="p",
        purpose="test",
    )
    plan = project(tmp_path, "cover", row, palettes()["tech"], "bleed-right", 0.68)
    slide = compile_page(plan, Task(slide_count=1))
    assert "linear-gradient(to left" in html(slide, tmp_path)
    pptx = render_presentation([slide], tmp_path / "native.pptx", tmp_path)
    with ZipFile(pptx) as z:
        xml = z.read("ppt/slides/slide1.xml")
        assert b"<a:gradFill" in xml and b'ang="10800000"' in xml and b'val="68000"' in xml
        assert z.read("ppt/media/image1.png") == photo.read_bytes()


def test_photo_color_is_not_pinned(tmp_path):
    a = tmp_path / "assets"
    a.mkdir()
    story = Story(pages=[{"content": {"title": "T", "image": "a.png"}}])
    for col, channel in [("#DA1613", 0), ("#1F21EA", 2)]:
        Image.new("RGB", (120, 80), col).save(a / "a.png")
        token = theme_for(tmp_path, story)
        rgb = bytes.fromhex(token.accent[1:])
        assert rgb[channel] == max(rgb)


def test_choose_whole_sequence():
    def t(name, n):
        return Trial(variant=name, family=name, score=n)

    assert sequence([[t("a", 80)], [t("a", 83), t("b", 79)], [t("a", 80)]]) == [0, 1, 0]
    assert sequence([[t("a", 80)], [t("a", 90), t("b", 59)], [t("a", 80)]]) == [0, 0, 0]


def test_rendered_selection_has_audit_and_no_writes(tmp_path):
    if not browser_path():
        pytest.skip("Chromium required")
    book = call(tmp_path, "create_presentation_workspace", slide_count=2)
    folder = Path(book.path)
    Image.new("RGB", (960, 540), "white").save(folder / "assets" / "blank.png")
    story = parse_outline("# Opening\nFirst\n![](blank.png)\n# End\nLast")
    res = call(tmp_path, "compose_deck", workspace_id=book.workspace_id, **story.model_dump())
    assert res.renders > 2
    assert any(v.attempts > 1 for v in res.pages[0].trials if v.variant.startswith("bleed-"))
    for choice in res.pages:
        selected = next(t for t in choice.trials if t.variant == choice.selected)
        assert selected.rendered and not selected.rejected and selected.contrast_min >= 3
    assert not list((folder / "slides").iterdir())
