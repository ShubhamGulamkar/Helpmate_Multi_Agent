
import uuid


from helpmate.tools.common import ToolSpec, ToolContext, to_json


def create_approval_tools(ctx: ToolContext) -> list[ToolSpec]:

    def request_approval(
        ticket_id: str,
        requested_action: str,
        reason: str,
        reviewer_role: str = "IT Support Lead"
    ) -> str:
        """
        Create a simulated human-review request.
        """

        if not ticket_id.strip():
            return to_json({"error": "ticket_id is required"})

        if not requested_action.strip():
            return to_json({
                "error": "requested_action is required"
            })

        if not reason.strip():
            return to_json({"error": "reason is required"})

        approval_id = f"APR-{uuid.uuid4().hex[:8].upper()}"

        event = ctx.log_action({
            "action": "mock_approval_request",
            "approval_id": approval_id,
            "ticket_id": ticket_id,
            "requested_action": requested_action,
            "reason": reason,
            "reviewer_role": reviewer_role,
            "status": "PENDING"
        })

        return to_json({
            "success": True,
            "approval_id": approval_id,
            "status": "PENDING",
            "message": "Human approval request recorded",
            "event": event
        })

    return [
        ToolSpec(
            func=request_approval,
            name="request_approval",
            description=(
                "Create a pending human-review request when a ticket "
                "requires human intervention, a sensitive action, "
                "or a decision beyond the agent's authority. "
                "This does not approve or execute the requested action."
            )
        )
    ]
