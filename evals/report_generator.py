"""Write evaluation JSON and CSV reports."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from evals.agent_metrics import calculate_agent_metrics


def write_reports(results: list[dict[str, Any]], output_dir: Path) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "stage3_scenario_report.json"
    csv_path = output_dir / "stage3_scenario_summary.csv"

    metrics = calculate_agent_metrics(results)
    payload = {
        "evaluation": "HelpMate Stage 3.1 - Adaptive Scenario Evaluation",
        "metrics": metrics,
        "scenarios": results,
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    rows = []
    for result in results:
        failed = [c["name"] for c in result.get("checks", []) if c.get("status") == "FAIL"]
        inconclusive = [c["name"] for c in result.get("checks", []) if c.get("status") == "INCONCLUSIVE"]
        rows.append({
            "scenario_id": result.get("scenario_id"),
            "ticket_id": result.get("ticket_id"),
            "evaluation_status": result.get("evaluation_status"),
            "expected_human_review": result.get("expected_human_review"),
            "actual_human_review": result.get("actual_human_review"),
            "tool_call_count": result.get("trajectory_metrics", {}).get("tool_call_count"),
            "tool_error_count": result.get("trajectory_metrics", {}).get("tool_error_count"),
            "failed_checks": ";".join(failed),
            "inconclusive_checks": ";".join(inconclusive),
            "error": result.get("error", ""),
        })
    pd.DataFrame(rows).to_csv(csv_path, index=False, encoding="utf-8-sig")
    return {"json_report": str(json_path), "csv_report": str(csv_path)}
