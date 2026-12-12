

from helpmate.tools.common import ToolSpec, ToolContext, to_json


def create_notification_tools(ctx: ToolContext) -> list[ToolSpec]:

    def send_notification(
        recipient: str,
        subject: str,
        message: str,
        ticket_id: str = ""
    ) -> str:
        """
        Create a mock notification record.
        """

        if not recipient.strip():
            return to_json({"error": "recipient is required"})

        if not subject.strip() or not message.strip():
            return to_json({
                "error": "subject and message are required"
            })

        event = ctx.log_action({
            "action": "mock_notification",
            "ticket_id": ticket_id,
            "recipient": recipient,
            "subject": subject,
            "message": message,
            "status": "SIMULATED"
        })

        return to_json({
            "success": True,
            "message": "Mock notification recorded",
            "event": event
        })

    return [
        ToolSpec(
            func=send_notification,
            name="send_notification",
            description=(
                "Create a simulated email or notification record. "
                "Use this when a stakeholder notification is appropriate. "
                "This tool does not send a real email."
            )
        )
    ]
