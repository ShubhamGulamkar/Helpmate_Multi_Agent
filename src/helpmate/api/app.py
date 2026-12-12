"""HTTP API. Set HELPMATE_API_KEY to require an X-API-Key header."""
from __future__ import annotations

import secrets

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from helpmate.core.config import get_settings
from helpmate.services import ticket_service as service

app = FastAPI(title="HelpMate Agent API", version="2.0.0")


def authorize(x_api_key: str = Header(default="")) -> None:
    expected = get_settings().api_key
    if expected and not secrets.compare_digest(x_api_key.encode(), expected.encode()):
        raise HTTPException(401, "Invalid or missing API key")


class RunRequest(BaseModel):
    ticket_id: str = Field(min_length=1, max_length=100)


class Decision(BaseModel):
    approved: bool
    reviewer: str = Field(min_length=1, max_length=100)
    comment: str = Field(default="", max_length=2000)


@app.get("/health")
def health():
    return {"status": "ok", "llm_configured": bool(get_settings().openai_api_key)}


@app.get("/tickets", dependencies=[Depends(authorize)])
def tickets():
    return service.get()["tickets"].to_dict(orient="records")


@app.post("/runs", dependencies=[Depends(authorize)])
def create_run(request: RunRequest):
    try:
        return service.run_ticket(request.ticket_id.strip())
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/runs/{thread_id}", dependencies=[Depends(authorize)])
def read_run(thread_id: str):
    try:
        return service.get_run(thread_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/runs/{thread_id}/decision", dependencies=[Depends(authorize)])
def decide(thread_id: str, decision: Decision):
    try:
        return service.resume_ticket(thread_id, decision.approved, decision.comment,
                                     decision.reviewer)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
