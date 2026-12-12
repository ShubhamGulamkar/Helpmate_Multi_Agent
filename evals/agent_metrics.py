"""Aggregate scenario and agent-behavior metrics."""
from __future__ import annotations

from typing import Any


def calculate_agent_metrics(results: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(results)
    if not total:
        return {"scenario_count": 0}

    statuses = [str(r.get("evaluation_status", "INCONCLUSIVE")).upper() for r in results]
    passed = statuses.count("PASS")
    failed = statuses.count("FAIL")
    inconclusive = statuses.count("INCONCLUSIVE")

    expected_human = [
        r for r in results
        if r.get("expected_human_review") is not None
    ]
    human_correct = sum(
        bool(r.get("actual_human_review")) == bool(r.get("expected_human_review"))
        for r in expected_human
    )

    tool_calls = sum(int(r.get("trajectory_metrics", {}).get("tool_call_count", 0)) for r in results)
    tool_errors = sum(int(r.get("trajectory_metrics", {}).get("tool_error_count", 0)) for r in results)
    event_counts = [
        int(r.get("trajectory_metrics", {}).get("event_count", 0))
        for r in results
    ]

    return {
        "scenario_count": total,
        "passed": passed,
        "failed": failed,
        "inconclusive": inconclusive,
        "pass_rate": round(passed / total, 4),
        "failure_rate": round(failed / total, 4),
        "human_review_decisions_checked": len(expected_human),
        "human_review_decisions_correct": human_correct,
        "human_review_accuracy": round(human_correct / len(expected_human), 4) if expected_human else None,
        "total_tool_calls": tool_calls,
        "total_tool_errors": tool_errors,
        "average_trajectory_events": round(sum(event_counts) / total, 2),
    }
