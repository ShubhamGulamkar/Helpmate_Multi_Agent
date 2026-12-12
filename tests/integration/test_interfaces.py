import json

from fastapi.testclient import TestClient

from helpmate.api.app import app
from helpmate.core.config import get_settings
from helpmate.mcp_client.client import MCPToolClient, default_target


def test_health_does_not_need_a_runtime():
    assert TestClient(app).get("/health").status_code == 200


def test_mcp_server_over_stdio(tmp_path):
    from dataclasses import replace
    client = MCPToolClient(default_target(replace(get_settings(), mcp_server_url=None)))
    try:
        assert {"get_ticket", "search_knowledge_base", "escalate_ticket"} <= {
            t["name"] for t in client.tools}
        found = json.loads(client.call("get_ticket", {"ticket_id": "TCK-00001"}))
        assert found["found"]
    finally:
        client.close()
