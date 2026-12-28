from pathlib import Path

import pytest
from PIL import Image
from test_tools import call

from agentic_presentation.engines.validation import validate_slide
from agentic_presentation.outline import parse_outline
from agentic_presentation.references import distance
from agentic_presentation.tools.automatic import RawPage, Story, Trial, inputs, sequence, theme_for
from agentic_presentation.tools.design_grammar import compile_choice, guide
from agentic_presentation.tools.freeform import contrast
from agentic_presentation.tools.layouts import compile_page
from agentic_presentation.tools.workspace import Task
from examples.atomic_examples import SAMPLES


def test_advice_before_assets_and_rendering(tmp_path):
    payload = {"title": "博物馆夜场", "subtitle": "四周的观察", "image": "a.png"}
    wide = call(
        tmp_path, "get_composition_advice", layout="cover", content=payload, image_ratio=2.5
    )
    tall = call(
        tmp_path, "get_composition_advice", layout="cover", content=payload, image_ratio=0.7
    )
    assert wide.candidates[0] == "panorama" and tall.candidates[0] == "facing"
    assert not list(tmp_path.iterdir())


def test_explicit_color_and_layout_are_independent(tmp_path):
    s = Story(
        pages=[{"content": {"title": "Test", "subtitle": "Goal"}}], theme="ink", accent="#126441"
    )
    base = theme_for(tmp_path, s)
    assert base.accent == s.accent
    for i in range(1, 20):
        s.style = f"edu{i:02}"
        assert theme_for(tmp_path, s) == base
    assert all(r.theme is None for r in call(tmp_path, "get_reference_styles").styles)
    s.accent = "#FFFF00"
    assert contrast(theme_for(tmp_path, s).accent, base.background) > 4.5
    assert s.accent == "#FFFF00"
    s.theme = "auto"
    s.accent = None
    s.style = None
    auto = theme_for(tmp_path, s)
    s.style = "edu16"
    assert auto == theme_for(tmp_path, s)


def test_reference_distance_ignores_inverted_color_and_brightness():
    grid = list(range(60))
    assert distance({"grid": grid}, {"grid": [228 - 2 * i for i in grid]}) == 0
    assert distance({"grid": grid}, {"grid": grid[29:] + grid[:29]}) > 0


def test_chapter_repetition():
    def tr(name, n):
        return Trial(variant=name, layout="divider", score=n, group="structure")

    rows = [
        [tr("white", 6), tr("black", 5)],
        [Trial(variant="chart", score=8)],
        [tr("white", 5), tr("black", 8)],
    ]
    assert sequence(rows) == [1, 0, 1]
    rows[0].pop()
    assert sequence(rows) == [0, 0, 0]
    rows[-1].pop(0)
    assert sequence(rows) == [0, 0, 0]


def test_semantics_and_common_zero():
    story = parse_outline(
        "# 每月入馆人数\n七月最多\n图表 入馆人数 | 人\n- 5月 | 0\n- 6月 | 12\n- 7月 | 24"
    )
    key, row = inputs(Path("."), story.pages)[0]
    assert guide(key, row.content).candidates[0] == "periods"
    p = compile_choice(key, row, "periods", theme_for(Path("."), story))
    bars = [v for v in p.canvas.layers if v.kind == "rect" and v.height > 0.1]
    assert len(bars) == 2 and bars[1].height == pytest.approx(bars[0].height * 2)
    assert bars[0].height + bars[0].y == pytest.approx(bars[1].height + bars[1].y)
    assert p.content["v0"] == "0"
    row.content.charts[0].points[0].label = "北馆"
    assert guide(key, row.content).candidates[0] == "bars-note"


def test_content_first_candidates_preserve_all_slots(tmp_path):
    for key, (tag, payload) in SAMPLES.items():
        row = RawPage(content=payload, slide_id=key, purpose=tag)
        style = Story(pages=[row], theme="ink")
        t = theme_for(tmp_path, style)
        for candidate in guide(key, row.content, [tag], 1.7).candidates:
            if candidate == "standard":
                continue
            plan = compile_choice(key, row, candidate, t)
            slide = compile_page(plan, Task(slide_count=1))
            assert plan.title == payload["title"]
            if row.content.image:
                assert plan.content["image"] == row.content.image
            assert validate_slide(slide, check_font=False).passed, (key, candidate)
            if row.content.items:
                for item in row.content.items:
                    for v in item.model_dump(exclude_none=True).values():
                        assert v in plan.content.values(), (key, candidate, v)
    Image.new("RGB", (160, 100), "white").save(tmp_path / "test.jpg")
    draft = parse_outline("# 标题\n副标题\n![](test.jpg)")
    assert inputs(None, draft.pages, asset_root=tmp_path)[0][0] == "cover"
