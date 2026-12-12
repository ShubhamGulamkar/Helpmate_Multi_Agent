from langgraph.types import interrupt

from helpmate.core.events import event, now


def human_approval(state: dict) -> dict:
    """Pause until a reviewer resumes the graph with Command(resume=...)."""
    decision = interrupt({
        "ticket_id": state["ticket_id"], "reasons": state.get("human_review_reasons", []),
        "rca_note": state.get("rca_note"), "critic_review": state.get("critic_review"),
    })
    approved = decision.get("approved") is True
    status = "approved" if approved else "rejected"
    return {
        "approval_status": status, "status": status,
        "approval_decision": {"approved": approved, "comment": str(decision.get("comment", "")),
                              "reviewer": str(decision.get("reviewer", "")), "timestamp": now()},
        "trajectory": [event("human_approval_completed", approval_status=status)],
    }
