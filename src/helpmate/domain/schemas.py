"""Validated data contracts shared by HelpMate Stage 2 agents."""
from __future__ import annotations

from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


class Claim(BaseModel):
    """One factual or diagnostic statement in the RCA."""

    claim_id: str = Field(default_factory=lambda: f"CLM-{uuid4().hex[:10]}")
    text: str = Field(min_length=1)
    # Values must match an evidence_id or source_id in the supplied evidence set.
    source_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    evidence_status: Literal[
        "pending_review", "supported", "partially_supported", "unsupported"
    ] = "pending_review"


class RCANote(BaseModel):
    """Seven-section RCA plus claim-level provenance."""

    ticket_id: str
    summary: str = ""
    affected_scope_environment: str = ""
    diagnosis_root_cause: str = ""
    resolution_recommended_fix: str = ""
    verification: str = ""
    preventive_action_kb_update: str = ""
    claims: list[Claim] = Field(default_factory=list)
    # References contain evidence IDs, not free-form URLs or invented labels.
    references: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    caveats: list[str] = Field(default_factory=list)


class CitationValidation(BaseModel):
    passed: bool
    valid_source_ids: list[str] = Field(default_factory=list)
    unknown_source_ids: list[str] = Field(default_factory=list)
    uncited_claim_ids: list[str] = Field(default_factory=list)
    citation_errors: list[str] = Field(default_factory=list)


class CriticReview(BaseModel):
    passed: bool = False
    supported_claims: list[str] = Field(default_factory=list)
    partially_supported_claims: list[str] = Field(default_factory=list)
    unsupported_claims: list[str] = Field(default_factory=list)
    missing_citations: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    feedback: list[str] = Field(default_factory=list)
    # Material problems not tied to one claim (for example an unsafe recommendation).
    blocking_issues: list[str] = Field(default_factory=list)
    revision_required: bool = True


class EvidenceItem(BaseModel):
    evidence_id: str
    source_id: str
    source_type: str = "unknown"
    title: str = ""
    content: str
    metadata: dict = Field(default_factory=dict)



