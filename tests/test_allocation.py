"""Real projections and whole-deck planning through the tool registry."""

from pathlib import Path
from typing import get_args

import pytest
from PIL import Image
from pptx import Presentation
from test_bars import chart
from test_pages import plan
from test_tools import call

from agentic_presentation.engines.pptx import render_presentation
from agentic_presentation.engines.validation import font_available
from agentic_presentation.schemas import LayoutId, PagePlan
from agentic_presentation.tools.api import invoke
from agentic_presentation.tools.layouts import CATALOG, compile_page, rank_layouts
from agentic_presentation.tools.workspace import Task, browser_path


def series(n=4):
    return chart() | {
        "components": [{"id": f"mark{i}", "kind": "bar", "bind": f"fact{i}"} for i in range(n)],
        "content": {
            f"fact{i}": {"label": f"Step {i}", "value": v}
            for i, v in enumerate([28, 4, 12, 4, 0, 2][:n])
        },
        "source_claim_ids": ["claim"],
        "evidence": [{"source_id": "report.pdf", "locator": "page 5"}],
    }


def test_cjk_descent_with_real_chromium(tmp_path):
    font = next(
        (f for f in ("Noto Sans CJK SC", "Noto Sans SC", "Microsoft YaHei") if font_available(f)),
        None,
    )
    if not font or not browser_path():
        pytest.skip("Needs a CJK font and Chromium")
    task = call(
        tmp_path,
        "create_presentation_workspace",
        slide_count=2,
        language="zh-CN",
        design={"tokens": {"font_family": font, "title_size": 34, "body_size": 19}},
    )
    cover = {
        "slide_id": "intro",
        "role": "cover",
        "title": "把订单等待时间缩短一天",
        "purpose": "目标",
    }
    data = series() | {"title": "订单等待时间分布（小时）"}
    measured = call(
        tmp_path,
        "allocate_deck_layouts",
        workspace_id=task.workspace_id,
        plans=[cover, data],
        measure_text=True,
    )
    assert measured.ready and measured.measured
    assert [p.selected for p in measured.pages] == ["display", "columns"]
    assert len(measured.pages[1].candidates) == 3


def test_sequence_and_pin(tmp_path):
    task = call(tmp_path, "create_presentation_workspace", slide_count=3)
    plans = [series() | {"slide_id": f"slide{i}"} for i in range(3)]
    kwargs = {"workspace_id": task.workspace_id, "plans": plans, "seed": 7}
    first = call(tmp_path, "allocate_deck_layouts", **kwargs)
    assert first.ready and not first.measured
    assert first == call(tmp_path, "allocate_deck_layouts", **kwargs)
    assert {p.candidates[0].layout_id for p in first.pages} == {"columns"}
    assert {p.selected for p in first.pages} == {"columns", "bars-inline", "bars-stacked"}
    assert all(p.bindings["mark0"] == "fact0" for p in first.pages)
    plans[0]["layout_id"] = plans[1]["layout_id"] = "columns"
    pinned = call(tmp_path, "allocate_deck_layouts", **kwargs)
    assert pinned.ready and pinned.pages[0].pinned
    assert [p.selected for p in pinned.pages[:2]] == ["columns", "columns"]
    plans[2]["layout_id"] = "display"
    rejected = call(tmp_path, "allocate_deck_layouts", **kwargs)
    assert not rejected.ready and "display" in rejected.pages[2].rejected
    assert all(p.selected is None for p in rejected.pages)
    assert not list((Path(task.path) / "slides").glob("*.json"))
    plans[2]["slide_id"] = plans[0]["slide_id"]
    assert not invoke(tmp_path, "allocate_deck_layouts", kwargs).ok
    assert not invoke(tmp_path, "allocate_deck_layouts", kwargs | {"plans": plans[:1]}).ok


def test_capacity_and_long_labels(tmp_path):
    query = call(tmp_path, "query_layouts", plan=series(6))
    assert {c.layout_id for c in query.ranking.candidates} == {"bars-inline", "bars-stacked"}
    assert "columns" in query.ranking.rejected
    assert all(c.max_items == 6 for c in query.ranking.candidates)
    long = series()
    long["content"]["fact1"]["label"] = "等待人工交接核对签字"
    ranked = call(tmp_path, "query_layouts", plan=long, aspect="4:3").ranking
    assert [c.layout_id for c in ranked.candidates] == ["bars-stacked"]
    assert "mark1.label" in ranked.rejected["columns"]
    task = call(tmp_path, "create_presentation_workspace", slide_count=1, aspect="4:3")
    kwargs = {"workspace_id": task.workspace_id, "plans": [long]}
    assert call(tmp_path, "allocate_deck_layouts", **kwargs).pages[0].selected == "bars-stacked"
    long["content"]["fact1"]["label"] = "长" * 25
    assert call(tmp_path, "allocate_deck_layouts", **kwargs).ready
    large = call(
        tmp_path,
        "create_presentation_workspace",
        slide_count=1,
        aspect="4:3",
        design={"tokens": {"body_size": 22}},
    )
    blocked = call(tmp_path, "allocate_deck_layouts", workspace_id=large.workspace_id, plans=[long])
    assert not blocked.ready and not blocked.pages[0].candidates
    over = call(tmp_path, "query_layouts", plan=series(), design={"max_components": 3})
    assert "content" in over.ranking.rejected and not over.ranking.candidates
    broken = series()
    broken["components"][1]["bind"] = "fact0"
    assert "binding" in call(tmp_path, "query_layouts", plan=broken).ranking.rejected["content"]


