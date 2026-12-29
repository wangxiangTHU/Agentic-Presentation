"""Regression tests for runtime routing and individual failure modes."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from agentic_presentation import annual
from agentic_presentation.tools import design_checks as gate
from agentic_presentation.tools import playbook
from agentic_presentation.tools.automatic import RawPage, Trial
from agentic_presentation.tools.design_grammar import AdviceRequest, get_composition_advice

SAMPLE = (Path(__file__).parents[1] / "samples" / "annual.txt").read_text(encoding="utf8")
REVIEW = annual.parse(SAMPLE, "annual_review")
PLAN = annual.parse(SAMPLE, "annual_plan")
CHART = {
    "title": "地区销售",
    "unit": "万元",
    "subtitle": "东区高于西区",
    "charts": [
        {
            "heading": "销售",
            "points": [{"label": "东区", "value": 60}, {"label": "西区", "value": 40}],
        }
    ],
}


def test_routes_through_public_advice():
    cases = []
    for story in [REVIEW, PLAN]:
        for r in story.pages:
            cases.append((r.tags[0], r.content, story.occasion, r.tags))
    cases.extend(
        [
            ("focus", REVIEW.pages[6].content, "annual_plan", []),
            ("quote", {"title": "用数据验证结论"}, None, []),
            ("chart", CHART, None, []),
            (
                "split",
                {"title": "现场观察", "image": "user.jpg", "subtitle": "观察记录"},
                "story",
                [],
            ),
            ("divider", {"title": "工作计划", "number": "02"}, None, []),
            (
                "compare",
                {
                    "title": "实验范围",
                    "items": [
                        {"heading": "发现", "body": "样本合格"},
                        {"heading": "局限", "body": "尚未验证"},
                    ],
                },
                "defense",
                [],
            ),
            (
                "table",
                {
                    "title": "部件验收",
                    "table": {
                        "headers": ["项目", "实测", "负责人", "状态"],
                        "rows": [["外壳", "1", "甲", "通过"], ["电机", "2", "乙", "阻断"]],
                        "highlight_row": 1,
                    },
                },
                None,
                [],
            ),
            ("chart", CHART, None, ["层级"]),
        ]
    )
    found = set()
    for key, c, mode, tags in cases:
        req = AdviceRequest(
            layout=key,
            content=c,
            tags=tags,
            occasion=mode,
            image_ratio=1.5 if key == "split" else None,
        )
        idea = get_composition_advice(None, req)
        found.update(idea.rule_ids)
        for code in idea.rule_ids:
            g = playbook.GUIDES[code]
            assert g["question"] in idea.goal and g["fallback"] in idea.avoid and g["owner"]
            assert g["evidence"] and g["prefer"]
            choices = set(idea.candidates) | set(idea.alternatives)
            assert any(
                playbook.score(code, Trial(variant=name), req.content) > 0 for name in choices
            ), code
    assert found == set(playbook.GUIDES)


def test_identity_and_status_survive_reorder():
    table = RawPage(
        content={
            "title": "核验",
            "table": {
                "headers": ["部件", "状态", "责任组"],
                "rows": [["甲", "通过", "一组"], ["乙", "阻断", "二组"]],
                "highlight_row": 1,
            },
        }
    ).content.table
    assert playbook.abnormal_row(table) == 2
    table.rows.reverse()
    assert playbook.abnormal_row(table) == 1


def test_changed_source_and_disagreement():
    other = annual.parse(SAMPLE.replace("2860", "3060").replace("2500", "2300"), "annual_plan")
    assert "直营店" in other.pages[2].content.title and "线上店" in PLAN.pages[2].content.title
    with pytest.raises(ValueError, match="V01"):
        annual.parse(SAMPLE.replace("剩余 70 万元", "剩余 80 万元"))
    assert annual.parse(SAMPLE.replace("剩余 70 万元", "剩余部分")).pages[5].source_note is None


def fake_node(key, value, y=0, pt=21):
    return {
        "id": key,
        "text": value,
        "pt": pt,
        "rows": [{"x": 0, "r": 80, "y": y, "b": y + 18, "text": value}],
    }


def verdict(elements, images=False):
    row = RawPage(content={"title": "核心判断", "subtitle": "核对说明"})
    trial = Trial(layout="quote", variant="standard", score=80, contrast_min=5)
    browser = SimpleNamespace(evaluate=lambda _: elements)
    plan = SimpleNamespace(
        canvas=SimpleNamespace(layers=[SimpleNamespace(kind="image")] if images else []), content={}
    )
    gate.apply(row, plan, trial, "S1", browser)
    return trial


@pytest.mark.parametrize("code", ["V05", "V06", "V07", "V09", "V10", "V11", "V12"])
def test_critic_blocks_or_deducts(code):
    lines = [fake_node("title", "核心判断", 0, 32), fake_node("subtitle", "核对说明", 50)]
    assert not verdict(lines).rejected
    if code == "V05":
        lines.append(fake_node("badge", "注释"))
    if code == "V06":
        lines[1]["rows"].append({"x": 0, "r": 50, "y": 73, "b": 90, "text": "，错误"})
    if code == "V07":
        lines.append(fake_node("folio", "01", 95, 48))
    if code == "V09":
        lines.append(fake_node("b0", "正文", 99, 12))
    if code == "V10":
        lines.append(fake_node("explain", "因为缺货导致下降", 95))
    if code == "V12":
        lines.append(fake_node("status", "已获批", 95))
    trial = verdict(lines, code == "V11")
    if code in {"V06", "V07", "V09"}:
        assert trial.score < 80 and trial.checks[code]["status"] == "warn"
    else:
        assert any(s.startswith(code) for s in trial.rejected)


def test_values_not_totals_and_no_119_percent_pie():
    r = RawPage(content=CHART)
    correct = {
        "title": "地区销售",
        "subtitle": "东区高于西区",
        "unit": "万元",
        "series": "销售",
        "l0": "东区",
        "l1": "西区",
        "v0": "60",
        "v1": "40",
    }
    assert not gate.core(r, "S2", "briefing-bars", correct)
    assert gate.core(r, "S2", "briefing-bars", {**correct, "v0": "40", "v1": "60"})
    assert gate.core(r, "S2", "briefing-bars", {**correct, "unit": "美元"})
    r.content.unit = "%"
    r.content.charts[0].points[0].value = 79
    assert gate.portions(r, "briefing-donut", {}) is False
    assert gate.portions(r, "briefing-bars", {}) is None


def test_no_first_row_bias_even_after_reordering():
    table = PLAN.pages[6].content.table
    labels = [
        SimpleNamespace(id=f"r{i}c{j}", color="ink", bold=j == 1, kind="text")
        for i in range(1, 5)
        for j in range(3)
    ]
    plan = SimpleNamespace(canvas=SimpleNamespace(layers=labels))
    assert gate.neutral_response(table, plan)
    labels[0].color = "red"
    assert not gate.neutral_response(table, plan)
    labels[0].color = "ink"
    labels[-1].bold = True
    assert not gate.neutral_response(table, plan)


def test_time_axis_and_table_contract():
    q = PLAN.pages[3].content.model_copy(deep=True)
    q.charts[1].points.reverse()
    assert not gate.shared_axes(q, "standard", {}, None)
    q.charts[0].points.reverse()
    assert not gate.chronology(q, "standard", {})
    m = PLAN.pages[7].content.model_copy(deep=True)
    m.items[-1].heading = "四月"
    assert not gate.chronology(m, "standard", {})
    table = PLAN.pages[6].content.table
    assert not gate.structure(table, "standard", {"h0": "错误表头"}, {})
