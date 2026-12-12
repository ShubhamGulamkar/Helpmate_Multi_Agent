from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class HelpMateState(TypedDict, total=False):
    """Plain JSON-friendly data only, so every checkpoint is portable."""

    ticket_id: str
    ticket: dict[str, Any]

    injection_detected: bool
    scope_decision: str
    metadata_conflicts: list[str]

    # Multi-agent collaboration
    next_agent: str
    instruction: str
    supervisor_turns: int
    agent_reports: Annotated[list[dict], operator.add]
    selected_tools: Annotated[list[dict], operator.add]
    tool_results: Annotated[list[dict], operator.add]

    # RCA
    investigation_summary: str
    evidence: list[dict]
    rca_note: dict | None
    citation_validation: dict
    critic_review: dict
    revision_count: int
    rca_error: bool

    # Review and approval
    needs_human: bool
    human_review_reasons: list[str]
    rca_requires_review: bool
    quality_review_reasons: list[str]
    security_policy_applied: bool
    approval_status: str
    approval_decision: dict

    final_response: str
    status: str
    success: bool
    errors: Annotated[list[str], operator.add]
    trajectory: Annotated[list[dict], operator.add]
