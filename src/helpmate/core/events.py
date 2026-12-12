"""Observable trajectory events (never private chain-of-thought)."""
from datetime import UTC, datetime


def now() -> str:
    return datetime.now(UTC).isoformat()


def event(event_type: str, **details) -> dict:
    return {"timestamp": now(), "event_type": event_type, **details}
