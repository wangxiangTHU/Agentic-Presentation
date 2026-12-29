from pathlib import Path

import pytest

from agentic_presentation.auto import load_story
from agentic_presentation.office_catalog import compile_grids
from agentic_presentation.tools import aesthetics
from agentic_presentation.tools import office_grid as grid
from agentic_presentation.tools.atomic_catalog import AtomicContent
from agentic_presentation.tools.automatic import RawPage, Trial, sequence, theme_for
from agentic_presentation.tools.design_checks import core, shared_axes
from agentic_presentation.tools.design_grammar import AdviceRequest, get_composition_advice

src = Path(__file__).parents[1] / "samples" / "annual.txt"


def test_real_atlas_is_relative_and_nonempty():
    assert len(grid.GRIDS) == 14
    assert len({v["origin"] for v in grid.GRIDS.values()}) >= 3
    for g in grid.GRIDS.values():
        assert g["heading_ratio"] > 1
        for x, y, w, h in grid.fit(g, 1, 2, 10, 4):
            assert 1 <= x < x + w <= 11.001 and 2 <= y < y + h <= 6.001


def test_infer_topology_from_rectangles_not_template_id():
    shapes = [
        {"role": role, "box": rect}
        for role, rect in [
            ("title", [0.1, 0.03, 0.8, 0.1]),
            ("obj", [0.1, 0.2, 0.32, 0.65]),
            ("obj", [0.50, 0.2, 0.4, 0.65]),
        ]
    ]
    doc = {
        "template": "Example",
        "ratio": 1.7778,
        "parts": {
            "ppt/slideLayouts/unknown.xml": {"shapes": shapes, "base": None, "layout": "twoObj"}
        },
    }
    rec = compile_grids([doc])["pair"]
    assert rec["regions"][0][2] == 0.4 and rec["regions"][1][0] == 0.5


@pytest.mark.parametrize("mode", ["annual_plan", "annual_review"])
def test_cover_series_not_assumed(mode):
    story = load_story(src, annual_mode=mode)
    series, _ = grid.quarterly(story)
    assert series.heading.endswith("实际" if mode == "annual_review" else "目标")
    row = next(p for p in story.pages if p.content.charts and series in p.content.charts)
    story.pages.append(row.model_copy(deep=True))
    assert grid.quarterly(story) is None
    story.pages.pop()
    series.points[1].label = "上半年"
    assert grid.quarterly(story) is None


def test_grid_options_in_planning_and_runtime(tmp_path):
    story = load_story(src, annual_mode="annual_review")
    story.theme = "consulting"
    story.accent = "#891122"
    theme = theme_for(tmp_path, story)
    assert theme.accent == story.accent
    c = AtomicContent(title="会议议程", items=[{"heading": "事项" + str(i)} for i in range(5)])
    row = RawPage(content=c, slide_id="agenda", purpose="目录")
    options = get_composition_advice(None, AdviceRequest(layout="agenda", content=c))
    for variant in ["grid-two_three", "grid-three_two"]:
        assert variant in options.alternatives
        trial = Trial(variant=variant)
        plan = grid.build("agenda", row, variant, theme, trial, 1, 1, story)
        assert all(plan.content[f"h{i}"] == it.heading for i, it in enumerate(c.items))
        assert any(getattr(l, "color", None) == theme.accent for l in plan.canvas.layers)


def test_equal_peers_no_fake_leader():
    story = load_story(src, annual_mode="annual_review")
    peers = next(
        p.content
        for p in story.pages
        if p.tags[0] == "kpi" and "全年" not in p.content.items[0].heading
    )
    assert set(grid.options("kpi", peers, "R4", story)) == {"grid-side"}


def test_aligned_quarters_and_source_total(tmp_path):
    story = load_story(src, annual_mode="annual_review")
    row = next(p for p in story.pages if p.content.charts)
    row.slide_id = "metric"
    row.purpose = "季度偏差"
    plan = grid.build(
        "dual",
        row,
        "grid-side",
        theme_for(tmp_path, story),
        Trial(variant="grid-side"),
        1,
        1,
        story,
    )
    nodes = {
        l.id: {
            "rows": [
                {
                    "x": l.x * 96,
                    "r": (l.x + l.width) * 96,
                    "y": l.y * 96,
                    "b": (l.y + l.height) * 96,
                }
            ]
        }
        for l in plan.canvas.layers
        if l.kind == "text"
    }
    assert shared_axes(row.content, "grid-side", nodes, plan)
    nodes["v0_0"]["rows"][0]["x"] += 25
    assert not shared_axes(row.content, "grid-side", nodes, plan)
    texts = {**plan.content, "title": plan.title}
    assert not core(row, "R2", "grid-side", texts)
    assert "net" in core(row, "R2", "grid-side", {**texts, "net": "999"})


def test_no_hardcoded_winner_and_avoid_repetition():
    a = Trial(
        variant="unknown",
        family="left-field",
        metrics={"zone": 0.2, "title_left": 0.08},
        signature=(120,) * 40,
        score=80,
    )
    b = a.model_copy(update={"variant": "old", "preference": 38})
    c = a.model_copy(
        update={
            "variant": "alternative",
            "family": "ledger",
            "score": 78,
            "metrics": {"zone": 0.62, "title_left": 0.08},
        }
    )
    assert aesthetics.prior(a, None) == aesthetics.prior(b, None)
    assert sequence([[a], [b, c]]) == [0, 1]
    b.diagnostics.update(decision_fit=100, retrieval=9)
    assert aesthetics.prior(b, "R1") == 3
