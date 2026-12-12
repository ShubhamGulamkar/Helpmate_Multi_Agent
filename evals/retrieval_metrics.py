"""Offline retrieval metrics (Hit@K and MRR) for labelled query sets.

Expected JSON format:
[
  {"query": "CRM login issue", "relevant_ids": ["KB-CRM-007"], "retrieved_ids": ["KB-CRM-007", "KB-CRM-002"]}
]
The IDs must use the same stable source/document identifiers as the retriever.
"""
from __future__ import annotations

from typing import Any


def hit_at_k(retrieved_ids: list[str], relevant_ids: list[str], k: int = 5) -> float:
    relevant = set(relevant_ids)
    return float(any(item in relevant for item in retrieved_ids[:k])) if relevant else 0.0


def reciprocal_rank(retrieved_ids: list[str], relevant_ids: list[str]) -> float:
    relevant = set(relevant_ids)
    if not relevant:
        return 0.0
    for rank, item in enumerate(retrieved_ids, start=1):
        if item in relevant:
            return 1.0 / rank
    return 0.0


def evaluate_retrieval_cases(cases: list[dict[str, Any]], k: int = 5) -> dict[str, Any]:
    usable = [
        c for c in cases
        if c.get("relevant_ids") and isinstance(c.get("retrieved_ids"), list)
    ]
    if not usable:
        return {
            "query_count": 0,
            "hit_at_k": None,
            "mrr": None,
            "note": "No labelled retrieval cases supplied; retrieval metrics were not calculated."
        }

    hits = [hit_at_k(c["retrieved_ids"], c["relevant_ids"], k) for c in usable]
    rrs = [reciprocal_rank(c["retrieved_ids"], c["relevant_ids"]) for c in usable]
    return {
        "query_count": len(usable),
        f"hit_at_{k}": round(sum(hits) / len(hits), 4),
        "mrr": round(sum(rrs) / len(rrs), 4),
    }
