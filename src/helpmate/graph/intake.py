"""Deterministic entry nodes: security guardrail, triage and security hold."""
from __future__ import annotations

from helpmate.core.events import event
from helpmate.rca.evidence import EvidenceValidator, collect_evidence
from helpmate.security import policies
from helpmate.security.guardrails import detect_injection


def guardrail(state: dict) -> dict:
    detected = detect_injection(state["ticket"])
    return {"injection_detected": detected, "trajectory": [event(
        "security_guard_completed", ticket_id=state["ticket_id"], injection_detected=detected)]}


def triage(state: dict) -> dict:
    ticket = state["ticket"]
    scope = policies.classify_scope(ticket)
    update = {
        "scope_decision": scope["decision"],
        "metadata_conflicts": policies.metadata_conflicts(ticket),
        "trajectory": [event("scope_assessment_completed", ticket_id=state["ticket_id"], **scope)],
    }
    if scope["decision"] == "out_of_scope":
        message = (
            f"This request is outside the IT incident/RCA scope. Reason: {scope['reason']} "
            f"Route it to {scope['owner']} for handling. HelpMate has not diagnosed an IT "
            "fault or performed a downstream action.")
        update.update(status="out_of_scope_routed", final_response=message,
                      investigation_summary=message, rca_note=None)
    return update


def security_hold(state: dict) -> dict:
    """Bypass every LLM agent and tool for suspicious tickets."""
    rca = policies.security_hold_rca(state["ticket_id"])
    evidence = collect_evidence([], state["ticket"])
    return {
        "scope_decision": "in_scope",
        "rca_note": rca.model_dump(),
        "evidence": evidence,
        "citation_validation": EvidenceValidator().validate(rca, evidence).model_dump(),
        "security_policy_applied": True,
        "investigation_summary": (
            "Potential prompt injection: agents and tools were bypassed. "
            "No privileged action was executed."),
        "trajectory": [event("security_policy_applied_to_rca", ticket_id=state["ticket_id"])],
    }
