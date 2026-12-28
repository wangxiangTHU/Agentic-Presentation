import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agentic_presentation.tools.api import TOOLS, invoke


def call(root, tool, **args):
    result = invoke(root, tool, args)
    jsonschema.validate(result.model_dump(mode="json"), TOOLS[tool].schema()["outputSchema"])
    assert result.ok, result.error
    return result.data


def test_cli(tmp_path):
    cmd = [
        sys.executable,
        "-m",
        "agentic_presentation",
        "--root",
        str(tmp_path),
        "call",
        "create_presentation_workspace",
    ]
    for raw, ok in [('{"slide_count":2}', True), ("bad", False), ('{"slide_count":0}', False)]:
        run = subprocess.run(cmd, input=raw, text=True, capture_output=True, check=False)
        assert (run.returncode == 0) == ok
        assert json.loads(run.stdout)["ok"] == ok


def test_protocol(tmp_path):
    async def check():
        config = StdioServerParameters(
            command=sys.executable,
            args=["-m", "agentic_presentation", "--root", str(tmp_path), "serve"],
            env=dict(os.environ),
        )
        async with stdio_client(config) as streams, ClientSession(*streams) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            assert {t.name for t in tools} == set(TOOLS)
            for tool in tools:
                jsonschema.Draft202012Validator.check_schema(tool.inputSchema)
                jsonschema.Draft202012Validator.check_schema(tool.outputSchema)
            response = await session.call_tool("get_capabilities", {})
            assert response.structuredContent["data"]["editable_pptx"]
            bad = await session.call_tool("create_presentation_workspace", {"slide_count": 0})
            assert bad.isError and bad.structuredContent["error"]["code"] == "invalid_input"
            created = await session.call_tool("create_presentation_workspace", {"slide_count": 1})
            key = created.structuredContent["data"]["workspace_id"]
            assets = await session.call_tool("list_assets", {"workspace_id": key})
            assert assets.structuredContent["data"]["files"] == []
            draft = {
                "slide_id": "custom",
                "title": "One idea",
                "purpose": "Design",
                "role": "cover",
                "canvas": {
                    "layers": [
                        {
                            "id": "title",
                            "kind": "text",
                            "x": 1,
                            "y": 1,
                            "width": 8,
                            "height": 0.1,
                            "size": 34,
                            "grow": True,
                        }
                    ]
                },
            }
            proof = await session.call_tool(
                "preflight_canvas",
                {"workspace_id": key, "plans": [draft], "measure_text": False, "repair": True},
            )
            checked = proof.structuredContent["data"]
            assert checked["ready"] and checked["pages"][0]["changes"][0]["field"] == "height"
            saved = await session.call_tool(
                "put_slide",
                {"workspace_id": key, "position": 1, "plan": checked["pages"][0]["plan"]},
            )
            assert saved.structuredContent["data"]["slide"]["elements"][0]["text"] == "One idea"

    asyncio.run(check())


def test_text_and_paths(tmp_path):
    task = call(tmp_path, "create_presentation_workspace", slide_count=1)
    assets = Path(task.path) / "assets"
    (assets / "资料.md").write_text("a" * 12000 + "第二段", encoding="utf8")
    args = {"workspace_id": task.workspace_id}
    assert len(call(tmp_path, "list_assets", **args).files) == 1
    assert call(tmp_path, "inspect_source", **args, name="资料.md", page=2).lines == ["第二段"]
    for name in ("../task.json", "C:\\notes.txt", "/etc/passwd", "nul.txt", "example.txt:stream"):
        assert not invoke(tmp_path, "inspect_source", dict(args, name=name)).ok
    assert not invoke(tmp_path, "list_assets", {"workspace_id": ".."}).ok
    assert not invoke(tmp_path, "inspect_source", dict(args, name="资料.md", page=3)).ok


def test_pdf(tmp_path):
    pytest.importorskip("pdfplumber")
    from PIL import Image
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    task = call(tmp_path, "create_presentation_workspace", slide_count=1)
    assets = Path(task.path) / "assets"
    pdf = canvas.Canvas(str(assets / "report.pdf"), pagesize=(400, 500))
    pdf.drawImage(ImageReader(Image.new("RGB", (40, 30), "blue")), 20, 350, 150, 90)
    pdf.drawString(20, 325, "Figure 1")
    for i in range(3):
        pdf.line(20, 200 + i * 30, 220, 200 + i * 30)
        pdf.line(20 + i * 100, 200, 20 + i * 100, 260)
    pdf.drawString(30, 240, "Month")
    pdf.drawString(130, 240, "Units")
    pdf.drawString(30, 210, "May")
    pdf.drawString(130, 210, "70")
    pdf.showPage()
    pdf.drawString(20, 450, "Second page")
    pdf.save()
    source = call(tmp_path, "inspect_source", workspace_id=task.workspace_id, name="report.pdf")
    assert source.page_count == 2 and source.tables[0][1] == ["May", "70"]
    figure = source.figures[0]
    assert figure.bbox == (20, 60, 170, 150) and figure.nearby_text == "Figure 1"
    with Image.open(assets / figure.asset) as image:
        assert image.size == (300, 180) and image.getpixel((10, 10)) == (0, 0, 255)
