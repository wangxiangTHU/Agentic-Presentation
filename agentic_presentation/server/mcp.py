"""Local stdio transport. The host retains all reasoning and model credentials."""

import asyncio
import base64
from pathlib import Path

from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from agentic_presentation.tools.api import TOOLS, invoke


def make_server(root: Path) -> Server:
    server = Server("agentic-presentation")

    @server.list_tools()
    async def list_tools() -> list[types.Tool]:
        return [types.Tool(**tool.schema()) for tool in TOOLS.values()]

    @server.call_tool(validate_input=False)
    async def call_tool(name: str, arguments: dict) -> types.CallToolResult:
        result = await asyncio.to_thread(invoke, root, name, arguments)
        content = [types.TextContent(type="text", text=result.model_dump_json())]
        for image in result.images:
            data = base64.b64encode(Path(image).read_bytes()).decode("ascii")
            content.append(types.ImageContent(type="image", mimeType="image/png", data=data))
        return types.CallToolResult(
            content=content, structuredContent=result.model_dump(mode="json"), isError=not result.ok
        )

    return server


async def serve(root: Path) -> None:
    server = make_server(root)
    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())
