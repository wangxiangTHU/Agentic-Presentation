from pathlib import Path

import pytest
from PIL import Image
from pydantic import ValidationError
from test_tools import call

from agentic_presentation.schemas import BridgeValue, PagePlan
from agentic_presentation.tools.api import invoke
from agentic_presentation.tools.direction import Brief, recommend_design
from agentic_presentation.tools.layouts import compile_page
from agentic_presentation.tools.scenarios import SCENARIOS
from agentic_presentation.tools.workspace import Task, browser_path


def test_library_and_routing(tmp_path):
    book = call(tmp_path, "design_library")
    assert len(book.industries) == 13 and len(book.styles) == 8 and len(book.relationships) == 8
    assert {"annual_review", "annual_plan"} <= set(book.purposes)
    assert len(book.purposes) == 12 and len(book.audiences) == 6
    assert "logistics" in call(tmp_path, "design_library", keyword="时间戳").industries
    assert set(SCENARIOS) == set(book.industries) - {"general"}
    for sector, scenarios in SCENARIOS.items():
        assert set(scenarios) == set(book.purposes)
        assert len({a.key_page for a in scenarios.values()}) == 6
        for name in scenarios:
            guide = recommend_design(
                tmp_path,
                Brief(industry=sector, purpose=name, audience="leaders", relationship="ranking"),
            )
            assert guide.key_page == scenarios[name].key_page
            assert len({option.key for option in guide.options}) == 3
            assert guide.design.tokens == guide.visual.tokens
    request = {
        "purpose": "客户提案与投标",
        "audience": "clients",
        "relationship": "scenario",
        "image_count": 2,
    }
    tech = call(tmp_path, "recommend_design", industry="software", **request)
    built = call(tmp_path, "recommend_design", industry="建筑与空间", **request)
    assert tech.options[0].key == "technical" and built.options[0].key == "minimal"
    assert tech.evidence != built.evidence and tech.key_page != built.key_page
    assert not invoke(tmp_path, "recommend_design", {**request, "style": "unknown"}).ok
    assert not list(tmp_path.iterdir())


def test_preserve_manual_choice_and_missing_data(tmp_path):
    base = {
        "purpose": "review",
        "industry": "finance",
        "audience": "leaders",
        "relationship": "change",
    }
    a = call(
        tmp_path,
        "recommend_design",
        **base,
        style="电影宽幅",
        evidence_complete=False,
        image_count=0,
    )
    assert a.options[0].key == "cinema" and a.figure_action == a.figure.fallback == a.key_page
    assert any("没有可用照片" in w for w in a.cautions)
    b = call(tmp_path, "recommend_design", **base, evidence_complete=True, medium="stage")
    assert b.figure_action == "瀑布图" and b.figure.executable == "bridge"
    assert b.design.tokens.body_size >= 22
    call(tmp_path, "create_presentation_workspace", slide_count=1, design=b.design.model_dump())
    c = call(tmp_path, "recommend_design", **{**base, "relationship": "scenario"}, image_count=0)
    assert c.figure_action == c.figure.fallback and c.visual.name not in ("电影宽幅", "杂志叙事")


TOTAL = {
    "start": 25,
    "start_label": "Plan",
    "end_label": "Actual",
    "expected_end": 20,
    "unit": "h",
    "steps": [
        {"label": "Offset", "delta": 5},
        {"label": "Hold", "delta": 0},
        {"label": "Gain", "delta": -10},
    ],
}


