"""Synchronous facade over the async MCP client.

One MCP session lives on a background event loop for the life of the process, so
the server (and its retrieval index) is started once rather than per tool call.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import threading
from concurrent.futures import Future

from mcp import Client, StdioServerParameters

from helpmate.core.config import Settings


def default_target(settings: Settings):
    """A remote server when HELPMATE_MCP_URL is set, otherwise a stdio subprocess."""
    if settings.mcp_server_url:
        return settings.mcp_server_url
    env = {**os.environ, "HELPMATE_HOME": str(settings.home)}
    return StdioServerParameters(
        command=sys.executable, args=["-m", "helpmate.mcp_server.server"], env=env)


class MCPToolClient:
    def __init__(self, target, timeout: float = 180.0):
        self._target, self._timeout = target, timeout
        self._loop = asyncio.new_event_loop()
        self._ready: Future = Future()
        threading.Thread(target=self._loop.run_forever, daemon=True, name="mcp-client").start()
        self._task = asyncio.run_coroutine_threadsafe(self._session(), self._loop)
        self.tools: list[dict] = self._ready.result(timeout)

    async def _session(self) -> None:
        # The session is entered and exited by this one task, as anyio requires.
        try:
            async with Client(self._target) as client:
                self._client, self._stop = client, asyncio.Event()
                listed = await client.list_tools()
                self._ready.set_result([
                    {"name": t.name, "description": t.description or "",
                     "parameters": t.input_schema} for t in listed.tools])
                await self._stop.wait()
        except BaseException as exc:
            if not self._ready.done():
                self._ready.set_exception(exc)
            raise

    def call(self, name: str, arguments: dict) -> str:
        future = asyncio.run_coroutine_threadsafe(
            self._client.call_tool(name, arguments), self._loop)
        result = future.result(self._timeout)
        text = "".join(getattr(c, "text", "") for c in result.content)
        if result.is_error:
            return json.dumps({"success": False, "tool_name": name, "error": text})
        return text

    def close(self) -> None:
        self._loop.call_soon_threadsafe(self._stop.set)
        self._task.result(30)
        self._loop.call_soon_threadsafe(self._loop.stop)
