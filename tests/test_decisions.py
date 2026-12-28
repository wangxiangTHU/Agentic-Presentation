import pytest

from agentic_presentation.engines.html import browser_page
from agentic_presentation.outline import parse_outline
from agentic_presentation.schemas import BarValue
from agentic_presentation.tools import body, decisions, studio_lab
from agentic_presentation.tools.atomic_catalog import AtomicContent, Item, Series
from agentic_presentation.tools.automatic import Trial, inputs, theme_for
from agentic_presentation.tools.workspace import browser_path


def series(vals):
    return Series(
        heading="测量值", points=[BarValue(value=v, label=str(i)) for i, v in enumerate(vals)]
    )


def options(key, c, tags=(), direction="keynote"):
    return [n.split("-")[-1] for n, _ in decisions.retrieve(key, c, tags, 1.6, direction)]


def test_distinct_and_explicit_composition():
    c = AtomicContent(
        title="部门构成", charts=[series([50, 48, 2])], unit="人", subtitle="参与部门"
    )
    assert options("chart", c) == ["track"]
    assert "radius" not in options("chart", c, ["构成"])
    c.charts = [series([70, 20, 10])]
    assert "radius" in options("chart", c, ["构成"])
    assert "radius" not in options("chart", c, ["构成"], "journal")
    assert not options("chart", c, ["构成"], "minimal")
    c.charts.append(series([32, 50, 18]))
    assert options("dual", c) == ["range"]
    assert "difference" in options("dual", c, ["可加总"])


def test_target_is_unique_and_position_independent():
    c = AtomicContent(
        title="工厂产能",
        items=[Item(heading=k, value="20 台") for k in ["达标目标", "上一季", "下一季"]],
    )
    for i in range(3):
        assert decisions.goal(c) == i and options("kpi", c) == ["target"]
        c.items.insert(0, c.items.pop())
    c.items[2].heading = "海外目标"
    assert options("kpi", c) == ["index"]
    c.items[2].heading = "其他"
    c.items[0].heading = "本季"
    assert options("kpi", c) == ["index"]


def test_retrieval_disambiguates_language_and_lengths():
    c = AtomicContent(
        title="选择哪条线路？", items=[Item(heading=k, body="不同措施") for k in ["高峰", "常规"]]
    )
    assert options("compare", c) == ["fork"]
    c.title = "两条线路的特点"
    assert options("compare", c) == ["parallel"]
    c.items.append(Item(heading="末班", body="补充说明" * 7))
    assert options("steps", c) == ["ledger"]
    assert body.icon_for(c.items[0]) is None
    assert body.icon_for(Item(heading="物流配送")) == "Truck"
    assert decisions.index().score("占比 构成 share")[0][0] == list(decisions.RULES).index("share")
    assert all(k in decisions.TERMS for rule in decisions.RULES.values() for k in rule["refs"])


@pytest.mark.skipif(not browser_path(), reason="local Chromium required")
def test_native_marks_on_logistics_and_fractional_differences(tmp_path):
    examples = [
        ("# 交付流程\n1. 订单检查 | 核实信息\n2. 打包 | 登记数量\n3. 配送 | 运至仓库", "path"),
        ("# 环节差额\n拆解 首期 | 次期 | 万元\n- 设备 | 3.1 | 2.3\n- 维护 | 1 | 1.2", "difference"),
        ("# 两类订单如何处理？\n- 加急 | 优先安排车辆\n- 常规 | 合并发运", "fork"),
        ("# 分工\n按项目归类。\n构成 项目数 | 项\n- 业务 | 63\n- 技术 | 37", "radius"),
    ]
    with browser_page(browser_path(), 40 / 3, 7.5) as page, studio_lab.Studio(page) as lab:
        for source, kind in examples:
            story = parse_outline(source)
            story.theme = "stage"
            key, row = inputs(tmp_path, story.pages)[0]
            name = "body-keynote-" + kind
            tr = Trial(variant=name)
            result = body.build(key, row, name, theme_for(tmp_path, story), lab, tr, 1, 1)
            assert tr.native_shapes > 0 and all(l.kind != "image" for l in result.canvas.layers)
            if kind == "path":
                assert tr.diagnostics["lucide_icons"] == 3
            if kind == "difference":
                assert result.content["hero"] == "−0.6 万元"
                assert result.content["totals"] == "4.1 → 3.5"
            if kind == "radius":
                assert result.content["hero"] == "63%"