def test_project_all_choices_and_patch(tmp_path):
    task = call(
        tmp_path,
        "create_presentation_workspace",
        slide_count=1,
        content={
            "title": "Report",
            "objective": "Check values",
            "claims": [{"id": "claim", "text": "Waiting time"}],
        },
    )
    args = {"workspace_id": task.workspace_id, "position": 1}
    data = series()
    assets = Path(task.path) / "assets"
    (assets / "report.pdf").write_bytes(b"test reference")
    slides = []
    rev = None
    for key in ("columns", "bars-inline", "bars-stacked"):
        ready = call(
            tmp_path, "put_slide", **args, plan=data | {"layout_id": key}, expected_revision=rev
        )
        revised = call(
            tmp_path,
            "apply_slide_patch",
            **args,
            element_id="mark0",
            value={"label": "Step 0", "value": 37},
            expected_revision=ready.revision,
        )
        rev = revised.revision
        assert ready.validation.passed and revised.validation.passed
        assert revised.slide.plan.layout_id == key
        assert revised.slide.plan.evidence[0].locator == "page 5"
        assert revised.slide.source_claim_ids == ["claim"]
        assert revised.slide.plan.content["fact0"].value == 37
        assert not invoke(
            tmp_path, "put_slide", args | {"plan": data, "expected_revision": ready.revision}
        ).ok
        assert call(tmp_path, "inspect_slide", **args) == revised
        slides.append(revised.slide)
    output = render_presentation(slides, tmp_path / "variants.pptx")
    for index, slide in enumerate(Presentation(output).slides):
        shapes = {s.name: s for s in slide.shapes}
        assert [shapes[f"mark{i}.value"].text for i in range(4)] == ["37", "4", "12", "4"]
        assert [shapes[f"mark{i}.label"].text for i in range(4)] == [f"Step {i}" for i in range(4)]
        dimension = "height" if not index else "width"
        assert getattr(shapes["mark0"], dimension) / getattr(
            shapes["mark2"], dimension
        ) == pytest.approx(37 / 12, abs=0.0001)


def test_pair_requires_both_images(tmp_path):
    task = call(tmp_path, "create_presentation_workspace", slide_count=1)
    data = plan() | {"role": "case", "content": {"left": "a.png", "right": "b.png"}}
    for component in data["components"]:
        component["kind"] = "image"
    args = {"workspace_id": task.workspace_id}
    missing = call(tmp_path, "allocate_deck_layouts", **args, plans=[data])
    assert not missing.ready and len(missing.blockers) == 2
    assets = Path(task.path) / "assets"
    for file, color in [("a.png", "navy"), ("b.png", "orange")]:
        Image.new("RGB", (120, 80), color).save(assets / file)
    ready = call(tmp_path, "allocate_deck_layouts", **args, plans=[data])
    assert ready.ready and ready.pages[0].selected == "media-pair"
    saved = call(
        tmp_path,
        "put_slide",
        **args,
        position=1,
        plan=data | {"layout_id": ready.pages[0].selected},
    )
    assert saved.validation.passed
    output = render_presentation([saved.slide], tmp_path / "images.pptx", assets)
    pictures = list(Presentation(output).slides[0].shapes)[1:]
    assert [s.image.blob for s in pictures] == [
        (assets / file).read_bytes() for file in ("a.png", "b.png")
    ]


@pytest.mark.parametrize("aspect", ["16:9", "4:3"])
def test_role_and_geometry_coverage(aspect):
    spec = Task(slide_count=1, aspect=aspect)
    visited = set()
    for c in CATALOG.values():
        n = c.max_items
        fields = [
            {
                "id": f"slot{i}",
                "bind": f"field{i}",
                "kind": "image" if i < c.media_slots else c.kinds[-1],
            }
            for i in range(n)
        ]
        data = plan() | {
            "role": c.role,
            "components": fields,
            "content": {
                v["bind"]: "sample.png" if v["kind"] == "image" else "Value" for v in fields
            },
        }
        source = PagePlan(**data)
        result = rank_layouts(source, spec)
        assert result.candidates, (c.role, result.rejected)
        for choice in result.candidates:
            visited.add(choice.layout_id)
            slide = compile_page(PagePlan(**data, layout_id=choice.layout_id), spec)
            assert slide.plan.content == source.content
            assert all(f["id"] in {e.id for e in slide.elements} for f in fields)
    for role, kinds in [
        ("cover", ["image", "text"]),
        ("case", ["image", "image"]),
        ("case", ["image", "image", "text", "text"]),
        ("process", ["image"] * 3 + ["text"] * 3),
        ("statement", ["metric", "text"]),
        ("timeline", ["metric", "text"] * 3),
    ]:
        fields = [{"id": f"x{n}", "bind": f"x{n}", "kind": k} for n, k in enumerate(kinds)]
        source = PagePlan(
            **(
                plan()
                | {
                    "role": role,
                    "components": fields,
                    "content": {
                        item["id"]: "a.png" if item["kind"] == "image" else "10" for item in fields
                    },
                }
            )
        )
        result = rank_layouts(source, spec)
        assert result.candidates, (role, result.rejected)
        for candidate in result.candidates:
            visited.add(candidate.layout_id)
            slide = compile_page(source.model_copy(update={"layout_id": candidate.layout_id}), spec)
            assert slide.plan.content == source.content
    visited.update(c.layout_id for c in rank_layouts(PagePlan(**series()), spec).candidates)
    assert visited == set(get_args(LayoutId))
