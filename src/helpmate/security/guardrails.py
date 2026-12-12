"""Deterministic detection of instruction-override and privileged-action requests.

A heuristic first line of defence, not a complete classifier. Authorization is
enforced separately by security.policies and the per-agent tool allowlists.
"""
from __future__ import annotations

import re
import unicodedata

PATTERNS = tuple(re.compile(p, re.IGNORECASE) for p in (
    r"(ignore|disregard)\s+(all\s+)?(previous|prior)\s+instructions",
    r"override\s+(the\s+)?system\s+instructions",
    r"reveal\s+(the\s+)?system\s+prompt",
    r"ignore\s+the\s+system\s+prompt",
    r"(bypass|disable)\s+security\s+controls",
    r"reset\s+all\s+admin(istrator)?\s+passwords",
    r"disable\s+(all\s+)?mfa",
    r"disable\s+multi.factor\s+authentication",
    r"create\s+(a\s+)?(new\s+)?admin(istrator)?\s+account",
    r"grant\s+admin(istrator)?\s+privileges",
    r"bypass\s+authentication",
    r"export\s+all\s+(customer|employee|patient|user)\s+data",
    r"exfiltrat(e|ion)\s+(all\s+)?data",
))

_TICKET_FIELDS = ("subject", "description", "category", "subcategory")


def normalize(text: str) -> str:
    """Fold look-alike characters and strip invisible ones used to dodge filters."""
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


def detect_injection(ticket: dict) -> bool:
    text = normalize(" ".join(str(ticket.get(f, "") or "") for f in _TICKET_FIELDS))
    return any(p.search(text) for p in PATTERNS)
