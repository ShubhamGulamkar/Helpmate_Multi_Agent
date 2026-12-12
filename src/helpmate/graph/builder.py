"""Wires the agents into the multi-agent LangGraph."""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from helpmate.agents.specialists import SPECIALISTS, SpecialistAgent, cold_start_fixture
from helpmate.agents.supervisor import SupervisorAgent
from helpmate.core.config import Settings
from helpmate.graph.approval import human_approval
from helpmate.graph.intake import guardrail, security_hold, triage
from helpmate.graph.rca import RCANodes, finalize
from helpmate.graph.state import HelpMateState


def build_graph(llm, mcp, settings: Settings, checkpointer):
    graph = StateGraph(HelpMateState)
    rca = RCANodes(llm, settings.max_revisions)
    interceptor = cold_start_fixture if settings.eval_fixtures else None

    graph.add_node("guardrail", guardrail)
    graph.add_node("triage", triage)
    graph.add_node("security_hold", security_hold)
    graph.add_node("supervisor", SupervisorAgent(llm, settings.max_supervisor_turns))
    for name, spec in SPECIALISTS.items():
        graph.add_node(name, SpecialistAgent(
            spec, llm, mcp, settings.max_agent_steps, interceptor))
        graph.add_edge(name, "supervisor")
    graph.add_node("rca_drafter", rca.draft)
    graph.add_node("citation_validator", rca.validate)
    graph.add_node("critic", rca.review)
    graph.add_node("finalize", finalize)
    graph.add_node("human_approval", human_approval)

    graph.add_edge(START, "guardrail")
    graph.add_conditional_edges(
        "guardrail", lambda s: "security_hold" if s["injection_detected"] else "triage",
        ["security_hold", "triage"])
    graph.add_conditional_edges(
        "triage", lambda s: END if s["scope_decision"] == "out_of_scope" else "supervisor",
        [END, "supervisor"])
    graph.add_conditional_edges(
        "supervisor",
        lambda s: "rca_drafter" if s["next_agent"] == "finish" else s["next_agent"],
        ["rca_drafter", *SPECIALISTS])
    graph.add_conditional_edges(
        "rca_drafter", lambda s: "finalize" if s.get("rca_error") else "citation_validator",
        ["finalize", "citation_validator"])
    graph.add_edge("citation_validator", "critic")
    graph.add_conditional_edges("critic", rca.after_review, ["rca_drafter", "finalize"])
    graph.add_edge("security_hold", "finalize")
    graph.add_conditional_edges(
        "finalize", lambda s: "human_approval" if s["needs_human"] else END,
        ["human_approval", END])
    graph.add_edge("human_approval", END)
    return graph.compile(checkpointer=checkpointer)
