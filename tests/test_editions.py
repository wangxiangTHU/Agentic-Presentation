"""Keep typesetting, tokens, geometry and examples independently replaceable."""

from zipfile import ZipFile

import pytest
from pptx import Presentation
from test_tools import call

from agentic_presentation.engines.html import html
from agentic_presentation.engines.pptx import render_presentation
from agentic_presentation.engines.validation import validate_slide
from agentic_presentation.tools.api import invoke
from agentic_presentation.tools.atomic import Compose, compose_atomic_slide
from agentic_presentation.tools.layouts import compile_page
from agentic_presentation.tools.workspace import Task
from examples.atomic_examples import SAMPLES
from examples.night_gallery import PAIRINGS, samples


def test_mixed_directions(tmp_path):
    choices = call(tmp_path, "get_art_directions")
    assert set(choices.palettes) == set(PAIRINGS.values())
    assert set(choices.treatments) == set(PAIRINGS)
    assert len(choices.layouts) == 5
    for treatment in choices.treatments:
        for req in samples(treatment):
            assert req["slide_id"] in choices.layouts
            for theme in choices.palettes.values():
                assert not {"treatment", "layout", "subject"}.intersection(theme.model_dump())
                plan = compose_atomic_slide(tmp_path, Compose(**req, theme=theme)).plan
                assert plan.content["source"] == req["source_note"]
                assert plan.title == req["content"]["title"]
                slide = compile_page(plan, Task(slide_count=1))
                checked = validate_slide(slide, check_font=False)
                assert checked.passed, (treatment, req["slide_id"], checked.issues)
                if "subject" in req:
                    assert (
                        next(f for f in plan.canvas.layers if f.id == "image").subject.model_dump()
                        == req["subject"]
                    )
    assert not list(tmp_path.iterdir())


def test_native_cjk_heading_and_horizontal_fallback(tmp_path):
    _, chart, *_ = samples("folio")
    plan = call(tmp_path, "compose_atomic_slide", theme="consulting", **chart).plan
    slide = compile_page(plan, Task(slide_count=1))
    source = html(slide, None)
    assert "writing-mode:vertical-rl" in source and "letter-spacing:0.125em" in source
    path = render_presentation([slide], tmp_path / "native.pptx")
    with ZipFile(path) as archive:
        xml = archive.read("ppt/slides/slide1.xml")
        assert xml.count(b'vert="eaVert"') == 1 and b' spc="' in xml
    assert plan.title in [s.text for s in Presentation(path).slides[0].shapes if s.has_text_frame]
    chart["content"]["title"] = "夜游 2026"
    mixed = call(tmp_path, "compose_atomic_slide", theme="magazine", **chart).plan
    assert not any(getattr(f, "vertical", False) for f in mixed.canvas.layers)


@pytest.mark.parametrize(
    "issue", ["missing_media", "layout", "newline", "overlong", "unplaced", "subject", "slots"]
)
def test_reject_unrendered_slots(tmp_path, issue):
    cover, chart, *_ = samples("folio")
    if issue == "missing_media":
        cover.pop("placement")
        cover.pop("subject")
        cover["content"].pop("image")
    if issue == "layout":
        cover = {
            "layout": "agenda",
            "slide_id": "agenda",
            "content": SAMPLES["agenda"][1],
            "purpose": "test",
            "treatment": "report",
        }
    if issue == "newline":
        cover["source_note"] = "a\nb"
    if issue == "overlong":
        cover["source_note"] = "a" * 49
    if issue == "unplaced":
        cover.pop("treatment")
    if issue == "subject":
        cover = {**chart, "subject": cover["subject"]}
    if issue == "slots":
        cover["content"]["title"] = "字" * 19
    assert not invoke(tmp_path, "compose_atomic_slide", {**cover, "theme": "stage"}).ok
