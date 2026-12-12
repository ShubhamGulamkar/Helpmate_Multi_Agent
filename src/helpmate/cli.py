"""helpmate run | resume"""
from __future__ import annotations

import argparse
import json
import logging

from helpmate.services import ticket_service as service


def main() -> None:
    parser = argparse.ArgumentParser(prog="helpmate", description="HelpMate multi-agent CLI")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Investigate a ticket")
    run.add_argument("--ticket-id", required=True)
    resume = commands.add_parser("resume", help="Approve or reject a paused run")
    resume.add_argument("--thread-id", required=True)
    resume.add_argument("--decision", choices=["approve", "reject"], required=True)
    resume.add_argument("--comment", default="")
    resume.add_argument("--reviewer", default="cli-user")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    try:
        if args.command == "run":
            result = service.run_ticket(args.ticket_id)
        else:
            result = service.resume_ticket(args.thread_id, args.decision == "approve",
                                           args.comment, args.reviewer)
    except ValueError as exc:
        parser.exit(1, f"error: {exc}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
