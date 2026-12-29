from pathlib import Path

import numpy as np
import pytest

from agentic_presentation.auto import load_story
from agentic_presentation.tools import consensus
from agentic_presentation.tools.automatic import Trial, inputs, theme_for
from agentic_presentation.tools.design_checks import core
from agentic_presentation.tools.planner import judge
from agentic_presentation.tools.press import brief, checks, compile, meeting

sample = Path(__file__).resolve().parents[1] / "samples" / "annual.txt"


def test_ranges():
    assert meeting.interval(4, 1, 0.1, 0.4) == pytest.approx((1.1, 2.5))
    assert meeting.interval(1, 1, 0.2, 0.2)[1] == 0
    assert list(meeting.expand([2, 1, 1])) == [(0, 0.5), (0.5, 0.75), (0.75, 1.0)]
    with pytest.raises(ValueError):
        list(meeting.expand([1, -1]))


def test_resampling():
    mu, sd, w = consensus.load()
    assert np.array_equal(np.asarray(consensus.assess(mu)["_members"]), np.zeros(31))
    assert consensus.assess(mu + sd * w.mean(0))["business_value"] > 0
    a = [0.9] * 24 + [-0.5] * 7
    assert consensus.margin(a) == 0
    a[-1] = 0.6
    assert consensus.margin(a) == 0.6
    assert consensus.margin(-np.asarray(a)) == -0.6
    assert consensus.margin([0.05] * 31) == 0
    rows = [{"_members": a}, {"_members": [0] * 31}]
    consensus.votes(rows, True)
    assert rows[0]["business_vote"] == -rows[1]["business_vote"] > 0
    assert rows[1]["business_support"] == 25
    assert all("_members" not in r for r in rows)
    consensus.votes(rows, False)
    assert not any(r["business_vote"] for r in rows)


@pytest.mark.parametrize(
    ("code", "name", "mark"),
    [
        ("R1", "digest", ""),
        ("R2", "variance", "variance1"),
        ("R3", "balance", "variance0"),
        ("R4", "register", ""),
        ("R5", "splitbar", "share0"),
        ("R6", "mandate", ""),
        ("R1", "digest-tint", ""),
        ("R2", "variance-tint", "variance1"),
        ("R3", "balance-tint", "variance0"),
        ("R4", "register-tint", ""),
        ("R6", "mandate-tint", ""),
        ("P5", "budget", "portion1"),
    ],
)
def test_meeting(tmp_path, code, name, mark):
    plan_mode = code[0] == "P"
    story = load_story(sample, annual_mode="annual_plan" if plan_mode else "annual_review")
    story.direction = "annual" if plan_mode else "briefing"
    i = int(code[-1])
    key, row = inputs(None, story.pages)[i]
    variant = "press-" + name
    assert variant in brief.analytical(key, row, code, story)
    if not plan_mode:
        assert variant not in brief.analytical(
            key, row, code, story.model_copy(update={"direction": "annual"})
        )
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
    if name == "budget":
        assert "total" not in values
        assert checks.validate(variant, row, plan, {**values, "title": "1312万元"})
        row.content.title = "各部门项目申请明细"
        fallback = compile.build(
            key,
            row,
            variant,
            theme_for(tmp_path, story),
            Trial(variant=variant, layout=key),
            i + 1,
            len(story.pages),
            story,
        )
        assert fallback.content["total"] == "312" and fallback.content["unit"] == "万元"
        row.content.title = plan.title
    role = brief.Brief.read(key, row, None, story, code).intent
    factors, _ = judge(plan, role, None, "screen", 1, 6, 1, 0, None, row.source_note)
    assert factors["type_floor"]
    if mark:
        assert factors["quantitative_encoding"] > 0
        part = next(x for x in plan.canvas.layers if x.id == mark)
        part.width += 0.05
        assert checks.validate(variant, row, plan, values)


def test_abstention_for_two_candidates():
    a, b = {"_members": [1] * 15 + [-1] * 16}, {"_members": [0] * 31}
    consensus.votes([a, b], True)
    assert a["business_vote"] == b["business_vote"] == 0
    assert a["business_abstain"] == b["business_abstain"] == 1
