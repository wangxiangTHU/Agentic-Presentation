"""Host-controlled composition, auditable repairs, safe patches and mixed workspaces."""

from pathlib import Path

import pytest
from PIL import Image
from pptx import Presentation
from test_pages import plan as template
from test_tools import call

from agentic_presentation.engines.pptx import render_presentation
from agentic_presentation.schemas import PagePlan
from agentic_presentation.tools.api import invoke
from agentic_presentation.tools.layouts import compile_page
from agentic_presentation.tools.workspace import Task, browser_path
from examples.art_direction import drafts
from examples.warehouse import plans


def story():
    return {
        "slide_id": "custom",
        "role": "statement",
        "title": "Dispatch",
        "purpose": "Trial",
        "content": {"body": "Shift one"},
        "canvas": {
            "x_guides": [0.6],
            "layers": [
                {
                    "kind": "rect",
                    "id": "paper",
                    "x": 0,
                    "y": 0,
                    "width": 5,
                    "height": 7.5,
                    "fill": "#0B2030",
                },
                {
                    "kind": "text",
                    "id": "title",
                    "over": ["paper"],
                    "x": 0.6,
                    "y": 0.5,
                    "width": 4,
                    "height": 1,
                    "size": 23,
                },
                {
                    "kind": "text",
                    "id": "body",
                    "x": 0.64,
                    "y": 2,
                    "width": 4,
                    "height": 0.2,
                    "over": ["paper"],
                    "size": 19,
                    "grow": True,
                },
            ],
        },
    }


def setup(tmp_path, n=1):
    return {
        "workspace_id": call(tmp_path, "create_presentation_workspace", slide_count=n).workspace_id
    }


def proof(tmp_path, args, plan, repair=True, measure=False):
    return call(
        tmp_path, "preflight_canvas", **args, plans=[plan], repair=repair, measure_text=measure
    )


def test_canvas_repair_is_nonwriting_idempotent_and_preserves_text(tmp_path):
    args = setup(tmp_path)
    p = story()
    assert not proof(tmp_path, args, p, False).ready
    report = proof(tmp_path, args, p)
    assert report.ready and not report.measured
    assert not list((tmp_path / args["workspace_id"] / "slides").iterdir())
    page = report.pages[0]
    assert page.plan.content == p["content"]
    assert {(c.id, c.field) for c in page.changes} == {("body", "height"), ("body", "x")}
    assert not proof(tmp_path, args, page.plan.model_dump()).pages[0].changes
    saved = call(tmp_path, "put_slide", **args, position=1, plan=page.plan.model_dump())
    assert saved.slide.elements[1].color == "#FFFFFF"
    assert saved.slide.elements[-1].x == 0.6
    assert saved.validation.passed


def test_collisions_and_mixed_deck_do_not_erase_the_design(tmp_path):
    args = setup(tmp_path, 2)
    custom = proof(tmp_path, args, story()).pages[0].plan.model_dump()
    mixed = call(tmp_path, "allocate_deck_layouts", **args, plans=[custom, template()])
    assert mixed.ready and mixed.pages[0].pinned and mixed.pages[0].selected is None
    assert mixed.pages[1].selected
    custom["canvas"]["layers"][-1]["y"] = 0.5
    assert not proof(tmp_path, args, custom).ready
    assert not invoke(tmp_path, "put_slide", dict(**args, position=1, plan=custom)).ok
    custom["canvas"]["layers"][-1]["over"].append("title")
    assert not invoke(tmp_path, "query_layouts", {"plan": custom}).ok


def test_layer_and_text_edits_require_live_revision(tmp_path):
    args = setup(tmp_path)
    p = proof(tmp_path, args, story()).pages[0].plan.model_dump()
    a = call(tmp_path, "put_slide", **args, position=1, plan=p)
    patch = dict(**args, position=1, element_id="body", expected_revision=a.revision)
    b = call(tmp_path, "apply_slide_patch", **patch, value="Shift two")
    assert a.slide.plan.canvas == b.slide.plan.canvas
    layer = p["canvas"]["layers"][-1] | {"y": 3, "bold": True}
    assert not invoke(tmp_path, "apply_slide_patch", patch | {"layer": layer}).ok
    patch["expected_revision"] = b.revision
    c = call(tmp_path, "apply_slide_patch", **patch, layer=layer)
    assert c.slide.elements[-1].y == 3 and c.slide.elements[-1].text == "Shift two"
    patch["expected_revision"] = c.revision
    assert not invoke(tmp_path, "apply_slide_patch", patch | {"layer": layer | {"y": 0.5}}).ok
    assert call(tmp_path, "inspect_slide", **args, position=1).revision == c.revision


@pytest.mark.parametrize("axis", ["x", "y"])
def test_subject_bounds_and_impossible_crop(tmp_path, axis):
    args = setup(tmp_path)
    path = tmp_path / args["workspace_id"] / "assets" / "a.png"
    Image.new("RGB", (400, 100) if axis == "x" else (100, 400), "teal").save(path)
    p = story()
    p["content"]["img"] = "a.png"
    subject = {"left": 0.78, "right": 0.99, "top": 0.78, "bottom": 0.99}
    layer = {
        "id": "img",
        "kind": "image",
        "fit": "cover",
        "subject": subject,
        "x": 6,
        "y": 1,
        "width": 4,
        "height": 4,
    }
    p["canvas"]["layers"].append(layer)
    assert not proof(tmp_path, args, p, False).ready
    r = proof(tmp_path, args, p)
    assert r.ready and r.pages[0].image_fit == {"img": 0.25}
    assert getattr(r.pages[0].plan.canvas.layers[-1], "focus_" + axis) > 0.95
    layer["locked"] = True
    assert not proof(tmp_path, args, p).ready
    layer["locked"] = False
    subject.update(left=0, top=0)
    assert not proof(tmp_path, args, p).ready
    layer["fit"] = "contain"
    assert proof(tmp_path, args, p).ready


