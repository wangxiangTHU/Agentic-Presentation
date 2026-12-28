"""Keep content shape, component geometry and colors independently replaceable."""

from collections import Counter
from copy import deepcopy

import pytest
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from test_tools import call

from agentic_presentation.engines.html import html
from agentic_presentation.engines.pptx import render_presentation
from agentic_presentation.engines.validation import validate_slide
from agentic_presentation.tools.api import invoke
from agentic_presentation.tools.atomic import COMPONENTS, Compose, compose_atomic_slide
from agentic_presentation.tools.atomic_catalog import LAYOUTS, Lookup, find_atomic_layouts
from agentic_presentation.tools.atomic_themes import palettes
from agentic_presentation.tools.layouts import compile_page
from agentic_presentation.tools.workspace import Task
from examples.atomic_examples import SAMPLES


def raw(key, theme="tech"):
    tag, content = SAMPLES[key]
    return {
        "slide_id": key,
        "purpose": "Proof",
        "content": deepcopy(content),
        "tags": [tag],
        "theme": theme,
    }


def test_assets_are_independent_and_searchable(tmp_path):
    themes = call(tmp_path, "get_theme_tokens").themes
    book = call(tmp_path, "find_atomic_layouts", limit=15)
    assert len(themes) == 4 and len(book.candidates) == 15
    assert set(COMPONENTS) == set(LAYOUTS) == set(SAMPLES)
    assert Counter(item.group for item in book.candidates) == {
        "structure": 4,
        "story": 4,
        "logic": 3,
        "data": 4,
    }
    assert all(
        not {"layout", "role", "image", "geometry", "tags", "photo_share", "slide_id"}.intersection(
            t.model_dump()
        )
        for t in themes.values()
    )
    found = call(tmp_path, "find_atomic_layouts", group="story", tags=["并列"])
    assert [v.key for v in found.candidates] == ["cards"]
    assert found.candidates[0].slots["items[].heading"].max_chars == 10
    assert found.candidates[0].slots["items[].body"].max_chars == 40
    assert not list(tmp_path.iterdir())


def test_all_60_layouts_preserve_content_and_use_theme(tmp_path):
    for key, (tag, content) in SAMPLES.items():
        selected = find_atomic_layouts(tmp_path, Lookup(content=content, tags=[tag]))
        assert [c.key for c in selected.candidates] == [key]
        baseline = None
        for name, t in palettes().items():
            page = compose_atomic_slide(tmp_path, Compose(**raw(key, name)))
            assert key == page.layout
            plan = page.plan
            assert plan.title == content["title"]
            assert baseline is None or baseline == plan.content
            baseline = plan.content
            slide = compile_page(plan, Task(slide_count=1))
            assert validate_slide(slide, check_font=False).passed
            assert slide.tokens.background == (t.accent if key == "divider" else t.background)
            assert next(e for e in slide.elements if e.id == "title").font_family == t.title_font
            assert all(el.font_size >= 13 for el in slide.elements if el.type == "text")
    assert not list(tmp_path.iterdir())


def test_issue_paths_and_no_truncation(tmp_path):
    args = raw("cards")
    args["layout"] = "cards"
    second = args["content"]["items"][1]
    second.update(heading="字" * 10, body="段" * 40)
    p = call(tmp_path, "compose_atomic_slide", **args)
    assert p.plan.content["b1"] == second["body"]
    second["heading"] += "超"
    second["body"] += "限"
    findings = call(tmp_path, "find_atomic_layouts", layout="cards", content=args["content"])
    assert not findings.candidates
    assert {(e.path, e.actual, e.limit) for e in findings.rejected["cards"]} == {
        ("items[1].heading", 11, 10),
        ("items[1].body", 41, 40),
    }
    assert not invoke(tmp_path, "compose_atomic_slide", args).ok


