from pathlib import Path
from types import SimpleNamespace

import pytest

from agentic_presentation import annual
from agentic_presentation.engines.type_runs import metric_runs
from agentic_presentation.tools.automatic import Trial, inputs, theme_for
from agentic_presentation.tools.design_grammar import guide
from agentic_presentation.tools.freeform import contrast
from agentic_presentation.tools.press import brief, checks, compile, fit, system

DATA = (Path(__file__).resolve().parents[1] / "samples/annual.txt").read_text(encoding="utf8")


def build(tmp, occasion, i, mode):
    story = annual.parse(DATA, "annual_" + occasion)
    key, row = inputs(None, story.pages)[i - 1]
    advice = guide(key, row.content, row.tags, None)
    from agentic_presentation.tools.automatic import sectors

    sectors.advise(advice, key, row.content, story, None, row.tags)
    code = next(iter(advice.rule_ids), None)
    name = "press-" + mode
    assert name in brief.candidates(key, row, code, story)
    assert not brief.candidates(key, row, code, story.model_copy(update={"engine": "classic"}))
    assert not brief.candidates(key, row, code, story.model_copy(update={"direction": "minimal"}))
    trial = Trial(variant=name, layout=key)
    p = compile.build(key, row, name, theme_for(tmp, story), trial, i, len(story.pages), story)
    return row, p, trial


@pytest.mark.parametrize(
    ("occasion", "page", "mode", "part"),
    [
        ("review", 3, "turn", "bar1"),
        ("plan", 4, "trend", "column0_1"),
        ("plan", 5, "calendar", "lane0"),
        ("plan", 3, "growth", "increase0"),
        ("plan", 3, "shares", "sector0"),
        ("review", 4, "stream", "join0"),
        ("review", 6, "reconcile", "sector0"),
        ("plan", 6, "funding", "sector1"),
    ],
)
def test_chart_readback(tmp_path, occasion, page, mode, part):
    row, p, t = build(tmp_path, occasion, page, mode)
    texts = {"title": p.title, **p.content}
    assert not checks.validate(t.variant, row, p, texts)
    r = next(x for x in p.canvas.layers if x.id == part)
    r.x += 0.1
    assert checks.validate(t.variant, row, p, texts)


@pytest.mark.parametrize("value", ["5200万元", "增长18.2%", "680 户", "−26.5%", "总计", "06 / 09"])
def test_native_typography(value):
    parts = metric_runs(value, 0.55)
    assert "".join(s for s, _ in parts) == value
    if value == "5200万元":
        assert parts == [("5200", 1.0), ("万元", 0.55)]


@pytest.mark.parametrize(
    "color", ["#006353", "#164D96", "#FFFEC5", "#970820", "#161616", "#7A47FC"]
)
def test_palette_readable(color):
    p = system.palette(SimpleNamespace(accent=color, background="#FFFFFF"))
    for a, b in [
        ("luminous", "field"),
        ("base", "paper"),
        ("ink", "soft"),
        ("light", "field"),
        ("negative", "soft"),
    ]:
        assert contrast(p[a], p[b]) >= 4.5


def test_diversity():
    assert brief.portfolio([["a", "b"], ["c", "b"], ["d"], ["a"]], 4) == ["a", "c", "d", "b"]


def test_office_reflow_guards(tmp_path):
    _row, p, t = build(tmp_path, "review", 1, "sweep")
    _, alt, new = build(tmp_path, "review", 1, "fold")
    page = SimpleNamespace(
        plan=p, design_brief={"goal": "signal"}, trials=[t, new], manual=False, selected=t.variant
    )
    result = SimpleNamespace(pages=[page], repairs=[])
    glyphs = {r.id: [72 * r.x, 72 * r.y, 20, 10] for r in p.canvas.layers if r.kind == "text"}
    assert not fit.inspect(page, glyphs)
    glyphs["title"] = glyphs["subtitle"]
    issue = fit.inspect(page, glyphs)
    assert issue
    new.candidate = alt
    new.rendered = True
    new.score = 82
    page.manual = True
    assert not fit.repair(result, [issue])
    page.manual = False
    assert fit.repair(result, [issue]) == 1
    assert page.selected == new.variant and t.rejected and not page.manual


def test_preview_layers_with_solid_and_no_stops(tmp_path):
    from agentic_presentation.tools.press.preview import swatches, write

    layers = [{"material": {"stops": None}, "fill": "#aaaABC"}, {"color": "#111222"}]
    assert swatches({"layers": layers}) == ["#AAAABC", "#111222"]
    write(tmp_path / "studio.html", [{"label": "</script><img src=x>"}])
    assert "</script><img" not in (tmp_path / "studio.html").read_text(encoding="utf8")


def test_inline_runs_do_not_count_as_extra_lines():
    from agentic_presentation.tools.automatic import browser_page, browser_path
    from agentic_presentation.tools.design_grammar import reading_order

    trial = Trial(variant="test", layout="kpi")
    slide = SimpleNamespace(
        elements=[SimpleNamespace(type="text", id="title", font_size=36)], width=13.333, height=7.5
    )
    with browser_page(browser_path(), 15, 10) as page:
        for count in (1, 2, 3):
            content = "<br>".join(
                ['达成<span style="color:teal">3500</span><small>万元</small>'] * count
            )
            page.set_content(
                '<div id="title" style="font-size:36pt;width:760px">' + content + "</div>"
            )
            reading_order(page, slide, trial)
            assert trial.metrics["lines_in_title"] == count


@pytest.mark.parametrize(
    ("key", "mode", "slots"),
    [
        ("agenda", "directory", {"items": [{"heading": v} for v in ["方法", "材料", "结论"]]}),
        ("divider", "chapter", {"number": "02", "subtitle": "样本与实验"}),
        (
            "matrix",
            "matrix",
            {
                "axes": {"columns": ["左", "右"], "rows": ["高", "低"]},
                "items": [{"heading": v, "body": "需要核实"} for v in "甲乙丙丁"],
            },
        ),
        ("split", "photo", {"image": "place.jpg", "subtitle": "注意边界"}),
        ("quote", "quote", {"subtitle": "主题发言"}),
    ],
)
def test_general_layout_bindings(tmp_path, key, mode, slots):
    from agentic_presentation.tools.automatic import Story

    story = Story.model_validate(
        {"theme": "ink", "pages": [{"content": {"title": "团队工作安排", **slots}, "tags": [key]}]}
    )
    if "image" in slots:
        (tmp_path / slots["image"]).touch()
    _, row = inputs(None, story.pages, asset_root=tmp_path)[0]
    name = "press-" + mode
    assert name in brief.candidates(key, row, None, story)
    t = Trial(variant=name, layout=key)
    plan = compile.build(key, row, name, theme_for(tmp_path, story), t, 1, 1, story)
    assert plan.title == row.content.title
    assert plan.canvas.layers
