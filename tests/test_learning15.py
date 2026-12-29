import json
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt

from agentic_presentation import library as l
from agentic_presentation.auto import load_story
from agentic_presentation.library_features import grade
from agentic_presentation.page_learning import arrangements, visible_type, writing_features
from agentic_presentation.tools import automatic as a
from agentic_presentation.tools import learned
from agentic_presentation.tools.design_checks import core


def pattern():
    return {
        "title": [5, 12, 88, 9],
        "role": "trend",
        "ratio": 1.778,
        "slots": [
            ["chart", 7, 29, 47, 60, 0, 0],
            ["text", 59, 29, 36, 20, 19, 20],
            ["text", 59, 57, 36, 20, 19, 20],
        ],
        "score": 80,
        "ref": "a123/3",
        "ratio_type": 1.8,
    }


def test_extract_only_geometry_and_visible_contrast():
    p = pattern()
    shapes = arrangements(p)
    assert [t["kind"] for t in shapes] == ["rows", "chart-split"]
    assert not arrangements(dict(p, ratio=1.333))
    p["slots"].append(["text", 59, 80, 36, 7, 19, 20])
    low = visible_type(Image.new("L", (640, 360), 245), p)
    assert low["faint_fraction"] == 1
    q = grade(
        {"quality_flags": [], "align": 0.8, "ratio_type": 1.8, "body_pt": 20},
        dict(
            low,
            activity=0.1,
            ink_spread=0.2,
            design_value=0,
            style_quality=0,
            balance=1,
            clip_margin=0,
            layout_quality=0,
        ),
    )
    assert q["flags"] == ["缩略图中文字区反差过低"]
    assert learned.tracks([[0, 20, 25, 10], [31, 20, 50, 10]], 0, 1, 11, 0.4) != learned.tracks(
        [[0, 20, 40, 10], [45, 20, 40, 10]], 0, 1, 11, 0.4
    )


def test_copy_excludes_generic_and_masks_actual_strings():
    c = {"form": "主题", "placeholder": False}
    writing_features("经营结果", "请根据原始底稿核对各季度经营数据", c)
    assert not c["copy_ok"]
    writing_features("预算同比增长18%", "私人客户名称与投资预算由财务组复核", c)
    assert c["syntax"] == ["基准", "方向", "数值"] and c["copy_ok"]
    assert all(t not in json.dumps(c, ensure_ascii=False) for t in ("私人客户", "18%", "财务组"))
    writing_features("年度预算", "此处填写部门名称和年度预算", c)
    assert c["placeholder"]


def test_compiler_scale_roundtrip_and_no_invented_figures():
    story = load_story(
        Path(__file__).resolve().parents[1] / "samples" / "annual.txt", annual_mode="annual_review"
    )
    row = next(row for key, row in a.inputs(None, story.pages) if key == "dual")
    p = pattern()
    p["arrangements"] = arrangements(p)
    data = {"layout": [p], "art": [], "revision": 15}
    assert not learned.eligible(None, "dual", row, "variance")
    opts = learned.eligible(data, "dual", row, "variance")
    name = "learned-chart-split"
    trial = a.Trial(variant=name, layout="dual", group=learned.LAYOUTS["dual"].group)
    plan = learned.build(
        name, opts[name], "dual", row, a.theme_for(None, story), trial, 3, len(story.pages), story
    )
    assert not core(row, None, name, {**plan.content, "title": plan.title})
    assert learned.bars_consistent(row.content.charts, plan)
    bar = next(s for s in plan.canvas.layers if s.id == "bar0")
    bar.width *= 1.5
    assert not learned.bars_consistent(row.content.charts, plan)
    assert "a123/3" in trial.source and "a123/3" not in str(plan.content)


def test_no_office_on_invalid_pages_no_loading_on_hit(tmp_path, monkeypatch):
    from agentic_presentation.tools import local_clip

    model_calls = []
    monkeypatch.setattr(local_clip, "load", lambda *a: model_calls.append(True))
    doc = Presentation()
    page = doc.slides.add_slide(doc.slide_layouts[6])
    page._element.set("show", "0")
    for j, words in enumerate(("预算与实际", "同一份底稿比较季度实际值与预算的差额")):
        t = page.shapes.add_textbox(Inches(0.5), Inches(0.6 + 2 * j), Inches(8), Inches(0.8))
        t.text = words
        t.text_frame.paragraphs[0].runs[0].font.size = Pt(24)
    src = tmp_path / "不可存档的标题.pptx"
    doc.save(src)
    loc = {}
    dest = tmp_path / "library"
    r = l.build(src, dest, office=True, located=loc.__setitem__)
    assert r["reasons"].get("隐藏页") == 1 and not r["published"] and list(loc.values()) == [src]
    assert l.build(src, dest, office=True)["cache_hits"] == 1 and not model_calls
    assert not l.page_list(dest, "excluded", role="trend", preflight=True) or r["pages"] == 1
    assert not l.page_list(dest, "excluded", role="unlisted", preflight=True)
    for f in dest.rglob("*"):
        if f.is_file():
            assert "不可存档的标题".encode() not in f.read_bytes()


def test_digest_bound_and_old_index_is_readable():
    p = pattern()
    p["arrangements"] = arrangements(p)
    data = {k: [] for k in l.KINDS}
    data.update(layout=[p], revision=15)
    assert l.digest(data, "trend")["used"] <= 96
    assert not l.digest(data, "trend", 2)["text"]
    assert not learned.eligible({"revision": 14}, "dual", None, "trend")


def test_control_path_excludes_compiled(monkeypatch):
    import numpy as np

    from agentic_presentation.tools import planner

    engine = object.__new__(planner.Engine)
    engine.library = {"version": 14, "revision": 15}

    def point(score, quality, compiled):
        return planner.Option(
            score,
            "closing",
            {
                "library_compiled": compiled,
                "design_value": quality,
                "business_value": quality,
                "template_vote": 0.5,
            },
            np.zeros(2),
            "closing",
        )

    engine.rows = [[point(75, 0.35, 0), point(82, -1, 1)]]
    assert engine.choose()[0] == [0]
    engine.rows = [[point(75, 0.35, 0), point(82, 0.38, 1)]]
    assert engine.choose()[0] == [1]
