

from helpmate.tools.common import ToolSpec, ToolContext, to_json, normalize_text


def create_ticket_tools(ctx: ToolContext) -> list[ToolSpec]:

    def get_ticket(ticket_id: str) -> str:
        """
        Retrieve the complete details of a ticket by ticket ID.
        """

        ticket_id = ticket_id.strip()

        if not ticket_id:
            return to_json({"error": "ticket_id is required"})

        # Search both datasets for direct ticket lookup.
        # Held-out tickets are allowed for direct lookup, but NOT for
        # historical similar-ticket retrieval.
        normal = ctx.read_csv("tickets.csv")
        heldout = ctx.read_csv("heldout_tickets.csv")

        frames = [df for df in [normal, heldout] if not df.empty]

        if not frames:
            return to_json({"error": "Ticket datasets not found"})

        import pandas as pd

        tickets = pd.concat(frames, ignore_index=True)

        if "ticket_id" not in tickets.columns:
            return to_json({"error": "ticket_id column is missing"})

        matched = tickets[
            tickets["ticket_id"].apply(normalize_text)
            == normalize_text(ticket_id)
        ]

        if matched.empty:
            return to_json({
                "found": False,
                "ticket_id": ticket_id,
                "message": "Ticket not found"
            })

        return to_json({
            "found": True,
            "ticket": matched.iloc[0].to_dict()
        })
    def update_ticket(
        ticket_id: str,
        new_status: str,
        work_note: str
    ) -> str:
        """
        Create a mock ticket-update record.
        """

        if not ticket_id.strip():
            return to_json({"error": "ticket_id is required"})

        if not new_status.strip():
            return to_json({"error": "new_status is required"})

        if not work_note.strip():
            return to_json({"error": "work_note is required"})

        event = ctx.log_action({
            "action": "mock_ticket_update",
            "ticket_id": ticket_id,
            "new_status": new_status,
            "work_note": work_note,
            "status": "SIMULATED"
        })

        return to_json({
            "success": True,
            "message": "Mock ticket update recorded",
            "event": event
        })    
    def get_open_tickets(
        affected_system: str,
        category: str = ""
    ) -> str:
        """
        Find open or in-progress tickets related to a system or category.
        """

        tickets = ctx.read_csv("tickets.csv")

        if tickets.empty:
            return to_json({
                "error": "Ticket dataset is unavailable"
            })

        required = {"status", "ticket_id"}

        if not required.issubset(tickets.columns):
            return to_json({
                "error": "Required ticket columns are missing"
            })

        open_statuses = {
            "open",
            "in progress",
            "pending",
            "assigned",
            "reopened"
        }

        matched = tickets[
            tickets["status"].apply(normalize_text).isin(open_statuses)
        ].copy()

        if "affected_system" in matched.columns and affected_system:
            matched = matched[
                matched["affected_system"].apply(normalize_text)
                == normalize_text(affected_system)
            ]

        if category and "category" in matched.columns:
            matched = matched[
                matched["category"].apply(normalize_text)
                == normalize_text(category)
            ]

        return to_json({
            "count": len(matched),
            "tickets": matched.head(20).to_dict(orient="records")
        })
    
    return [
        ToolSpec(
            func=get_ticket,
            name="get_ticket",
            description=(
                "Retrieve the complete details of an existing IT support "
                "ticket using its ticket ID. Use this when the user provides "
                "a ticket ID or when more ticket context is required."
            )
        ),
        ToolSpec(
            func=get_open_tickets,
            name="get_open_tickets",
            description=(
                "Find related open or in-progress tickets for an affected "
                "application/system and optionally category. Use this to "
                "check whether other users are reporting the same incident."
            )
        ), 
        ToolSpec(
            func=update_ticket,
            name="update_ticket",
            description=(
                "Create a simulated ticket-update record. "
                "This does not modify the original ticket CSV or an "
                "external ITSM system. Use only when a ticket update "
                "has been explicitly requested or is appropriate."
            )
        )
    ]
