import pytest
from PIL import Image, ImageDraw

from agentic_presentation.engines.html import browser_page
from agentic_presentation.outline import parse_outline
from agentic_presentation.schemas import ImagePlacement
from agentic_presentation.tools import artboard, studio_lab
from agentic_presentation.tools.automatic import Trial, inputs, theme_for
from agentic_presentation.tools.workspace import browser_path


def test_additive_inputs_require_explicit_opt_in(tmp_path):
    source = "# 平均处理时间\n双图 改造前 | 改造后 | 秒\n- 入场 | 5 | 2\n- 核实 | 3 | 4"
    for header, is_sum in [("双图", False), ("拆解", True)]:
        story = parse_outline(source.replace("双图", header))
        key, row = inputs(tmp_path, story.pages)[0]
        modes = artboard.modes(key, row.content, row.tags, "briefing")
        assert key == "dual" and ("briefing-bridge" in modes) == is_sum
        assert ("briefing-stack" in modes) == is_sum
        assert "briefing-pair" in modes
    with pytest.raises(ValueError, match="系列"):
        parse_outline(source.replace("| 5 | 2", "| 5"))


def test_only_composition_can_use_donut(tmp_path):
    basic = "# 地区分布\n南区更多\n图表 份数 | 份\n- 南区 | 13\n- 北区 | 7"
    for tag in ("构成", "图表"):
        s = parse_outline(basic.replace("图表", tag))
        key, row = inputs(tmp_path, s.pages)[0]
        assert ("keynote-donut" in artboard.modes(key, row.content, row.tags, "keynote")) == (
            tag == "构成"
        )
        row.content.charts[0].points[1].value = 0
        assert "keynote-donut" not in artboard.modes(key, row.content, row.tags, "keynote")


@pytest.mark.skipif(not browser_path(), reason="Chromium required")
def test_stacked_coordinates_reconcile_positive_negative_flat_and_decimal(tmp_path):
    story = parse_outline(
        "# 前后变化\n拆解 当前 | 目标 | 小时\n- 取货 | 3.1 | 1.2\n- 复核 | 0.2 | 1.4\n- 交接 | 2 | 2"
    )
    story.theme = "consulting"
    key, row = inputs(tmp_path, story.pages)[0]
    with browser_page(browser_path(), 40 / 3, 7.5) as page, studio_lab.Studio(page) as lab:
        for mode in ("briefing-bridge", "keynote-stack", "journal-pair"):
            trial = Trial(variant=mode)
            plan = artboard.build(key, row, mode, theme_for(tmp_path, story), lab, trial, 1, 1)
            assert trial.source.startswith("apache/echarts@6.1.0/")
            assert "image" not in plan.content
            if mode.endswith("-bridge"):
                assert [plan.content[f"v{i}"] for i in range(5)] == [
                    "5.3",
                    "-1.9",
                    "+1.2",
                    "0",
                    "4.6",
                ]
            if mode.endswith("-stack"):
                assert [plan.content[f"total{i}"] for i in range(2)] == ["5.3", "4.6"]


@pytest.mark.skipif(not browser_path(), reason="Chromium required")
def test_text_reflow_and_primary_subject_override(tmp_path):
    asset = tmp_path / "assets"
    asset.mkdir()
    picture = Image.new("RGB", (810, 420), "white")
    draw = ImageDraw.Draw(picture)
    for x in range(600, 800, 6):
        draw.line((x, 45, x, 391), "#961133", 3)
    picture.save(asset / "test.png")
    story = parse_outline(
        "# 观察报告\n每晚有 310 人在七点前入馆，超过后两小时的总和。\n![](test.png)"
    )
    story.theme = "magazine"
    key, row = inputs(tmp_path, story.pages)[0]
    with browser_page(browser_path(), 40 / 3, 7.5) as page, studio_lab.Studio(page) as lab:
        for explicit in (False, True):
            if explicit:
                row.placement = ImagePlacement(fit="cover", focus_x=0.14)
            trial = Trial(variant="journal-cover")
            plan = artboard.build(
                key, row, "journal-cover", theme_for(tmp_path, story), lab, trial, 1, 1
            )
            before = plan.content.copy()
            lab.refine(tmp_path, plan, row, trial)
            assert before == plan.content
            image = next(s for s in plan.canvas.layers if s.kind == "image")
            assert trial.diagnostics["pretext_checked"] >= 1
            if explicit:
                assert image.focus_x == 0.14 and "crop_x" not in trial.diagnostics
            else:
                assert image.focus_x > 0.5


@pytest.mark.skipif(studio_lab.cv2 is None, reason="OpenCV required")
def test_busy_background_at_title_costs_more():
    empty = Image.new("L", (250, 100), 220)
    busy = empty.copy()
    draw = ImageDraw.Draw(busy)
    for x in range(2, 250, 6):
        draw.line((x, 0, x, 100), 0, 2)
    tr = Trial(variant="stage", layout="cover")
    assert studio_lab.photo_cost(empty, tr) < studio_lab.photo_cost(busy, tr)
    assert studio_lab.evaluate_pixels(busy, tr) >= 0 and "edge_mass_x" in tr.diagnostics