def test_editable_bridge_and_boundaries(tmp_path):
    plan = PagePlan(
        slide_id="sample",
        title="Units",
        purpose="Difference",
        role="chart",
        canvas={
            "layers": [
                {
                    "kind": "text",
                    "id": "title",
                    "size": 30,
                    "x": 1,
                    "y": 0,
                    "width": 8,
                    "height": 1,
                },
                {"kind": "bridge", "id": "total", "x": 1, "y": 2, "width": 10, "height": 4},
            ]
        },
        content={"total": TOTAL},
    )
    slide = compile_page(plan, Task(slide_count=1))
    marks = {el.id: el for el in slide.elements}
    assert marks["total.4.metric"].text == "20h" and marks["total.3.metric"].text == "-10h"
    assert "total.2.bar" not in marks
    assert marks["total.1.bar"].height * 2 == pytest.approx(marks["total.3.bar"].height)
    assert marks["total.3.bar"].y == pytest.approx(marks["total.1.bar"].y)
    spec = call(tmp_path, "create_presentation_workspace", slide_count=1)
    page = {"workspace_id": spec.workspace_id, "position": 1}
    rev = call(tmp_path, "put_slide", **page, plan=plan.model_dump()).revision
    edited = call(
        tmp_path,
        "apply_slide_patch",
        **page,
        expected_revision=rev,
        element_id="total",
        value={**TOTAL, "start": 27, "expected_end": 22},
    )
    assert edited.revision != rev and edited.slide.plan.content["total"].expected_end == 22
    with pytest.raises(ValidationError):
        PagePlan.model_validate({**plan.model_dump(), "content": {"total": "27"}})
    with pytest.raises(ValidationError):
        PagePlan.model_validate({**plan.model_dump(), "canvas": None})


@pytest.mark.parametrize(
    "changes",
    [
        {"expected_end": 99},
        {"start": False},
        {"steps": []},
        {"steps": [{"label": "Cost", "delta": -27}, {"label": "Income", "delta": 22}]},
        {"steps": [{"label": "Rounded", "delta": -5.1}]},
        {"start": 0, "steps": [{"label": "Zero", "delta": 0}], "expected_end": 0},
    ],
)
def test_inconsistent_bridge(changes):
    with pytest.raises(ValidationError):
        BridgeValue.model_validate({**TOTAL, **changes})


@pytest.mark.skipif(browser_path() is None, reason="Chrome required")
def test_pixels_revision_and_locked_frame(tmp_path):
    env = call(tmp_path, "create_presentation_workspace", slide_count=1)
    Image.new("RGB", (300, 200), "#121212").save(Path(env.path) / "assets" / "dark.png")
    page = {"workspace_id": env.workspace_id, "position": 1}
    title = {
        "kind": "text",
        "id": "title",
        "size": 32,
        "x": 1,
        "y": 1,
        "width": 6,
        "height": 1,
        "over": ["media"],
        "color": "#121212",
    }
    plan = {
        "title": "Hidden",
        "slide_id": "s",
        "purpose": "Readability",
        "role": "cover",
        "content": {"media": "dark.png", "body": "Locked"},
        "canvas": {
            "layers": [
                {
                    "kind": "image",
                    "id": "media",
                    "x": 0,
                    "y": 0,
                    "width": 9,
                    "height": 6,
                    "fit": "cover",
                },
                title,
                {**title, "id": "body", "y": 3, "locked": True},
            ]
        },
    }
    original = call(tmp_path, "put_slide", **page, plan=plan)
    token = call(tmp_path, "render_slide", **page).evidence_ids[0]
    check = call(
        tmp_path, "analyze_render", **page, evidence_id=token, repair=True, opening_style="poster"
    )
    assert check.changes == ["title"] and check.before[0].p10 == 1 and check.after[0].p10 > 4.5
    assert check.after[1].weak and len(check.warnings) == 2
    assert 0.52 < check.image_fraction < 0.54  # text covers part of the 9 x 6 image
    assert len(check.images) == 2 and check.plan.content == original.slide.plan.content
    assert call(tmp_path, "inspect_slide", **page).revision == original.revision
    call(
        tmp_path,
        "put_slide",
        **page,
        expected_revision=check.revision,
        plan=check.plan.model_dump(),
    )
    assert not invoke(tmp_path, "analyze_render", {**page, "evidence_id": token}).ok
    assert not call(tmp_path, "get_task_status", workspace_id=env.workspace_id).reviews
