from pathlib import Path

import numpy as np
import pytest

from agentic_presentation.auto import load_story
from agentic_presentation.tools import business, encoding
from agentic_presentation.tools.automatic import Trial, inputs, theme_for
from agentic_presentation.tools.planner import judge
from agentic_presentation.tools.press import board, brief, checks, compile

root = Path(__file__).resolve().parents[1] / "samples"


@pytest.mark.parametrize(
    ("mode", "pos", "code", "name", "mark", "alter"),
    [
        ("annual_review", 3, "R2", "bullet", "tick0", "x"),
        ("annual_plan", 4, "P3", "bullet", "amount1", "width"),
        ("annual_review", 4, "R3", "contribution", "part0", "width"),
    ],
)
def test_data_marks(tmp_path, mode, pos, code, name, mark, alter):
    story = (
        load_story(root / "annual.txt", annual_mode=mode)
        if mode != "research"
        else load_story(root / "research.json")
    )
    story.direction = "briefing"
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
    goal = "bridge" if code == "R3" else "variance"
    layers = plan.canvas.layers
    measured, _ = judge(plan, goal, None, "screen", 1, 5, 1, 0, None)
    assert measured["quantitative_encoding"] > 0
    assert (
        encoding.data_support(
            goal,
            [l for l in layers if l.kind == "rect"],
            [l for l in layers if l.kind == "text"],
            values,
        )
        == 1
    )
    f = next(e for e in plan.canvas.layers if e.id == mark)
    setattr(f, alter, getattr(f, alter) + 0.07)
    assert checks.validate(variant, row, plan, values)


def test_offsets():
    assert list(board.diverge([1, -7, 4, 0, -1])) == [(0, 1), (-7, 0), (1, 5), (0, 0), (-8, -7)]
    groups = board.bands(4, 1, 7, 0.15)
    assert groups[0][0] == pytest.approx(1.0)
    assert sum(groups[-1]) == pytest.approx(7.0)
    assert len({round(w, 7) for _, w in groups}) == 1
    with pytest.raises(ValueError):
        board.bands(-1, 1, 4)


def test_business_weights():
    mean, scale, w = business.load()
    assert mean.shape == scale.shape == w.shape == (564,)
    assert np.isfinite(w).all() and (scale > 0).all()
    assert business.predict(mean) == 0.0
    assert business.predict(mean + w * scale) > 0.0


def test_briefing_unlock():
    story = load_story(root / "annual.txt", annual_mode="annual_review")
    story.direction = "briefing"
    key, row = inputs(None, story.pages)[4]
    options = brief.analytical(key, row, "R4", story)
    assert "press-triptych" in options and "press-atlas" in options
    assert not brief.analytical(key, row, "R4", story.model_copy(update={"engine": "classic"}))


def test_legacy_compatibility():
    import json

    from agentic_presentation.tools.preference import WEIGHTS

    assert json.loads(WEIGHTS.read_text(encoding="utf8"))["fit"]["groups"] == 117
    assert "frames" not in json.loads(business.WEIGHTS.read_text(encoding="utf8"))


def test_contextual_repetition():
    from agentic_presentation.tools.planner import Option, transition

    factors = {
        "anchor_x": 0.0,
        "anchor_y": 0.0,
        "title_x": 0.0,
        "title_y": 0.0,
        "title_size": 32.0,
        "folio_y": 0.0,
        "folio_x": 0.0,
        "large_field": 0.32,
    }
    a = Option(78, "argument", factors, (1, 0), "focus")
    b = Option(77, "comparison", factors, (1, 0), "compare")
    c = Option(77, "comparison", dict(factors, large_field=0.1), (1, 0), "compare")
    assert transition(a, b, None, a, False) > transition(a, c, None, a, False)


def test_meeting_context(tmp_path):
    from PIL import Image

    from agentic_presentation.tools.planner import Engine

    story = load_story(root / "annual.txt", annual_mode="annual_plan")
    key, row = inputs(None, story.pages)[2]
    plan = compile.build(
        key,
        row,
        "press-bullet",
        theme_for(tmp_path, story),
        Trial(variant="press-bullet", layout=key),
        3,
        len(story.pages),
        story,
    )
    dark = Image.new("RGB", (50, 50), "#303030")
    options = [(plan, dark, 1, 7, 1, 0)]
    normal = Engine("off").add(key, "growth", options)[0]
    briefed = Engine("off", briefing=True).add(key, "growth", options)[0]
    assert normal.score > briefed.score and briefed.factors["business_vote"] == 0
