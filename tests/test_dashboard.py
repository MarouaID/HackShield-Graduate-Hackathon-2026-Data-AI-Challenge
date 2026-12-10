"""Offline checks for the local review dashboard API payloads."""

from __future__ import annotations

import unittest

from vericlaim.web import get_case_payload, list_case_summaries


class DashboardTests(unittest.TestCase):
    def test_case_list_contains_the_four_synthetic_scenarios(self) -> None:
        summaries = list_case_summaries()
        self.assertEqual(
            {item["claim_id"] for item in summaries},
            {"CLM-SYN-001", "CLM-SYN-002", "CLM-SYN-003", "CLM-SYN-004"},
        )

    def test_dashboard_marks_decision_as_not_integrated_and_keeps_reference_separate(self) -> None:
        payload = get_case_payload("CLM-SYN-001")
        self.assertEqual(payload["decision_engine"]["status"], "not_integrated")
        self.assertEqual(payload["benchmark_reference"]["route"], "automatic")
        self.assertEqual(payload["evidence_store_status"], "partial_person_a")
        self.assertNotIn("resolved_path", str(payload))
        self.assertIn("C-01", payload["contract_clause_ids"])
        self.assertIn("C-05", payload["contract_clause_ids"])


if __name__ == "__main__":
    unittest.main()
