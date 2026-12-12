
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class ToolSpec:
    """Framework-neutral tool definition; the MCP server publishes these."""

    func: Callable[..., str]
    name: str
    description: str


@dataclass
class ToolContext:
    """Shared dependencies available to all HelpMate tools."""

    project_root: Path | str = PROJECT_ROOT
    _retriever: Any = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        self.project_root = Path(self.project_root).resolve()

    @property
    def data_dir(self) -> Path:
        return self.project_root / "data"

    @property
    def var_dir(self) -> Path:
        return self.project_root / "var"

    @property
    def actions_file(self) -> Path:
        return self.var_dir / "tool_actions.jsonl"

    def read_csv(self, filename: str) -> pd.DataFrame:
        path = self.data_dir / filename

        if not path.exists():
            return pd.DataFrame()

        return pd.read_csv(path, dtype=str).fillna("")

    def get_retriever(self):
        """Return one shared Retriever instance for this tool context."""

        if self._retriever is None:
            from helpmate.retrieval.hybrid import Retriever

            self._retriever = Retriever(
                data_dir=self.data_dir,
                chroma_path=self.var_dir / "chroma"
            )

        return self._retriever

    def pending_action(self, action: str, ticket_id: str) -> dict[str, Any] | None:
        if not self.actions_file.exists():
            return None
        with self.actions_file.open(encoding="utf-8") as file:
            for line in file:
                event = json.loads(line)
                if (event.get("action"), event.get("ticket_id"), event.get("status")) == (
                    action, ticket_id, "PENDING_REVIEW"
                ):
                    return event
        return None

    def log_action(self, action: dict[str, Any]) -> dict[str, Any]:
        self.var_dir.mkdir(parents=True, exist_ok=True)

        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **action
        }

        with self.actions_file.open("a", encoding="utf-8") as file:
            file.write(
                json.dumps(event, ensure_ascii=False, default=str) + "\n"
            )

        return event


def normalize_text(value: Any) -> str:
    if value is None:
        return ""

    return str(value).lower().strip()


def tokenize(value: Any) -> set[str]:
    text = normalize_text(value)

    return {
        token
        for token in re.findall(r"[a-z0-9]+", text)
        if len(token) > 1
    }


def lexical_score(query: str, document: str) -> float:
    query_tokens = tokenize(query)
    document_tokens = tokenize(document)

    if not query_tokens or not document_tokens:
        return 0.0

    return (
        len(query_tokens.intersection(document_tokens))
        / len(query_tokens)
    )


def to_json(data: Any) -> str:
    return json.dumps(
        data,
        indent=2,
        ensure_ascii=False,
        default=str
    )

