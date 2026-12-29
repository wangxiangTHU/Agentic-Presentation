"""Regression checks independent of candidate labels and random A/B position."""

import pytest
from PIL import Image
from test_atomic import raw

from agentic_presentation.tools import local_clip, planner
from agentic_presentation.tools.atomic import Compose, compose_atomic_slide
from agentic_presentation.tools.review_local import vote
from agentic_presentation.tools.vision import MIN_CONFIDENCE


def test_unchanged_picture_unchanged_score(tmp_path):
    plan = compose_atomic_slide(tmp_path, Compose.model_validate(raw("chart"))).plan
    renamed = plan.model_copy(deep=True)
    for i, frame in enumerate(renamed.canvas.layers):
        new = f"changed{i}"
        if frame.id in renamed.content:
            renamed.content[new] = renamed.content.pop(frame.id)
        frame.id = new
    engine = planner.Engine("off")
    assert planner.intent("chart", Compose.model_validate(raw("chart")).content) == "growth"
    a, b = engine.add("chart", "growth", [(p, None, 1, 5.0, 1, 0) for p in (plan, renamed)])
    assert a == b
    assert a.factors["visual_vote"] == 0


def test_bad_install_is_not_an_inference(monkeypatch, tmp_path):
    monkeypatch.setenv("AUTOLAYOUT_CLIP", str(tmp_path / "empty"))
    assert local_clip.load("auto") is None
    assert local_clip.load("off") is None
    with pytest.raises(ValueError, match="CLIP"):
        local_clip.load("required")


def test_blind_vote_preserves_ambiguity():
    assert vote(0.123, 0.1231)["choice"] == "tie"
    assert vote(0.123, 0.1242)["confidence"] < MIN_CONFIDENCE
    assert vote(0.12, 0.14)["choice"] == "B"
    assert vote(0.14, 0.12)["choice"] == "A"


def test_real_dual_encoder_when_installed():
    model = local_clip.load()
    if not model:
        pytest.skip("No local weights")
    # Reuse the existing non-generated test fixture.
    from pathlib import Path

    path = next(Path("examples").rglob("*.jpg"), None)
    if not path:
        pytest.skip("Fixture not installed")
    with Image.open(path) as pic:
        one = model.measure(pic, "photo")
        two = model.measure(pic, "rows")
    assert one["clip_goal"] != two["clip_goal"]
    assert one["clip_clean"] == two["clip_clean"]


def test_consistency_is_relative_to_the_other_page():
    a = {"title_y": 0.15, "title_x": 0.09, "title_size": 38, "folio_x": 0.8, "folio_y": 0.92}
    b = {**a, "title_y": 0.3, "folio_y": 0.08}
    assert planner.consistency(a, a) == planner.consistency(b, b) == 0
    assert planner.consistency(a, b) == planner.consistency(b, a) > 0


def test_typed_engine_rejects_unmeasured_required_review(tmp_path):
    from test_tools import call

    from agentic_presentation.tools.api import invoke
    from examples.autonomous_deck import BRIEF, material

    pages = material()
    task = call(tmp_path, "create_presentation_workspace", slide_count=len(pages))
    result = invoke(
        tmp_path,
        "design_deck",
        {
            "workspace_id": task.workspace_id,
            "pages": pages,
            "brief": BRIEF,
            "measure_text": False,
            "vision": "required",
        },
    )
    assert not result.ok and "measure_text" in result.error.message
