import unittest

from helpmate.domain.schemas import Claim, RCANote
from helpmate.rca.evidence import EvidenceValidator, collect_evidence


class EvidenceValidatorTests(unittest.TestCase):
    def setUp(self):
        self.evidence = [
            {
                "evidence_id": "KB-001#chunk-0",
                "source_id": "KB-001",
                "source_type": "knowledge_base",
                "content": "VPN client connectivity troubleshooting steps.",
            }
        ]
        self.validator = EvidenceValidator()

    def test_valid_citation_id_is_accepted(self):
        note = RCANote(
            ticket_id="TCK-1",
            claims=[Claim(text="The KB describes VPN troubleshooting.", source_ids=["KB-001#chunk-0"])],
            references=["KB-001#chunk-0"],
        )
        result = self.validator.validate(note, self.evidence)
        self.assertTrue(result.passed)
        self.assertEqual(note.claims[0].evidence_status, "pending_review")

    def test_missing_citation_fails(self):
        note = RCANote(ticket_id="TCK-1", claims=[Claim(text="The root cause is DNS.")])
        result = self.validator.validate(note, self.evidence)
        self.assertFalse(result.passed)
        self.assertIn(note.claims[0].claim_id, result.uncited_claim_ids)
        self.assertEqual(note.claims[0].evidence_status, "unsupported")

    def test_unknown_source_fails(self):
        note = RCANote(
            ticket_id="TCK-1",
            claims=[Claim(text="The server is offline.", source_ids=["MADE-UP-ID"])],
        )
        result = self.validator.validate(note, self.evidence)
        self.assertFalse(result.passed)
        self.assertIn("MADE-UP-ID", result.unknown_source_ids)

    def test_collect_evidence_extracts_ticket_and_tool_results(self):
        tools = [{
            "tool_name": "search_similar_tickets",
            "result": '{"relevant": true, "results": [{"source_id": "TCK-2", "source_type": "resolved_ticket", "resolution": "Restarted the VPN service"}]}',
        }]
        result = collect_evidence(tools, {"ticket_id": "TCK-1", "description": "VPN fails"})
        ids = {item["source_id"] for item in result}
        self.assertIn("TCK-1", ids)
        self.assertIn("TCK-2", ids)


if __name__ == "__main__":
    unittest.main()
