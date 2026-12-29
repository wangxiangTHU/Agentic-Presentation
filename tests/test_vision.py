"""Visual search exercises real Chromium boards and the MCP sampling protocol."""

import asyncio
import base64
import json
import os
import sys
from io import BytesIO
from pathlib import Path

import pytest
from filelock import FileLock
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
from PIL import Image, ImageChops
from test_atomic import raw
from test_canvas import story
from test_tools import call

from agentic_presentation.tools.api import invoke
from agentic_presentation.tools.workspace import browser_path
from examples.vision_gallery import gallery

TOOL = "refine_slide_design"
JUDGE = {
    "choice": "A",
    "confidence": 0.9,
    "dimension": "hierarchy",
    "target": "title",
    "observation": "The heading is hard to distinguish from body text.",
}
BIGGER = [{"id": "title", "size": 32}]


def start(root, *, locked=False, weak=False, neighbors=False, source=None, rounds=2):
    if not browser_path():
        pytest.skip("Needs Chromium")
    book = call(root, "create_presentation_workspace", slide_count=2 if neighbors else 1)
    base = {"workspace_id": book.workspace_id}
    p = story()
    p["canvas"]["layers"][2]["height"] = 1
    p["canvas"]["layers"][1].update(locked=locked, color="#162130" if weak else "#FFFFFF")
    if source:
        p = call(root, "compose_atomic_slide", **source).plan.model_dump(mode="json")
    current = call(root, "put_slide", **base, position=1, plan=p)
    if neighbors:
        call(root, "put_slide", **base, position=2, plan=p | {"slide_id": "other"})
    renders = call(root, "render_deck", **base)
    return base | {
        "position": 1,
        "goal": "Prioritize the main heading",
        "evidence_id": renders.evidence_ids[0],
        "expected_revision": current.revision,
        "include_neighbors": neighbors,
        "source": source,
        "max_rounds": rounds,
    }


def reply(turn, **values):
    return {"turn_id": turn.turn_id, "judgment": JUDGE | values}


def test_blind_comparison_and_retain_best(tmp_path, monkeypatch):
    args = start(tmp_path)
    first = call(tmp_path, TOOL, **args)
    assert first.status == "needs_review" and not first.plan
    monkeypatch.setattr("agentic_presentation.tools.vision.secrets.choice", lambda _: "B")
    pair = call(tmp_path, TOOL, **args, reply=reply(first, edits=BIGGER))
    assert pair.status == "needs_review" and pair.history[0].difference > 0
    assert "incumbent" not in pair.prompt and "Dispatch" not in pair.prompt
    for choice, confidence in [("tie", 0.99), ("uncertain", 0.87), ("A", 0.64), ("B", 0.98)]:
        stop = call(tmp_path, TOOL, **args, reply=reply(pair, choice=choice, confidence=confidence))
        assert stop.status == "unchanged" and stop.plan is None
    pair2 = call(tmp_path, TOOL, **args, reply=reply(pair, edits=[{"id": "title", "y": 0.77}]))
    assert pair2.history[-1].accepted_alternative
    done = call(
        tmp_path,
        TOOL,
        **args,
        reply=reply(pair2, choice="B", edits=BIGGER, observation="Keep the title. </script>"),
    )
    assert done.status == "proposed" and "limit" in done.reason
    assert done.changed_elements == {"title": ["font_size"]}
    assert done.plan.canvas.layers[1].size == 32 and done.plan.canvas.layers[1].y == 0.5
    assert done.plan.content == {"body": "Shift one"}
    original = call(tmp_path, "inspect_slide", workspace_id=args["workspace_id"], position=1)
    assert original.revision == args["expected_revision"]
    state = call(tmp_path, "get_task_status", workspace_id=args["workspace_id"])
    assert state.slide_evidence[1] == args["evidence_id"] and not state.reviews
    trace = tmp_path / "trace.json"
    trace.write_text(done.model_dump_json(), encoding="utf8")
    report = gallery(tmp_path / args["workspace_id"], [trace, trace])
    assert args["workspace_id"] not in report and "Keep the title. </script>" not in report
    data = json.loads(report.split('id="records">')[1].split("</script>")[0])
    assert len(data["pairs"]) == 2 and len(data["images"]) == 3
    assert [p["kept"] for p in data["pairs"]] == ["A", "B"]


def test_reject_invalid_actions_and_retry(tmp_path):
    args = start(tmp_path)
    first = call(tmp_path, TOOL, **args)
    for change in [
        {"choice": "B"},
        {"target": "ghost"},
        {"edits": BIGGER * 2},
        {"edits": [{"id": "title", "value": "replacement"}]},
        {"approve": True},
    ]:
        assert not invoke(tmp_path, TOOL, args | {"reply": reply(first, **change)}).ok
    for edit in (
        {"id": "body", "size": 12},
        {"id": "title", "focus_x": 0.5},
        {"id": "paper", "x": 2},
    ):
        retry = call(tmp_path, TOOL, **args, reply=reply(first, edits=[edit]))
        assert retry.history[-1].rejection and retry.images == first.images
    retry = call(tmp_path, TOOL, **args, reply=reply(first, edits=[{"id": "title", "y": 2}]))
    assert "overlap" in retry.history[-1].rejection.lower()
    stop = call(tmp_path, TOOL, **args, reply=reply(retry, edits=[{"id": "title", "x": 14}]))
    assert stop.status == "unchanged" and stop.history[-1].rejection
    same = call(tmp_path, TOOL, **args, reply=reply(first, edits=[{"id": "title", "size": 23}]))
    assert same.status == "unchanged" and "Repeated" in same.reason