def test_ties_require_intent(tmp_path):
    args = raw("cards")
    args["content"]["items"] = [{"heading": s, "body": "Explanation"} for s in ("A", "B", "C")]
    args.pop("tags")
    x = call(tmp_path, "find_atomic_layouts", content=args["content"])
    assert {c.key for c in x.candidates} == {"cards", "steps"}
    assert not invoke(tmp_path, "compose_atomic_slide", args).ok
    assert call(tmp_path, "compose_atomic_slide", **args, tags=["流程"]).layout == "steps"
    assert call(tmp_path, "compose_atomic_slide", **args, tags=["并列"]).layout == "cards"
    args["content"]["subtitle"] = "Claim"
    assert call(tmp_path, "compose_atomic_slide", **args).layout == "focus"
    assert not invoke(tmp_path, "compose_atomic_slide", {**args, "layout": "cards"}).ok


@pytest.mark.parametrize(
    "key,field,change",
    [
        ("agenda", "items", []),
        ("cover", "image", "../photo.jpg"),
        ("split", "image", "not-a-photo.pdf"),
        ("quote", "subtitle", "Two\nlines"),
        ("divider", "number", "1234"),
        ("matrix", "axes", {"columns": ["长" * 9, "B"], "rows": ["A", "B"]}),
        (
            "table",
            "table",
            {"headers": ["A", "B", "C"], "rows": [["1", "2"], ["2", "3"]], "highlight_row": 1},
        ),
        (
            "table",
            "table",
            {
                "headers": ["A", "B", "C"],
                "rows": [["1", "2", "3"], ["2", "3", "4"]],
                "highlight_row": 3,
            },
        ),
        (
            "table",
            "table",
            {
                "headers": ["A", "B", "C"],
                "rows": [["字" * 10, "2", "3"], ["2", "3", "4"]],
                "highlight_row": 1,
            },
        ),
        ("kpi", "items", [{"heading": "Average", "value": "5"}]),
    ],
)
def test_invalid_payloads(tmp_path, key, field, change):
    args = raw(key)
    args["content"][field] = change
    assert not invoke(tmp_path, "compose_atomic_slide", {**args, "layout": key}).ok


def test_chart_order_units_and_shared_scale(tmp_path):
    args = raw("dual")
    page = call(tmp_path, "compose_atomic_slide", **args)
    slide = compile_page(page.plan, Task(slide_count=1))
    shapes = {e.id: e for e in slide.elements}
    assert shapes["bar0_0"].width / shapes["bar1_0"].width == pytest.approx(28 / 8)
    assert shapes["bar0_1"].width == pytest.approx(shapes["bar1_1"].width)
    points = args["content"]["charts"][1]["points"]
    points.reverse()
    assert not invoke(tmp_path, "compose_atomic_slide", args).ok
    points.reverse()
    points[0]["value"] = -1
    assert not invoke(tmp_path, "compose_atomic_slide", args).ok
    points[0]["value"] = 0
    args["content"].pop("unit")
    assert not invoke(tmp_path, "compose_atomic_slide", args).ok


def test_custom_image_placement_and_balanced_display(tmp_path):
    from agentic_presentation.tools.composition import line_count

    request = raw("split")
    request["placement"] = {"fit": "cover", "focus_x": 0.8}
    slide = call(tmp_path, "compose_atomic_slide", **request)
    assert next(l for l in slide.plan.canvas.layers if l.kind == "image").focus_x == 0.8
    assert not invoke(
        tmp_path, "compose_atomic_slide", {**raw("quote"), "placement": {"fit": "contain"}}
    ).ok
    for name in palettes():
        for key in ("cover", "quote", "split"):
            plan = compose_atomic_slide(tmp_path, Compose(**raw(key, name))).plan
            layer = next(l for l in plan.canvas.layers if l.id == "title")
            assert line_count(plan.title, layer.width, layer.size) == 1


def test_custom_tokens_and_round_trip(tmp_path):
    t = palettes()["tech"].model_dump()
    t.update(accent="#663300", radius=0.09)
    args = raw("cards", t)
    plan = call(tmp_path, "compose_atomic_slide", **args).plan
    slide = compile_page(plan, Task(slide_count=1))
    assert "#663300" in html(slide, None) and "border-radius:0.09in" in html(slide, None)
    path = render_presentation([slide], tmp_path / "cards.pptx")
    panel = next(s for s in Presentation(path).slides[0].shapes if s.name == "panel0")
    assert panel.auto_shape_type == MSO_SHAPE.ROUNDED_RECTANGLE and panel.adjustments[0] > 0
