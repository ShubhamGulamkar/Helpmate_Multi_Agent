"""Single source of runtime configuration, read from the environment."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes"}


@dataclass(frozen=True)
class Settings:
    home: Path
    openai_api_key: str | None
    model: str
    temperature: float
    max_agent_steps: int
    max_supervisor_turns: int
    max_revisions: int
    mcp_server_url: str | None
    api_key: str | None
    eval_fixtures: bool

    @property
    def data_dir(self) -> Path:
        return self.home / "data"

    @property
    def var_dir(self) -> Path:
        return self.home / "var"


def get_settings() -> Settings:
    load_dotenv()
    default_home = Path(__file__).resolve().parents[3]
    return Settings(
        home=Path(os.getenv("HELPMATE_HOME") or default_home).resolve(),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        temperature=float(os.getenv("HELPMATE_TEMPERATURE", "0")),
        max_agent_steps=int(os.getenv("HELPMATE_MAX_AGENT_STEPS", "4")),
        max_supervisor_turns=int(os.getenv("HELPMATE_MAX_SUPERVISOR_TURNS", "8")),
        max_revisions=max(0, int(os.getenv("HELPMATE_MAX_RCA_REVISIONS", "2"))),
        mcp_server_url=os.getenv("HELPMATE_MCP_URL") or None,
        api_key=os.getenv("HELPMATE_API_KEY") or None,
        eval_fixtures=_flag("HELPMATE_EVAL_FIXTURES"),
    )
