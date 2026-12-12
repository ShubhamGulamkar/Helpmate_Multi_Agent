
import uuid


from helpmate.tools.common import ToolSpec, ToolContext, to_json


def create_escalation_tools(ctx: ToolContext) -> list[ToolSpec]:

    def escalate_ticket(
        ticket_id: str,
        reason: str,
        priority: str = "P2",
        suggested_problem_summary: str = ""
    ) -> str:
        """
        Create a simulated problem-ticket escalation record.
        """

        if not ticket_id.strip():
            return to_json({"error": "ticket_id is required"})

        if not reason.strip():
            return to_json({"error": "reason is required"})

        # Idempotent: a retry or re-run must not open a second problem record.
        existing = ctx.pending_action("mock_escalation", ticket_id)
        if existing:
            return to_json({
                "success": True,
                "message": "Existing mock escalation reused",
                "escalation_id": existing["escalation_id"],
                "problem_ticket_proposed": bool(existing.get("suggested_problem_summary", "").strip()),
                "suggested_problem_summary": existing.get("suggested_problem_summary", ""),
                "status": existing["status"],
            })

        escalation_id = f"PRB-{uuid.uuid4().hex[:8].upper()}"

        event = ctx.log_action({
            "action": "mock_escalation",
            "escalation_id": escalation_id,
            "ticket_id": ticket_id,
            "reason": reason,
            "priority": priority,
            "suggested_problem_summary": suggested_problem_summary,
            "status": "PENDING_REVIEW"
        })

        return to_json({
            "success": True,
            "message": "Mock escalation record created",
            "escalation_id": escalation_id,
            "problem_ticket_proposed": bool(suggested_problem_summary.strip()),
            "suggested_problem_summary": suggested_problem_summary,
            "status": "PENDING_REVIEW",
            "event": event
        })

    return [
        ToolSpec(
            func=escalate_ticket,
            name="escalate_ticket",
            description=(
                "Create a simulated problem-management escalation record for an IT incident requiring specialist investigation. Include a concise suggested_problem_summary to propose a linked problem/RCA ticket. This creates a mock record only; it does not create a real ticket."
            )
        )
    ]
