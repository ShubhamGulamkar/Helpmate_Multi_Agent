"""Offline fixtures: a scripted LLM and the real MCP server running in memory."""
import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from helpmate.core.config import get_settings
from helpmate.domain.schemas import Claim, CriticReview, RCANote
from helpmate.mcp_server.server import create_server
from helpmate.services.ticket_service import create_runtime
from helpmate.tools import ToolContext

ROOT = Path(__file__).resolve().parents[1]
CALLS = {
    "search_knowledge_base": {"query": "CRM outage"},
    "search_similar_tickets": {"query": "CRM outage"},
    "get_asset_details": {"affected_system": "CRM"},
    # Deliberately wrong ticket ID: the agent layer must replace it.
    "escalate_ticket": {"ticket_id": "SOMEONE-ELSE", "reason": "outage",
                        "suggested_problem_summary": "CRM outage"},
}


class FakeLLM:
    """Each specialist calls its tools once; the supervisor follows `route`."""

    def __init__(self, route=(), schema=None, tools=()):
        self.route, self.schema, self.tools = list(route), schema, tools

    def bind_tools(self, tools):
        return FakeLLM(tools=[t["function"]["name"] for t in tools])

    def with_structured_output(self, schema):
        child = FakeLLM(schema=schema)
        child.route = self.route
        return child

    def invoke(self, messages):
        if self.schema is RCANote:
            ticket_id = messages[-1].content.split('"ticket_id": "')[1].split('"')[0]
            return RCANote(ticket_id=ticket_id, summary="P1 CRM outage; cause not established.",
                           claims=[Claim(text="Users cannot reach CRM.", source_ids=[ticket_id])])
        if self.schema is CriticReview:
            return CriticReview(supported_claims=["C1"])
        if self.schema is not None:
            return self.schema(next_agent=self.route.pop(0) if self.route else "finish")
        if any(m.type == "tool" for m in messages):
            return AIMessage(content="done")
        return AIMessage(content="", tool_calls=[
            {"name": n, "args": CALLS[n], "id": n} for n in self.tools if n in CALLS])


@pytest.fixture
def make_runtime(tmp_path):
    shutil.copytree(ROOT / "data", tmp_path / "data")
    created = []

    def build(route=()):
        settings = replace(get_settings(), home=tmp_path, eval_fixtures=False)
        server = create_server(ToolContext(project_root=tmp_path))
        runtime = create_runtime(settings, llm=FakeLLM(route), mcp_target=server)
        created.append(runtime)
        return runtime

    yield build
    for runtime in created:
        runtime["mcp"].close()
