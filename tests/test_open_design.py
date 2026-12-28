from pathlib import Path

import pytest
from test_tools import call

from agentic_presentation.engines.html import browser_page
from agentic_presentation.engines.validation import validate_slide
from agentic_presentation.outline import parse_outline
from agentic_presentation.tools import open_design
from agentic_presentation.tools.automatic import RawPage, Story, Trial, inputs, theme_for
from agentic_presentation.tools.layouts import compile_page
from agentic_presentation.tools.workspace import Task, browser_path


def test_choices_are_semantic_and_independent_of_color(tmp_path):
    row = {
        "title": "渠道对接",
        "items": [{"heading": h, "body": "交接人签字确认"} for h in ("登记", "验收", "留存")],
    }

    def advice(direction, tags):
        return call(
            tmp_path,
            "get_composition_advice",
            layout="steps",
            content=row,
            direction=direction,
            tags=tags,
        )

    assert next(iter(advice("auto", []).alternatives)) == "antv-steps"
    assert next(iter(advice("auto", ["交接"]).alternatives)) == "antv-route"
    assert not advice("minimal", []).alternatives
    s = Story(pages=[{"content": row}], theme="ink", accent="#006B64")
    a = theme_for(tmp_path, s)
    s.direction = "diagram"
    assert a == theme_for(tmp_path, s)
    assert not list(tmp_path.iterdir())


def test_missing_slot_rejected():
    with pytest.raises(ValueError, match="item-desc"):
        open_design.verify_slots(
            {"slots": [{"index": 0, "role": "item-label", "text": "登记"}]},
            [{"label": "登记", "desc": "请签字"}],
        )


def test_zero_excludes_plugin_and_markup_falls_back(tmp_path):
    s = parse_outline("# 各时段入场人数\n早晨最多\n图表 人数 | 人\n- 早晨 | 8\n- 深夜 | 0")
    key, row = inputs(tmp_path, s.pages)[0]
    assert not open_design.propose(key, row.content)
    bad = RawPage(content={"title": "物料验收", "items": [{"heading": "A", "body": "<img>"}]})
    with pytest.raises(ValueError, match="特殊符号"):
        open_design.build(
            "steps", bad, "antv-steps", theme_for(tmp_path, s), None, Trial(variant="test")
        )


@pytest.mark.skipif(not browser_path(), reason="Chromium required")
def test_runtime_native_paths_and_scale(tmp_path):
    s = parse_outline("# 到馆时间\n午后最多\n图表 人数 | 人\n- 早间 | 18\n- 午后 | 36\n- 傍晚 | 9")
    s.theme = "ink"
    s.accent = "#115893"
    t = theme_for(tmp_path, s)
    with browser_page(browser_path(), 40 / 3, 7.5) as browser:

        def get(mode, key, **kwargs):
            row = RawPage(
                slide_id="example", purpose="Test", content=kwargs, source_note="演示数据"
            )
            audit = Trial(variant=mode)
            plan = open_design.build(key, row, mode, t, browser, audit)
            slide = compile_page(plan, Task(slide_count=1))
            assert audit.native_shapes > 0 and audit.source
            assert validate_slide(slide, check_font=False).passed, mode
            assert plan.content["source"] == "演示数据"
            assert all(e.type != "image" for e in slide.elements)
            return plan

        for n in [3, 4]:
            entries = [
                {"heading": h, "body": "记录订单首次进入系统的时间。"}
                for h in ("系统接单", "开始拣货", "打包复核", "揽收交接")[:n]
            ]
            for mode in ["antv-steps", "antv-route"]:
                plan = get(mode, "steps", title="从接单到出仓", items=entries)
                assert all(
                    plan.content[f"head{i}"] == item["heading"]
                    and plan.content[f"body{i}"] == item["body"]
                    for i, item in enumerate(entries)
                )
        plan = get("antv-column", "chart", **s.pages[0].content.model_dump(exclude_none=True))
        bars = [
            e for e in plan.canvas.layers if e.kind == "rect" and e.height < 6 and e.height > 0.1
        ]
        assert len(bars) == 3 and bars[0].height == pytest.approx(2 * bars[2].height, rel=0.001)
        assert bars[0].y + bars[0].height == pytest.approx(bars[1].y + bars[1].height)
        assert bars[1].fill == s.accent
        get("bricks-quote", "quote", title="从一个问题开始", subtitle="观察笔记")
        get("bricks-stage", "cover", title="现场观察", subtitle="记录")
        get(
            "bricks-index", "agenda", title="目录", items=[{"heading": "背景"}, {"heading": "结论"}]
        )
        get("bricks-chapter", "divider", title="背景", number="01")


@pytest.mark.skipif(not browser_path(), reason="Chromium required")
def test_compare_and_fallback(tmp_path, monkeypatch):
    story = parse_outline("# 各时段入场人数\n早晨最多\n图表 人数 | 人\n- 早晨 | 8\n- 深夜 | 2")
    book = call(tmp_path, "create_presentation_workspace", slide_count=1)

    def compose():
        result = call(
            tmp_path,
            "compose_deck",
            workspace_id=book.workspace_id,
            keep_candidates=True,
            **story.model_dump(),
        )
        return result.pages[0]

    page = compose()
    assert {"antv-column", "poster", "folio", "report"} <= {v.variant for v in page.trials}
    assert all(v.thumbnail and v.candidate for v in page.trials if v.score is not None)
    monkeypatch.setattr(open_design, "VENDOR", Path(tmp_path) / "missing")
    page = compose()
    assert page.selected != "antv-column"
    failed = next(v for v in page.trials if v.variant == "antv-column")
    assert failed.rejected and not failed.candidate and failed.score is None
