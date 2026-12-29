"""Exercise the selection, local search and independent whole-deck decision."""

import asyncio
import base64
import json
import os
import sys
from io import BytesIO
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
from PIL import Image, ImageChops
from test_atomic import raw
from test_tools import call
from test_vision import BIGGER, JUDGE, start

from agentic_presentation.tools.api import invoke
from examples.vision_gallery import gallery

TOOL = "refine_deck_design"
VERDICT = {"choice": "B", "confidence": 0.9, "observation": "The larger title anchors both pages."}


def setup_deck(root, **options):
    slide = start(root, **options)
    ws = slide["workspace_id"]
    state = call(root, "get_task_status", workspace_id=ws)
    return {
        "workspace_id": ws,
        "goal": slide["goal"],
        "evidence_ids": list(state.slide_evidence.values()),
    }


def select(*positions):
    return {
        "observation": "Make headings easier to scan.",
        "targets": [{"position": i, "goal": f"Clarify heading {i}"} for i in positions],
    }


def answer(root, args, turn, decision):
    return call(root, TOOL, **args, reply={"turn_id": turn.turn_id, "judgment": decision})


def test_global_gate_releases_whole_set_only(tmp_path, monkeypatch):
    args = setup_deck(tmp_path, neighbors=True)
    ws = args["workspace_id"]
    monkeypatch.setattr("agentic_presentation.tools.vision.secrets.choice", lambda _: "A")
    first = call(tmp_path, TOOL, **args)
    assert first.phase == "overview" and not first.changes
    board = answer(tmp_path, args, first, select(2, 1))
    for pos in (2, 1):
        assert board.phase == "slide" and board.position == pos and not board.changes
        pair = answer(tmp_path, args, board, JUDGE | {"edits": BIGGER})
        assert pair.phase == "slide" and not pair.changes
        board = answer(tmp_path, args, pair, JUDGE | {"choice": "B"})
    assert board.phase == "comparison" and not board.changes and not board.original_side
    for choice, confidence in [("A", 1), ("tie", 0.95), ("uncertain", 1), ("B", 0.64)]:
        stop = answer(tmp_path, args, board, VERDICT | {"choice": choice, "confidence": confidence})
        assert stop.status == "unchanged" and stop.images == first.images and not stop.changes
        assert all(p.status == "proposed" for p in stop.reviewed)
    done = answer(tmp_path, args, board, VERDICT)
    assert (
        done.phase == "done" and done.status == "proposed" and done.comparison_id == board.turn_id
    )
    assert [c.position for c in done.changes] == [2, 1]
    for c in done.changes:
        assert c.plan.canvas.layers[1].size == 32
        saved = call(tmp_path, "inspect_slide", workspace_id=ws, position=c.position)
        assert c.expected_revision == saved.revision and c.plan != saved.slide.plan
    state = call(tmp_path, "get_task_status", workspace_id=ws)
    assert list(state.slide_evidence.values()) == args["evidence_ids"] and not state.reviews
    trace = tmp_path / "trace.json"
    trace.write_text(done.model_dump_json(), encoding="utf8")
    report = gallery(tmp_path / ws, [trace, trace])
    data = json.loads(report.split('id="records">')[1].split("</script>")[0])
    assert [p["page"] for p in data["pairs"]] == [2, 1, None]
    assert data["pairs"][-1]["kept"] == "B" and ws not in report
    trace.write_text(
        done.model_copy(update={"original_side": "B"}).model_dump_json(), encoding="utf8"
    )
    with pytest.raises(ValueError, match="sequence"):
        gallery(tmp_path / ws, [trace])


def test_budget_and_stale_context(tmp_path):
    args = setup_deck(tmp_path, neighbors=True) | {"max_pages": 1}
    ws = args["workspace_id"]
    board = call(tmp_path, TOOL, **args)

    def attempt(value, **updates):
        return invoke(
            tmp_path,
            TOOL,
            args | {"reply": {"turn_id": board.turn_id, "judgment": value}} | updates,
        )

    for invalid in [JUDGE, VERDICT, select(1, 2), select(1, 1), select(3)]:
        assert not attempt(invalid).ok
    assert attempt(select()).data.status == "unchanged"
    assert not attempt(select(1), goal="different").ok
    assert not attempt(select(1), max_pages=3).ok
    assert not invoke(tmp_path, TOOL, args | {"evidence_ids": args["evidence_ids"][::-1]}).ok
    assert not invoke(tmp_path, TOOL, args | {"sources": [raw("chart", "consulting")]}).ok
    image = Path(board.images[0])
    content = image.read_bytes()
    image.write_bytes(b"changed")
    assert not attempt(select(1)).ok
    image.write_bytes(content)
    call(tmp_path, "render_slide", workspace_id=ws, position=2)
    assert "Stale" in attempt(select(1)).error.message
    state = call(tmp_path, "get_task_status", workspace_id=ws)
    assert (
        "context changed"
        in attempt(select(1), evidence_ids=list(state.slide_evidence.values())).error.message
    )


def test_blocked_page_stops_review(tmp_path):
    args = setup_deck(tmp_path, locked=True, weak=True)
    first = call(tmp_path, TOOL, **args)
    slide = answer(tmp_path, args, first, select(1))
    done = answer(tmp_path, args, slide, JUDGE)
    assert done.status == "blocked" and done.reviewed[0].warnings
    assert not done.changes and not done.verdict


def test_deck_sampling_stdio(tmp_path):
    source = raw("chart", "consulting")
    args = setup_deck(tmp_path, source=source) | {
        "sources": [source],
        "max_pages": 1,
        "auto_sample": True,
    }
    seen = []

    async def sample(ctx, params):
        prompt, picture = [m.content for m in params.messages]
        assert params.includeContext == "none" and str(tmp_path) not in prompt.text
        board = Image.open(BytesIO(base64.b64decode(picture.data))).convert("RGB")
        seen.append(board)
        if len(seen) == 1:
            decision = select(1)
        elif len(seen) == 2:
            assert "wide_chart" in prompt.text
            decision = JUDGE | {"treatment": "wide_chart"}
        else:
            # Select the changed pixels at both scales regardless of side assignment.
            reference = seen[1] if len(seen) == 3 else seen[0]
            assert board.width > 2 * reference.width
            left = board.crop((0, 0, *reference.size))
            choice = "A" if ImageChops.difference(reference, left).getbbox() else "B"
            decision = (JUDGE if len(seen) == 3 else VERDICT) | {"choice": choice}
        return types.CreateMessageResult(
            role="assistant",
            model="fixture",
            content=types.TextContent(type="text", text=json.dumps(decision)),
        )

    async def exercise():
        server = StdioServerParameters(
            command=sys.executable,
            args=["-m", "agentic_presentation", "--root", str(tmp_path), "serve"],
            env=dict(os.environ),
        )
        async with (
            stdio_client(server) as streams,
            ClientSession(*streams, sampling_callback=sample) as client,
        ):
            await client.initialize()
            result = await client.call_tool(TOOL, args)
            assert not result.isError and len(seen) == 4
            data = result.structuredContent["data"]
            assert data["status"] == "proposed" and len(data["changes"]) == 1

    asyncio.run(exercise())
