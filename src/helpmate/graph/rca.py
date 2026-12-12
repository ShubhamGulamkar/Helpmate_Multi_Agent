"""RCA team: drafter agent, citation validator, critic agent and the final quality gate."""
from __future__ import annotations

import logging

from helpmate.agents.critic import CriticAgent
from helpmate.agents.rca_drafter import RCADrafter
from helpmate.core.events import event
from helpmate.domain.schemas import CriticReview, RCANote
from helpmate.rca.evidence import EvidenceValidator, collect_evidence
from helpmate.security import policies

log = logging.getLogger(__name__)


def apply_verdict(rca: RCANote, review: CriticReview, citations_passed: bool) -> CriticReview:
    """Derive pass/fail from the findings, so the verdict cannot contradict them."""
    for claim in rca.claims:
        cid = claim.claim_id
        if cid in review.unsupported_claims or cid in review.missing_citations or not claim.source_ids:
            claim.evidence_status = "unsupported"
        elif cid in review.supported_claims and cid not in review.partially_supported_claims:
            claim.evidence_status = "supported"
        else:  # partially supported, or the critic did not assess it
            claim.evidence_status = "partially_supported"

    def ids(status: str) -> list[str]:
        return [c.claim_id for c in rca.claims if c.evidence_status == status]

    review.supported_claims = ids("supported")
    review.partially_supported_claims = ids("partially_supported")
    review.unsupported_claims = ids("unsupported")
    review.passed = bool(rca.claims) and citations_passed and not (
        review.partially_supported_claims or review.unsupported_claims
        or review.contradictions or review.blocking_issues)
    review.revision_required = not review.passed
    return review


class RCANodes:
    def __init__(self, llm, max_revisions: int):
        self.drafter, self.critic = RCADrafter(llm), CriticAgent(llm)
        self.validator = EvidenceValidator()
        self.max_revisions = max_revisions

    def draft(self, state: dict) -> dict:
        previous = state.get("rca_note")
        feedback = (state.get("critic_review") or {}).get("feedback", [])
        summary = "\n\n".join(
            f"[{r['agent']}] {r['report']}" for r in state.get("agent_reports", []))
        if conflicts := state.get("metadata_conflicts"):
            summary += "\n\nDATA QUALITY WARNING: " + " ".join(conflicts)
        evidence = collect_evidence(state.get("tool_results", []), ticket=state["ticket"])
        revision = state.get("revision_count", 0) + (1 if previous else 0)
        try:
            rca = self.drafter.draft(
                ticket=state["ticket"], evidence=evidence, investigation_summary=summary,
                previous_rca=RCANote(**previous) if previous else None,
                critic_feedback=feedback)
        except Exception as exc:
            return self._failed("drafter", exc)
        rca.ticket_id = state["ticket_id"]
        for number, claim in enumerate(rca.claims, start=1):
            claim.claim_id = f"C{number}"  # model-chosen IDs are not guaranteed unique
        return {
            "rca_note": rca.model_dump(), "evidence": evidence, "revision_count": revision,
            "investigation_summary": summary,
            "trajectory": [event("rca_drafted", revision=revision, evidence_count=len(evidence))],
        }

    def validate(self, state: dict) -> dict:
        rca = RCANote(**state["rca_note"])
        result = self.validator.validate(rca, state["evidence"])
        return {
            "rca_note": rca.model_dump(), "citation_validation": result.model_dump(),
            "trajectory": [event("citation_validation", passed=result.passed,
                                 errors=result.citation_errors)],
        }

    def review(self, state: dict) -> dict:
        rca = RCANote(**state["rca_note"])
        citations = state["citation_validation"]
        try:
            review = self.critic.review(state["ticket"], rca, state["evidence"], citations)
        except Exception as exc:
            return self._failed("critic", exc)
        if not citations["passed"]:
            review.missing_citations = list(dict.fromkeys(
                review.missing_citations + citations["uncited_claim_ids"]))
            review.feedback = review.feedback + citations["citation_errors"]
        review = apply_verdict(rca, review, citations["passed"])
        return {
            "rca_note": rca.model_dump(), "critic_review": review.model_dump(),
            "trajectory": [event("critic_review", passed=review.passed,
                                 revision=state.get("revision_count", 0),
                                 feedback=review.feedback)],
        }

    def after_review(self, state: dict) -> str:
        if state.get("rca_error") or state["critic_review"]["passed"]:
            return "finalize"
        return "rca_drafter" if state.get("revision_count", 0) < self.max_revisions else "finalize"

    @staticmethod
    def _failed(stage: str, exc: Exception) -> dict:
        log.exception("RCA %s failed", stage)
        return {"rca_error": True, "success": False, "errors": [f"RCA {stage} error: {exc}"],
                "trajectory": [event("rca_error", stage=stage, error=str(exc))]}


def finalize(state: dict) -> dict:
    """Apply policies, then make the two independent decisions: quality and approval."""
    ticket = state["ticket"]
    injected = state.get("injection_detected", False)
    conflicts = state.get("metadata_conflicts", [])
    rca = RCANote(**state["rca_note"]) if state.get("rca_note") else None
    citations = state.get("citation_validation") or {}
    review = CriticReview(**(state.get("critic_review") or {}))
    failed = state.get("rca_error", False)

    if rca:
        if conflicts and not injected:
            policies.apply_metadata_conflict(rca, conflicts)
        valid = set(citations.get("valid_source_ids", []))
        cited = {s for c in rca.claims for s in c.source_ids}
        rca.references = [r for r in rca.references if r in valid] or sorted(cited & valid)

    quality = []
    if failed:
        quality.append("RCA generation failed.")
    elif not injected and not review.passed:
        quality.append("RCA contains unresolved critic, citation or claim issues.")
    if injected:
        quality.append("Deterministic security hold replaced the automated RCA.")

    reasons = policies.human_review_reasons(ticket, state.get("selected_tools", []), injected)
    if failed:
        reasons.append("RCA generation failed and requires manual review.")
    needs_human = bool(reasons)
    status = ("awaiting_human_approval" if needs_human
              else "completed_with_quality_review" if quality else "completed")
    summary = (rca.summary if rca else "") or "RCA unavailable. Manual investigation required."
    return {
        "rca_note": rca.model_dump() if rca else None,
        "needs_human": needs_human, "human_review_reasons": reasons,
        "rca_requires_review": bool(quality), "quality_review_reasons": quality,
        "approval_status": "pending" if needs_human else "not_required",
        "status": status, "final_response": summary,
        "trajectory": [event("human_review_decision", needs_human=needs_human,
                             reasons=reasons, status=status)],
    }
