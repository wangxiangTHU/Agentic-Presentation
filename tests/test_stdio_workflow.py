"""Run the same protocol fixture as tests/mcp/check.mjs over an actual stdio pipe."""

import asyncio
import base64
import json
import os
import sys
from pathlib import Path
from time import monotonic

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agentic_presentation.tools.workspace import browser_path, office_backend


def test_stdio_workflow(tmp_path):
    if not browser_path() or not office_backend():
        pytest.skip("Needs Chromium and an Office renderer")
    asyncio.run(scenario(tmp_path))


async def scenario(root):
    started = monotonic()
    plan = json.loads((Path(__file__).parent / "mcp" / "scenario.json").read_text(encoding="utf8"))
    config = StdioServerParameters(
        command=sys.executable,
        args=["-m", "agentic_presentation", "--root", str(root), "serve"],
        env=dict(os.environ),
    )
    async with stdio_client(config) as streams, ClientSession(*streams) as session:
        await session.initialize()
        tools = await session.list_tools()
        count = 0

        async def call(name, args, image=False):
            nonlocal count
            response = await session.call_tool(name, args)
            assert not response.isError, response.content[0].text[:300]
            data = response.structuredContent
            assert data["ok"]
            if image:
                png = next(v for v in response.content if v.type == "image")
                assert png.mimeType == "image/png"
                assert base64.b64decode(png.data) == Path(data["images"][0]).read_bytes()
            count += 1
            return data["data"]

        profile = await call("get_capabilities", {})
        assert profile["html_screenshot"] and profile["pptx_preview"]
        created = await call("create_presentation_workspace", {"slide_count": 1})
        deck = {"workspace_id": created["workspace_id"]}
        page = deck | {"position": 1}
        allocation = await call(
            "allocate_deck_layouts", deck | {"plans": [plan], "measure_text": True}
        )
        assert allocation["ready"] and allocation["measured"]
        plan["layout_id"] = allocation["pages"][0]["selected"]
        info = await call("put_slide", page | {"plan": plan})
        assert info["slide"]["plan"]["layout_id"] == plan["layout_id"]
        first = await call("render_slide", page, True)
        await call(
            "record_review",
            page
            | {
                "review": {
                    "evidence_id": first["evidence_ids"][0],
                    "verdict": "fail",
                    "summary": "Protocol fixture: pluralize days.",
                }
            },
        )
        await call(
            "apply_slide_patch",
            page
            | {
                "expected_revision": info["revision"],
                "element_id": "second",
                "value": "Trial B   6 days",
            },
        )
        assert not (await call("get_task_status", deck))["reviews"]
        new = await call("render_slide", page, True)
        assert first["evidence_ids"] != new["evidence_ids"]
        fixture = {"verdict": "pass", "summary": "Automated protocol fixture only"}
        await call(
            "record_review", page | {"review": fixture | {"evidence_id": new["evidence_ids"][0]}}
        )
        await call("render_deck", deck, True)
        exported = await call("export_pptx", deck, True)
        await call(
            "record_review", deck | {"review": fixture | {"evidence_id": exported["evidence_id"]}}
        )
        assert (await call("validate_deck", deck))["complete"]
        print(
            len(tools.tools),
            count,
            round(monotonic() - started, 2),
            exported["renderer"],
            exported["pixel_deltas"],
        )
