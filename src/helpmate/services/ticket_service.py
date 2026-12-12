"""Application service used by the CLI, API, UI and evaluation suite."""
from __future__ import annotations

import atexit
import logging
import sqlite3
import threading
import uuid

import pandas as pd
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from helpmate.core.config import Settings, get_settings
from helpmate.graph.builder import build_graph
from helpmate.mcp_client.client import MCPToolClient, default_target
from helpmate.tools import ToolContext

log = logging.getLogger(__name__)
_runtime: dict | None = None
_lock = threading.Lock()


class ToolInfo:
    def __init__(self, name: str):
        self.name = name


def create_runtime(settings: Settings | None = None, llm=None, mcp_target=None) -> dict:
    """Build every dependency. Tests inject a fake LLM and an in-memory MCP server."""
    settings = settings or get_settings()
    if llm is None:
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is missing. Copy .env.example to .env.")
        from langchain_openai import ChatOpenAI
        llm = ChatOpenAI(model=settings.model, temperature=settings.temperature,
                         api_key=settings.openai_api_key, timeout=60, max_retries=3)

    def load(name: str) -> pd.DataFrame:
        return pd.read_csv(settings.data_dir / name, dtype=str).fillna("")

    tickets, heldout = load("tickets.csv"), load("heldout_tickets.csv")
    settings.var_dir.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(settings.var_dir / "checkpoints.sqlite", check_same_thread=False)
    checkpointer = SqliteSaver(connection)
    checkpointer.setup()
    mcp = MCPToolClient(mcp_target or default_target(settings))
    return {
        "tickets": tickets,
        "all_tickets": pd.concat([tickets, heldout], ignore_index=True)
        .drop_duplicates("ticket_id"),
        "tools": [ToolInfo(t["name"]) for t in mcp.tools],
        "context": ToolContext(project_root=settings.home),
        "mcp": mcp,
        "graph": build_graph(llm, mcp, settings, checkpointer),
        "checkpoint_connection": connection,
    }


def get() -> dict:
    global _runtime
    with _lock:
        if _runtime is None:
            _runtime = create_runtime()
            atexit.register(_runtime["mcp"].close)
    return _runtime


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": 100}


def _response(state: dict, thread_id: str) -> dict:
    defaults = {
        "rca_note": None, "critic_review": {}, "citation_validation": {}, "evidence": [],
        "revision_count": 0, "needs_human": False, "scope_decision": "in_scope",
        "metadata_conflicts": [], "rca_requires_review": False, "human_review_reasons": [],
        "approval_status": "not_required", "approval_decision": None, "selected_tools": [],
        "tool_results": [], "agent_reports": [], "trajectory": [], "errors": [],
        "final_response": "", "status": "completed", "success": True,
    }
    result = {key: state.get(key, default) for key, default in defaults.items()}
    result.update(
        thread_id=thread_id, ticket_id=state.get("ticket_id"),
        iterations=state.get("supervisor_turns", 0),
        decision_summary=state.get("investigation_summary") or result["final_response"])
    return result


def run_ticket(tid: str, thread_id: str | None = None, runtime: dict | None = None) -> dict:
    rt = runtime or get()
    matched = rt["all_tickets"][rt["all_tickets"]["ticket_id"] == str(tid)]
    if matched.empty:
        raise ValueError(f"Ticket {tid} was not found.")
    thread_id = thread_id or f"helpmate-{tid}-{uuid.uuid4().hex[:10]}"
    if rt["graph"].get_state(_config(thread_id)).values:
        raise ValueError(f"Thread {thread_id} already exists.")
    log.info("Investigating ticket=%s thread=%s", tid, thread_id)
    state = rt["graph"].invoke(
        {"ticket_id": str(tid), "ticket": matched.iloc[0].to_dict(), "success": True},
        config=_config(thread_id))
    return _response(state, thread_id)


def get_run(thread_id: str, runtime: dict | None = None) -> dict:
    rt = runtime or get()
    state = rt["graph"].get_state(_config(thread_id)).values
    if not state:
        raise ValueError(f"Unknown thread: {thread_id}")
    return _response(state, thread_id)


def resume_ticket(thread_id: str, approved: bool, comment: str = "", reviewer: str = "",
                  runtime: dict | None = None) -> dict:
    rt = runtime or get()
    with _lock:  # one decision per pending approval
        if "human_approval" not in rt["graph"].get_state(_config(thread_id)).next:
            raise ValueError(f"Thread {thread_id} has no pending approval.")
        state = rt["graph"].invoke(
            Command(resume={"approved": approved, "comment": comment, "reviewer": reviewer}),
            config=_config(thread_id))
    return _response(state, thread_id)
