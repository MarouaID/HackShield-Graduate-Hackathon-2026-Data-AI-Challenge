"""Small offline checks for Person A's synthetic-data pipeline."""

from __future__ import annotations

import re
import unittest

from vericlaim.person_a.extractors import extract_claim_evidence
from vericlaim.person_a.loader import (
    _load_claim,
    read_json,
    validate_bundle,
    CLAIMS_PATH,
    POLICIES_PATH,
)


class PersonAPipelineTests(unittest.TestCase):
    def test_all_four_synthetic_claims_validate_and_emit_traceable_evidence(self) -> None:
        claims = read_json(CLAIMS_PATH)
        policies = read_json(POLICIES_PATH)
        for claim_id in ("CLM-SYN-001", "CLM-SYN-002", "CLM-SYN-003", "CLM-SYN-004"):
            with self.subTest(claim_id=claim_id):
                raw = _load_claim(claims, claim_id)
                policy = next(row for row in policies if row["policy_id"] == raw["policy_id"])
                validation = validate_bundle(raw, policy)
                self.assertEqual(validation["status"], "validated")
                extracted = extract_claim_evidence(claim_id)
                self.assertTrue(extracted["evidences"])
                for evidence in extracted["evidences"]:
                    self.assertRegex(evidence.evidence_id, re.compile(r"^ev-[a-z0-9-]+$"))
                    self.assertIn(evidence.source_type, {"form", "image", "pdf", "audio", "contract"})
                    self.assertGreaterEqual(evidence.confidence, 0)
                    self.assertLessEqual(evidence.confidence, 1)

    def test_missing_attachment_is_observable_without_deleting_the_case(self) -> None:
        raw = _load_claim(read_json(CLAIMS_PATH), "CLM-SYN-001")
        raw["attachments"] = ["../sample-claim/this-file-is-missing.jpg"]
        policy = next(
            row for row in read_json(POLICIES_PATH)
            if row["policy_id"] == raw["policy_id"]
        )
        result = validate_bundle(raw, policy)
        self.assertEqual(result["status"], "invalid_input")
        self.assertEqual(result["resolved_attachments"][0]["status"], "missing")
        self.assertIn("claim_case", result)
        self.assertTrue(result["errors"])

    def test_internal_document_fields_are_normalized_to_evidence_contract_names(self) -> None:
        extracted = extract_claim_evidence("CLM-SYN-001")
        by_id = {evidence.evidence_id: evidence for evidence in extracted["evidences"]}
        self.assertEqual(by_id["ev-form-estimated-amount"].attributes["amount_eur"], 1850)
        self.assertEqual(by_id["ev-pdf-estimate-amount"].attributes["amount_eur"], 1850.0)
        self.assertEqual(by_id["ev-pdf-estimate-damage-zone"].attributes["zone"], "aile avant gauche et portiere avant gauche")
        self.assertNotIn("repair_estimate_amount_eur", by_id["ev-pdf-estimate-amount"].attributes)
        self.assertNotIn("repair_zone", by_id["ev-pdf-estimate-damage-zone"].attributes)


if __name__ == "__main__":
    unittest.main()