def test_locked_low_contrast_cannot_pass(tmp_path):
    args = start(tmp_path, weak=True, locked=True, rounds=1)
    first = call(tmp_path, TOOL, **args)
    for action in ({"edits": BIGGER}, {"fix_contrast": True}, {}):
        result = call(tmp_path, TOOL, **args, reply=reply(first, **action))
        assert result.status == "blocked" and not result.plan and result.warnings


def test_source_replay_and_glyph_repair(tmp_path, monkeypatch):
    monkeypatch.setattr("agentic_presentation.tools.vision.secrets.choice", lambda _: "A")
    args = start(tmp_path, source=raw("chart", "consulting"))
    first = call(tmp_path, TOOL, **args)
    assert "wide_chart" in first.prompt
    different = args | {"source": args["source"] | {"theme": "stage"}}
    assert not invoke(tmp_path, TOOL, different).ok
    retry = call(tmp_path, TOOL, **args, reply=reply(first, edits=[{"id": "bar0_0", "width": 4}]))
    assert "only size" in retry.history[-1].rejection
    pair = call(tmp_path, TOOL, **args, reply=reply(retry, treatment="wide_chart"))
    done = call(tmp_path, TOOL, **args, reply=reply(pair, choice="B"))
    rebuilt = call(tmp_path, "compose_atomic_slide", **args["source"], treatment="wide_chart")
    assert done.plan == rebuilt.plan
    weak = start(tmp_path, weak=True)
    turn = call(tmp_path, TOOL, **weak)
    pair = call(tmp_path, TOOL, **weak, reply=reply(turn, fix_contrast=True))
    done = call(tmp_path, TOOL, **weak, reply=reply(pair, choice="B"))
    assert done.status == "proposed" and done.changed_elements == {"title": ["color"]}


def test_evidence_and_neighbors_expire(tmp_path):
    args = start(tmp_path, neighbors=True)
    first = call(tmp_path, TOOL, **args)
    folder = tmp_path / args["workspace_id"]
    answer = args | {"reply": reply(first)}
    assert not invoke(tmp_path, TOOL, answer | {"goal": "Another goal"}).ok
    assert not invoke(tmp_path, TOOL, answer | {"expected_revision": "a" * 64}).ok
    image = Path(first.images[0])
    data = image.read_bytes()
    image.write_bytes(b"stale")
    assert not invoke(tmp_path, TOOL, answer).ok
    image.write_bytes(data)
    call(tmp_path, "render_slide", workspace_id=args["workspace_id"], position=2)
    assert "context changed" in invoke(tmp_path, TOOL, answer).error.message
    current = call(tmp_path, TOOL, **args)
    record = folder / "qa" / f"vision-{current.turn_id}.json"
    record.write_bytes(record.read_bytes() + b" ")
    assert not invoke(tmp_path, TOOL, args | {"reply": reply(current)}).ok
    call(tmp_path, "render_slide", workspace_id=args["workspace_id"], position=1)
    assert "Stale" in invoke(tmp_path, TOOL, answer).error.message


def test_sampling_over_stdio(tmp_path):
    args = start(tmp_path, rounds=1)
    received = []
    folder = tmp_path / args["workspace_id"]

    async def sample(context, params):
        # Protocol fixture: pick the panel whose pixels changed. This is not a quality judgment.
        assert params.includeContext == "none"
        text, picture = [m.content for m in params.messages]
        assert picture.type == "image" and picture.mimeType == "image/png"
        assert str(folder) not in text.text and "Shift one" not in text.text
        with FileLock(folder / ".lock", timeout=0):
            board = Image.open(BytesIO(base64.b64decode(picture.data))).convert("RGB")
        received.append(board)
        if len(received) == 1:
            output = json.dumps(JUDGE | {"edits": BIGGER})
        elif len(received) == 2:
            original = received[0]
            assert board.width > 2 * original.width
            left = board.crop((0, 0, *original.size))
            side = "A" if ImageChops.difference(original, left).getbbox() else "B"
            output = json.dumps(JUDGE | {"choice": side})
        else:
            output = "not a judgment"
        return types.CreateMessageResult(
            role="assistant", model="fixture", content=types.TextContent(type="text", text=output)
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
            manual = await client.call_tool(TOOL, args)
            assert not received and manual.content[1].type == "image"
            auto = await client.call_tool(TOOL, args | {"auto_sample": True})
            assert not auto.isError and len(received) == 2
            result = auto.structuredContent["data"]
            assert result["status"] == "proposed" and result["history"][-1]["accepted_alternative"]
            invalid = await client.call_tool(TOOL, args | {"auto_sample": True})
            assert invalid.structuredContent["data"]["sampling_note"] and len(received) == 3
        async with stdio_client(server) as streams, ClientSession(*streams) as client:
            await client.initialize()
            fallback = await client.call_tool(TOOL, args | {"auto_sample": True})
            data = fallback.structuredContent["data"]
            assert data["status"] == "needs_review" and "unavailable" in data["sampling_note"]

    asyncio.run(exercise())