def test_canvas_validation_and_budget(tmp_path):
    p = story()
    for i in range(8):
        key = f"p{i}"
        p["content"][key] = "test"
        p["canvas"]["layers"].append(
            {"id": key, "kind": "text", "size": 12, "x": 6, "y": i * 0.8, "width": 3, "height": 0.6}
        )
    assert len(PagePlan(**p).content) > 6
    for bad in [
        p | {"layout_id": "rail"},
        p | {"components": [{"id": "a", "bind": "a"}]},
        p | {"content": p["content"] | {"lost": "value"}},
    ]:
        assert not invoke(tmp_path, "query_layouts", {"plan": bad}).ok
    p["canvas"]["layers"][-1]["color"] = "red;display:none"
    assert not invoke(tmp_path, "query_layouts", {"plan": p}).ok


def test_mixed_locks_and_font_floor(tmp_path):
    args = setup(tmp_path)
    p = story()
    layer = p["canvas"]["layers"][-1]
    layer.update(size=30, min_size=14, grow=False, height=0.42)
    result = proof(tmp_path, args, p)
    assert result.ready and 14 <= result.pages[0].plan.canvas.layers[-1].size < 30
    layer["min_size"] = 26
    assert not proof(tmp_path, args, p).ready
    layer.update(grow=True, locked=True)
    assert not proof(tmp_path, args, p).ready


def test_identical_story_and_editable_bars(tmp_path):
    for free, regular in zip(drafts(), plans(), strict=True):
        assert (free["title"], free["content"]) == (regular["title"], regular["content"])
    page = compile_page(PagePlan(**drafts()[1]), Task(slide_count=1))
    target = render_presentation([page], tmp_path / "bar.pptx")
    slide = Presentation(target).slides[0]
    shapes = {s.name: s for s in slide.shapes}
    assert shapes["queue.value"].text == "28"
    assert shapes["queue"].width == pytest.approx(7 * shapes["pack"].width, abs=8)


def test_chrome_and_stale_preview(tmp_path):
    if not browser_path():
        pytest.skip("Chromium unavailable")
    args = setup(tmp_path)
    report = proof(tmp_path, args, story(), measure=True)
    assert report.measured and report.ready
    saved = call(tmp_path, "put_slide", **args, position=1, plan=report.pages[0].plan.model_dump())
    preview = call(tmp_path, "render_slide", **args, position=1)
    assert Path(preview.images[0]).is_file() and not preview.overflow
    call(
        tmp_path,
        "apply_slide_patch",
        **args,
        position=1,
        expected_revision=saved.revision,
        element_id="body",
        value="Shift two",
    )
    assert not call(tmp_path, "get_task_status", **args).slide_evidence


def test_locked_objects_and_contrast(tmp_path):
    args = setup(tmp_path)
    p = story()
    p["canvas"]["layers"][-1].update(locked=True, height=1, color="#0B2030")
    checked = proof(tmp_path, args, p)
    assert checked.ready and any("low contrast" in w for w in checked.pages[0].warnings)
    assert not checked.pages[0].changes


def test_browser_balance_preserves_copy_and_stays_inside_frame(tmp_path):
    if not browser_path():
        pytest.skip("Chromium unavailable")
    args = setup(tmp_path)
    p = story()
    p["content"]["body"] = "First trial. Next trial."
    p["canvas"]["layers"][-1].update(
        width=2.3, height=1.6, size=18, min_size=16, balance=True, keep_together=["Next trial"]
    )
    checked = proof(tmp_path, args, p, measure=True)
    assert checked.ready
    frame = checked.pages[0].plan.canvas.layers[-1]
    assert checked.pages[0].plan.content == p["content"]
    assert frame.width <= 2.3 and 16 <= frame.size <= 18
    assert (
        not proof(tmp_path, args, checked.pages[0].plan.model_dump(), False, True).pages[0].blockers
    )


def test_undeclared_image_text_collision_and_invalid_assets(tmp_path):
    args = setup(tmp_path)
    p = story()
    p["content"]["media"] = "item.jpg"
    p["canvas"]["layers"].insert(
        0, {"id": "media", "kind": "image", "x": 5, "y": 0, "width": 5, "height": 6}
    )
    missing = proof(tmp_path, args, p)
    assert not missing.ready
    p["content"]["media"] = "../item.jpg"
    assert not invoke(tmp_path, "preflight_canvas", dict(**args, plans=[p], measure_text=False)).ok
    p["content"]["media"] = "item.jpg"
    Image.new("RGB", (120, 90), "brown").save(
        tmp_path / args["workspace_id"] / "assets" / "item.jpg"
    )
    p["canvas"]["layers"][2].update(x=5.2)
    assert not proof(tmp_path, args, p).ready
    p["canvas"]["layers"][2].update(over=["media"])
    checked = proof(tmp_path, args, p)
    assert checked.ready and any("photo" in w for w in checked.pages[0].warnings)
