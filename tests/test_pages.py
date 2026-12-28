import typing

import pytest
from test_tools import call

from agentic_presentation.engines.validation import validate_slide
from agentic_presentation.schemas import PagePlan, Role, SlideElement, SlideIR
from agentic_presentation.tools.api import invoke
from agentic_presentation.tools.layouts import CATALOG, compile_page
from agentic_presentation.tools.workspace import Task


def plan():
    return {
        "slide_id": "intro",
        "title": "Water use",
        "purpose": "Compare",
        "role": "comparison",
        "content": {"left": "2018", "right": "2025"},
        "components": [{"id": "before", "bind": "left"}, {"id": "after", "bind": "right"}],
    }


def test_discovery(tmp_path):
    assert call(tmp_path, "get_design_system").tokens.columns == 12
    assert {c.role for c in call(tmp_path, "query_layouts", semantic="time").layouts} == {
        "timeline",
        "roadmap",
    }
    assert set(CATALOG) == set(typing.get_args(Role))


@pytest.mark.parametrize("aspect", ["16:9", "4:3"])
def test_contracts(aspect):
    for c in CATALOG.values():
        data = plan()
        items = [
            {"id": f"k{i}", "bind": f"k{i}", "kind": "image" if i < c.media_slots else c.kinds[-1]}
            for i in range(c.max_items)
        ]
        data.update(
            role=c.role,
            components=items,
            content={s["id"]: "x.png" if s["kind"] == "image" else "value" for s in items},
        )
        page = compile_page(PagePlan(**data), Task(slide_count=1, aspect=aspect))
        assert validate_slide(page).passed


def test_page(tmp_path):
    key = call(tmp_path, "create_presentation_workspace", slide_count=2).workspace_id
    args = {"workspace_id": key, "position": 1}
    info = call(tmp_path, "put_slide", **args, plan=plan())
    assert call(tmp_path, "inspect_slide", **args) == info
    assert call(tmp_path, "validate_slide", **args).passed
    assert not invoke(tmp_path, "put_slide", dict(args, plan=plan())).ok
    assert not invoke(tmp_path, "put_slide", dict(args, position=2, plan=plan())).ok
    for edits in [
        {"title": " "},
        {"components": []},
        {"content": {"left": "a", "right": "b" * 150}},
        {"components": [{"id": "title", "bind": "left"}, {"id": "after", "bind": "right"}]},
    ]:
        assert not invoke(
            tmp_path, "put_slide", dict(args, expected_revision=info.revision, plan=plan() | edits)
        ).ok
    assert call(tmp_path, "inspect_slide", **args) == info
    missing = call(
        tmp_path,
        "put_slide",
        **args,
        expected_revision=info.revision,
        plan=plan() | {"evidence": [{"source_id": "absent.pdf"}], "source_claim_ids": ["absent"]},
    )
    assert {x.code for x in missing.validation.issues} == {"missing_asset", "unverified_claim"}


def test_geometry():
    el = SlideElement(id="a", type="text", text=" ", x=0, y=0, width=1, height=1)
    page = SlideIR(slide_id="s1", title="x", purpose="test", elements=[el, el])
    page.tokens.font_family = "Absent font family 99889"
    assert {i.code for i in validate_slide(page).issues} == {
        "duplicate_element_id",
        "empty_text",
        "overlap",
        "missing_font",
    }
