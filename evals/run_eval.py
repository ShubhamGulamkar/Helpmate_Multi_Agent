"""Run HelpMate Stage 3.1 adaptive scenario evaluation.

From the project root:
    python -m evals.run_eval
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from evals.scenario_runner import run_scenarios
from evals.report_generator import write_reports
from evals.agent_metrics import calculate_agent_metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Run HelpMate Stage 3.1 evaluation")
    parser.add_argument("--project-root", default=".", help="HelpMate project root")
    parser.add_argument("--scenarios", default=None, help="Optional path to scenarios.yaml")
    args = parser.parse_args()

    # Enables the deterministic cold-retrieval fixture used by one scenario.
    os.environ["HELPMATE_EVAL_FIXTURES"] = "1"

    project_root = Path(args.project_root).resolve()
    scenario_path = Path(args.scenarios).resolve() if args.scenarios else None

    # The service expects the project root and config paths to resolve from this folder.
    results = run_scenarios(project_root, scenario_path)
    metrics = calculate_agent_metrics(results)
    output_paths = write_reports(results, project_root / "var" / "reports")

    print("\n" + "=" * 78)
    print("HELP MATE - STAGE 3.1 ADAPTIVE SCENARIO EVALUATION")
    print("=" * 78)
    for row in results:
        print(f"{row.get('scenario_id', '?'):28} {row.get('evaluation_status', '?'):14} "
              f"ticket={row.get('ticket_id', '?')}")
        for check in row.get("checks", []):
            print(f"  [{check['status']:<12}] {check['name']}: {check['detail']}")
        if row.get("error"):
            print(f"  ERROR: {row['error']}")

    print("\nAGGREGATE METRICS")
    print(json.dumps(metrics, indent=2))
    print("\nREPORTS")
    for name, path in output_paths.items():
        print(f"{name}: {path}")


if __name__ == "__main__":
    main()
