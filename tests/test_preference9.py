import json
from pathlib import Path

import pytest

from agentic_presentation.auto import load_story
from agentic_presentation.tools.automatic import Trial, inputs, theme_for
from agentic_presentation.tools.planner import Engine
from agentic_presentation.tools.preference import WEIGHTS
from agentic_presentation.tools.press import brief, checks, compile, flow

root = Path(__file__).resolve().parents[1] / "samples"


@pytest.mark.parametrize(
    ("mode", "pos", "code", "name", "mark", "alter"),
    [
        ("annual_plan", 6, "P5", "tiles", "tile0", "height"),
        ("annual_review", 6, "R5", "flow", "out0", "height"),
        ("annual_plan", 3, "P1", "paired", "end1", "x"),
        ("research", 3, None, "range", "median2", "x"),
    ],
)
def test_data_marks(tmp_path, mode, pos, code, name, mark, alter):
    story = (
        load_story(root / "annual.txt", annual_mode=mode)
        if mode != "research"
        else load_story(root / "research.json")
    )
    story.direction = "auto"
    key, row = inputs(None, story.pages)[pos - 1]
    variant = "press-" + name
    assert variant in brief.analytical(key, row, code, story)
    assert not brief.analytical(key, row, code, story.model_copy(update={"engine": "classic"}))
    rec = Trial(variant=variant, layout=key)
    plan = compile.build(
        key, row, variant, theme_for(tmp_path, story), rec, pos, len(story.pages), story
    )
    values = {"title": plan.title, **plan.content}
    assert not checks.validate(variant, row, plan, values)
    f = next(e for e in plan.canvas.layers if e.id == mark)
    setattr(f, alter, getattr(f, alter) + 0.07)
    assert checks.validate(variant, row, plan, values)


def test_area_conservation_and_links():
    data = [13, 9, 7, 18, 5]
    rect = flow.treemap(data, 0, 0, 4, 6)
    for i, (x, y, w, h) in rect.items():
        assert w * h == pytest.approx(24 * data[i] / sum(data))
        for j, (u, v, a, b) in rect.items():
            if i == j:
                continue
            assert min(x + w, u + a) - max(x, u) < 1e-8 or min(y + h, v + b) - max(y, v) < 1e-8
    strips = list(flow.links(data, 1, 6, 0.25))
    assert sum(t[-1] for t in strips) == pytest.approx(5)
    with pytest.raises(ValueError):
        flow.treemap([2, -1], 0, 0, 5, 1)


def test_learned_preferences_only_from_actual_render():
    record = json.loads(WEIGHTS.read_text(encoding="utf8"))["fit"]
    assert record["groups"] == 117
    assert sum(t for t, _ in record["folds"]) == record["held_out"]["pairs"] == 841
    assert Engine("off").model is None
