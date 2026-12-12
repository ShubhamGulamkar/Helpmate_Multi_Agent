"""HelpMate MCP server: publishes the IT-support tools over the Model Context Protocol.

    helpmate-mcp                              # stdio (any MCP client)
    helpmate-mcp --transport streamable-http  # HTTP on 127.0.0.1:8001/mcp
"""
from __future__ import annotations

import argparse
import logging
import sys

from mcp.server.mcpserver import MCPServer

from helpmate.core.config import get_settings
from helpmate.tools import ToolContext, build_toolset


def create_server(context: ToolContext | None = None) -> MCPServer:
    context = context or ToolContext(project_root=get_settings().home)
    server = MCPServer("helpmate-it-support", log_level="WARNING")
    for spec in build_toolset(context):
        server.add_tool(spec.func, name=spec.name, description=spec.description,
                        structured_output=False)
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="HelpMate MCP tool server")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()

    # stdout carries the protocol in stdio mode, so logs must go to stderr.
    logging.basicConfig(level=logging.INFO, stream=sys.stderr)
    server = create_server()
    if args.transport == "stdio":
        server.run("stdio")
    else:
        server.run("streamable-http", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
