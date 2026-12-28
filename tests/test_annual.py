from pathlib import Path

import pytest

from agentic_presentation import annual
from agentic_presentation.auto import load_story
from agentic_presentation.tools import year_pages
from agentic_presentation.tools.automatic import inputs

SOURCE = Path(__file__).parents[1] / "samples" / "annual.txt"
SAMPLE = SOURCE.read_text(encoding="utf8")


def test_one_document_two_uses():
    review = load_story(SOURCE)
    plan = load_story(SOURCE, annual_mode="annual_plan")
    assert review.occasion == "annual_review" and plan.occasion == "annual_plan"
    assert (
        review.pages[1].content.items[0].value == plan.pages[1].content.items[1].value == "5200万元"
    )
    assert plan.pages[1].content.items[0].value == "6240万元"
    assert plan.pages[1].content.items[2].value == "增长20%"
    assert review.pages[3].content.table.highlight_row == 3
    assert "312万元" in plan.pages[5].content.title
    for story in [review, plan]:
        assert all(p.content.image is None for p in story.pages)
        assert len(inputs(None, story.pages)) == len(story.pages)
    assert annual.parse(SAMPLE.replace("用途 = 年终总结", "用途 = 年初规划")) == plan


def test_different_units_and_org():
    text = (
        SAMPLE.replace("销售额", "交付量")
        .replace("单位 = 万元", "单位 = 件", 1)
        .replace("retail", "logistics")
        .replace("1750", "1751")
        .replace("2440", "2441")
    )
    a, b = [annual.parse(text, mode) for mode in annual.MODES]
    assert (
        a.pages[1].content.items[0].value == "5201件"
        and b.pages[1].content.items[1].value == "5201件"
    )
    assert "1039件" in b.pages[1].content.title
    assert a.industry == "logistics"
    assert b.pages[5].content.unit == "万元"
    assert a.pages[1].content.items[1].value == "104%"


@pytest.mark.parametrize(
    "old,new,error",
    [
        ("1750", "1751", "合计"),
        ("2160", "2159", "合计"),
        ("Q2 | Q4", "Q3 | Q1", "季度"),
        ("销售额", "满意率", "比例"),
        ("直营店 | 2050", "线上店 | 2050", "重复"),
        ("线上店 | 1600", "线上店 | -1", "非负"),
        ("预算单位 = 万元", "预算单位 = 万元\n预算单位 = 元", "重复"),
    ],
)
def test_invalid_sheet(old, new, error):
    with pytest.raises(ValueError, match=error):
        annual.parse(SAMPLE.replace(old, new), "annual_plan")


def test_general_tables_keep_their_original_semantics():
    c = annual.parse(SAMPLE, "annual_plan").pages[4].content
    assert year_pages.choose("table", c, "annual_plan") == "schedule"
    assert not year_pages.choose("table", c, "review")
    c.table.rows[0][2] = "Q4"
    assert not year_pages.choose("table", c, "annual_plan")
