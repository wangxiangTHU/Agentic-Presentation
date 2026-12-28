"""Unseen subjects and edge cases for shared, evidence-driven rules."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from agentic_presentation.tools import decisions
from agentic_presentation.tools import sectors as s
from agentic_presentation.tools.atomic_catalog import AtomicContent, Item, Table
from agentic_presentation.tools.automatic import Story, Trial
from agentic_presentation.tools.design_grammar import AdviceRequest, get_composition_advice


def sheet(labels, *rows, title="分组结果"):
    return AtomicContent(title=title, table=Table(headers=labels, rows=list(rows), highlight_row=1))


def test_utility_review_no_color_or_header_position_assumption():
    c = sheet(["厂站", "实际电费", "电费预算"], ["甲", "1,050.20", "900"], ["乙", "78.2", "100"])
    ctx = s.Context(industry="energy", occasion="review")
    assert s.match("table", c, ctx, None) == "variance"
    assert s.budget_pair(c) == ("电费", [Decimal("150.20"), Decimal("-21.8")])
    req = AdviceRequest(layout="table", content=c, **ctx.model_dump())
    idea = get_composition_advice(None, req)
    assert next(iter(idea.alternatives)) == "evidence-variance"
    assert s.SCENARIOS["energy"]["review"].key_page in idea.goal
    # A different context can change rank, never create the missing data.
    rec = Trial(variant="evidence-variance", metrics={"tight_pairs": 0, "text_area": 0.24})
    other = s.Context(industry="education", occasion="training")
    assert s.preference(rec.variant, ctx, rec) > s.preference(rec.variant, other, rec)
    c.table.rows[0][1] = "1,05.00"
    assert not s.match("table", c, ctx, None)


@pytest.mark.parametrize("x", ["N/A", "2%", "112件", "--", "120k", "10至20", "-", "3e9"])
def test_ambiguous_budget_values_retain_table(x):
    c = sheet(["团队", "预算", "实际"], ["一", "100", x], ["二", "100", "95"])
    assert s.match("table", c, s.Context(industry="finance"), None) is None


def test_ambiguous_measures_need_explicit_claim():
    c = sheet(
        ["园区", "预算电量", "实际电量", "预算电费", "实际电费"],
        ["西", "2", "3", "1", "4"],
        ["东", "2", "1", "2", "2"],
    )
    assert not s.budget_pair(c)
    c.title = "电量变化"
    assert s.budget_pair(c) == ("电量", [1, -1])
    c.title = "电量与电费变化"
    assert not s.budget_pair(c)


def test_education_distribution_reorders_complete_columns_only():
    c = sheet(
        ["年级", "Q3", "Q1", "n", "中位数"],
        ["一", "8", "-5", "23", "4"],
        ["二", "9", "0", "40", "2"],
    )
    assert s.distribution(c) == ([0, 3, 2, 4, 1], [-5, 4, 8, 0, 2, 9])
    ctx = s.Context(industry="education", occasion="training")
    assert s.match("table", c, ctx, None) == "quartiles"
    c.table.rows[1][4] = "10"
    assert not s.match("table", c, ctx, None)
    c.table.rows[1][4] = "1"
    c.table.rows[0][3] = "0"
    assert not s.match("table", c, ctx, None)
    c.table.rows[0][3] = "20"
    c.table.headers[4] = "均值"
    assert not s.match("table", c, ctx, None)


def test_context_cannot_make_a_decision_tree_from_limits():
    c = AtomicContent(
        title="可以选择哪个解释？",
        items=[Item(heading=h, body="请查原始记录") for h in ["证据", "局限"]],
    )
    assert decisions.describe("compare", c, [], None)[0] == {"equal"}
    assert s.match("compare", c, s.Context(), None) == "scope"
    c.items[1].heading = "备选解释"
    assert decisions.describe("compare", c, [], None)[0] == {"question"}
    c.title = "数据差在哪？"
    assert decisions.describe("compare", c, [], None)[0] == {"equal"}


def test_software_issue_and_unrelated_matrix():
    c = sheet(
        ["版本", "负责人", "状态", "实际"], ["a", "甲", "发布", "2"], ["b", "乙", "暂缓", "1"]
    )
    ctx = s.Context(industry="software", occasion="incident")
    assert s.match("table", c, ctx, None) == "acceptance"
    m = AtomicContent(
        title="服务分级", axes={"rows": ["未中断", "中断服务"], "columns": ["内部", "外部"]}
    )
    assert s.match("matrix", m, ctx, None) == "priority" and s.blocked(m) == 1
    m.axes.rows = ("中断服务", "停产")
    assert not s.match("matrix", m, ctx, None)


def test_same_photo_new_topic_and_explicit_context():
    c = AtomicContent(title="展览里的书", image="book.jpg", subtitle="封面与装帧")
    ctx = s.Context(industry="culture", occasion="story")
    assert s.match("split", c, ctx, 1.5) == "still"
    assert not s.match("split", c, ctx, 0.6)
    assert not s.match("split", c, s.Context(industry="energy", occasion="review"), 1.5)
    story = Story(pages=[{"content": c}], accent="#305173", **ctx.model_dump())
    assert story.accent == "#305173"
    assert Story.model_validate_json(story.model_dump_json()) == story
    with pytest.raises(ValidationError):
        Story(pages=[{"content": c}], industry="made-up")
