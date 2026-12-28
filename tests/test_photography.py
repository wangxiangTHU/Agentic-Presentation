"""Image slot contracts, theme resolution and native PowerPoint crop parity."""

from pathlib import Path

import pytest
from PIL import Image
from pptx import Presentation
from test_tools import call

from agentic_presentation.engines.html import html
from agentic_presentation.engines.pptx import render_presentation, verify_pptx
from agentic_presentation.schemas import PagePlan
from agentic_presentation.tools.layouts import compile_page, rank_layouts
from agentic_presentation.tools.themes import PRESETS
from agentic_presentation.tools.workspace import Task
from examples.warehouse import plans


@pytest.mark.parametrize("name", list(PRESETS))
def test_preset_is_editable_and_all_pages_fit(tmp_path, name):
    d = call(tmp_path, "get_design_system", theme=name)
    original = PRESETS[name].model_copy()
    assert d.tokens == original
    d.tokens.font_family = "Test"
    assert PRESETS[name] == original
    task = Task(slide_count=10, design=d)
    for p in plans():
        plan = PagePlan(**p)
        ranked = rank_layouts(plan, task)
        assert ranked.candidates, (name, plan.slide_id, ranked.rejected)
        slide = compile_page(
            plan.model_copy(update={"layout_id": ranked.candidates[0].layout_id}), task
        )
        assert slide.tokens.background == (
            original.foreground if plan.tone == "contrast" else original.background
        )
        assert slide.tokens.font_family == "Test"


def test_ratio_changes_selected_layout_and_bad_asset_blocks(tmp_path):
    workspace = call(tmp_path, "create_presentation_workspace", slide_count=1)
    asset = Path(workspace.path) / "assets" / "aisle.jpg"
    p = plans()[0]

    def assign():
        return call(
            tmp_path, "allocate_deck_layouts", workspace_id=workspace.workspace_id, plans=[p]
        )

    asset.write_bytes(b"not a jpeg")
    assert not assign().ready
    for size, layout in [((80, 100), "photo-cover"), ((300, 100), "panorama")]:
        Image.new("RGB", size, "navy").save(asset)
        row = assign().pages[0]
        assert row.selected == layout
        assert row.candidates[0].image_fit["aisle"] > 0.8


@pytest.mark.parametrize("size", [(300, 80), (60, 200)])
def test_asymmetric_crop_preserves_source_and_matches_css(tmp_path, size):
    p = plans()[0]
    p["components"][0].update(focus_x=0.25, focus_y=0.75)
    asset = tmp_path / "aisle.jpg"
    Image.new("RGB", size, "orange").save(asset)
    slide = compile_page(PagePlan(**(p | {"layout_id": "photo-left"})), Task(slide_count=1))
    assert "object-fit:cover;object-position:25.0% 75.0%" in html(slide, tmp_path)
    output = render_presentation([slide], tmp_path / "crop.pptx", tmp_path)
    pic = next(s for s in Presentation(output).slides[0].shapes if s.name == "aisle")
    assert pic.image.blob == asset.read_bytes()
    ratio = (pic.width / pic.height) / (size[0] / size[1])
    lost_x = max(0, 1 - ratio)
    lost_y = max(0, 1 - 1 / ratio)
    assert (pic.crop_left, pic.crop_right, pic.crop_top, pic.crop_bottom) == pytest.approx(
        [lost_x * 0.25, lost_x * 0.75, lost_y * 0.75, lost_y * 0.25], abs=1e-5
    )


def test_picture_identity_and_media_discovery(tmp_path):
    p = plans()[5]
    contract = call(tmp_path, "query_layouts", plan=p).layouts[0]
    assert contract.image_counts == (1, 2, 3)
    for name, color in [("scan.jpg", "navy"), ("dock.jpg", "orange")]:
        Image.new("RGB", (120, 80), color).save(tmp_path / name)
    slide = compile_page(PagePlan(**(p | {"layout_id": "diptych"})), Task(slide_count=1))
    target = render_presentation([slide], tmp_path / "photo.pptx", tmp_path)
    (tmp_path / "scan.jpg").write_bytes((tmp_path / "dock.jpg").read_bytes())
    with pytest.raises(ValueError, match="Picture source mismatch for scan"):
        verify_pptx(target, [slide], tmp_path)


def test_gallery_rejects_missing_or_wrong_caption(tmp_path):
    p = plans()[5]

    def rank():
        return call(tmp_path, "query_layouts", plan=p).ranking

    assert [c.layout_id for c in rank().candidates] == ["diptych"]
    p["components"][-1]["kind"] = "metric"
    assert "caption" in rank().rejected["diptych"]
    del p["content"][p["components"].pop()["bind"]]
    assert not rank().candidates
