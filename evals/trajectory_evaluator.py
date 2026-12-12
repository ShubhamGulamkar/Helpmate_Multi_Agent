
"""Trajectory and tool-use metrics for HelpMate evaluation."""

from __future__ import annotations

from collections import Counter
from typing import Any


TOOL_EVENTS = {
    "tool_selected",
    "tool_call",
    "tool_start",
}

ERROR_EVENTS = {
    "tool_error",
    "tool_failed",
    "error",
}

DECISION_EVENTS = {
    "coordinator_decision",
    "decision",
    "agent_decision",
}


def _event_name(event: dict[str, Any]) -> str:
    """Support event names used by Stage 1 and Stage 2."""

    value = (
        event.get("event_type")
        or event.get("event")
        or event.get("type")
        or ""
    )

    return str(value).strip().lower()


def _tool_name(event: dict[str, Any]) -> str:
    """Extract a tool name from top-level or nested event details."""

    keys = (
        "tool",
        "tool_name",
        "name",
        "selected_tool",
    )

    # Stage 1 currently records tool_name at the top level.
    for key in keys:
        value = event.get(key)

        if isinstance(value, str) and value.strip():
            return value.strip()

    # Support nested event structures as well.
    nested_keys = (
        "details",
        "data",
        "metadata",
    )

    for nested_key in nested_keys:
        nested = event.get(nested_key)

        if not isinstance(nested, dict):
            continue

        for key in keys:
            value = nested.get(key)

            if isinstance(value, str) and value.strip():
                return value.strip()

    return ""


def evaluate_trajectory(trajectory: Any) -> dict[str, Any]:
    """
    Summarize observable agent actions.

    This evaluates recorded events only. It does not attempt to infer
    private reasoning or hidden model decisions.
    """

    events = trajectory if isinstance(trajectory, list) else []

    tool_calls = []
    errors = []
    decisions = 0
    iterations = 0

    for event in events:

        if not isinstance(event, dict):
            continue

        name = _event_name(event)

        if name in TOOL_EVENTS:
            tool_calls.append(
                _tool_name(event) or "unknown_tool"
            )

        if name in ERROR_EVENTS:
            errors.append(event)

        if name in DECISION_EVENTS:
            decisions += 1
            iterations += 1

    counts = Counter(tool_calls)

    return {
        "event_count": len(events),
        "tool_call_count": len(tool_calls),
        "unique_tool_count": len(counts),
        "tool_call_counts": dict(counts),
        "tool_sequence": tool_calls,
        "tool_error_count": len(errors),
        "decision_event_count": decisions,
        "iteration_count": iterations,
    }
