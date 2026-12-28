"""Regression checks for simultaneous edits, semantic fills and non-writing repair."""

from pathlib import Path

import pytest
from pptx import Presentation
from pptx.dml.color import RGBColor
from test_atomic import raw
from test_canvas import story
from test_tools import call

from agentic_presentation.engines.html import html
from agentic_presentation.engines.pptx import render_presentation, verify_pptx
from agentic_presentation.tools.api import invoke
from agentic_presentation.tools.atomic_themes import palettes
from agentic_presentation.tools.workspace import browser_path


def saved(root, plan):
    book = call(root, "create_presentation_workspace", slide_count=1)
    args = {"workspace_id": book.workspace_id, "position": 1}
    page = call(root, "put_slide", **args, plan=plan)
    return args, page


def bars(slide):
    return {e.id: e for e in slide.elements if e.role == "bar"}


@pytest.mark.parametrize("theme", ["tech", "stage", "consulting", "magazine"])
def test_peak_follows_data_through_patch_and_export(tmp_path, theme):
    source = raw("chart", theme)
    tokens = palettes()[theme]
    plan = call(tmp_path, "compose_atomic_slide", **source).plan
    args, page = saved(tmp_path, plan.model_dump())
    assert bars(page.slide)["bar0_0"].fill == tokens.accent
    new = plan.content["bar0_1"].model_dump() | {"value": 100}
    changed = call(
        tmp_path,
        "apply_slide_patch",
        **args,
        expected_revision=page.revision,
        element_id="bar0_1",
        value=new,
    )
    drawn = bars(changed.slide)
    assert drawn["bar0_1"].fill == tokens.accent
    assert drawn["bar0_0"].fill == tokens.neutral_bar
    assert drawn["bar0_0"].width == pytest.approx(drawn["bar0_1"].width * 0.28)
    assert tokens.accent in html(changed.slide, None).split('id="bar0_1"')[1].split(">")[0]
    path = render_presentation([changed.slide], tmp_path / "orders.pptx")
    deck = Presentation(path)
    shape = next(s for s in deck.slides[0].shapes if s.name == "bar0_1")
    assert str(shape.fill.fore_color.rgb) == tokens.accent[1:]
    if theme == "tech":
        shape.width += 1000
    else:
        shape.fill.fore_color.rgb = RGBColor.from_string(tokens.neutral_bar[1:])
    deck.save(path)
    with pytest.raises(ValueError, match="bar0_1"):
        verify_pptx(path, [changed.slide])


def test_dual_ties_zero_and_literal_color(tmp_path):
    plan = call(tmp_path, "compose_atomic_slide", **raw("dual")).plan
    tokens = palettes()["tech"]
    frame = next(f for f in plan.canvas.layers if f.id == "bar0_1")
    frame.fill = "#FD437A"
    args, page = saved(tmp_path, plan.model_dump())
    edits = {
        key: plan.content[key].model_dump() | {"value": n}
        for key, n in [("bar0_0", 0), ("bar0_1", 7), ("bar1_3", 8)]
    }
    preview = call(
        tmp_path,
        "propose_slide_revision",
        **args,
        expected_revision=page.revision,
        edits=edits,
        measure_text=False,
    )
    assert not preview.measured and not preview.ready and not preview.images
    assert preview.changed_elements["bar0_0"] == ["removed"]
    assert "fill" in preview.changed_elements["bar0_2"]
    assert call(tmp_path, "inspect_slide", **args) == page
    changed = call(
        tmp_path,
        "put_slide",
        **args,
        plan=preview.plan.model_dump(),
        expected_revision=preview.expected_revision,
    )
    drawn = bars(changed.slide)
    assert drawn["bar0_1"].fill == "#FD437A"
    assert drawn["bar0_2"].fill == tokens.accent
    for key in ("bar1_0", "bar1_2", "bar1_3"):
        assert drawn[key].fill == tokens.accent
        assert drawn[key].width == pytest.approx(drawn["bar0_2"].width * 8 / 12)
    assert not invoke(
        tmp_path, "propose_slide_revision", args | {"expected_revision": page.revision}
    ).ok


def test_batch_is_atomic_and_validates_final_bindings(tmp_path):
    plan = call(tmp_path, "compose_atomic_slide", **raw("chart")).plan
    args, page = saved(tmp_path, plan.model_dump())
    args.update(expected_revision=page.revision, measure_text=False)
    a, b = [plan.content[key].model_dump() for key in ("bar0_0", "bar0_1")]
    for edits in [{"bar0_0": b}, {"title": "New", "missing": "bad"}]:
        assert not invoke(tmp_path, "propose_slide_revision", args | {"edits": edits}).ok
    preview = call(tmp_path, "propose_slide_revision", **args, edits={"bar0_0": b, "bar0_1": a})
    assert preview.plan.content["bar0_1"].label == a["label"]
    assert call(tmp_path, "inspect_slide", workspace_id=args["workspace_id"], position=1) == page


@pytest.mark.parametrize("locked", [False, True])
def test_measured_repair_preserves_original_evidence(tmp_path, locked):
    if not browser_path():
        pytest.skip("Needs Chromium")
    plan = story()
    plan["canvas"]["layers"][1].update(color="#122232", locked=locked)
    args, page = saved(tmp_path, plan)
    old = call(tmp_path, "render_slide", **args)
    png = Path(old.images[0]).read_bytes()
    proposal = call(
        tmp_path,
        "propose_slide_revision",
        **args,
        expected_revision=page.revision,
        edits={"body": "New text"},
        repair=True,
    )
    assert proposal.measured and proposal.ready is not locked
    assert Path(proposal.images[0]).is_file()
    assert proposal.weak_before[0].id == "title"
    assert bool(proposal.weak_after) == locked
    assert proposal.recolored == ([] if locked else ["title"])
    assert any(change.field == "height" for change in proposal.adjustments)
    assert call(tmp_path, "inspect_slide", **args) == page
    assert Path(old.images[0]).read_bytes() == png
    assert (
        call(tmp_path, "render_deck", workspace_id=args["workspace_id"]).evidence_ids
        == old.evidence_ids
    )
