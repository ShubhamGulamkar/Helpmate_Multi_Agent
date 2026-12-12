"""Evidence extraction and deterministic citation-integrity checks.

This validator checks provenance (does a cited source exist?). It does NOT
claim to prove semantic entailment. Semantic support and contradictions are
reviewed independently by the Critic agent.
"""
from __future__ import annotations

import json
from typing import Any

from helpmate.domain.schemas import CitationValidation, RCANote

_TEXT_KEYS = {
    "content", "snippet", "text", "description", "resolution", "summary",
    "subject", "title", "body", "article_text", "resolution_code",
    "affected_system", "category", "environment", "diagnosis", "root_cause",
    "recommendation", "file_name", "name",
    "asset_name", "asset_type", "owner", "status", "criticality", "dependencies",
}
ACTION_TOOLS = {"escalate_ticket", "send_notification", "update_ticket", "request_approval"}

_META_KEYS = {
    "source_id", "source_type", "ticket_id", "chunk_id", "chunk_index",
    "score", "rank_score", "semantic_similarity", "semantic_distance",
    "lexical_overlap", "relevant", "result_count", "search_method",
}


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return ", ".join(value)
    if isinstance(value, (str, int, float, bool)):
        return str(value).strip()
    return ""


def collect_evidence(tool_results: list[dict], ticket: dict | None = None) -> list[dict]:
    """Convert Stage 1 tool observations into a normalized evidence list."""
    collected: list[dict] = []
    seen: set[str] = set()

    def add_record(record: dict, inherited_type: str = "unknown") -> None:
        source_id = _as_text(record.get("source_id") or record.get("ticket_id") or record.get("asset_id"))
        chunk_id = _as_text(record.get("chunk_id"))
        source_type = _as_text(record.get("source_type") or record.get("doc_type") or inherited_type or "unknown")
        evidence_id = chunk_id or source_id

        content_parts = []
        for key, value in record.items():
            if key in _TEXT_KEYS:
                text_value = _as_text(value)
                if text_value:
                    content_parts.append(f"{key}: {text_value}")
        content = "\n".join(content_parts).strip()

        if not source_id or not evidence_id or not content:
            return
        dedupe_key = evidence_id
        if dedupe_key in seen:
            return
        seen.add(dedupe_key)
        collected.append({
            "evidence_id": evidence_id,
            "source_id": source_id,
            "source_type": source_type,
            "title": _as_text(record.get("title") or record.get("subject") or record.get("file_name")),
            "content": content[:6000],
            "metadata": {k: v for k, v in record.items() if k in _META_KEYS},
        })

    def walk(value: Any, inherited_type: str = "unknown") -> None:
        if isinstance(value, dict):
            if value.get("relevant") is False or value.get("success") is False:
                # Do not treat explicitly irrelevant/failed result wrappers as evidence.
                for child in value.values():
                    if isinstance(child, (dict, list)):
                        walk(child, inherited_type)
                return
            this_type = _as_text(value.get("source_type") or value.get("doc_type") or inherited_type)
            if value.get("source_id") or value.get("ticket_id") or value.get("asset_id"):
                add_record(value, this_type)
            for key, child in value.items():
                if isinstance(child, (dict, list)):
                    child_type = this_type
                    if key in {"resolution_notes"}:
                        child_type = "resolution_note"
                    elif key in {"related_escalations"}:
                        child_type = "escalation_context"
                    elif key in {"results"} and child_type == "unknown":
                        child_type = "retrieved_document"
                    walk(child, child_type)
        elif isinstance(value, list):
            for child in value:
                walk(child, inherited_type)

    if ticket:
        ticket_record = dict(ticket)
        ticket_record["source_id"] = _as_text(ticket_record.get("ticket_id"))
        ticket_record["source_type"] = "current_ticket"
        add_record(ticket_record, "current_ticket")

    for result in tool_results or []:
        raw = result.get("result", "") if isinstance(result, dict) else result
        tool_name = result.get("tool_name", "unknown") if isinstance(result, dict) else "unknown"
        # Records of simulated actions describe what the agents did, not the fault.
        if tool_name in ACTION_TOOLS:
            continue
        try:
            parsed = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, json.JSONDecodeError):
            continue
        walk(parsed, tool_name)

    return collected


class EvidenceValidator:
    """Validates citation IDs and required citations for RCA claims."""

    def validate(self, rca: RCANote, evidence: list[dict]) -> CitationValidation:
        valid_ids: set[str] = set()
        for item in evidence:
            if item.get("evidence_id"):
                valid_ids.add(str(item["evidence_id"]))
            if item.get("source_id"):
                valid_ids.add(str(item["source_id"]))

        unknown: set[str] = set()
        uncited: list[str] = []
        errors: list[str] = []

        for claim in rca.claims:
            if not claim.source_ids:
                uncited.append(claim.claim_id)
                claim.evidence_status = "unsupported"
                errors.append(f"{claim.claim_id}: no source citation was supplied")
                continue
            valid_for_claim = [sid for sid in claim.source_ids if sid in valid_ids]
            invalid_for_claim = [sid for sid in claim.source_ids if sid not in valid_ids]
            unknown.update(invalid_for_claim)
            if invalid_for_claim:
                errors.append(
                    f"{claim.claim_id}: unknown source ID(s): {', '.join(invalid_for_claim)}"
                )
            if not valid_for_claim:
                claim.evidence_status = "unsupported"
            elif invalid_for_claim:
                claim.evidence_status = "partially_supported"
            else:
                # Citation exists; semantic support is still pending Critic review.
                claim.evidence_status = "pending_review"

        # The references section must also use IDs from the actual evidence set.
        for ref in rca.references:
            if ref not in valid_ids:
                unknown.add(ref)
                errors.append(f"References contains unknown source ID: {ref}")

        return CitationValidation(
            passed=not errors,
            valid_source_ids=sorted(valid_ids),
            unknown_source_ids=sorted(unknown),
            uncited_claim_ids=uncited,
            citation_errors=errors,
        )
