import pytest
from pptx import Presentation
from test_tools import call

from agentic_presentation.engines.pptx import render_presentation
from agentic_presentation.tools.api import invoke


def chart():
    return {
        "role": "chart",
        "purpose": "Compare durations",
        "slide_id": "delay",
        "title": "Hours",
        "content": {"a": {"label": "Pick", "value": 12}, "b": {"label": "Pack", "value": 6}},
        "components": [{"id": name, "bind": name, "kind": "bar"} for name in ("a", "b")],
    }


def test_editable_bars(tmp_path):
    layouts = call(tmp_path, "query_layouts", role="chart").layouts
    assert any(c.flow == "bars" for c in layouts)
    task = call(tmp_path, "create_presentation_workspace", slide_count=1)
    args = {"workspace_id": task.workspace_id, "position": 1}
    page = call(tmp_path, "put_slide", **args, plan=chart())
    assert page.validation.passed
    elements = {el.id: el for el in page.slide.elements}
    assert elements["a"].width == 2 * elements["b"].width
    revised = call(
        tmp_path,
        "apply_slide_patch",
        **args,
        expected_revision=page.revision,
        element_id="b",
        value={"label": "Pack", "value": 3},
    )
    path = render_presentation([revised.slide], tmp_path / "chart.pptx")
    shapes = {shape.name: shape for shape in Presentation(path).slides[0].shapes}
    assert shapes["a"].width == pytest.approx(4 * shapes["b"].width, abs=4)
    assert shapes["b.value"].text == "3" and shapes["b.label"].text == "Pack"


@pytest.mark.parametrize("bad", [-3, True, "6", None])
def test_no_invalid_bars(tmp_path, bad):
    key = call(tmp_path, "create_presentation_workspace", slide_count=1).workspace_id
    plan = chart()
    plan["content"]["a"]["value"] = bad
    assert not invoke(tmp_path, "put_slide", {"workspace_id": key, "position": 1, "plan": plan}).ok
