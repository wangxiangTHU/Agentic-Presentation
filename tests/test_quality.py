from pathlib import Path

import pytest
from PIL import Image
from pptx import Presentation
from test_pages import plan
from test_tools import call

from agentic_presentation.tools.api import invoke
from agentic_presentation.tools.workspace import browser_path, office_backend


def setup_page(tmp_path, **opts):
    created = call(tmp_path, "create_presentation_workspace", slide_count=1, **opts)
    args = {"workspace_id": created.workspace_id, "position": 1}
    info = call(tmp_path, "put_slide", **args, plan=plan())
    return args, info


def test_patch(tmp_path):
    args, old = setup_page(tmp_path)
    patch = args | {"element_id": "after", "expected_revision": old.revision, "value": "2026"}
    changed = call(tmp_path, "apply_slide_patch", **patch)
    assert changed.slide.plan.content == {"left": "2018", "right": "2026"}
    assert old.revision != changed.revision
    assert not invoke(tmp_path, "apply_slide_patch", patch).ok
    bad = patch | {"expected_revision": changed.revision, "element_id": "wrong"}
    assert not invoke(tmp_path, "apply_slide_patch", bad).ok
    assert call(tmp_path, "inspect_slide", **args) == changed
    unsafe = plan() | {
        "role": "chart",
        "components": [{"kind": "image", "id": "img", "bind": "a"}],
        "content": {"a": "../outside.png"},
    }
    assert not invoke(
        tmp_path, "put_slide", args | {"expected_revision": changed.revision, "plan": unsafe}
    ).ok
    assert call(tmp_path, "inspect_slide", **args) == changed


def test_incomplete(tmp_path):
    key = call(tmp_path, "create_presentation_workspace", slide_count=2).workspace_id
    state = call(tmp_path, "get_task_status", workspace_id=key)
    assert not state.complete and "slide_count" in state.blockers
    assert not invoke(tmp_path, "export_pptx", {"workspace_id": key}).ok


def test_roundtrip_evidence(tmp_path):
    if not browser_path() or not office_backend():
        pytest.skip("Needs Chromium and an Office renderer")
    args, old = setup_page(tmp_path, aspect="4:3")
    deck = {"workspace_id": args["workspace_id"]}

    def status():
        return call(tmp_path, "validate_deck", **deck)

    preview = call(tmp_path, "render_slide", **args)
    rendered = call(tmp_path, "render_deck", **deck)
    assert rendered.evidence_ids == preview.evidence_ids
    assert Path(rendered.images[0]).is_file()
    assert not status().complete
    # Protocol fixtures exercise state transitions, not a model's judgment.
    review = {
        "verdict": "pass",
        "summary": "Protocol fixture",
        "evidence_id": preview.evidence_ids[0],
    }
    issue = {"severity": "error", "code": "crop", "message": "Clipped"}
    assert not invoke(tmp_path, "record_review", args | {"review": review | {"issues": [issue]}}).ok
    for verdict in ("fail", "unjudgeable"):
        state = call(tmp_path, "record_review", **args, review=review | {"verdict": verdict})
        assert not state.complete and "review_required:1" in state.blockers
    call(tmp_path, "record_review", **args, review=review)
    output = call(tmp_path, "export_pptx", **deck)
    assert output.images and output.evidence_id
    assert not status().complete
    state = call(
        tmp_path, "record_review", **deck, review=review | {"evidence_id": output.evidence_id}
    )
    assert state.complete and status().complete
    assert Presentation(output.path).slides[0].shapes[0].text == plan()["title"]
    for path in (
        Path(output.path),
        Path(output.images[0]),
        Path(preview.images[0]),
        Path(preview.images[0]).with_suffix(".html"),
    ):
        original = path.read_bytes()
        path.write_bytes(b"changed")
        assert not status().complete
        path.write_bytes(original)
        assert status().complete
    call(
        tmp_path,
        "apply_slide_patch",
        **args,
        element_id="title",
        value="New title",
        expected_revision=old.revision,
    )
    assert not status().complete and not status().reviews
    assert not invoke(tmp_path, "record_review", args | {"review": review}).ok
    assert not invoke(tmp_path, "export_pptx", deck).ok
    new = call(tmp_path, "render_slide", **args)
    assert new.evidence_ids != preview.evidence_ids
    assert not invoke(tmp_path, "record_review", args | {"review": review}).ok


def test_media_change(tmp_path):
    if not browser_path():
        pytest.skip("Needs Chromium")
    task = call(tmp_path, "create_presentation_workspace", slide_count=1)
    args = {"workspace_id": task.workspace_id, "position": 1}
    path = Path(task.path) / "assets" / "chart.png"
    Image.new("RGB", (120, 100), "blue").save(path)
    data = plan() | {
        "role": "chart",
        "content": {"value": "chart.png"},
        "components": [{"id": "img", "bind": "value", "kind": "image"}],
    }
    call(tmp_path, "put_slide", **args, plan=data)
    first = call(tmp_path, "render_slide", **args)
    Image.new("RGB", (120, 100), "green").save(path)
    state = call(tmp_path, "get_task_status", workspace_id=task.workspace_id)
    assert first.evidence_ids and not state.slide_evidence
    path.write_bytes(b"corrupt")
    assert not call(tmp_path, "validate_slide", **args).passed


def test_overflow(tmp_path):
    if not browser_path():
        pytest.skip("Needs Chromium")
    args, info = setup_page(tmp_path)
    call(
        tmp_path,
        "apply_slide_patch",
        **args,
        element_id="title",
        value="W" * 85,
        expected_revision=info.revision,
    )
    assert call(tmp_path, "render_slide", **args).overflow == {"1": ["title"]}
    assert not invoke(tmp_path, "export_pptx", {"workspace_id": args["workspace_id"]}).ok


def test_multislide(tmp_path):
    if not browser_path() or not office_backend():
        pytest.skip("Needs Chromium and an Office renderer")
    task = call(tmp_path, "create_presentation_workspace", slide_count=2, language="zh-CN")
    deck = {"workspace_id": task.workspace_id}
    for pos, heading in ((2, "第二页"), (1, "第一页")):
        page = plan() | {"slide_id": f"p{pos}", "title": heading}
        call(tmp_path, "put_slide", **deck, position=pos, plan=page)
    rendered = call(tmp_path, "render_deck", **deck)
    assert len(set(rendered.evidence_ids)) == 2
    output = call(tmp_path, "export_pptx", **deck)
    assert len(output.pixel_deltas) == 2
    assert [s.shapes[0].text for s in Presentation(output.path).slides] == ["第一页", "第二页"]
    assert not call(tmp_path, "validate_deck", **deck).complete
