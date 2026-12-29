from pathlib import Path

import pytest

from agentic_presentation.auto import load_story
from agentic_presentation.tools import page_preference
from agentic_presentation.tools.automatic import Trial, inputs, theme_for
from agentic_presentation.tools.design_checks import core, shared_axes
from agentic_presentation.tools.planner import judge
from agentic_presentation.tools.press import brief, checks, compile, feature

sample = Path(__file__).resolve().parents[1] / "samples" / "annual.txt"


def test_anchors():
    assert feature.columns([-4, 0, 6], 1, 6) == (4, [(4, 2), (4, 0), (1, 3)])
    assert feature.columns([-3, -5], 1, 6)[0] == 1
    assert feature.columns([3, 5], 1, 6)[0] == 6
    with pytest.raises(ValueError):
        feature.columns([0, 0], 1, 6)
    with pytest.raises(ValueError):
        list(feature.sectors([-1, 2]))
    assert list(feature.sectors([1, 3])) == [(-0.25, 0), (0, 0.75)]
    assert feature.stations(3, 1, 7) == [2, 4, 6]
    assert len({r["url"] for r in page_preference.examples()}) == 12


@pytest.mark.parametrize(
    "code,name,mark",
    [
        ("R1", "overture", None),
        ("R2", "pulse", "delta0"),
        ("R4", "fan", None),
        ("R5", "orbit", "sector0"),
        ("R6", "decision", None),
        ("P7", "milestones", "station1"),
    ],
)
def test_feature(tmp_path, code, name, mark):
    plan_mode = code[0] == "P"
    story = load_story(sample, annual_mode="annual_plan" if plan_mode else "annual_review")
    story.direction = "annual" if plan_mode else "briefing"
    i = int(code[-1])
    key, row = inputs(None, story.pages)[i]
    variant = "press-" + name
    assert variant in brief.analytical(key, row, code, story)
    assert not brief.analytical(key, row, code, story.model_copy(update={"engine": "classic"}))
    plan = compile.build(
        key,
        row,
        variant,
        theme_for(tmp_path, story),
        Trial(variant=variant, layout=key),
        i + 1,
        len(story.pages),
        story,
    )
    values = {"title": plan.title, **plan.content}
    assert not core(row, code, variant, values)
    assert not checks.validate(variant, row, plan, values)
    role = brief.Brief.read(key, row, None, story, code).intent
    factors, _ = judge(plan, role, None, "screen", 1, 6, 1, 0, None, row.source_note)
    assert factors["type_floor"]
    if name == "fan":
        assert factors["aligned_peers"] and not factors["grid_reading"]
    if mark:
        if name != "milestones":
            assert factors["quantitative_encoding"] > 0
        if name == "pulse":
            assert factors["signed_columns"]
            assert checks.validate(variant, row, plan, {**values, "diff1": "9999"})
            nodes = {
                r.id: {"rows": [{"x": r.x * 96, "r": (r.x + r.width) * 96, "y": r.y * 96}]}
                for r in plan.canvas.layers
            }
            assert shared_axes(row.content, variant, nodes, plan)
            nodes["diff1"]["rows"][0]["x"] += 14
            assert not shared_axes(row.content, variant, nodes, plan)
            del nodes["v1_1"]
            assert not shared_axes(row.content, variant, nodes, plan)
        if name == "orbit":
            ids = [x.id for x in plan.canvas.layers]
            assert max(ids.index("sector0"), ids.index("sector1")) < ids.index("cap")
            assert checks.validate(variant, row, plan, {**values, "pct0": "0%"})
        part = next(x for x in plan.canvas.layers if x.id == mark)
        part.width += 0.05
        assert checks.validate(variant, row, plan, values)
