from pathlib import Path
from types import SimpleNamespace

import pytest

from agentic_presentation import annual
from agentic_presentation.tools import finance
from agentic_presentation.tools.automatic import Trial, inputs, theme_for
from agentic_presentation.tools.design_checks import core
from agentic_presentation.tools.design_grammar import AdviceRequest, get_composition_advice
from agentic_presentation.tools.freeform import contrast

DATA = (Path(__file__).resolve().parents[1] / "samples/annual.txt").read_text(encoding="utf8")


def sample(mode, n, name, tmp, source=DATA):
    story = annual.parse(source, "annual_" + mode)
    assert story.direction == "annual"
    key, row = inputs(None, story.pages)[n - 1]
    trial = Trial(variant="report-" + name, layout=key)
    plan = finance.build(
        key, row, trial.variant, theme_for(tmp, story), trial, n, len(story.pages), story
    )
    return row, plan, trial.variant, {**plan.content, "title": plan.title}


@pytest.mark.parametrize(
    ("occasion", "n", "name", "field"),
    [
        ("review", 3, "delta", "var0"),
        ("review", 4, "bridge", "join1"),
        ("review", 4, "bridge", "change2"),
        ("plan", 3, "drivers", "change1"),
        ("plan", 4, "pairs", "pair1_0"),
        ("plan", 5, "calendar", "lane1"),
        ("plan", 6, "capital", "fund0"),
    ],
)
def test_graph_checks_geometry_even_if_number_unchanged(occasion, n, name, field, tmp_path):
    row, plan, variant, texts = sample(occasion, n, name, tmp_path)
    assert not finance.audit_graph(variant, row, plan, texts)
    obj = next(x for x in plan.canvas.layers if x.id == field)
    if name in ["capital", "calendar"]:
        obj.width += 0.09
    else:
        obj.y += 0.09
    assert finance.audit_graph(variant, row, plan, texts)


def test_changed_input_recomputes_waterfall(tmp_path):
    other = DATA.replace("950 |", "952 |").replace("| 2440 |", "| 2442 |")
    row, plan, variant, texts = sample("review", 4, "bridge", tmp_path, other)
    assert texts["net"] == "+202" and texts["diff0"] == "+242"
    assert not finance.audit_graph(variant, row, plan, texts)
    assert finance.audit_graph(variant, row, plan, {**texts, "net": "+200"})
    assert not core(row, "R3", variant, texts)


def test_no_zero_value_bar_or_fake_increment(tmp_path):
    other = DATA.replace("950 | 1180", "1000 | 1180").replace("| 2440 |", "| 2490 |")
    row, plan, variant, texts = sample("review", 3, "delta", tmp_path, other)
    assert texts["diff0"] == "0" and "var0" not in {x.id for x in plan.canvas.layers}
    assert not finance.audit_graph(variant, row, plan, texts)


def test_calendar_counts_and_totals(tmp_path):
    row, plan, variant, texts = sample("plan", 5, "calendar", tmp_path)
    assert [texts[f"load{i}"] for i in range(4)] == ["3 项", "3 项", "2 项", "1 项"]
    assert finance.audit_graph(variant, row, plan, {**texts, "load0": "2 项"})
    row, plan, variant, texts = sample("plan", 6, "capital", tmp_path)
    assert finance.audit_graph(variant, row, plan, {**texts, "total": "311"})


@pytest.mark.parametrize(
    "accent", ["#006353", "#164D96", "#FCF5BD", "#B43217", "#571590", "#444444"]
)
def test_foreground_pairs(accent):
    colors = finance.tones(SimpleNamespace(accent=accent, background="#0C1021"))
    for a, b in [
        ("base", "paper"),
        ("muted", "paper"),
        ("luminous", "field"),
        ("light", "field"),
        ("negative", "paper"),
        ("pending", "paper"),
    ]:
        assert contrast(colors[a], colors[b]) >= 4.5
    assert colors["base"] != colors["negative"]


def test_retrieval_in_advice_and_respects_other_directions(tmp_path):
    s = annual.parse(DATA, "annual_review")
    key, row = inputs(None, s.pages)[3]
    req = AdviceRequest(
        layout=key, content=row.content, tags=row.tags, direction="annual", occasion=s.occasion
    )
    assert "report-bridge" in get_composition_advice(tmp_path, req).alternatives
    assert not finance.options(key, row, "R3", s.model_copy(update={"direction": "industrial"}))
    assert not finance.options(key, row, "R3", s.model_copy(update={"style": "edu01"}))
    assert not finance.options(
        "compare", s.pages[5].model_copy(update={"source_note": None}), "R5", s
    )
