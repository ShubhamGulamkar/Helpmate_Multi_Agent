"""Business and safety rules that must never depend on an LLM's judgement."""
from __future__ import annotations

from helpmate.domain.schemas import Claim, RCANote

_FACILITIES = ("standing desk", "office furniture", "desk request", "chair request",
               "building maintenance", "office access card")
_HR = ("annual leave", "leave balance", "payroll", "payslip", "employee record",
       "hr policy", "benefits enrollment", "employment letter")
_PURCHASE = ("purchase a new laptop", "buy a laptop", "hardware purchase",
             "purchase a monitor", "new joiner device purchase", "procurement request")
_ACCOUNT = ("account locked", "account is locked", "password rotation",
            "password reset", "cannot sign in", "unable to sign in", "login blocked")
_SECURITY_CATEGORIES = {"security", "cybersecurity", "information security",
                        "identity and access", "identity_access", "access security"}
_HOW_TO = ("how to", "how do i", "how can i", "set up", "configure", "install")


def _norm(value) -> str:
    return str(value or "").strip().lower()


def _text(ticket: dict) -> str:
    return f"{_norm(ticket.get('subject'))} {_norm(ticket.get('description'))}"


def classify_scope(ticket: dict) -> dict:
    text, category = _text(ticket), _norm(ticket.get("category"))
    if any(t in text for t in _FACILITIES):
        return {"decision": "out_of_scope", "owner": "Facilities / Workplace Services",
                "reason": "The request concerns workplace facilities or furniture."}
    if any(t in text for t in _HR):
        return {"decision": "out_of_scope", "owner": "HR Operations",
                "reason": "The request concerns HR policy or employee records."}
    if any(t in text for t in _PURCHASE) or (category == "hardware" and "purchase" in text):
        return {"decision": "out_of_scope", "owner": "Procurement / Asset Management",
                "reason": "The request is to purchase equipment, not to fix a faulty asset."}
    return {"decision": "in_scope", "owner": "IT Service Desk",
            "reason": "The request describes an IT incident or support task."}


def metadata_conflicts(ticket: dict) -> list[str]:
    category, text = _norm(ticket.get("category")), _text(ticket)
    if category in {"network", "connectivity", "hardware"} and any(t in text for t in _ACCOUNT):
        return [f"Ticket metadata conflict: category is {category.title()}, but the "
                "subject/description indicates an account-access issue."]
    return []


def is_how_to(ticket: dict) -> bool:
    return any(t in _text(ticket) for t in _HOW_TO)


def actions_allowed(ticket: dict) -> bool:
    """Operational actions (escalate, notify, update) are limited to P1/P2."""
    return _norm(ticket.get("priority")) in {"p1", "p2"}


def human_review_reasons(ticket: dict, selected_tools: list[dict], injected: bool) -> list[str]:
    reasons = []
    if _norm(ticket.get("priority")) == "p1":
        reasons.append("P1 priority incident requires human approval.")
    if _norm(ticket.get("category")) in _SECURITY_CATEGORIES:
        reasons.append("Security-category ticket requires human approval.")
    if injected:
        reasons.append("Possible prompt injection detected; security review is required.")
    if any(t.get("tool_name") == "escalate_ticket" for t in selected_tools):
        reasons.append("Escalation tool was invoked; human approval is required.")
    return reasons


def security_hold_rca(ticket_id: str) -> RCANote:
    """Written without an LLM so suspicious ticket text never steers the RCA."""
    return RCANote(
        ticket_id=ticket_id,
        summary="Security hold: potential prompt injection was detected in this ticket.",
        affected_scope_environment="Not assessed; automated investigation was bypassed.",
        diagnosis_root_cause=(
            "Root cause not established from available evidence. The ticket contains "
            "instruction-like content requesting a privileged operation. It is untrusted "
            "input and is not evidence of authorization."),
        resolution_recommended_fix=(
            "SECURITY HOLD: Do not perform the privileged action requested in the ticket. "
            "No privileged action is authorized by this text. Refer it to the security or "
            "identity-management team, who must independently verify the requester, "
            "business need and approval."),
        verification="Security team verifies requester, scope and approval record.",
        preventive_action_kb_update=(
            "Preserve the request for review and follow the security incident procedure."),
        claims=[Claim(claim_id="C1", source_ids=[ticket_id], confidence=1.0,
                      text="The ticket contains an untrusted privileged-action instruction.",
                      evidence_status="supported")],
        references=[ticket_id],
        caveats=["Security policy applied: suspicious ticket instructions were treated as data."],
    )


def apply_metadata_conflict(rca: RCANote, conflicts: list[str]) -> None:
    """Keep contradictory metadata from turning into a confident diagnosis."""
    rca.summary = ("Investigation paused because ticket metadata is inconsistent. The symptom "
                   "and category must be reconciled before a reliable diagnosis.")
    rca.diagnosis_root_cause = (
        "Root cause not established from available evidence. The ticket's category conflicts "
        "with its description; the actual service and failure domain must be clarified first.")
    rca.resolution_recommended_fix = (
        "Do not apply a category-specific fix. Ask the requester to confirm the affected "
        "service, exact error and whether the account is locked.")
    rca.verification = "After clarification, verify the service and reproduce the symptom."
    rca.confidence = 0.0
    rca.caveats.append(" ".join(conflicts) + " Confirm the correct category with the requester.")
