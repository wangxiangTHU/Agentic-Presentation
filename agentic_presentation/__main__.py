"""CLI fallback and stdio server entry point."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from .tools.api import TOOLS, Error, Result, invoke


def main() -> int:
    parser = argparse.ArgumentParser(prog="agentic-presentation")
    parser.add_argument("--root", type=Path, default=Path(".presentation-workspaces"))
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("serve")
    sub.add_parser("tools")
    call = sub.add_parser("call")
    call.add_argument("tool")
    call.add_argument("arguments", nargs="?", default="-", help="JSON object or '-' for stdin")
    opts = parser.parse_args()
    if opts.action == "serve":
        from .server.mcp import serve

        asyncio.run(serve(opts.root.resolve()))
        return 0
    if opts.action == "tools":
        print(json.dumps([t.schema() for t in TOOLS.values()]))
        return 0
    try:
        args = json.loads(sys.stdin.buffer.read() if opts.arguments == "-" else opts.arguments)
        result = invoke(opts.root, opts.tool, args)
    except (ValueError, UnicodeError) as exc:
        result = Result(ok=False, error=Error(code="invalid_json", message=str(exc)))
    print(json.dumps(result.model_dump(mode="json")))
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
